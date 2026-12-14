"""Create a leakage-safe, regression-balanced property training CSV.

Balancing is done by downsampling only within city/property-type/price-band
strata. No listing is duplicated and no rent or aggregate housing record is
converted into a sale label.
"""
from __future__ import annotations

import argparse
import json
from pathlib import Path

import pandas as pd

from hamza_don_real_estate.models.valuation.real_data import TARGET, read_listings


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--input", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--max-per-stratum", type=int, default=800)
    parser.add_argument("--seed", type=int, default=20261215)
    args = parser.parse_args()

    frame, audit = read_listings(args.input)
    # Fixed log-price bands are stable across sources and prevent expensive
    # listings from being drowned out by the large low-price majority.
    log_price = frame[TARGET].clip(lower=1).map(lambda value: __import__("math").log10(value))
    frame = frame.assign(price_band=pd.cut(log_price, bins=[0, 6, 6.7, 7.3, 8, 9, 99],
                                           labels=["<1m", "1-5m", "5-20m", "20-100m", "100m-1b", ">1b"],
                                           include_lowest=True).astype(str))
    keys = ["city", "property_type", "price_band"]
    before = frame.groupby(keys, dropna=False).size().reset_index(name="rows_before")
    pieces = []
    for _, group in frame.groupby(keys, dropna=False, sort=False):
        pieces.append(group if len(group) <= args.max_per_stratum else group.sample(args.max_per_stratum, random_state=args.seed))
    balanced = pd.concat(pieces, ignore_index=True).sample(frac=1, random_state=args.seed).reset_index(drop=True)
    after = balanced.groupby(keys, dropna=False).size().reset_index(name="rows_after")
    args.output.parent.mkdir(parents=True, exist_ok=True)
    balanced.drop(columns=["price_band", "price_per_sqft"], errors="ignore").to_csv(args.output, index=False)
    report = {"input": str(args.input), "output": str(args.output), "source_audit": audit,
              "rows_before": len(frame), "rows_after": len(balanced), "max_per_stratum": args.max_per_stratum,
              "strata": before.merge(after, on=keys, how="outer").fillna(0).to_dict(orient="records")}
    args.output.with_suffix(".manifest.json").write_text(json.dumps(report, indent=2), encoding="utf-8")
    print(json.dumps({"rows_before": len(frame), "rows_after": len(balanced), "output": str(args.output)}, indent=2))


if __name__ == "__main__":
    main()
