"""Load the three existing model bundles without changing their model packages."""

import json
import os
from functools import lru_cache
from pathlib import Path
from typing import Any

import joblib
import pandas as pd

from hamza_don_real_estate.core.model_registry import load_model
from hamza_don_real_estate.core.paths import MODEL_ARTIFACTS_DIR
from hamza_don_real_estate.models.valuation.real_data import canonical_inputs

MODEL_NAMES = ("risk", "valuation", "profit")
MODEL_TARGETS = {
    "risk": "risk_level",
    "valuation": "sale_price_pkr",
    "profit": "net_roi_3yr_pct",
}


class ModelUnavailable(RuntimeError):
    pass


class ModelClient:
    def __init__(
        self,
        name: str,
        version: str,
        root: Path = MODEL_ARTIFACTS_DIR,
        *,
        allow_synthetic: bool = False,
    ):
        self.name = name
        self.version = version
        self.synthetic_mode = False
        bundle_dir = root / name / version
        metadata_path = bundle_dir / "metadata.json"
        if not metadata_path.is_file():
            raise ModelUnavailable(f"{name} model metadata is missing")
        try:
            metadata = json.loads(metadata_path.read_text(encoding="utf-8"))
            self.output_transform = metadata.get("output_transform", "identity")
            if self.output_transform not in {"identity", "log1p"}:
                raise ValueError("Unsupported model output transform")
            self.features = metadata["feature_names"]
            if metadata.get("model_name") != name or metadata.get("version") != version:
                raise ValueError("Model identity does not match selected path")
            if metadata.get("target_column") != MODEL_TARGETS[name]:
                raise ValueError("Model target does not match its specialist role")
            if (
                not isinstance(self.features, list)
                or not self.features
                or any(not isinstance(feature, str) for feature in self.features)
                or len(set(self.features)) != len(self.features)
            ):
                raise ValueError("Model feature schema is empty")
            provenance = metadata.get("training_data_provenance")
            deployment_approved = metadata.get("deployment_approved") is True
            if provenance == "verified_real" and deployment_approved:
                self.synthetic_mode = False
            elif (
                allow_synthetic
                and provenance == "synthetic"
                and metadata.get("deployment_approved") is False
            ):
                self.synthetic_mode = True
            else:
                raise ValueError("Model provenance/approval does not permit recommendation use")
            self.model = load_model(name, version, root=root)
            if not callable(getattr(self.model, "predict", None)):
                raise ValueError("Model bundle has no predict method")
        except Exception as exc:
            raise ModelUnavailable(f"{name} model bundle is invalid") from exc

    def predict(self, listing: dict[str, Any]) -> Any:
        # The listing's asking price is the same feature as sale_price_pkr in the
        # profit training projection; valuation training excludes its target.
        inputs = dict(listing)
        if self.name == "valuation" and "location" in self.features:
            inputs = {**inputs, **canonical_inputs(inputs)}
            if inputs.get("latitude") is None or inputs.get("longitude") is None:
                raise ValueError("Valuation requires latitude and longitude")
        inputs.setdefault("sale_price_pkr", inputs.get("asking_price_pkr"))
        missing = [feature for feature in self.features if feature not in inputs]
        if missing:
            raise ValueError(f"Listing lacks required {self.name} model features")
        frame = pd.DataFrame([{feature: inputs[feature] for feature in self.features}], columns=self.features)
        result = self.model.predict(frame)
        if len(result) != 1:
            raise ValueError(f"{self.name} model returned an unexpected result count")
        value = result[0]
        value = value.item() if hasattr(value, "item") else value
        if self.output_transform == "log1p":
            import numpy as np
            value = float(np.expm1(value))
        return value


def load_model_clients(root: Path = MODEL_ARTIFACTS_DIR) -> dict[str, ModelClient]:
    allow_synthetic = os.getenv("HDRE_SYNTHETIC_DEMO", "false").casefold() == "true"
    default_version = "synthetic-v2" if allow_synthetic else "v1"
    versions = tuple(
        (name, os.getenv(f"HDRE_{name.upper()}_MODEL_VERSION", default_version))
        for name in MODEL_NAMES
    )
    return _load_model_clients_cached(root, versions, allow_synthetic)


@lru_cache(maxsize=8)
def _load_model_clients_cached(
    root: Path, versions: tuple[tuple[str, str], ...], allow_synthetic: bool
) -> dict[str, ModelClient]:
    # Load all three before processing any listing; no partial recommendation set.
    return {
        name: ModelClient(name, version, root=root, allow_synthetic=allow_synthetic)
        for name, version in versions
    }
