"""Deterministic ranking that combines outputs from the three specialist models."""

from math import isfinite
from typing import Any

WEIGHTS = {
    "balanced": {"value": 0.30, "return": 0.40, "risk": 0.30},
    "low_risk": {"value": 0.20, "return": 0.20, "risk": 0.60},
    "high_return": {"value": 0.20, "return": 0.60, "risk": 0.20},
}


def _number(value: Any, field: str) -> float:
    try:
        result = float(value)
    except (TypeError, ValueError) as exc:
        raise ValueError(f"Model returned an invalid {field} value") from exc
    if not isfinite(result):
        raise ValueError(f"Model returned a non-finite {field} value")
    return result


def score_candidate(
    listing: dict[str, Any],
    *,
    predicted_value_pkr: Any,
    predicted_risk: Any,
    predicted_roi_3yr_pct: Any,
    goal: str,
) -> dict[str, Any]:
    """Score one listing; the three model outputs are all required."""
    goal = {"value": "balanced", "yield": "high_return", "safety": "low_risk"}.get(goal, goal)
    if goal not in WEIGHTS:
        raise ValueError(f"Unsupported recommendation goal: {goal}")
    asking_price = _number(listing.get("asking_price_pkr"), "asking price")
    estimated_value = _number(predicted_value_pkr, "valuation")
    roi = _number(predicted_roi_3yr_pct, "profit")
    if asking_price <= 0 or estimated_value <= 0:
        raise ValueError("Price values must be positive")

    risk_label = str(predicted_risk).strip().casefold()
    if risk_label not in {"low", "medium", "high"}:
        raise ValueError("Risk model must return a low, medium, or high label")
    risk_merit = {"low": 1.0, "medium": 0.5, "high": 0.0}[risk_label]

    # Normalize model outputs to a shared 0..1 range for stable weighted ranking.
    valuation_merit = min(1.0, max(0.0, 0.5 + (estimated_value - asking_price) / estimated_value))
    return_merit = min(1.0, max(0.0, (roi + 10.0) / 30.0))
    weights = WEIGHTS[goal]
    total = (
        valuation_merit * weights["value"]
        + return_merit * weights["return"]
        + risk_merit * weights["risk"]
    )
    return {
        "property_id": str(listing["property_id"]),
        "city": str(listing["city"]),
        "locality": str(listing["locality"]),
        "property_type": str(listing["property_type"]),
        "asking_price_pkr": int(asking_price),
        "predicted_valuation_pkr": int(round(estimated_value)),
        "predicted_roi_3yr_pct": round(roi, 2),
        "predicted_risk_level": risk_label,
        "score": round(total * 100, 2),
    }
