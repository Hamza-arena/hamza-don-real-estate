"""Load versioned model bundles from the local artifact store."""

from pathlib import Path

import joblib

from hamza_don_real_estate.core.paths import MODEL_ARTIFACTS_DIR

SUPPORTED_MODELS = {"risk", "valuation", "profit"}


def load_model(model_name: str, version: str, root: Path = MODEL_ARTIFACTS_DIR):
    """Load a bundle saved at artifacts/models/<name>/<version>/model.joblib."""
    if model_name not in SUPPORTED_MODELS:
        raise ValueError(
            f"Unknown model {model_name!r}; choose one of {sorted(SUPPORTED_MODELS)}"
        )
    bundle_path = root / model_name / version / "model.joblib"
    if not bundle_path.is_file():
        raise FileNotFoundError(f"Model bundle not found: {bundle_path}")
    return joblib.load(bundle_path)
