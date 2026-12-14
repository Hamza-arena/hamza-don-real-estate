"""Balance the compatible external sale/rent benchmarks independently.

These outputs are intentionally not joined to the sale training table: rent and
sale prices are different targets and the contextual PBS files have no row-level
price target.
"""
from __future__ import annotations

import argparse
import re
from pathlib import Path

import pandas as pd


def parse_price(value):
    text = str(value).strip().lower().replace(",", "")
    text = re.sub(r"^pkr\s*", "", text)
    units = {"crore": 10_000_000, "cr": 10_000_000, "lakh": 100_000, "lac": 100_000, "thousand": 1_000, "k": 1_000}
    m = re.fullmatch(r"([0-9]+(?:\.[0-9]+)?)\s*(crore|cr|lakh|lac|thousand|k)?", text)
    return float(m.group(1)) * units.get(m.group(2), 1) if m else None


def balance(path: Path, output: Path, target_column: str, group_column: str, cap: int):
    frame = pd.read_csv(path)
    frame["target_pkr"] = frame[target_column].map(parse_price)
    frame = frame[frame.target_pkr.notna() & (frame.target_pkr > 0)].copy()
    frame["price_band"] = pd.cut(frame.target_pkr.map(lambda x: __import__("math").log10(x)), [0, 6, 6.7, 7.3, 8, 9, 99], labels=False).astype(str)
    pieces = []
    for _, group in frame.groupby([group_column, "price_band"], dropna=False, sort=False):
        pieces.append(group if len(group) <= cap else group.sample(cap, random_state=20261215))
    out = pd.concat(pieces, ignore_index=True).sample(frac=1, random_state=20261215)
    output.parent.mkdir(parents=True, exist_ok=True)
    out.to_csv(output, index=False)
    print(f"{path.name}: {len(frame)} -> {len(out)} rows ({target_column})")


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--root", type=Path, default=Path("data/external/pakistan_housing"))
    args = parser.parse_args()
    balance(args.root / "karachi-pakistan-property-prices-2023.csv", args.root / "karachi-property-prices-2023-balanced.csv", "price", "type", 1000)
    balance(args.root / "lahore-property-rents-2022.csv", args.root / "lahore-property-rents-2022-balanced.csv", "Price", "Type", 1000)


if __name__ == "__main__":
    main()
