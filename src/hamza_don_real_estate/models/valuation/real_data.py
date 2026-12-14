"""Cleaning and profiling for the supplied Pakistan property listing export.

The source is a listing export, so the target is an asking price rather than a
completed transaction price.  This module never fabricates missing values and
keeps all learned imputation inside the training pipeline.
"""

from __future__ import annotations

import csv
import hashlib
import re
import zipfile
from io import BytesIO
from pathlib import Path
from typing import Any

import pandas as pd

FEATURES = [
    "city", "location", "province_name", "property_type", "area_sqft",
    "bedrooms", "bathrooms", "latitude", "longitude", "date_year", "date_month",
]
TARGET = "sale_price_pkr"


def _price(value: Any) -> float | None:
    if pd.isna(value):
        return None
    if isinstance(value, (int, float)):
        return float(value) if float(value) > 0 else None
    text = str(value).strip().lower().replace(",", "")
    text = re.sub(r"^(pkr|rs\.?)\s*", "", text)
    if not re.fullmatch(r"\d+(?:\.\d+)?(?:\s*(?:crore|cr|lakh|lac)(?:\s+\d+(?:\.\d+)?\s*(?:crore|cr|lakh|lac))*)?", text):
        return None
    return sum(float(n) * {"crore": 10000000, "cr": 10000000, "lakh": 100000, "lac": 100000}.get(u, 1) for n,u in re.findall(r"(\d+(?:\.\d+)?)\s*(crore|cr|lakh|lac)?", text)) or None


def _area(value: Any, marla_sqft: float = 225) -> float | None:
    if pd.isna(value):
        return None
    text = str(value).strip().lower().replace(",", "")
    match = re.fullmatch(r"([0-9]+(?:\.[0-9]+)?)\s*(sq\s*ft|sqft|square feet|square yards|sqyd|marla|kanal|acre)", text)
    if not match:
        return None
    number = float(match.group(1))
    unit = (match.group(2) or "sqft").replace(" ", "")
    # The convention is explicit and configurable at the call site in future.
    return number * {"marla": marla_sqft, "kanal": 20 * marla_sqft, "acre": 43_560, "squareyards": 9, "sqyd": 9}.get(unit, 1) if number > 0 else None


def normalize_category(value):
    if pd.isna(value):
        return "unknown"
    text = " ".join(str(value).strip().casefold().split())
    return {"flat": "apartment", "farm house": "farmhouse"}.get(text, text) or "unknown"


def fingerprint(frame):
    columns = [c for c in FEATURES if c not in {"date_year", "date_month"}]
    return pd.util.hash_pandas_object(frame[columns], index=False).astype(str)


def canonical_inputs(values):
    row = dict(values)
    row.setdefault("location", row.get("locality"))
    for key in ("city", "location", "province_name", "property_type"):
        row[key] = normalize_category(row.get(key))
    return {key: row.get(key) if row.get(key) is not None else np.nan for key in FEATURES}


def read_listings(path: Path, marla_sqft: float = 225, output_dir: Path | None = None) -> tuple[pd.DataFrame, dict[str, Any]]:
    """Read, clean, and audit a semicolon/comma delimited listing export."""
    path = Path(path).expanduser().resolve()
    if not path.is_file():
        raise FileNotFoundError(path)
    source_bytes = path.read_bytes()
    source_name = path.name
    if path.suffix.casefold() == ".zip":
        with zipfile.ZipFile(BytesIO(source_bytes)) as archive:
            candidates = [item for item in archive.infolist() if item.filename.casefold().endswith(".csv")]
            if not candidates:
                raise ValueError("ZIP dataset does not contain a CSV member")
            source_name = candidates[0].filename
            source_bytes = archive.read(candidates[0])
    try:
        decoded = source_bytes.decode("utf-8-sig")
        encoding_name = "utf-8-sig"
    except UnicodeDecodeError:
        decoded = source_bytes.decode("cp1252")
        encoding_name = "cp1252"
    sample = decoded[:8192]
    delimiter = csv.Sniffer().sniff(sample, delimiters=";,\t").delimiter
    frame = pd.read_csv(BytesIO(source_bytes), sep=delimiter, encoding=encoding_name, low_memory=False)
    frame.columns = [str(column).strip() for column in frame.columns]
    required = {"price", "area", "purpose", "city", "property_type", "location", "date_added", "latitude", "longitude"}
    missing = required - set(frame.columns)
    if missing:
        raise ValueError(f"Listing export is missing required columns: {sorted(missing)}")
    original_rows = len(frame)
    purpose = frame["purpose"].astype("string").str.strip().str.casefold()
    sale_mask = purpose.isin({"for sale", "sale", "sell"})
    excluded_rentals = int((~sale_mask).sum())
    frame = frame.loc[sale_mask].copy()
    frame[TARGET] = frame["price"].map(_price)
    frame["area_sqft"] = frame["area"].map(lambda value: _area(value, marla_sqft))
    frame["bedrooms"] = pd.to_numeric(frame.get("bedrooms"), errors="coerce")
    frame["bathrooms"] = pd.to_numeric(frame.get("baths"), errors="coerce")
    frame["latitude"] = pd.to_numeric(frame.get("latitude"), errors="coerce")
    frame["longitude"] = pd.to_numeric(frame.get("longitude"), errors="coerce")
    dates = pd.to_datetime(frame.get("date_added"), errors="coerce", format="%m-%d-%Y")
    frame["date_year"] = dates.dt.year
    frame["date_month"] = dates.dt.month
    frame["location"] = frame["location"].astype("string")
    frame["city"] = frame["city"].astype("string")
    frame["province_name"] = frame.get("province_name", pd.Series(index=frame.index, dtype="string")).astype("string")
    frame["property_type"] = frame["property_type"].astype("string")
    for column in ("city", "location", "province_name", "property_type"):
        frame[column] = frame[column].map(normalize_category)
    valid_target = frame[TARGET].notna() & (frame[TARGET] > 0)
    valid_coords = frame["latitude"].between(-90, 90) & frame["longitude"].between(-180, 180)
    required_text = frame[["city", "property_type"]].notna().all(axis=1)
    invalid_rows = int((~(valid_target & required_text)).sum())
    # Keep the supplied fixes explicit. No invented market-price or city
    # boundary thresholds are applied here.
    valid_rows = valid_target & required_text
    quarantine = frame.loc[~valid_rows, ["property_id", *FEATURES, TARGET]].copy()
    quarantine["reason"] = "missing_or_nonpositive_price_or_required_text"
    frame = frame.loc[valid_rows].copy()
    frame["price_per_sqft"] = frame[TARGET] / frame.area_sqft
    duplicate_ids = 0
    if "property_id" in frame.columns:
        duplicate_ids = int(frame.duplicated("property_id").sum())
        frame = frame.drop_duplicates("property_id", keep="first")
    if output_dir:
        output_dir.mkdir(parents=True, exist_ok=True)
        quarantine.to_csv(output_dir / "quarantine.csv", index=False)
        frame.drop(columns=["agency", "agent", "page_url"], errors="ignore").to_csv(output_dir / "cleaned_listings.csv", index=False)
    audit = {
        "source_file": str(path),
        "source_member": source_name,
        "source_sha256": hashlib.sha256(path.read_bytes()).hexdigest(),
        "delimiter": delimiter,
        "original_rows": original_rows,
        "sale_rows": int(sale_mask.sum()),
        "excluded_non_sale_rows": excluded_rentals,
        "invalid_target_or_required_rows": invalid_rows,
        "duplicate_identifier_rows_removed": duplicate_ids,
        "rows_after_cleaning": len(frame),
        "quarantined_rows": len(quarantine),
        "review_rules": "sale-only rows, strict PKR parsing, Marla/Kanal area parsing, malformed/nonpositive target quarantine",
        "rule_note": "No invented market-price, room-count, or city-boundary thresholds are applied.",
        "date_min": str(dates.min()), "date_max": str(dates.max()),
        "missing_percent": {str(key): round(float(value) * 100, 3) for key, value in frame[FEATURES + [TARGET]].isna().mean().items()},
        "invalid_coordinate_rows": int((~valid_coords.loc[frame.index]).sum()),
        "asking_price_target": True,
        "area_conversion": {"marla_sqft": marla_sqft, "kanal_marla": 20},
    }
    return frame.reset_index(drop=True), audit

