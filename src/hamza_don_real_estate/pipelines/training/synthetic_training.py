"""Train and hold out synthetic development models without changing model packages."""

import json
import hashlib
import math
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd
from sklearn.compose import ColumnTransformer
from sklearn.dummy import DummyClassifier, DummyRegressor
from sklearn.ensemble import RandomForestClassifier, RandomForestRegressor
from sklearn.metrics import (
    accuracy_score,
    balanced_accuracy_score,
    classification_report,
    confusion_matrix,
    f1_score,
    mean_absolute_error,
    mean_squared_error,
    median_absolute_error,
    precision_score,
    r2_score,
    recall_score,
)
from sklearn.model_selection import train_test_split
from sklearn.preprocessing import OneHotEncoder
from sklearn.pipeline import Pipeline

from hamza_don_real_estate.core.paths import MODEL_ARTIFACTS_DIR, PROJECT_ROOT
from hamza_don_real_estate.pipelines.artifacts import save_model_bundle
from hamza_don_real_estate.pipelines.data_quality.specs import SPECS

VERSION = "synthetic-v2"
RANDOM_STATE = 42
TEST_FRACTION = 0.2


def _json_safe(value: Any):
    if isinstance(value, dict):
        return {str(key): _json_safe(item) for key, item in value.items()}
    if isinstance(value, (list, tuple)):
        return [_json_safe(item) for item in value]
    if isinstance(value, (np.integer,)):
        return int(value)
    if isinstance(value, (np.floating,)):
        value = float(value)
    if isinstance(value, float) and not math.isfinite(value):
        return None
    if isinstance(value, (str, int, float, bool)) or value is None:
        return value
    return str(value)


def _atomic_json(path: Path, payload: dict[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_suffix(path.suffix + ".tmp")
    temporary.write_text(json.dumps(_json_safe(payload), indent=2), encoding="utf-8")
    temporary.replace(path)


def _load_task_data(model_name: str) -> tuple[pd.DataFrame, str]:
    spec = SPECS[model_name]
    path = PROJECT_ROOT / "data" / model_name / f"{model_name}_train.csv"
    if not path.is_file():
        raise FileNotFoundError(f"Synthetic starter dataset missing: {path}")
    frame = pd.read_csv(path, encoding="utf-8-sig")
    missing_columns = set(spec.columns) - set(frame.columns)
    if missing_columns:
        raise ValueError(f"{model_name} dataset missing columns: {sorted(missing_columns)}")
    frame = frame.loc[:, list(spec.columns)].copy()
    if len(frame) < 100:
        raise ValueError(f"{model_name} dataset has too few rows: {len(frame)}")
    if frame["property_id"].isna().any() or frame["property_id"].duplicated().any():
        raise ValueError(f"{model_name} dataset contains empty or duplicate property IDs")
    if frame[spec.target].isna().any():
        raise ValueError(f"{model_name} target contains missing values")
    numeric_features = [column for column in spec.numeric_ranges if column in frame.columns]
    for column in numeric_features:
        frame[column] = pd.to_numeric(frame[column], errors="raise")
        if not np.isfinite(frame[column].to_numpy(dtype=float)).all():
            raise ValueError(f"{model_name} column {column} has non-finite numbers")
    for column in spec.categorical:
        frame[column] = frame[column].astype("string").str.strip()
        if frame[column].isna().any() or frame[column].eq("").any():
            raise ValueError(f"{model_name} column {column} has missing categories")
    if model_name == "risk" and frame[spec.target].nunique() < 2:
        raise ValueError("Risk dataset needs at least two target classes")
    return frame, str(path.relative_to(PROJECT_ROOT))


def _shared_validation_property_ids(frames: dict[str, pd.DataFrame]) -> set[str]:
    """Create one risk-stratified property holdout shared by all specialists."""
    risk = frames["risk"]
    _, validation_ids = train_test_split(
        risk["property_id"].astype(str),
        test_size=TEST_FRACTION,
        random_state=RANDOM_STATE,
        stratify=risk[SPECS["risk"].target],
    )
    expected_ids = set(risk["property_id"].astype(str))
    for model_name, frame in frames.items():
        current_ids = set(frame["property_id"].astype(str))
        if current_ids != expected_ids:
            raise ValueError(
                f"{model_name} property IDs do not match the risk dataset; "
                "a shared recommendation holdout cannot be guaranteed"
            )
    return set(validation_ids.astype(str))


def _split(frame: pd.DataFrame, validation_property_ids: set[str]):
    property_ids = frame["property_id"].astype(str)
    known_ids = set(property_ids)
    if not validation_property_ids or not validation_property_ids <= known_ids:
        raise ValueError("Shared validation IDs are empty or missing from a model dataset")
    validation_mask = property_ids.isin(validation_property_ids)
    train_frame = frame.loc[~validation_mask].copy()
    validation_frame = frame.loc[validation_mask].copy()
    if len(validation_frame) != len(validation_property_ids):
        raise ValueError("Shared validation IDs are duplicated in a model dataset")
    return train_frame, validation_frame


def _build_pipeline(model_name: str, features: list[str]):
    spec = SPECS[model_name]
    categorical = [column for column in spec.categorical if column in features]
    numeric = [column for column in features if column not in categorical]
    transform = ColumnTransformer(
        transformers=[
            ("categorical", OneHotEncoder(handle_unknown="ignore"), categorical),
            ("numeric", "passthrough", numeric),
        ],
        remainder="drop",
    )
    if spec.task == "classification":
        estimator = RandomForestClassifier(
            n_estimators=300, min_samples_leaf=2, class_weight="balanced_subsample",
            random_state=RANDOM_STATE, n_jobs=1,
        )
    else:
        estimator = RandomForestRegressor(
            n_estimators=300, min_samples_leaf=2, random_state=RANDOM_STATE, n_jobs=1,
        )
    return Pipeline([("features", transform), ("estimator", estimator)])


def _train_and_validate(
    model_name: str,
    frame: pd.DataFrame,
    dataset_path: str,
    validation_property_ids: set[str],
    split_fingerprint: str,
) -> dict[str, Any]:
    spec = SPECS[model_name]
    train_frame, validation_frame = _split(frame, validation_property_ids)
    feature_names = [column for column in spec.columns if column not in {"property_id", spec.target}]
    X_train = train_frame[feature_names]
    y_train = train_frame[spec.target]
    X_valid = validation_frame[feature_names]
    y_valid = validation_frame[spec.target]

    model = _build_pipeline(model_name, feature_names)
    model.fit(X_train, y_train)
    prediction = model.predict(X_valid)
    metrics: dict[str, Any] = {
        "model": model_name,
        "version": VERSION,
        "task": spec.task,
        "dataset": dataset_path,
        "synthetic_data": True,
        "deployment_approved": False,
        "rows_total": len(frame),
        "rows_train": len(train_frame),
        "rows_validation": len(validation_frame),
        "features": feature_names,
        "target": spec.target,
        "random_state": RANDOM_STATE,
        "validation_fraction": TEST_FRACTION,
        "split_strategy": "shared_risk_stratified_property_id_holdout",
        "shared_validation_rows": len(validation_property_ids),
        "shared_validation_property_ids_sha256": split_fingerprint,
    }

    if spec.task == "classification":
        labels = sorted(frame[spec.target].unique().tolist())
        metrics["validation_target_distribution"] = y_valid.value_counts().sort_index().to_dict()
        dummy = DummyClassifier(strategy="most_frequent").fit(X_train, y_train)
        baseline = dummy.predict(X_valid)
        metrics.update({
            "accuracy": accuracy_score(y_valid, prediction),
            "balanced_accuracy": balanced_accuracy_score(y_valid, prediction),
            "precision_macro": precision_score(y_valid, prediction, average="macro", zero_division=0),
            "recall_macro": recall_score(y_valid, prediction, average="macro", zero_division=0),
            "f1_macro": f1_score(y_valid, prediction, average="macro", zero_division=0),
            "baseline_most_frequent_accuracy": accuracy_score(y_valid, baseline),
            "baseline_most_frequent_f1_macro": f1_score(y_valid, baseline, average="macro", zero_division=0),
            "labels": labels,
            "confusion_matrix": confusion_matrix(y_valid, prediction, labels=labels).tolist(),
            "classification_report": classification_report(y_valid, prediction, labels=labels, output_dict=True, zero_division=0),
        })
    else:
        y_valid_numeric = y_valid.astype(float)
        prediction_numeric = prediction.astype(float)
        baseline = DummyRegressor(strategy="median").fit(X_train, y_train).predict(X_valid)
        baseline_mae = mean_absolute_error(y_valid_numeric, baseline)
        model_mae = mean_absolute_error(y_valid_numeric, prediction_numeric)
        metrics.update({
            "mae": model_mae,
            "rmse": math.sqrt(mean_squared_error(y_valid_numeric, prediction_numeric)),
            "median_absolute_error": median_absolute_error(y_valid_numeric, prediction_numeric),
            "r2": r2_score(y_valid_numeric, prediction_numeric),
            "baseline_median_mae": baseline_mae,
            "mae_improvement_over_baseline_pct": (baseline_mae - model_mae) / baseline_mae * 100 if baseline_mae else None,
        })
        if model_name == "profit":
            metrics["roi_sign_accuracy"] = accuracy_score(y_valid_numeric > 0, prediction_numeric > 0)

    artifact_path = save_model_bundle(
        model,
        model_name=model_name,
        version=VERSION,
        feature_names=feature_names,
        target_column=spec.target,
        training_data=dataset_path,
        training_data_provenance="synthetic",
        deployment_approved=False,
    )
    report_dir = PROJECT_ROOT / "artifacts" / "reports" / VERSION
    report_path = report_dir / f"{model_name}_metrics.json"
    _atomic_json(report_path, metrics)
    prediction_frame = validation_frame[["property_id", spec.target]].copy()
    prediction_frame = prediction_frame.rename(columns={spec.target: "actual"})
    prediction_frame["predicted"] = prediction
    prediction_frame.to_csv(report_dir / f"{model_name}_validation_predictions.csv", index=False)
    return {
        **metrics,
        "artifact_path": str(artifact_path),
        "metrics_path": str(report_path),
    }


def train_all_synthetic_models() -> dict[str, Any]:
    loaded = {name: _load_task_data(name) for name in ("risk", "valuation", "profit")}
    frames = {name: value[0] for name, value in loaded.items()}
    validation_property_ids = _shared_validation_property_ids(frames)
    split_fingerprint = hashlib.sha256(
        "\n".join(sorted(validation_property_ids)).encode("utf-8")
    ).hexdigest()
    report_dir = PROJECT_ROOT / "artifacts" / "reports" / VERSION
    _atomic_json(report_dir / "shared_validation_manifest.json", {
        "version": VERSION,
        "synthetic_data_only": True,
        "split_strategy": "risk-stratified shared property-ID holdout",
        "validation_fraction": TEST_FRACTION,
        "random_state": RANDOM_STATE,
        "property_id_count": len(validation_property_ids),
        "property_ids_sha256": split_fingerprint,
        "property_ids": sorted(validation_property_ids),
    })
    results = {
        name: _train_and_validate(
            name, frames[name], loaded[name][1], validation_property_ids, split_fingerprint
        )
        for name in ("risk", "valuation", "profit")
    }
    summary = {
        "version": VERSION,
        "synthetic_data_only": True,
        "production_approved": False,
        "models": {
            name: {
                "artifact_path": result["artifact_path"],
                "metrics_path": result["metrics_path"],
                "rows_train": result["rows_train"],
                "rows_validation": result["rows_validation"],
                "primary_metric": result.get("f1_macro", result.get("mae")),
            }
            for name, result in results.items()
        },
        "validation_metrics": results,
    }
    summary_path = PROJECT_ROOT / "artifacts" / "reports" / VERSION / "summary.json"
    _atomic_json(summary_path, summary)
    summary["summary_path"] = str(summary_path)
    return summary
