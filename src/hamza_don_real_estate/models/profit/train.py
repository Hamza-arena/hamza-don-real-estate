"""Profit-only training entry point.

Run with: python -m hamza_don_real_estate.models.profit.train
This module may read data/profit/ and write artifacts/models/profit/ only.
"""

from hamza_don_real_estate.core.paths import PROJECT_ROOT

MODEL_NAME = "profit"
DATASET_PATH = PROJECT_ROOT / "data" / "profit" / "profit_train.csv"
TARGET_COLUMN = "net_roi_3yr_pct"
ARTIFACT_DIR = PROJECT_ROOT / "artifacts" / "models" / MODEL_NAME
CONFIG_PATH = PROJECT_ROOT / "configs" / "profit.yaml"


def main() -> None:
    raise SystemExit(
        "Profit training code is not implemented yet. Its dataset is "
        f"{DATASET_PATH}, target is {TARGET_COLUMN}, and outputs belong in {ARTIFACT_DIR}."
    )


if __name__ == "__main__":
    main()
