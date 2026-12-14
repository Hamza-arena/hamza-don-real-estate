"""Auto-dispatch incoming real CSVs to Risk, Valuation, and Profit refiners.

Drop CSVs in data/incoming/, add source_manifest.json, then run:
    python scripts/prepare_real_data.py
Original dataset filenames are kept; task selection is based on target columns.
"""

import argparse
import csv
import json
import sys
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from hamza_don_real_estate.pipelines.data_quality.refinement import (  # noqa: E402
    DataRefinementError,
    refine_dataset,
    validate_source_attestation,
)
from hamza_don_real_estate.pipelines.data_quality.specs import SPECS  # noqa: E402


def _headers(path: Path) -> set[str]:
    with path.open("r", newline="", encoding="utf-8-sig") as file:
        reader = csv.DictReader(file)
        fields = reader.fieldnames or []
        if not fields or len(fields) != len(set(fields)):
            raise ValueError("CSV needs one header row with unique column names")
        return set(fields)


def _read_manifest(csv_path: Path, incoming_dir: Path) -> tuple[dict[str, Any] | None, Path | None]:
    per_file = csv_path.with_suffix(".source.json")
    global_manifest = incoming_dir / "source_manifest.json"
    manifest_path = per_file if per_file.is_file() else global_manifest
    if not manifest_path.is_file():
        return None, None
    try:
        manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        raise ValueError(f"Could not read source manifest: {manifest_path.name}") from exc
    if not isinstance(manifest, dict):
        raise ValueError("Source manifest must be a JSON object")
    source_reference = manifest.get("source_reference")
    if not isinstance(source_reference, str) or not source_reference.strip() or "add your" in source_reference.casefold() or "replace with" in source_reference.casefold():
        raise ValueError("Source manifest needs a non-empty source_reference")
    validate_source_attestation(
        source_reference=source_reference,
        provenance=manifest.get("provenance"),
        acquisition_date=manifest.get("acquisition_date"),
        permitted_use_status=manifest.get("permitted_use_status"),
        permitted_use_reference=manifest.get("permitted_use_reference"),
    )
    mappings = manifest.get("column_map", {})
    if not isinstance(mappings, dict):
        raise ValueError("column_map must be a JSON object")
    for model_name, mapping in mappings.items():
        if model_name not in SPECS or not isinstance(mapping, dict):
            raise ValueError("column_map must map risk/valuation/profit to canonical-to-source objects")
        if any(not isinstance(key, str) or not isinstance(value, str) for key, value in mapping.items()):
            raise ValueError("Column map entries must be strings")
    return manifest, manifest_path


def prepare_directory(incoming_dir: Path) -> dict[str, Any]:
    incoming_dir = incoming_dir.expanduser().resolve()
    if not incoming_dir.is_dir():
        raise ValueError(f"Incoming data directory not found: {incoming_dir}")
    csv_files = sorted(path for path in incoming_dir.glob("*.csv") if path.is_file())
    if not csv_files:
        raise ValueError(f"No CSV files found in {incoming_dir}")

    report: dict[str, Any] = {"incoming_directory": str(incoming_dir), "files": []}
    for csv_path in csv_files:
        entry: dict[str, Any] = {"file": csv_path.name, "tasks": {}}
        try:
            manifest, manifest_path = _read_manifest(csv_path, incoming_dir)
            if manifest is None:
                raise ValueError(
                    f"Add {csv_path.stem}.source.json or a shared source_manifest.json with the source attestation"
                )
            headers = _headers(csv_path)
            entry["source_manifest"] = manifest_path.name if manifest_path else None
            found_target = False
            for model_name, spec in SPECS.items():
                mapping = manifest.get("column_map", {}).get(model_name, {})
                target_header = mapping.get(spec.target, spec.target)
                if target_header not in headers:
                    entry["tasks"][model_name] = {
                        "status": "skipped",
                        "reason": f"Target column {target_header!r} not found",
                    }
                    continue
                found_target = True
                try:
                    result = refine_dataset(
                        model_name=model_name,
                        input_path=csv_path,
                        source_reference=manifest["source_reference"],
                        provenance=manifest["provenance"],
                        acquisition_date=manifest["acquisition_date"],
                        permitted_use_status=manifest["permitted_use_status"],
                        permitted_use_reference=manifest["permitted_use_reference"],
                        output_dir=ROOT / "data" / model_name / "refined" / csv_path.stem,
                        column_map=mapping,
                        validation_fraction=float(manifest.get("validation_fraction", 0.2)),
                        seed=int(manifest.get("seed", 20261214)),
                        minimum_group_rows=int(manifest.get("minimum_group_rows", 5)),
                    )
                    entry["tasks"][model_name] = {
                        "status": result["status"],
                        "target": result["target"],
                        "train_rows": result["train_rows_after_balance"],
                        "validation_rows": result["validation_rows_unbalanced"],
                        "output_directory": result["output_directory"],
                    }
                except DataRefinementError as exc:
                    entry["tasks"][model_name] = {
                        "status": "blocked",
                        "reason": str(exc),
                        "quality_report": str(exc.report_path) if exc.report_path else None,
                    }
            if not found_target:
                entry["status"] = "blocked"
                entry["reason"] = "No supported target column found; no target will be inferred or invented"
            else:
                statuses = [task["status"] for task in entry["tasks"].values()]
                entry["status"] = "ready" if "blocked" not in statuses else "partial_or_blocked"
        except (OSError, UnicodeError, ValueError, csv.Error) as exc:
            entry["status"] = "blocked"
            entry["reason"] = str(exc)
        report["files"].append(entry)

    report["status"] = "ready" if all(row.get("status") == "ready" for row in report["files"]) else "review_required"
    report_path = incoming_dir / "dispatch_report.json"
    temp_path = report_path.with_suffix(".json.tmp")
    temp_path.write_text(json.dumps(report, indent=2, ensure_ascii=False), encoding="utf-8")
    temp_path.replace(report_path)
    report["report_file"] = str(report_path)
    return report


def main() -> int:
    parser = argparse.ArgumentParser(description="Automatically refine incoming real property CSVs by their target columns.")
    parser.add_argument("--input-dir", type=Path, default=ROOT / "data" / "incoming")
    args = parser.parse_args()
    try:
        report = prepare_directory(args.input_dir)
    except (OSError, ValueError) as exc:
        print(f"Data preparation stopped: {exc}", file=sys.stderr)
        return 2
    print(json.dumps(report, indent=2, ensure_ascii=False))
    return 0 if report["status"] == "ready" else 1


if __name__ == "__main__":
    raise SystemExit(main())
