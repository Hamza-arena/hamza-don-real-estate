from dataclasses import dataclass


@dataclass(frozen=True)
class DatasetSpec:
    model_name: str
    columns: tuple[str, ...]
    target: str
    task: str
    categorical: tuple[str, ...]
    numeric_ranges: dict[str, tuple[float | None, float | None]]
    enum_values: dict[str, dict[str, str]]


ENUMS = {
    "property_type": {
        "house": "house", "apartment": "apartment", "flat": "apartment",
        "plot": "plot", "commercial": "commercial", "shop": "commercial",
        "commercial shop": "commercial", "commercial_shop": "commercial",
    },
    "condition": {
        "good": "good", "excellent": "good", "very good": "good", "new": "good",
        "fair": "fair", "average": "fair",
        "needs_repair": "needs_repair", "needs repair": "needs_repair", "poor": "needs_repair",
    },
    "legal_status": {
        "verified": "verified", "clear": "verified", "pending": "pending",
        "incomplete": "pending", "not verified": "pending", "unclear": "pending", "disputed": "disputed",
    },
    "flood_zone": {
        "low": "low", "none": "low", "no": "low", "medium": "medium", "moderate": "medium", "high": "high",
    },
    "risk_level": {
        "low": "low", "low risk": "low", "low_risk": "low",
        "medium": "medium", "medium risk": "medium", "medium_risk": "medium",
        "high": "high", "high risk": "high", "high_risk": "high",
    },
    "has_gas": {"yes": "yes", "y": "yes", "true": "yes", "1": "yes", "no": "no", "n": "no", "false": "no", "0": "no"},
    "has_electricity": {"yes": "yes", "y": "yes", "true": "yes", "1": "yes", "no": "no", "n": "no", "false": "no", "0": "no"},
    "has_water": {"yes": "yes", "y": "yes", "true": "yes", "1": "yes", "no": "no", "n": "no", "false": "no", "0": "no"},
}


RISK = DatasetSpec(
    model_name="risk",
    columns=(
        "property_id", "city", "locality", "property_type", "area_sqft", "year_built",
        "condition", "legal_status", "document_completeness_pct", "flood_zone",
        "crime_index_0_100", "has_gas", "has_electricity", "has_water", "risk_level",
    ),
    target="risk_level",
    task="classification",
    categorical=("city", "locality", "property_type", "condition", "legal_status", "flood_zone", "has_gas", "has_electricity", "has_water", "risk_level"),
    numeric_ranges={
        "area_sqft": (50, 10_000_000), "year_built": (1700, 2100),
        "document_completeness_pct": (0, 100), "crime_index_0_100": (0, 100),
    },
    enum_values=ENUMS,
)

VALUATION = DatasetSpec(
    model_name="valuation",
    columns=(
        "property_id", "city", "locality", "property_type", "area_sqft", "bedrooms", "bathrooms",
        "year_built", "condition", "floor", "parking_spaces", "distance_to_cbd_km", "has_gas",
        "has_electricity", "has_water", "sale_price_pkr",
    ),
    target="sale_price_pkr",
    task="regression",
    categorical=("city", "locality", "property_type", "condition", "has_gas", "has_electricity", "has_water"),
    numeric_ranges={
        "area_sqft": (50, 10_000_000), "bedrooms": (0, 30), "bathrooms": (0, 30),
        "year_built": (1700, 2100), "floor": (0, 300), "parking_spaces": (0, 100),
        "distance_to_cbd_km": (0, 1000), "sale_price_pkr": (1, 10**15),
    },
    enum_values=ENUMS,
)

PROFIT = DatasetSpec(
    model_name="profit",
    columns=(
        "property_id", "city", "locality", "property_type", "area_sqft", "bedrooms", "bathrooms",
        "year_built", "condition", "distance_to_cbd_km", "parking_spaces", "legal_status",
        "document_completeness_pct", "flood_zone", "sale_price_pkr", "monthly_rent_pkr",
        "annual_maintenance_pkr", "annual_property_tax_pkr", "net_roi_3yr_pct",
    ),
    target="net_roi_3yr_pct",
    task="regression",
    categorical=("city", "locality", "property_type", "condition", "legal_status", "flood_zone"),
    numeric_ranges={
        "area_sqft": (50, 10_000_000), "bedrooms": (0, 30), "bathrooms": (0, 30),
        "year_built": (1700, 2100), "distance_to_cbd_km": (0, 1000), "parking_spaces": (0, 100),
        "document_completeness_pct": (0, 100), "sale_price_pkr": (1, 10**15),
        "monthly_rent_pkr": (0, 10**12), "annual_maintenance_pkr": (0, 10**12),
        "annual_property_tax_pkr": (0, 10**12), "net_roi_3yr_pct": (-100, 100_000),
    },
    enum_values=ENUMS,
)

SPECS = {spec.model_name: spec for spec in (RISK, VALUATION, PROFIT)}
