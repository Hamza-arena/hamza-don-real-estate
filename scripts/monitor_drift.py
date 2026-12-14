"""Compute simple, training-reference PSI drift reports for a CSV export.

This is an offline monitoring command. It never approves or deploys a model.
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path

import numpy as np
import pandas as pd


def _psi(reference: pd.Series, current: pd.Series, bins: int = 10) -> float:
    ref = pd.to_numeric(reference, errors="coerce").dropna()
    cur = pd.to_numeric(current, errors="coerce").dropna()
    if len(ref) < 20 or len(cur) < 20:
        return 0.0
    if ref.nunique() == 1:
        return 0.0 if cur.nunique() == 1 and float(cur.iloc[0]) == float(ref.iloc[0]) else 20.0
    edges = np.unique(np.quantile(ref, np.linspace(0, 1, bins + 1)))
    if len(edges) < 3:
        return 0.0
    ref_counts, _ = np.histogram(ref, bins=edges)
    cur_counts, _ = np.histogram(cur, bins=edges)
    ref_pct = np.maximum(ref_counts / len(ref), 1e-6)
    cur_pct = np.maximum(cur_counts / len(cur), 1e-6)
    return float(np.sum((cur_pct - ref_pct) * np.log(cur_pct / ref_pct)))


def report(reference_path: Path, current_path: Path, threshold: float = 0.2) -> dict:
    reference = pd.read_csv(reference_path)
    current = pd.read_csv(current_path)
    result = {"reference": str(reference_path), "current": str(current_path), "threshold": threshold, "features": {}}
    for column in sorted(set(reference.columns) & set(current.columns)):
        if pd.api.types.is_numeric_dtype(reference[column]) or pd.to_numeric(reference[column], errors="coerce").notna().mean() > 0.95:
            value = _psi(reference[column], current[column])
            result["features"][column] = {"psi": value, "alert": value > threshold}
        else:
            ref = reference[column].fillna("<missing>").astype(str).value_counts(normalize=True)
            cur = current[column].fillna("<missing>").astype(str).value_counts(normalize=True)
            categories = set(ref.index) | set(cur.index)
            value = float(sum((max(cur.get(key, 0.0), 1e-6) - max(ref.get(key, 0.0), 1e-6)) * np.log(max(cur.get(key, 0.0), 1e-6) / max(ref.get(key, 0.0), 1e-6)) for key in categories))
            result["features"][column] = {"psi": value, "alert": value > threshold}
    result["alert_count"] = sum(item["alert"] for item in result["features"].values())
    return result


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("reference", type=Path)
    parser.add_argument("current", type=Path)
    parser.add_argument("--threshold", type=float, default=0.2)
    parser.add_argument("--output", type=Path)
    args = parser.parse_args()
    result = report(args.reference, args.current, args.threshold)
    rendered = json.dumps(result, indent=2)
    if args.output:
        args.output.parent.mkdir(parents=True, exist_ok=True)
        args.output.write_text(rendered, encoding="utf-8")
    print(rendered)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
