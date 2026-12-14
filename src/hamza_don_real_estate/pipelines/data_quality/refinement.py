"""Auditable, deterministic real-data cleaning and training-only balancing.

No language model, imputation, synthetic row generation, or fuzzy fact repair is used.
"""

import csv
import hashlib
import json
import random
import statistics
import unicodedata
from collections import Counter, defaultdict
from datetime import date, datetime, timezone
from decimal import Decimal, InvalidOperation
from pathlib import Path
from typing import Any

from hamza_don_real_estate.core.paths import PROJECT_ROOT
from hamza_don_real_estate.pipelines.data_quality.specs import SPECS, DatasetSpec

INTEGER_COLUMNS = {
    "area_sqft", "bedrooms", "bathrooms", "year_built", "floor", "parking_spaces",
    "document_completeness_pct", "crime_index_0_100",
}
PLOT_NOT_APPLICABLE_FIELDS = {"year_built", "bedrooms", "bathrooms", "floor", "parking_spaces"}


class DataRefinementError(ValueError):
    """Input data cannot be safely turned into a model-ready dataset."""

    report_path: Path | None = None


PERMITTED_USE_STATUSES = {
    "licensed", "public_open_data", "consented", "first_party", "other_documented",
}


def validate_source_attestation(
    *,
    source_reference: str,
    provenance: str,
    acquisition_date: str,
    permitted_use_status: str,
    permitted_use_reference: str,
) -> str:
    """Validate required source metadata; values remain an operator attestation."""
    if provenance != "verified_real":
        raise DataRefinementError("Only user-attested verified_real sources can enter this real-data pipeline")
    if not isinstance(source_reference, str) or not source_reference.strip():
        raise DataRefinementError("Provide a non-empty source reference such as a licensed export name or URL")
    try:
        acquired = date.fromisoformat(acquisition_date)
    except (TypeError, ValueError) as exc:
        raise DataRefinementError("acquisition_date must use YYYY-MM-DD format") from exc
    if acquired.isoformat() != acquisition_date:
        raise DataRefinementError("acquisition_date must use YYYY-MM-DD format")
    if acquired > datetime.now(timezone.utc).date():
        raise DataRefinementError("acquisition_date cannot be in the future")
    if not isinstance(permitted_use_status, str) or permitted_use_status not in PERMITTED_USE_STATUSES:
        allowed = ", ".join(sorted(PERMITTED_USE_STATUSES))
        raise DataRefinementError(f"permitted_use_status must be one of: {allowed}")
    if not isinstance(permitted_use_reference, str) or not permitted_use_reference.strip():
        raise DataRefinementError("Provide a permission or terms reference for the permitted-use attestation")
    return acquired.isoformat()


def _sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as file:
        for block in iter(lambda: file.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def _clean_text(value: str) -> str:
    return " ".join(unicodedata.normalize("NFC", value).strip().split())


def _parse_number(value: str, field: str, spec: DatasetSpec) -> str:
    try:
        number = Decimal(value.replace(",", "").strip())
    except (InvalidOperation, AttributeError) as exc:
        raise ValueError(f"{field}: not a valid number") from exc
    if not number.is_finite():
        raise ValueError(f"{field}: non-finite number")
    minimum, maximum = spec.numeric_ranges[field]
    if minimum is not None and number < Decimal(str(minimum)):
        raise ValueError(f"{field}: below allowed minimum {minimum}")
    if maximum is not None and number > Decimal(str(maximum)):
        raise ValueError(f"{field}: above allowed maximum {maximum}")
    if field in INTEGER_COLUMNS:
        if number != number.to_integral_value():
            raise ValueError(f"{field}: expected a whole number")
        return str(int(number))
    return format(number.normalize(), "f")


def _canonicalize(raw: dict[str, str | None], row_number: int, spec: DatasetSpec, source_columns: dict[str, str]) -> dict[str, str]:
    row: dict[str, str] = {}
    errors: list[str] = []
    for field in spec.columns:
        source_column = source_columns[field]
        value = raw.get(source_column)
        cleaned = _clean_text(value or "")
        if (
            row.get("property_type") == "plot"
            and field in PLOT_NOT_APPLICABLE_FIELDS
            and cleaned.casefold() in {"", "n/a", "na", "not applicable", "0"}
        ):
            # Zero is the documented not-applicable encoding for undeveloped land.
            row[field] = "0"
            continue
        if not cleaned:
            errors.append(f"{field}: missing value")
            continue
        if field in spec.numeric_ranges:
            try:
                if field == "year_built" and row.get("property_type") == "plot" and cleaned == "0":
                    row[field] = "0"
                    continue
                row[field] = _parse_number(cleaned, field, spec)
            except ValueError as exc:
                errors.append(str(exc))
            continue
        if field == "property_id":
            row[field] = cleaned
            continue
        if field == "city":
            row[field] = cleaned.title()
            continue
        if field in spec.enum_values:
            key = cleaned.casefold().replace("-", "_")
            canonical = spec.enum_values[field].get(key)
            if canonical is None:
                errors.append(f"{field}: unsupported category {cleaned!r}")
            else:
                row[field] = canonical
            continue
        row[field] = cleaned

    year_field = "year_built"
    if year_field in row and int(row[year_field]) > datetime.now().year + 1:
        errors.append(f"{year_field}: later than the current year")
    if not row.get("property_id"):
        errors.append("property_id: empty identifier")
    if errors:
        raise ValueError("; ".join(errors))
    row["_source_row"] = str(row_number)
    return row


def _read_source(path: Path, spec: DatasetSpec, column_map: dict[str, str] | None):
    if not path.is_file():
        raise DataRefinementError(f"Input file not found: {path}")
    try:
        with path.open("r", newline="", encoding="utf-8-sig") as file:
            reader = csv.DictReader(file)
            headers = reader.fieldnames or []
            if not headers or len(headers) != len(set(headers)):
                raise DataRefinementError("CSV must have one header row with unique column names")
            mapping = column_map or {}
            unknown_targets = set(mapping) - set(spec.columns)
            if unknown_targets:
                raise DataRefinementError(f"Column map contains unknown canonical fields: {sorted(unknown_targets)}")
            source_columns = {field: mapping.get(field, field) for field in spec.columns}
            missing = {source for source in source_columns.values() if source not in headers}
            if missing:
                raise DataRefinementError(f"Required source columns are missing: {sorted(missing)}")
            if len(set(source_columns.values())) != len(source_columns):
                raise DataRefinementError("Column map must map each canonical field to a distinct source column")
            canonical_rows = []
            quarantine = []
            row_count = 0
            for row_number, raw in enumerate(reader, start=2):
                row_count += 1
                try:
                    canonical_rows.append(_canonicalize(raw, row_number, spec, source_columns))
                except ValueError as exc:
                    quarantine.append({
                        "source_row": row_number,
                        "property_id": _clean_text(raw.get(source_columns["property_id"]) or ""),
                        "quality_reason": str(exc),
                        "data_json": json.dumps(raw, ensure_ascii=False, sort_keys=True),
                    })
            if row_count == 0:
                raise DataRefinementError("Input CSV contains a header but no data rows")
            return canonical_rows, quarantine, row_count, headers, source_columns
    except UnicodeDecodeError as exc:
        raise DataRefinementError("CSV must be UTF-8 or UTF-8 with BOM") from exc
    except csv.Error as exc:
        raise DataRefinementError("CSV could not be parsed") from exc


def _deduplicate(rows: list[dict[str, str]], quarantine: list[dict[str, Any]], fields: tuple[str, ...]):
    grouped: dict[str, list[dict[str, str]]] = defaultdict(list)
    for row in rows:
        grouped[row["property_id"].casefold()].append(row)
    clean: list[dict[str, str]] = []
    conflict_count = 0
    duplicate_count = 0
    for property_key, entries in grouped.items():
        signatures = {tuple(item[field] for field in fields if field != "property_id") for item in entries}
        if len(signatures) > 1:
            conflict_count += len(entries)
            for item in entries:
                quarantine.append({
                    "source_row": item["_source_row"], "property_id": item["property_id"],
                    "quality_reason": "conflicting rows share the same property_id",
                    "data_json": json.dumps({field: item[field] for field in fields}, ensure_ascii=False, sort_keys=True),
                })
            continue
        clean.append(entries[0])
        for duplicate in entries[1:]:
            duplicate_count += 1
            quarantine.append({
                "source_row": duplicate["_source_row"], "property_id": duplicate["property_id"],
                "quality_reason": "exact duplicate property_id row",
                "data_json": json.dumps({field: duplicate[field] for field in fields}, ensure_ascii=False, sort_keys=True),
            })
    return clean, duplicate_count, conflict_count


def _split(rows: list[dict[str, str]], spec: DatasetSpec, validation_fraction: float, seed: int):
    rng = random.Random(seed)
    train: list[dict[str, str]] = []
    validation: list[dict[str, str]] = []
    if spec.task == "classification":
        groups: dict[str, list[dict[str, str]]] = defaultdict(list)
        for row in rows:
            groups[row[spec.target]].append(row)
        if len(groups) < 2 or any(len(group) < 2 for group in groups.values()):
            raise DataRefinementError("Risk data needs at least two labels with at least two rows per label")
        for group_rows in groups.values():
            rng.shuffle(group_rows)
            count = max(1, round(len(group_rows) * validation_fraction))
            count = min(count, len(group_rows) - 1)
            validation.extend(group_rows[:count])
            train.extend(group_rows[count:])
    else:
        rng.shuffle(rows)
        validation_count = max(1, round(len(rows) * validation_fraction))
        validation_count = min(validation_count, len(rows) - 2)
        validation = rows[:validation_count]
        train = rows[validation_count:]
    if len(train) < 10 or len(validation) < 2:
        raise DataRefinementError("Not enough valid rows for a separate train and validation split")
    return train, validation


def _balance_training(rows: list[dict[str, str]], spec: DatasetSpec, seed: int, minimum_group_rows: int):
    rng = random.Random(seed)
    groups: dict[str, list[dict[str, str]]] = defaultdict(list)
    if spec.task == "classification":
        for row in rows:
            groups[row[spec.target]].append(row)
        group_description = spec.target
    else:
        for row in rows:
            key = f"{row['city'].casefold()}|{row['property_type']}"
            groups[key].append(row)
        group_description = "city × property_type"

    if len(groups) == 1:
        return sorted(rows, key=lambda row: row["property_id"].casefold()), [], {
            "method": "none_single_group", "group_by": group_description,
            "before": {key: len(value) for key, value in groups.items()},
            "after": {key: len(value) for key, value in groups.items()},
            "excluded_rare_group_rows": 0,
        }

    rare_groups = {key: value for key, value in groups.items() if len(value) < minimum_group_rows}
    eligible = {key: value for key, value in groups.items() if len(value) >= minimum_group_rows}
    if len(eligible) < 2:
        raise DataRefinementError(
            f"Cannot balance {group_description}: fewer than two groups have {minimum_group_rows} rows; "
            "collect more verified examples instead of duplicating or inventing rows"
        )
    target_count = min(len(value) for value in eligible.values())
    balanced = []
    for key in sorted(eligible):
        chosen = rng.sample(eligible[key], target_count)
        balanced.extend(chosen)
    excluded = [row for values in rare_groups.values() for row in values]
    before = {key: len(value) for key, value in sorted(groups.items())}
    after = {key: target_count for key in sorted(eligible)}
    return sorted(balanced, key=lambda row: row["property_id"].casefold()), excluded, {
        "method": "deterministic_downsample_without_replacement",
        "group_by": group_description,
        "before": before,
        "after": after,
        "excluded_rare_group_rows": len(excluded),
        "minimum_group_rows": minimum_group_rows,
    }


def _quartile_summary(rows: list[dict[str, str]], target: str):
    values = sorted(float(row[target]) for row in rows)
    if not values:
        return {}
    def at(fraction):
        return values[round((len(values) - 1) * fraction)]
    return {"min": values[0], "p25": at(0.25), "median": statistics.median(values), "p75": at(0.75), "max": values[-1]}


def _target_summary(rows: list[dict[str, str]], spec: DatasetSpec):
    if spec.task == "classification":
        return dict(sorted(Counter(row[spec.target] for row in rows).items()))
    return _quartile_summary(rows, spec.target)


def _group_counts(rows: list[dict[str, str]], spec: DatasetSpec):
    if spec.task == "classification":
        return dict(sorted(Counter(row[spec.target] for row in rows).items()))
    key_name = "city × property_type"
    counts = Counter(f"{row['city'].casefold()}|{row['property_type']}" for row in rows)
    return {key_name: dict(sorted(counts.items()))}


def _outlier_flags(rows: list[dict[str, str]], spec: DatasetSpec):
    candidate_fields = [field for field in spec.numeric_ranges if field == spec.target or field in {"area_sqft", "sale_price_pkr", "monthly_rent_pkr", "distance_to_cbd_km"}]
    flags = []
    summary = {}
    for field in candidate_fields:
        values = sorted(float(row[field]) for row in rows)
        if len(values) < 4:
            summary[field] = 0
            continue
        q1 = values[round((len(values) - 1) * 0.25)]
        q3 = values[round((len(values) - 1) * 0.75)]
        spread = q3 - q1
        lower, upper = q1 - 1.5 * spread, q3 + 1.5 * spread
        count = 0
        for row in rows:
            value = float(row[field])
            if value < lower or value > upper:
                count += 1
                flags.append({
                    "property_id": row["property_id"], "column": field,
                    "value": row[field], "lower_iqr_fence": round(lower, 6),
                    "upper_iqr_fence": round(upper, 6),
                    "action": "flagged_and_retained_for_review",
                })
        summary[field] = count
    return flags, summary


def _write_csv(path: Path, fieldnames: list[str], rows: list[dict[str, Any]]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    temp_path = path.with_suffix(path.suffix + ".tmp")
    with temp_path.open("w", newline="", encoding="utf-8-sig") as file:
        writer = csv.DictWriter(file, fieldnames=fieldnames, extrasaction="ignore")
        writer.writeheader()
        writer.writerows(rows)
    temp_path.replace(path)


def _write_json(path: Path, data: dict[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    temp_path = path.with_suffix(path.suffix + ".tmp")
    temp_path.write_text(json.dumps(data, indent=2, ensure_ascii=False), encoding="utf-8")
    temp_path.replace(path)


def _public_rows(rows: list[dict[str, str]], spec: DatasetSpec):
    return [{field: row[field] for field in spec.columns} for row in rows]


def refine_dataset(
    *,
    model_name: str,
    input_path: Path,
    source_reference: str,
    provenance: str,
    acquisition_date: str,
    permitted_use_status: str,
    permitted_use_reference: str,
    output_dir: Path | None = None,
    column_map: dict[str, str] | None = None,
    validation_fraction: float = 0.2,
    seed: int = 20261214,
    minimum_group_rows: int = 5,
) -> dict[str, Any]:
    """Refine one task CSV; validation rows retain their natural distribution."""
    if model_name not in SPECS:
        raise DataRefinementError(f"Unknown model dataset: {model_name}")
    acquisition_date = validate_source_attestation(
        source_reference=source_reference,
        provenance=provenance,
        acquisition_date=acquisition_date,
        permitted_use_status=permitted_use_status,
        permitted_use_reference=permitted_use_reference,
    )
    if not 0.05 <= validation_fraction <= 0.4:
        raise DataRefinementError("validation_fraction must be between 0.05 and 0.40")
    if minimum_group_rows < 2:
        raise DataRefinementError("minimum_group_rows must be at least 2")

    spec = SPECS[model_name]
    source = input_path.expanduser().resolve()
    known_synthetic = {
        (PROJECT_ROOT / "data" / "master_synthetic.csv").resolve(),
        (PROJECT_ROOT / "data" / "risk" / "risk_train.csv").resolve(),
        (PROJECT_ROOT / "data" / "valuation" / "valuation_train.csv").resolve(),
        (PROJECT_ROOT / "data" / "profit" / "profit_train.csv").resolve(),
    }
    if source in known_synthetic or "synthetic" in source.name.casefold():
        raise DataRefinementError("Synthetic starter data is blocked; provide a real verified source file")
    if not source.is_file():
        raise DataRefinementError(f"Input file not found: {source}")

    output_base = (output_dir or (PROJECT_ROOT / "data" / model_name / "refined")).expanduser().resolve()
    run_id = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%S%fZ")
    output = output_base / run_id
    source_hash = _sha256(source)
    valid_rows, quarantine, input_rows, headers, source_columns = _read_source(source, spec, column_map)
    clean_rows, exact_duplicates, conflicting_duplicates = _deduplicate(valid_rows, quarantine, spec.columns)
    # Add review flags only; plausible high-value properties remain in the real data.
    outlier_rows, outlier_summary = _outlier_flags(clean_rows, spec)
    report: dict[str, Any] = {
        "status": "processing",
        "model": model_name,
        "task": spec.task,
        "target": spec.target,
        "input_file_name": source.name,
        "source_reference": source_reference.strip(),
        "source_provenance": "verified_real (user attestation; not independently verified by code)",
        "acquisition_date": acquisition_date,
        "permitted_use_status": permitted_use_status,
        "permitted_use_reference": permitted_use_reference.strip(),
        "source_sha256": source_hash,
        "input_rows": input_rows,
        "valid_rows_before_deduplication": len(valid_rows),
        "clean_unique_rows": len(clean_rows),
        "quarantined_rows": len(quarantine),
        "exact_duplicate_rows_removed": exact_duplicates,
        "conflicting_duplicate_rows_quarantined": conflicting_duplicates,
        "unrecognized_source_columns_ignored": sorted(set(headers) - set(source_columns.values())),
        "column_mapping": column_map or {},
        "target_distribution_before_split": _target_summary(clean_rows, spec),
        "outlier_rows_by_column": outlier_summary,
        "outliers_are_retained": True,
        "synthetic_rows_created": 0,
        "duplicate_rows_created": 0,
        "validation_fraction": validation_fraction,
        "seed": seed,
        "created_at_utc": datetime.now(timezone.utc).isoformat(),
        "run_id": run_id,
        "output_directory": str(output),
    }

    try:
        if len(clean_rows) < 20:
            raise DataRefinementError(
                f"Only {len(clean_rows)} valid unique rows remain; at least 20 are needed to split safely"
            )
        train_rows, validation_rows = _split(clean_rows, spec, validation_fraction, seed)
        unbalanced_train_counts = Counter(
            row[spec.target] if spec.task == "classification" else f"{row['city'].casefold()}|{row['property_type']}"
            for row in train_rows
        )
        balanced_rows, balance_excluded, balance_report = _balance_training(
            train_rows, spec, seed, minimum_group_rows
        )
        if len(balanced_rows) < 20:
            raise DataRefinementError("Balancing left fewer than 20 training rows; add examples to under-represented groups")
        training_ids = {row["property_id"].casefold() for row in balanced_rows}
        validation_ids = {row["property_id"].casefold() for row in validation_rows}
        if training_ids & validation_ids:
            raise DataRefinementError("Property ID leakage detected between train and validation splits")
        if len(training_ids) != len(balanced_rows):
            raise DataRefinementError("Duplicate property IDs detected in the balanced training output")

        report.update({
            "status": "ready_for_model_training",
            "train_rows_before_balance": len(train_rows),
            "train_rows_after_balance": len(balanced_rows),
            "validation_rows_unbalanced": len(validation_rows),
            "train_groups_before_balance": dict(sorted(unbalanced_train_counts.items())),
            "train_groups_after_balance": _group_counts(balanced_rows, spec),
            "validation_groups_before_balance": _group_counts(validation_rows, spec),
            "balance": balance_report,
            "target_distribution_after_balance": _target_summary(balanced_rows, spec),
            "validation_target_distribution": _target_summary(validation_rows, spec),
            "balance_excluded_rows": len(balance_excluded),
            "quarantine_reasons": dict(Counter(row["quality_reason"] for row in quarantine)),
        })

        output.mkdir(parents=True, exist_ok=True)
        columns = list(spec.columns)
        _write_csv(output / "refined_all.csv", columns, _public_rows(clean_rows, spec))
        _write_csv(output / "train.csv", columns, _public_rows(balanced_rows, spec))
        _write_csv(output / "validation.csv", columns, _public_rows(validation_rows, spec))
        _write_csv(output / "quarantine.csv", ["source_row", "property_id", "quality_reason", "data_json"], quarantine)
        _write_csv(
            output / "balance_excluded.csv", list(spec.columns) + ["balance_reason"],
            [{**{field: row[field] for field in spec.columns}, "balance_reason": "group below minimum rows"} for row in balance_excluded],
        )
        _write_csv(output / "outliers_for_review.csv", ["property_id", "column", "value", "lower_iqr_fence", "upper_iqr_fence", "action"], outlier_rows)

        output_hashes = {
            name: _sha256(output / name)
            for name in ("refined_all.csv", "train.csv", "validation.csv", "quarantine.csv", "balance_excluded.csv", "outliers_for_review.csv")
        }
        manifest = {
            "model": model_name,
            "run_id": run_id,
            "target_column": spec.target,
            "feature_columns": [column for column in spec.columns if column not in {"property_id", spec.target}],
            "source_provenance": "verified_real (user attestation)",
            "source_reference": source_reference.strip(),
            "acquisition_date": acquisition_date,
            "permitted_use_status": permitted_use_status,
            "permitted_use_reference": permitted_use_reference.strip(),
            "source_sha256": source_hash,
            "output_sha256": output_hashes,
            "synthetic_rows_created": 0,
            "duplicate_rows_created": 0,
            "train_file": str(output / "train.csv"),
            "validation_file": str(output / "validation.csv"),
        }
        _write_json(output / "quality_report.json", report)
        _write_json(output / "manifest.json", manifest)
        return report
    except DataRefinementError as exc:
        report.update({"status": "blocked", "blocking_reason": str(exc)})
        output.mkdir(parents=True, exist_ok=True)
        _write_csv(output / "refined_all.csv", list(spec.columns), _public_rows(clean_rows, spec))
        _write_csv(output / "quarantine.csv", ["source_row", "property_id", "quality_reason", "data_json"], quarantine)
        _write_csv(output / "outliers_for_review.csv", ["property_id", "column", "value", "lower_iqr_fence", "upper_iqr_fence", "action"], outlier_rows)
        _write_json(output / "quality_report.json", report)
        exc.report_path = output / "quality_report.json"
        raise
