"""Transparent post-processing for an assumed closing-price estimate.

This is deliberately independent of ML: the source dataset contains asking prices,
not completed transactions.
"""
from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path
import re


@dataclass(frozen=True)
class ClosingAssumption:
    discount_pct: float = 30.0
    source: str = "assumption"
    acquisition_cost_pct: float = 0.0

    def __post_init__(self):
        if not 0 <= float(self.discount_pct) < 100:
            raise ValueError("discount_pct must be between 0 (inclusive) and 100 (exclusive)")
        if self.source not in {"assumption", "hmis", "dealer_survey"}:
            raise ValueError("source must be assumption, hmis, or dealer_survey")
        if float(self.acquisition_cost_pct) < 0:
            raise ValueError("acquisition_cost_pct must be non-negative")

    @property
    def factor(self) -> float:
        return 1.0 - float(self.discount_pct) / 100.0

    def closing_price(self, asking: float, city: str | None = None, property_type: str | None = None) -> float:
        value = float(asking)
        if value < 0:
            raise ValueError("asking price must be non-negative")
        return round(value * self.factor, 2)

    def as_dict(self) -> dict:
        return {
            "discount_pct": float(self.discount_pct),
            "source": self.source,
            "acquisition_cost_pct": float(self.acquisition_cost_pct),
            "note": "Not learned from transaction data.",
        }


def _config() -> ClosingAssumption:
    discount = None
    path = Path(__file__).resolve().parents[3] / "configs" / "closing_assumption.yaml"
    if path.is_file():
        text = path.read_text(encoding="utf-8")
        match = re.search(r"^\s*closing_discount_pct:\s*([0-9.]+)", text, re.MULTILINE)
        if match:
            discount = float(match.group(1))
        source_match = re.search(r'^\s*source:\s*["\']?([\w-]+)', text, re.MULTILINE)
        source = source_match.group(1) if source_match else "assumption"
        cost_match = re.search(r"^\s*acquisition_cost_pct:\s*([0-9.]+)", text, re.MULTILINE)
        cost = float(cost_match.group(1)) if cost_match else 0.0
    else:
        source, cost = "assumption", 0.0
    if os.getenv("HDRE_CLOSING_DISCOUNT_PCT") is not None:
        discount = float(os.environ["HDRE_CLOSING_DISCOUNT_PCT"])
    return ClosingAssumption(30.0 if discount is None else discount, source, cost)


def closing_price(asking: float, city: str | None = None, property_type: str | None = None) -> float:
    """Return the assumed closing price; never represents a verified transaction."""
    return _config().closing_price(asking, city, property_type)


def current_assumption() -> ClosingAssumption:
    return _config()
