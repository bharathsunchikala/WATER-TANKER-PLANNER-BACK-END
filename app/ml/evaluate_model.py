import json

import joblib
from sklearn.metrics import mean_absolute_error, r2_score, root_mean_squared_error

from app.ml.paths import BUNDLE
from app.ml.preprocess import prepare, split


def evaluate(model, sample):
    x, y = sample
    predicted = model.predict(x)
    return {
        "mae_litres": float(mean_absolute_error(y, predicted)),
        "rmse_litres": float(root_mean_squared_error(y, predicted)),
        "r2": float(r2_score(y, predicted)),
    }


if __name__ == "__main__":
    bundle = joblib.load(BUNDLE)
    test = split(*prepare())[2]
    print(json.dumps({bundle["name"]: evaluate(bundle["model"], test)}, indent=2))
