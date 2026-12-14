"""Authenticated client workspace API for saved searches and properties."""

from functools import wraps

from flask import Blueprint, g, jsonify, request, session
from flask_wtf.csrf import generate_csrf
from pydantic import ValidationError

from backend.db_models import (
    ClientProfile,
    Offer,
    Property,
    PropertyImage,
    PropertyStatus,
    SavedProperty,
    SavedSearch,
    SearchQuery,
    User,
    Viewing,
    Inquiry,
)
from backend.extensions import db
from hamza_don_real_estate.pipelines.recommendation.orchestrator import (
    RecommendationPipeline,
    RecommendationUnavailable,
)

user_api = Blueprint("user_api", __name__, url_prefix="/api/user")


def _error(message: str, status: int = 400):
    return jsonify({"error": message}), status


def _client_required(view):
    @wraps(view)
    def wrapped(*args, **kwargs):
        user_id = session.get("user_id")
        user = db.session.get(User, user_id) if user_id else None
        profile = ClientProfile.query.filter_by(user_id=user.id).first() if user and user.is_active else None
        if not user or not user.is_active or not profile:
            return _error("Client sign-in is required.", 401)
        g.client_user = user
        g.client_profile = profile
        return view(*args, **kwargs)

    return wrapped


def _payload() -> dict:
    value = request.get_json(silent=True)
    if not isinstance(value, dict):
        raise ValueError("Send the request as a JSON object.")
    return value


def _validated_search(data: dict):
    from hamza_don_real_estate.pipelines.recommendation.contracts import RecommendationRequest

    allowed = {"query", "city", "property_type", "min_price_pkr", "max_price_pkr", "min_bedrooms", "goal", "limit"}
    unknown = set(data) - allowed - {"label"}
    if unknown:
        raise ValueError(f"Unsupported search fields: {', '.join(sorted(unknown))}.")
    return RecommendationRequest.model_validate({key: value for key, value in data.items() if key in allowed})


def _search_json(saved: SavedSearch, query: SearchQuery) -> dict:
    return {
        "id": saved.id,
        "label": saved.label,
        "query": query.query_text,
        "city": query.city,
        "property_type": query.property_type,
        "min_price_pkr": int(query.min_price_pkr) if query.min_price_pkr is not None else None,
        "max_price_pkr": int(query.max_price_pkr) if query.max_price_pkr is not None else None,
        "min_bedrooms": query.min_bedrooms,
        "goal": query.goal,
        "limit": query.result_limit,
    }


def _saved_property_json(saved: SavedProperty, item: Property) -> dict:
    image = PropertyImage.query.filter_by(property_id=item.id).order_by(PropertyImage.sort_order, PropertyImage.id).first()
    return {
        "id": item.id,
        "public_id": item.public_id,
        "title": item.title,
        "city": item.city.name,
        "locality": item.neighborhood.name,
        "property_type": item.property_type.name,
        "status": item.status.name,
        "asking_price_pkr": int(item.asking_price_pkr),
        "area_sqft": item.area_sqft,
        "bedrooms": item.bedrooms,
        "bathrooms": item.bathrooms,
        "image_url": image.image_url if image else None,
        "saved_id": saved.id,
    }


@user_api.get("/csrf")
def csrf_token():
    return jsonify({"csrf_token": generate_csrf()})


@user_api.get("/dashboard")
@_client_required
def dashboard():
    profile_id = g.client_profile.id
    saved_properties = (
        db.session.query(SavedProperty, Property)
        .join(Property, Property.id == SavedProperty.property_id)
        .filter(SavedProperty.user_id == g.client_user.id)
        .order_by(SavedProperty.id.desc())
        .limit(6)
        .all()
    )
    saved_searches = (
        db.session.query(SavedSearch, SearchQuery)
        .join(SearchQuery, SearchQuery.id == SavedSearch.search_query_id)
        .filter(SavedSearch.user_id == g.client_user.id)
        .order_by(SavedSearch.id.desc())
        .limit(6)
        .all()
    )
    return jsonify({
        "user": {"name": g.client_user.full_name, "email": g.client_user.email},
        "counts": {
            "saved_properties": SavedProperty.query.filter_by(user_id=g.client_user.id).count(),
            "saved_searches": SavedSearch.query.filter_by(user_id=g.client_user.id).count(),
            "inquiries": Inquiry.query.filter_by(client_id=profile_id).count(),
            "upcoming_viewings": Viewing.query.filter_by(client_id=profile_id).filter(Viewing.status.in_(["requested", "confirmed"])).count(),
            "offers": Offer.query.filter_by(client_id=profile_id).count(),
        },
        "saved_properties": [
            _saved_property_json(saved, item) for saved, item in saved_properties
        ],
        "saved_searches": [
            _search_json(saved, query) for saved, query in saved_searches
        ],
    })


@user_api.get("/saved-searches")
@_client_required
def get_saved_searches():
    rows = (
        db.session.query(SavedSearch, SearchQuery)
        .join(SearchQuery, SearchQuery.id == SavedSearch.search_query_id)
        .filter(SavedSearch.user_id == g.client_user.id)
        .order_by(SavedSearch.id.desc())
        .all()
    )
    return jsonify({"items": [_search_json(saved, query) for saved, query in rows]})


@user_api.post("/recommendations")
@_client_required
def get_recommendations():
    try:
        data = _payload()
        search = _validated_search(data)
        result = RecommendationPipeline().run(search).model_dump()
        synthetic = "synthetic" in result["disclaimer"].casefold()
        return jsonify({
            "result": result,
            "provenance": "synthetic" if synthetic else "verified_real",
            "production_approved": False if synthetic else None,
        })
    except (ValueError, ValidationError) as exc:
        return _error(str(exc))
    except RecommendationUnavailable:
        return _error(
            "Live recommendations are unavailable. Verified listings and all approved model bundles are required.",
            503,
        )


@user_api.post("/saved-searches")
@_client_required
def save_search():
    try:
        data = _payload()
        search = _validated_search(data)
        label = data.get("label")
        if not isinstance(label, str) or not label.strip() or len(label.strip()) > 100:
            raise ValueError("Provide a search name of at most 100 characters.")
        values = search.model_dump()
        existing = (
            db.session.query(SavedSearch, SearchQuery)
            .join(SearchQuery, SearchQuery.id == SavedSearch.search_query_id)
            .filter(
                SavedSearch.user_id == g.client_user.id,
                SearchQuery.query_text == values["query"],
                SearchQuery.city == values["city"],
                SearchQuery.property_type == values["property_type"],
                SearchQuery.min_price_pkr == values["min_price_pkr"],
                SearchQuery.max_price_pkr == values["max_price_pkr"],
                SearchQuery.min_bedrooms == values["min_bedrooms"],
                SearchQuery.goal == values["goal"],
                SearchQuery.result_limit == values["limit"],
            )
            .first()
        )
        if existing:
            return jsonify({"item": _search_json(*existing), "duplicate": True})
        query = SearchQuery(
            query_text=values["query"], city=values["city"], property_type=values["property_type"],
            min_price_pkr=values["min_price_pkr"], max_price_pkr=values["max_price_pkr"],
            min_bedrooms=values["min_bedrooms"], goal=values["goal"], result_limit=values["limit"],
        )
        db.session.add(query)
        db.session.flush()
        saved = SavedSearch(user_id=g.client_user.id, search_query_id=query.id, label=label.strip())
        db.session.add(saved)
        db.session.commit()
        return jsonify({"item": _search_json(saved, query), "duplicate": False}), 201
    except (ValueError, ValidationError) as exc:
        db.session.rollback()
        return _error(str(exc))
    except Exception:
        db.session.rollback()
        raise


@user_api.delete("/saved-searches/<int:saved_search_id>")
@_client_required
def delete_saved_search(saved_search_id: int):
    saved = SavedSearch.query.filter_by(id=saved_search_id, user_id=g.client_user.id).first()
    if not saved:
        return _error("Saved search was not found in your account.", 404)
    db.session.delete(saved)
    db.session.commit()
    return jsonify({"deleted": True})


@user_api.get("/saved-properties")
@_client_required
def get_saved_properties():
    rows = (
        db.session.query(SavedProperty, Property)
        .join(Property, Property.id == SavedProperty.property_id)
        .filter(SavedProperty.user_id == g.client_user.id)
        .order_by(SavedProperty.id.desc())
        .all()
    )
    return jsonify({"items": [_saved_property_json(saved, item) for saved, item in rows]})


@user_api.post("/saved-properties")
@_client_required
def save_property():
    try:
        data = _payload()
        public_id = data.get("public_id")
        if not isinstance(public_id, str) or not public_id.strip() or len(public_id.strip()) > 24:
            raise ValueError("Provide a valid property public ID.")
    except ValueError as exc:
        return _error(str(exc))
    item = (
        Property.query.join(PropertyStatus, PropertyStatus.id == Property.status_id)
        .filter(Property.public_id == public_id.strip(), PropertyStatus.name == "available")
        .first()
    )
    if not item:
        return _error("This property is not available to save.", 404)
    existing = SavedProperty.query.filter_by(user_id=g.client_user.id, property_id=item.id).first()
    if existing:
        return jsonify({"item": _saved_property_json(existing, item), "duplicate": True})
    saved = SavedProperty(user_id=g.client_user.id, property_id=item.id)
    db.session.add(saved)
    db.session.commit()
    return jsonify({"item": _saved_property_json(saved, item), "duplicate": False}), 201


@user_api.delete("/saved-properties/<path:public_id>")
@_client_required
def delete_saved_property(public_id: str):
    item = Property.query.filter_by(public_id=public_id).first()
    saved = SavedProperty.query.filter_by(
        user_id=g.client_user.id, property_id=item.id if item else None
    ).first()
    if not saved:
        return _error("Saved property was not found in your account.", 404)
    db.session.delete(saved)
    db.session.commit()
    return jsonify({"deleted": True})
