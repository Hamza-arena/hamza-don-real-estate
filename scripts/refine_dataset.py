"""Refine and balance one attested real-world dataset without synthesizing rows.

Example:
python scripts/refine_dataset.py --model risk --input C:/data/risk.csv \
  --source-reference "licensed export" --provenance verified_real \
  --acquisition-date 2026-06-01 --permitted-use-status licensed \
  --permitted-use-reference "dataset license ID or terms URL"
"""

import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from hamza_don_real_estate.pipelines.data_quality.refinement import (  # noqa: E402
    DataRefinementError,
    refine_dataset,
)


def main() -> int:
    parser = argparse.ArgumentParser(description="Validate, deduplicate, split, and balance one real property dataset.")
    parser.add_argument("--model", required=True, choices=("risk", "valuation", "profit"))
    parser.add_argument("--input", required=True, type=Path, help="Source CSV path")
    parser.add_argument("--source-reference", required=True, help="Dataset/license/export reference for the audit manifest")
    parser.add_argument("--provenance", required=True, choices=("verified_real",), help="Explicit user attestation; this does not independently verify truth")
    parser.add_argument("--acquisition-date", required=True, help="Source acquisition/export date in YYYY-MM-DD format")
    parser.add_argument(
        "--permitted-use-status", required=True,
        choices=("licensed", "public_open_data", "consented", "first_party", "other_documented"),
        help="Explicit operator attestation of the allowed-use basis",
    )
    parser.add_argument("--permitted-use-reference", required=True, help="License, terms, consent, or other permission reference")
    parser.add_argument("--column-map", type=Path, help="Optional JSON mapping canonical_column -> source_column")
    parser.add_argument("--output-dir", type=Path, help="Parent output directory; a unique run folder is created inside it")
    parser.add_argument("--validation-fraction", type=float, default=0.2)
    parser.add_argument("--seed", type=int, default=20261214)
    parser.add_argument("--minimum-group-rows", type=int, default=5)
    args = parser.parse_args()

    column_map = None
    if args.column_map:
        try:
            column_map = json.loads(args.column_map.read_text(encoding="utf-8"))
            if not isinstance(column_map, dict) or any(
                not isinstance(key, str) or not isinstance(value, str)
                for key, value in column_map.items()
            ):
                raise ValueError("Column map must be a JSON object of string-to-string mappings")
        except (OSError, json.JSONDecodeError, ValueError) as exc:
            parser.error(f"Could not read column map: {exc}")

    try:
        report = refine_dataset(
            model_name=args.model,
            input_path=args.input,
            source_reference=args.source_reference,
            provenance=args.provenance,
            acquisition_date=args.acquisition_date,
            permitted_use_status=args.permitted_use_status,
            permitted_use_reference=args.permitted_use_reference,
            output_dir=args.output_dir,
            column_map=column_map,
            validation_fraction=args.validation_fraction,
            seed=args.seed,
            minimum_group_rows=args.minimum_group_rows,
        )
    except DataRefinementError as exc:
        print(f"Dataset blocked: {exc}", file=sys.stderr)
        if exc.report_path:
            print(f"Audit report: {exc.report_path}", file=sys.stderr)
        return 2
    print(json.dumps({
        "status": report["status"],
        "model": report["model"],
        "input_rows": report["input_rows"],
        "clean_unique_rows": report["clean_unique_rows"],
        "train_rows_after_balance": report["train_rows_after_balance"],
        "validation_rows_unbalanced": report["validation_rows_unbalanced"],
        "output_directory": report["output_directory"],
    }, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
