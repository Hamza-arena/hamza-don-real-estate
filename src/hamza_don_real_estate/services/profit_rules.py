"""Rule-based rental yield calculations (not an ML forecast)."""
from __future__ import annotations

from math import isfinite


def calculate_profit(closing_price: float, monthly_rent_pkr=None, annual_maintenance_pkr=0,
                     annual_property_tax_pkr=0, acquisition_cost_pct=0) -> dict:
    if monthly_rent_pkr in (None, "", 0):
        return {"gross_yield_pct": None, "net_yield_pct": None, "rent_source": "rent_unavailable",
                "method": "rule_based_assumption"}
    closing = float(closing_price)
    rent = float(monthly_rent_pkr)
    if closing <= 0 or not all(isfinite(v) for v in (rent, float(annual_maintenance_pkr or 0), float(annual_property_tax_pkr or 0))):
        return {"gross_yield_pct": None, "net_yield_pct": None, "rent_source": "rent_unavailable",
                "method": "rule_based_assumption"}
    annual = rent * 12
    net = annual - float(annual_maintenance_pkr or 0) - float(annual_property_tax_pkr or 0)
    denominator = closing * (1 + float(acquisition_cost_pct or 0) / 100)
    return {"gross_yield_pct": round(annual / closing * 100, 2),
            "net_yield_pct": round(net / denominator * 100, 2), "rent_source": "listing",
            "method": "rule_based_assumption"}
