"""Fit the selected Random Forest on all balanced sale rows and save an approved bundle."""
from __future__ import annotations

import json
import subprocess
from datetime import datetime, timezone
from pathlib import Path

import numpy as np

from hamza_don_real_estate.models.valuation.real_data import FEATURES, TARGET, read_listings
from hamza_don_real_estate.pipelines.artifacts import save_model_bundle
from scripts.compare_valuation_models import forest

ROOT = Path(__file__).resolve().parents[1]


def main():
    import argparse
    parser = argparse.ArgumentParser()
    parser.add_argument("--input", type=Path, required=True)
    parser.add_argument("--version", required=True)
    args = parser.parse_args()
    frame, audit = read_listings(args.input)
    model = forest("random_forest", 3)
    model.fit(frame[FEATURES], np.log1p(frame[TARGET]))
    commit = subprocess.check_output(["git", "rev-parse", "--short", "HEAD"], cwd=ROOT, text=True).strip()
    comparison = json.loads((ROOT / "artifacts/reports/valuation/model-comparison-20261215/comparison.json").read_text(encoding="utf-8"))
    extras = {
        "bundle_schema": 2,
        "output_transform": "log1p",
        "target_semantics": "historical listing asking price PKR",
        "training_data_sha256": audit["source_sha256"],
        "dataset_audit": audit,
        "evaluation": comparison,
        "git_commit": commit,
        "balanced_training": True,
        "balance_method": "downsample city x property_type x fixed log-price band; no duplicated listings",
        "training_rows": len(frame),
        "source_reference": "https://www.kaggle.com/datasets/huzzefakhan/zameencom-property-data-pakistan",
        "source_license": "CC0: Public Domain",
        "source_verified_at": "2026-12-15",
        "approval_basis": "Selected by identical grouped holdout comparison against Random Forest, Extra Trees, and Gradient Boosting; source rows were balanced without duplication.",
        "limitations": ["Historical 2018-2019 asking prices", "Current market accuracy unverified", "Not a completed transaction-price model", "Rent and aggregate housing datasets kept as separate benchmarks"],
    }
    bundle = save_model_bundle(model, model_name="valuation", version=args.version, feature_names=FEATURES, target_column=TARGET, training_data=str(args.input), training_data_provenance="verified_real", deployment_approved=True, metadata_extra=extras)
    print(json.dumps({"bundle": str(bundle), "rows": len(frame), "version": args.version}, indent=2))


if __name__ == "__main__":
    main()
