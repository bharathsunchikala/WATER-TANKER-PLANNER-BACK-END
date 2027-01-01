"""Run with python -m app.ml.train_model from the project root."""

import json
from functools import lru_cache

import joblib
import numpy as np
from sklearn.dummy import DummyRegressor
from sklearn.ensemble import (
    GradientBoostingRegressor,
    IsolationForest,
    RandomForestRegressor,
)
from sklearn.linear_model import LinearRegression

from app.ml.evaluate_model import evaluate
from app.ml.language import train_language
from app.ml.paths import BUNDLE, METRICS, SEED, WATER
from app.ml.preprocess import prepare, split


def train():
    if not WATER.exists():
        from scripts.generate_dataset import main

        main()
    training, validation, test = split(*prepare())
    models = {
        "historical_mean": DummyRegressor(strategy="mean"),
        "linear_regression": LinearRegression(),
        "random_forest": RandomForestRegressor(n_estimators=48, min_samples_leaf=6, random_state=SEED),
        "gradient_boosting": GradientBoostingRegressor(n_estimators=120, max_depth=4, random_state=SEED),
    }
    scores = {name: evaluate(model.fit(*training), validation) for name, model in models.items()}
    best = min(scores, key=lambda name: scores[name]["mae_litres"])
    x, y = training
    anomaly = IsolationForest(n_estimators=64, contamination=0.02, random_state=SEED)
    anomaly.fit(np.column_stack([x[:, 0], y, y - x[:, 10]]))
    classifier, nlp_metrics = train_language()
    metrics = {
        "synthetic": True,
        "selected_model": best,
        "sample_counts": {"train": len(y), "validation": len(validation[1]), "test": len(test[1])},
        "validation": scores,
        "test": evaluate(models[best], test),
        "nlp": nlp_metrics,
    }
    bundle = {
        "name": best,
        "model": models[best],
        "anomaly": anomaly,
        "classifier": classifier,
        "metrics": metrics,
    }
    temporary = BUNDLE.with_suffix(".tmp")
    joblib.dump(bundle, temporary, compress=3)
    temporary.replace(BUNDLE)
    METRICS.write_text(json.dumps(metrics, indent=2) + "\n", encoding="utf-8")
    return bundle


@lru_cache(maxsize=1)
def load_models():
    return joblib.load(BUNDLE) if BUNDLE.exists() else train()


if __name__ == "__main__":
    print(json.dumps(train()["metrics"], indent=2))
