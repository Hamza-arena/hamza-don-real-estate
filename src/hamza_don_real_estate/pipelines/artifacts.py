"""Utilities for saving deployable, versioned model bundles."""

import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import joblib

from hamza_don_real_estate.core.paths import MODEL_ARTIFACTS_DIR

MODEL_TARGETS = {
    "risk": "risk_level",
    "valuation": "sale_price_pkr",
    "profit": "net_roi_3yr_pct",
}


def save_model_bundle(
    model: Any,
    *,
    model_name: str,
    version: str,
    feature_names: list[str],
    target_column: str,
    training_data: str,
    training_data_provenance: str = "synthetic",
    deployment_approved: bool = False,
    metadata_extra: dict[str, Any] | None = None,
    root: Path = MODEL_ARTIFACTS_DIR,
) -> Path:
    """Persist a model bundle under that model's independent version folder."""
    if model_name not in MODEL_TARGETS:
        raise ValueError(f"Unsupported specialist model: {model_name}")
    if not version or Path(version).name != version or version in {".", ".."}:
        raise ValueError("Model version must be a single safe folder name")
    if target_column != MODEL_TARGETS[model_name]:
        raise ValueError(f"{model_name} model target must be {MODEL_TARGETS[model_name]}")
    if not feature_names or any(not isinstance(name, str) for name in feature_names):
        raise ValueError("Model feature names must be a non-empty list of strings")
    if len(feature_names) != len(set(feature_names)) or target_column in feature_names:
        raise ValueError("Model feature names must be unique and exclude the target")
    if deployment_approved and training_data_provenance != "verified_real":
        raise ValueError("Only models trained on verified real data can be deployment-approved")
    reserved = {'model_name','version','feature_names','target_column','training_data','training_data_provenance','deployment_approved','created_at_utc'}
    if reserved.intersection(metadata_extra or {}):
        raise ValueError('Extra metadata cannot override reserved fields')
    destination = root / model_name / version
    destination.mkdir(parents=True, exist_ok=False)
    joblib.dump(model, destination / "model.joblib")
    metadata = {
        "model_name": model_name,
        "version": version,
        "feature_names": feature_names,
        "target_column": target_column,
        "training_data": training_data,
        "training_data_provenance": training_data_provenance,
        "deployment_approved": deployment_approved,
        "created_at_utc": datetime.now(timezone.utc).isoformat(),
    }
    if metadata_extra:
        metadata.update(metadata_extra)
    (destination / "metadata.json").write_text(
        json.dumps(metadata, indent=2), encoding="utf-8"
    )
    return destination
