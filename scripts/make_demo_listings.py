"""Build a clearly-labelled demo listing CSV from held-out real source rows.

The generated CSV is local-only and ignored by git; no values are invented.
"""
from __future__ import annotations
import argparse, csv, json
from pathlib import Path
import pandas as pd
from hamza_don_real_estate.models.valuation.real_data import read_listings

TEMPLATE = Path("data/listings/listings_template.csv")
MODEL_FIELDS = {"location", "province_name", "latitude", "longitude", "date_year", "date_month"}

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--source", default="data/incoming/property/Property.csv.zip")
    ap.add_argument("--output", default="data/listings/demo_listings.csv")
    ap.add_argument("--limit", type=int, default=250)
    args = ap.parse_args()
    frame, audit = read_listings(Path(args.source))
    held_out = frame.iloc[::5].head(args.limit).copy()
    columns = next(csv.reader([TEMPLATE.read_text(encoding="utf-8").splitlines()[0]]))
    out = pd.DataFrame(index=held_out.index)
    fallback_ids = pd.Series([f"DEMO-{x}" for x in held_out.index], index=held_out.index)
    out["property_id"] = held_out.get("property_id", fallback_ids).fillna(fallback_ids)
    mapping = {"city":"city", "locality":"location", "location":"location", "province_name":"province_name", "property_type":"property_type", "asking_price_pkr":"sale_price_pkr"}
    for target, source in mapping.items():
        if target not in out: out[target] = held_out.get(source, "")
    for col in columns:
        if col not in out: out[col] = held_out[col] if col in held_out else ""
    out = out[columns]
    Path(args.output).parent.mkdir(parents=True, exist_ok=True)
    out.to_csv(args.output, index=False)
    Path(args.output).with_suffix(".manifest.json").write_text(json.dumps({"source": "historical export, not live listings", "held_out_rule": "every fifth cleaned source row", "rows": len(out), "audit": audit}, indent=2, default=str), encoding="utf-8")
    print(f"wrote {len(out)} rows to {args.output}")

if __name__ == "__main__": main()
