"""Strict CSV listing source; point it at a verified listings export."""

import csv
import math
import os
from pathlib import Path
from typing import Any

from hamza_don_real_estate.core.paths import PROJECT_ROOT
from hamza_don_real_estate.pipelines.recommendation.contracts import RecommendationRequest
from hamza_don_real_estate.services.closing_assumption import closing_price

REQUIRED_COLUMNS = {
    "property_id", "city", "locality", "property_type", "asking_price_pkr",
    "area_sqft", "bedrooms", "bathrooms", "year_built", "condition",
    "floor", "parking_spaces", "distance_to_cbd_km", "has_gas",
    "has_electricity", "has_water", "legal_status",
    "document_completeness_pct", "flood_zone", "crime_index_0_100",
    "monthly_rent_pkr", "annual_maintenance_pkr", "annual_property_tax_pkr",
}
NUMERIC_COLUMNS = {
    "asking_price_pkr", "area_sqft", "bedrooms", "bathrooms", "year_built",
    "floor", "parking_spaces", "distance_to_cbd_km",
    "document_completeness_pct", "crime_index_0_100", "monthly_rent_pkr",
    "annual_maintenance_pkr", "annual_property_tax_pkr",
}


class ListingDataError(RuntimeError):
    pass


class CsvListingProvider:
    def __init__(self, path: Path | None = None):
        configured = os.getenv("HDRE_LISTINGS_CSV")
        requested_demo = os.getenv("HDRE_SYNTHETIC_DEMO", "false").casefold() == "true"
        if requested_demo and (configured or path is not None):
            raise ListingDataError("Synthetic demo mode uses only the bundled synthetic examples; clear custom listing paths")
        self.synthetic_demo = requested_demo
        self.path = (
            PROJECT_ROOT / "data" / "master_synthetic.csv"
            if self.synthetic_demo
            else path or (Path(configured) if configured else PROJECT_ROOT / "data" / "listings" / "listings.csv")
        )

    def fetch(self, request: RecommendationRequest) -> list[dict[str, Any]]:
        if not self.path.is_file():
            raise ListingDataError("Property listing source is not configured")
        try:
            with self.path.open("r", newline="", encoding="utf-8-sig") as file:
                reader = csv.DictReader(file)
                columns = set(reader.fieldnames or ())
                required = REQUIRED_COLUMNS - {"asking_price_pkr"} if self.synthetic_demo else REQUIRED_COLUMNS
                missing = required - columns
                if missing:
                    raise ListingDataError("Listing source is missing required columns")
                rows: list[dict[str, Any]] = []
                seen_ids: set[str] = set()
                for raw in reader:
                    item = dict(raw)
                    item["property_id"] = (item.get("property_id") or "").strip()
                    if not item["property_id"] or item["property_id"] in seen_ids:
                        raise ListingDataError("Listing source has an empty or duplicate property_id")
                    seen_ids.add(item["property_id"])
                    if self.synthetic_demo:
                        # Sale price is exposed only as the synthetic listing's asking price.
                        item["sale_price_pkr"] = float(item["sale_price_pkr"])
                        item["asking_price_pkr"] = item["sale_price_pkr"]
                        item.pop("risk_level", None)
                        item.pop("net_roi_3yr_pct", None)
                    for column in NUMERIC_COLUMNS:
                        if item.get(column, "") in (None, ""):
                            item[column] = None
                            continue
                        item[column] = float(item[column])
                        if not math.isfinite(item[column]):
                            raise ListingDataError("Listing source has a non-finite numeric value")
                    if item["asking_price_pkr"] is None or item["area_sqft"] is None or item["asking_price_pkr"] <= 0 or item["area_sqft"] <= 0:
                        raise ListingDataError("Listing source has invalid price or area values")
                    if item["bedrooms"] is not None and item["bedrooms"] < 0 or item["document_completeness_pct"] is not None and item["document_completeness_pct"] > 100:
                        raise ListingDataError("Listing source has out-of-range property attributes")
                    for column in ("city", "locality", "property_type"):
                        if not str(item.get(column, "")).strip():
                            raise ListingDataError("Listing source has an empty required text value")
                    if self._matches(item, request):
                        rows.append(item)
                return rows
        except ListingDataError:
            raise
        except (OSError, csv.Error, TypeError, ValueError, KeyError) as exc:
            raise ListingDataError("Listing source could not be read or validated") from exc

    @staticmethod
    def _matches(item: dict[str, Any], request: RecommendationRequest) -> bool:
        if request.city and str(item["city"]).casefold() != request.city.casefold():
            return False
        if request.property_type and str(item["property_type"]).casefold() != request.property_type:
            return False
        price = item["asking_price_pkr"] if request.price_basis == "asking" else closing_price(item["asking_price_pkr"], item.get("city"), item.get("property_type"))
        if request.min_price_pkr is not None and price < request.min_price_pkr:
            return False
        if request.max_price_pkr is not None and price > request.max_price_pkr:
            return False
        if request.min_bedrooms is not None and item["bedrooms"] < request.min_bedrooms:
            return False
        query_terms = request.query.casefold().split()
        searchable = " ".join((str(item["city"]), str(item["locality"]), str(item["property_type"]))).casefold()
        return all(term in searchable for term in query_terms)
