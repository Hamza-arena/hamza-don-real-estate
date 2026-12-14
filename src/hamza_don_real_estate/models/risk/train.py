"""Risk-only training entry point.

Run with: python -m hamza_don_real_estate.models.risk.train
This module may read data/risk/ and write artifacts/models/risk/ only.
"""

from hamza_don_real_estate.core.paths import PROJECT_ROOT

MODEL_NAME = "risk"
DATASET_PATH = PROJECT_ROOT / "data" / "risk" / "risk_train.csv"
TARGET_COLUMN = "risk_level"
ARTIFACT_DIR = PROJECT_ROOT / "artifacts" / "models" / MODEL_NAME
CONFIG_PATH = PROJECT_ROOT / "configs" / "risk.yaml"


def main() -> None:
    raise SystemExit(
        "Risk training code is not implemented yet. Its dataset is "
        f"{DATASET_PATH}, target is {TARGET_COLUMN}, and outputs belong in {ARTIFACT_DIR}."
    )


if __name__ == "__main__":
    main()
