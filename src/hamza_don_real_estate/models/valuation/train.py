"""Valuation-only training entry point.

Run with: python -m hamza_don_real_estate.models.valuation.train
This module may read data/valuation/ and write artifacts/models/valuation/ only.
"""

from hamza_don_real_estate.core.paths import PROJECT_ROOT

MODEL_NAME = "valuation"
DATASET_PATH = PROJECT_ROOT / "data" / "valuation" / "valuation_train.csv"
TARGET_COLUMN = "sale_price_pkr"
ARTIFACT_DIR = PROJECT_ROOT / "artifacts" / "models" / MODEL_NAME
CONFIG_PATH = PROJECT_ROOT / "configs" / "valuation.yaml"


def main() -> None:
    raise SystemExit(
        "Valuation training code is not implemented yet. Its dataset is "
        f"{DATASET_PATH}, target is {TARGET_COLUMN}, and outputs belong in {ARTIFACT_DIR}."
    )


if __name__ == "__main__":
    main()
