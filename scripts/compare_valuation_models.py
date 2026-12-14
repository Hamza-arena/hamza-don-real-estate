"""Compare independently trained valuation estimators on the balanced sale data."""
from __future__ import annotations

import json
import time
from pathlib import Path

import numpy as np
import pandas as pd
from sklearn.compose import ColumnTransformer
from sklearn.ensemble import ExtraTreesRegressor, GradientBoostingRegressor, RandomForestRegressor
from sklearn.impute import SimpleImputer
from sklearn.metrics import mean_absolute_error, r2_score
from sklearn.model_selection import GroupShuffleSplit
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import OneHotEncoder, OrdinalEncoder

from hamza_don_real_estate.models.valuation.real_data import FEATURES, TARGET, fingerprint, read_listings

SEED = 20261215


def scores(y, pred):
    err = np.abs(y - pred)
    return {
        "mae_pkr": float(mean_absolute_error(y, pred)),
        "r2": float(r2_score(y, pred)),
        "within_10_percent": float((err / y <= .10).mean() * 100),
        "within_20_percent": float((err / y <= .20).mean() * 100),
        "within_40_percent": float((err / y <= .40).mean() * 100),
        "count": int(len(y)),
    }


def forest(kind, leaf):
    cats = ["city", "location", "province_name", "property_type"]
    pre = ColumnTransformer([
        ("category", OneHotEncoder(handle_unknown="ignore", min_frequency=5), cats),
        ("numeric", SimpleImputer(strategy="median", keep_empty_features=True), [c for c in FEATURES if c not in cats]),
    ])
    klass = RandomForestRegressor if kind == "random_forest" else ExtraTreesRegressor
    model = klass(n_estimators=80, min_samples_leaf=leaf, max_features=.8, max_depth=24, n_jobs=1, random_state=SEED)
    return Pipeline([("preprocess", pre), ("model", model)])


def gradient_boosting():
    cats = ["city", "location", "province_name", "property_type"]
    numeric = [c for c in FEATURES if c not in cats]
    pre = ColumnTransformer([
        ("category", Pipeline([("impute", SimpleImputer(strategy="most_frequent")), ("encode", OrdinalEncoder(handle_unknown="use_encoded_value", unknown_value=-1))]), cats),
        ("numeric", SimpleImputer(strategy="median", keep_empty_features=True), numeric),
    ])
    return Pipeline([("preprocess", pre), ("model", GradientBoostingRegressor(n_estimators=180, learning_rate=.05, max_depth=3, loss="huber", random_state=SEED))])


def main():
    import argparse
    parser = argparse.ArgumentParser()
    parser.add_argument("--input", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    frame, audit = read_listings(args.input)
    groups = fingerprint(frame)
    train_idx, test_idx = next(GroupShuffleSplit(n_splits=1, test_size=.2, random_state=SEED).split(frame, groups=groups))
    train, test = frame.iloc[train_idx], frame.iloc[test_idx]
    candidates = [("random_forest", forest("random_forest", 3)), ("extra_trees", forest("extra_trees", 2)), ("gradient_boosting", gradient_boosting())]
    results = []
    fitted = {}
    for name, model in candidates:
        started = time.monotonic()
        model.fit(train[FEATURES], np.log1p(train[TARGET]))
        pred = np.maximum(0, np.expm1(model.predict(test[FEATURES])))
        row = {"model": name, "seconds": time.monotonic() - started, **scores(test[TARGET].to_numpy(), pred)}
        results.append(row); fitted[name] = model
        print(json.dumps(row), flush=True)
    selected = max(results, key=lambda row: (row["within_20_percent"], -row["mae_pkr"]))
    args.output.mkdir(parents=True, exist_ok=True)
    (args.output / "comparison.json").write_text(json.dumps({"input_audit": audit, "rows": len(frame), "selected": selected, "results": results}, indent=2), encoding="utf-8")
    print(json.dumps({"selected": selected, "results": results}, indent=2))


if __name__ == "__main__":
    main()
