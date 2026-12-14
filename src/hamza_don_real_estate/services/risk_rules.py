"""Conservative, explainable risk heuristic; not a trained model."""
from __future__ import annotations


def risk_assessment(listing: dict, fairness_ratio: float | None = None) -> dict:
    score = 0.0
    factors = []
    legal = str(listing.get("legal_status") or "").strip().casefold()
    if not legal:
        factors.append("legal_status: insufficient data")
    elif legal not in {"clear", "verified", "approved", "complete"}:
        score += 25; factors.append("legal_status: not verified")
    docs = listing.get("document_completeness_pct")
    if docs in (None, ""):
        factors.append("document_completeness: insufficient data")
    else:
        missing = max(0.0, 100.0 - float(docs)); score += missing * .35
        if missing: factors.append(f"document_completeness: {missing:.0f}% missing")
    flood = str(listing.get("flood_zone") or "").strip().casefold()
    if not flood: factors.append("flood_zone: insufficient data")
    elif flood in {"high", "yes", "true", "flood"}: score += 25; factors.append("flood_zone: elevated")
    crime = listing.get("crime_index_0_100")
    if crime in (None, ""): factors.append("crime_index: insufficient data")
    else:
        score += min(20.0, max(0.0, float(crime)) * .2)
        if float(crime) > 0: factors.append("crime_index contributes to score")
    for field, label in (("has_gas", "gas"), ("has_electricity", "electricity"), ("has_water", "water")):
        value = listing.get(field)
        if value in (None, ""): factors.append(f"{label}: insufficient data")
        elif str(value).casefold() in {"0", "false", "no", "n"}: score += 5; factors.append(f"{label}: unavailable")
    if fairness_ratio is not None and fairness_ratio > 1.15:
        score += min(20.0, (fairness_ratio - 1.15) * 100); factors.append("overpricing relative to model asking estimate")
    score = round(min(100.0, max(0.0, score)), 2)
    return {"score": score, "band": "low" if score < 34 else "medium" if score < 67 else "high",
            "factors": factors, "method": "rule_based_heuristic"}
