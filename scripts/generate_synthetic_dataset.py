"""Generate deterministic, balanced synthetic data for the three HDRE models.

Run from the project root with: python scripts/generate_synthetic_dataset.py
All generated values are simulated and are not real property listings or advice.
"""

import csv
import random
import statistics
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "data"
ROW_COUNT = 3_000
SEED = 20_261_214

CITIES = {
    "Lahore": ["DHA", "Gulberg", "Bahria Town", "Johar Town", "Model Town"],
    "Karachi": ["DHA", "Gulshan-e-Iqbal", "Clifton", "North Nazimabad", "Scheme 33"],
    "Islamabad": ["F-10", "G-11", "Bahria Enclave", "DHA Phase 2", "I-8"],
    "Rawalpindi": ["Bahria Town", "Satellite Town", "DHA Phase 1", "Chaklala", "Adyala Road"],
    "Faisalabad": ["Kohinoor City", "D-Ground", "Canal Road", "Wapda City", "People's Colony"],
    "Multan": ["Bosan Road", "DHA Multan", "Gulgasht", "Shah Rukn-e-Alam", "Cantt"],
}
PROPERTY_TYPES = ("apartment", "house", "plot", "commercial")
CONDITIONS = ("good", "fair", "needs_repair")

MASTER_FIELDS = [
    "property_id", "city", "locality", "property_type", "area_sqft",
    "bedrooms", "bathrooms", "year_built", "condition", "floor",
    "parking_spaces", "distance_to_cbd_km", "has_gas", "has_electricity",
    "has_water", "legal_status", "document_completeness_pct", "flood_zone",
    "crime_index_0_100", "sale_price_pkr", "monthly_rent_pkr",
    "annual_maintenance_pkr", "annual_property_tax_pkr", "risk_level",
    "net_roi_3yr_pct",
]

VALUATION_FIELDS = [
    "property_id", "city", "locality", "property_type", "area_sqft",
    "bedrooms", "bathrooms", "year_built", "condition", "floor",
    "parking_spaces", "distance_to_cbd_km", "has_gas", "has_electricity",
    "has_water", "sale_price_pkr",
]
RISK_FIELDS = [
    "property_id", "city", "locality", "property_type", "area_sqft",
    "year_built", "condition", "legal_status", "document_completeness_pct",
    "flood_zone", "crime_index_0_100", "has_gas", "has_electricity",
    "has_water", "risk_level",
]
PROFIT_FIELDS = [
    "property_id", "city", "locality", "property_type", "area_sqft",
    "bedrooms", "bathrooms", "year_built", "condition", "distance_to_cbd_km",
    "parking_spaces", "legal_status", "document_completeness_pct", "flood_zone",
    "sale_price_pkr", "monthly_rent_pkr", "annual_maintenance_pkr",
    "annual_property_tax_pkr", "net_roi_3yr_pct",
]


def make_rows() -> list[dict[str, object]]:
    rng = random.Random(SEED)
    city_names = list(CITIES)
    # These are arbitrary simulation coefficients, not estimates of current markets.
    synthetic_city_price_index = {
        "Lahore": 1.16, "Karachi": 1.10, "Islamabad": 1.28,
        "Rawalpindi": 0.94, "Faisalabad": 0.78, "Multan": 0.72,
    }
    synthetic_city_growth_pct = {
        "Lahore": 5.2, "Karachi": 4.5, "Islamabad": 5.8,
        "Rawalpindi": 4.2, "Faisalabad": 3.8, "Multan": 3.6,
    }
    rows: list[dict[str, object]] = []

    for i in range(ROW_COUNT):
        city = city_names[i % len(city_names)]
        property_type = PROPERTY_TYPES[(i // len(city_names)) % len(PROPERTY_TYPES)]
        locality_list = CITIES[city]
        locality = locality_list[(i // (len(city_names) * len(PROPERTY_TYPES))) % len(locality_list)]
        area_ranges = {
            "apartment": (550, 2_600), "house": (900, 5_500),
            "plot": (900, 5_000), "commercial": (250, 2_200),
        }
        area_sqft = rng.randint(*area_ranges[property_type])
        year_built = rng.randint(1975, 2025)
        condition = rng.choices(CONDITIONS, weights=(52, 34, 14), k=1)[0]
        condition_factor = {"good": 1.10, "fair": 1.0, "needs_repair": 0.82}[condition]
        property_factor = {"apartment": 1.12, "house": 1.0, "plot": 0.88, "commercial": 1.20}[property_type]
        age_factor = max(0.78, 1 - max(0, 2025 - year_built) * 0.0035)
        base_per_sqft = rng.uniform(4_000, 13_000) * synthetic_city_price_index[city]
        sale_price = int(round(base_per_sqft * area_sqft * property_factor * condition_factor * age_factor / 10_000) * 10_000)
        sale_price = max(1_500_000, sale_price)

        if property_type == "plot":
            bedrooms = bathrooms = 0
        elif property_type == "commercial":
            bedrooms = 0
            bathrooms = rng.choice((1, 1, 2))
        else:
            bedrooms = max(1, min(7, area_sqft // (430 if property_type == "house" else 380)))
            bathrooms = max(1, min(6, bedrooms + rng.choice((-1, 0, 0, 1))))

        has_gas = rng.choices(("yes", "no"), weights=(82, 18), k=1)[0]
        has_electricity = rng.choices(("yes", "no"), weights=(98, 2), k=1)[0]
        has_water = rng.choices(("yes", "no"), weights=(91, 9), k=1)[0]
        legal_status = rng.choices(("verified", "pending", "disputed"), weights=(75, 19, 6), k=1)[0]
        docs_pct = rng.randint(50, 100) if legal_status == "verified" else rng.randint(15, 89)
        flood_zone = rng.choices(("low", "medium", "high"), weights=(72, 20, 8), k=1)[0]
        crime_index = rng.randint(5, 85)
        distance_to_cbd = round(rng.uniform(1.0, 28.0), 1)
        floor = rng.randint(0, 15) if property_type == "apartment" else 0
        parking = rng.randint(0, 3) if property_type != "plot" else 0

        annual_yield_pct = rng.uniform(0.045, 0.082) if property_type != "plot" else rng.uniform(0.0, 0.012)
        monthly_rent = int(round(sale_price * annual_yield_pct / 12 / 1_000) * 1_000)
        annual_maintenance = int(round(sale_price * rng.uniform(0.003, 0.012) / 10_000) * 10_000)
        annual_tax = int(round(sale_price * rng.uniform(0.001, 0.004) / 1_000) * 1_000)

        risk_score = (
            {"verified": 0.02, "pending": 0.13, "disputed": 0.30}[legal_status]
            + (100 - docs_pct) / 100 * 0.23
            + {"low": 0.02, "medium": 0.12, "high": 0.25}[flood_zone]
            + {"good": 0.02, "fair": 0.09, "needs_repair": 0.19}[condition]
            + crime_index * 0.0014
            + min(35, 2025 - year_built) * 0.0015
            + (has_gas == "no") * 0.025
            + (has_electricity == "no") * 0.07
            + (has_water == "no") * 0.04
            + rng.uniform(-0.025, 0.025)
        )

        # A three-year scenario target: rental yield, simulated appreciation,
        # operating costs and transaction friction. Centering balances +/- returns.
        rental_component = annual_yield_pct * 100 * 3
        operating_cost_component = (annual_maintenance + annual_tax) / sale_price * 300
        simulated_appreciation = (synthetic_city_growth_pct[city] + rng.uniform(-3.5, 3.5)) * 3
        condition_adjustment = {"good": 1.5, "fair": 0.0, "needs_repair": -3.0}[condition]
        raw_roi = (
            rental_component + simulated_appreciation - operating_cost_component
            - 7.0 + condition_adjustment - (flood_zone == "high") * 2.0
            - (legal_status == "disputed") * 2.0 + rng.uniform(-4.0, 4.0)
        )

        rows.append({
            "property_id": f"HDRE{i + 1:06d}", "city": city, "locality": locality,
            "property_type": property_type, "area_sqft": area_sqft,
            "bedrooms": bedrooms, "bathrooms": bathrooms, "year_built": year_built,
            "condition": condition, "floor": floor, "parking_spaces": parking,
            "distance_to_cbd_km": distance_to_cbd, "has_gas": has_gas,
            "has_electricity": has_electricity, "has_water": has_water,
            "legal_status": legal_status, "document_completeness_pct": docs_pct,
            "flood_zone": flood_zone, "crime_index_0_100": crime_index,
            "sale_price_pkr": sale_price, "monthly_rent_pkr": monthly_rent,
            "annual_maintenance_pkr": annual_maintenance,
            "annual_property_tax_pkr": annual_tax, "_risk_score": risk_score,
            "_raw_roi": raw_roi,
        })

    # Rank-based labels guarantee exactly 1,500 examples in each risk class.
    risk_order = sorted(range(ROW_COUNT), key=lambda ix: rows[ix]["_risk_score"])
    for rank, ix in enumerate(risk_order):
        rows[ix]["risk_level"] = "low" if rank < ROW_COUNT // 2 else "high"

    roi_median = statistics.median(row["_raw_roi"] for row in rows)
    for row in rows:
        net_roi = float(row["_raw_roi"]) - roi_median
        if net_roi == 0:
            net_roi = 0.000001 if row["property_id"][-1] in "13579" else -0.000001
        row["net_roi_3yr_pct"] = round(net_roi, 4)
        row.pop("_risk_score")
        row.pop("_raw_roi")
    return rows


def write_csv(path: Path, fields: list[str], rows: list[dict[str, object]]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", newline="", encoding="utf-8-sig") as file:
        writer = csv.DictWriter(file, fieldnames=fields, extrasaction="ignore")
        writer.writeheader()
        writer.writerows(rows)


def main() -> None:
    rows = make_rows()
    if len({row["property_id"] for row in rows}) != ROW_COUNT:
        raise ValueError("Generated duplicate property IDs")
    for name, fields in (
        ("master", MASTER_FIELDS), ("valuation", VALUATION_FIELDS),
        ("risk", RISK_FIELDS), ("profit", PROFIT_FIELDS),
    ):
        signatures = {tuple(row[field] for field in fields if field != "property_id") for row in rows}
        if len(signatures) != ROW_COUNT:
            raise ValueError(f"Duplicate non-ID records found in {name} data")
    risk_counts = {label: sum(row["risk_level"] == label for row in rows) for label in ("low", "high")}
    roi_counts = {
        label: sum((row["net_roi_3yr_pct"] > 0) == (label == "profitable") for row in rows)
        for label in ("profitable", "not_profitable")
    }
    if risk_counts != {"low": 1_500, "high": 1_500}:
        raise ValueError(f"Risk labels are not balanced: {risk_counts}")
    if roi_counts != {"profitable": 1_500, "not_profitable": 1_500}:
        raise ValueError(f"Profit outcomes are not balanced: {roi_counts}")

    write_csv(DATA / "master_synthetic.csv", MASTER_FIELDS, rows)
    write_csv(DATA / "valuation" / "valuation_train.csv", VALUATION_FIELDS, rows)
    write_csv(DATA / "risk" / "risk_train.csv", RISK_FIELDS, rows)
    write_csv(DATA / "profit" / "profit_train.csv", PROFIT_FIELDS, rows)
    print(f"Created 4 CSV files from {ROW_COUNT} unique synthetic properties.")
    print(f"Risk labels: {risk_counts}; profit outcomes (ROI sign): {roi_counts}.")


if __name__ == "__main__":
    main()
