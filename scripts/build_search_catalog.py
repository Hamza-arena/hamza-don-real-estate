"""Build the public read-only catalog from the verified real listing export."""
from pathlib import Path

from hamza_don_real_estate.models.valuation.real_data import FEATURES, TARGET, read_listings


def main():
    import argparse
    parser = argparse.ArgumentParser()
    parser.add_argument("--input", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    frame, audit = read_listings(args.input)
    columns = ["property_id", *FEATURES, TARGET]
    frame[columns].to_csv(args.output, index=False)
    args.output.with_suffix(".audit.json").write_text(__import__("json").dumps(audit, indent=2), encoding="utf-8")
    print(f"wrote {len(frame)} searchable real listings to {args.output}")


if __name__ == "__main__":
    main()
