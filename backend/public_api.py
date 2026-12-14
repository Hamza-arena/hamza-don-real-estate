"""Public read-only search over the verified real property listing catalog."""

from functools import lru_cache
from pathlib import Path

import pandas as pd
from flask import Blueprint, current_app, jsonify, request

public_api = Blueprint("public_api", __name__, url_prefix="/api/public")


@lru_cache(maxsize=1)
def _catalog(path: str) -> pd.DataFrame:
    frame = pd.read_csv(path, low_memory=False)
    frame["city_key"] = frame["city"].astype(str).str.casefold()
    frame["location_key"] = frame["location"].astype(str).str.casefold()
    frame["type_key"] = frame["property_type"].astype(str).str.casefold()
    return frame


@public_api.get("/properties/search")
def search_properties():
    catalog_path = Path(current_app.config["HDRE_SEARCH_CATALOG"])
    if not catalog_path.is_file():
        return jsonify({"error": "Verified property search catalog is not prepared."}), 503
    try:
        limit = min(max(int(request.args.get("limit", 24)), 1), 100)
        offset = max(int(request.args.get("offset", 0)), 0)
        max_price = float(request.args["max_price_pkr"]) if request.args.get("max_price_pkr") else None
        min_bedrooms = int(request.args["min_bedrooms"]) if request.args.get("min_bedrooms") else None
    except ValueError:
        return jsonify({"error": "limit, offset, max_price_pkr, and min_bedrooms must be numeric."}), 400
    frame = _catalog(str(catalog_path))
    query = request.args.get("query", "").strip().casefold()
    city = request.args.get("city", "").strip().casefold()
    property_type = request.args.get("property_type", "").strip().casefold()
    result = frame
    if city:
        result = result[result.city_key == city]
    if property_type:
        result = result[result.type_key == property_type]
    if query:
        result = result[result.location_key.str.contains(query, regex=False) | result.city_key.str.contains(query, regex=False) | result.type_key.str.contains(query, regex=False)]
    if max_price is not None:
        result = result[result.sale_price_pkr <= max_price]
    if min_bedrooms is not None:
        result = result[result.bedrooms >= min_bedrooms]
    total = len(result)
    result = result.iloc[offset:offset + limit]
    items = []
    for row in result.to_dict("records"):
        items.append({
            "property_id": str(row.get("property_id", "")),
            "title": f"{row['property_type'].title()} in {row['location']}",
            "city": row["city"], "location": row["location"], "province_name": row["province_name"],
            "property_type": row["property_type"], "asking_price_pkr": float(row["sale_price_pkr"]),
            "area_sqft": float(row["area_sqft"]) if pd.notna(row["area_sqft"]) else None,
            "bedrooms": int(row["bedrooms"]) if pd.notna(row["bedrooms"]) else None,
            "bathrooms": int(row["bathrooms"]) if pd.notna(row["bathrooms"]) else None,
            "latitude": float(row["latitude"]), "longitude": float(row["longitude"]),
            "date_added": str(row.get("date_added", "")),
        })
    return jsonify({"items": items, "total": total, "limit": limit, "offset": offset, "source": "verified_real_listing_catalog", "target": "historical listing asking price PKR"})
