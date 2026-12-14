"""Train and validate the three isolated estimators on starter synthetic data."""

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from hamza_don_real_estate.pipelines.training.synthetic_training import (  # noqa: E402
    train_all_synthetic_models,
)


def main() -> None:
    summary = train_all_synthetic_models()
    print(json.dumps({
        "version": summary["version"],
        "production_approved": summary["production_approved"],
        "summary_path": summary["summary_path"],
        "models": summary["models"],
    }, indent=2))


if __name__ == "__main__":
    main()
