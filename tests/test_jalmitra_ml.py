import numpy as np
import pytest

from app.ml.evaluate_model import evaluate
from app.ml.paths import WATER
from app.ml.predict import deplete
from app.ml.preprocess import prepare, split
from app.ml.train_model import load_models
from scripts.generate_dataset import generate


def test_physical_balance_and_features(tmp_path):
    load_models()
    a = generate()
    assert len(a) >= 8760
    assert (
        a.starting_litres + a.municipal_litres + a.tanker_litres - a.usage_litres == a.tank_litres
    ).all()
    assert (a.starting_litres[1:].to_numpy() == a.tank_litres[:-1].to_numpy()).all()
    assert a.tank_litres.between(0, 20000).all()
    x, y = prepare(WATER)
    np.testing.assert_array_equal(y, a.usage_litres[24:])
    a.loc[48:, "usage_litres"] = 9999
    changed = tmp_path / "changed.csv"
    a.to_csv(changed, index=False)
    new_x, _ = prepare(changed)
    np.testing.assert_array_equal(x[:25], new_x[:25])
    assert not np.array_equal(x[25], new_x[25])


def test_selection_and_holdout():
    bundle = load_models()
    data = split(*prepare())
    metrics = bundle["metrics"]
    assert metrics["selected_model"] == min(
        metrics["validation"], key=lambda k: metrics["validation"][k]["mae_litres"]
    )
    assert evaluate(bundle["model"], data[-1]) == pytest.approx(metrics["test"])
    assert deplete(12500, [500] * 24) == 25
    assert deplete(-1, [500] * 24) == 0
