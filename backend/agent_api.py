"""Authenticated agent workspace API using the existing property CRM schema."""

from datetime import datetime, timezone
from decimal import Decimal, InvalidOperation
from functools import wraps
import os
from uuid import uuid4

from flask import Blueprint, g, jsonify, request, session
from flask_wtf.csrf import generate_csrf
from sqlalchemy import func
from werkzeug.security import check_password_hash

from backend.db_models import (
    AgentAssignment,
    AgentProfile,
    City,
    Inquiry,
    InquiryMessage,
    Listing,
    ListingStatusHistory,
    ModelRun,
    ModelVersion,
    Neighborhood,
    Offer,
    PriceHistory,
    ProfitProjection,
    Property,
    PropertyFeature,
    PropertyImage,
    PropertyStatus,
    PropertyType,
    RiskAssessmentRecord,
    Transaction,
    User,
    UserRole,
    ValuationRecord,
    Viewing,
)
from backend.extensions import db

agent_api = Blueprint("agent_api", __name__, url_prefix="/api/agent")

MODEL_FEATURES = {
    "year_built", "floor", "parking_spaces", "distance_to_cbd_km", "has_gas",
    "has_electricity", "has_water", "legal_status", "document_completeness_pct",
    "flood_zone", "crime_index_0_100", "monthly_rent_pkr",
    "annual_maintenance_pkr", "annual_property_tax_pkr",
}
IMAGE_ASSETS = {"villa-dha.webp", "apartment-gulberg.webp", "family-bahria.webp", "commercial-johar.webp"}
INQUIRY_STATUSES = {"open", "contacted", "viewing", "closed"}
VIEWING_STATUSES = {"requested", "confirmed", "completed", "cancelled"}
OFFER_STATUSES = {"draft", "pending", "countered", "accepted", "declined", "withdrawn"}


class PayloadError(ValueError):
    pass


def _error(message: str, status: int = 400):
    return jsonify({"error": message}), status


def _payload() -> dict:
    data = request.get_json(silent=True)
    if not isinstance(data, dict):
        raise PayloadError("Send a JSON object.")
    return data


def _text(data: dict, key: str, *, required=True, limit=180) -> str:
    value = data.get(key)
    if value is None:
        value = ""
    if not isinstance(value, str):
        raise PayloadError(f"{key} must be text.")
    value = value.strip()
    if required and not value:
        raise PayloadError(f"{key} is required.")
    if len(value) > limit:
        raise PayloadError(f"{key} must be {limit} characters or fewer.")
    return value


def _decimal(data: dict, key: str, *, minimum=0, maximum=10**15) -> Decimal:
    try:
        value = Decimal(str(data.get(key, "")))
    except (InvalidOperation, ValueError):
        raise PayloadError(f"{key} must be a number.") from None
    if not value.is_finite() or value < minimum or value > maximum:
        raise PayloadError(f"{key} is outside the accepted range.")
    return value


def _integer(data: dict, key: str, *, minimum=0, maximum=10_000_000) -> int:
    value = data.get(key)
    if isinstance(value, bool):
        raise PayloadError(f"{key} must be a whole number.")
    try:
        parsed = int(value)
    except (TypeError, ValueError):
        raise PayloadError(f"{key} must be a whole number.") from None
    if str(value).strip() not in {str(parsed), f"{parsed}.0"} or not minimum <= parsed <= maximum:
        raise PayloadError(f"{key} is outside the accepted range.")
    return parsed


def _agent_required(view):
    @wraps(view)
    def wrapped(*args, **kwargs):
        profile_id = session.get("agent_profile_id")
        if not profile_id:
            return _error("Agent sign-in is required.", 401)
        profile = db.session.get(AgentProfile, profile_id)
        user = db.session.get(User, profile.user_id) if profile else None
        if not profile or not user or not user.is_active:
            session.clear()
            return _error("This agent account is inactive or unavailable.", 401)
        g.agent_profile = profile
        g.agent_user = user
        return view(*args, **kwargs)

    return wrapped


def _agent_property_ids(agent_id: int) -> set[int]:
    # Keep property scope explicit across direct listings and later assignments.
    ids = {row[0] for row in db.session.query(Listing.property_id).filter_by(agent_id=agent_id).all()}
    ids.update(row[0] for row in db.session.query(AgentAssignment.property_id).filter_by(agent_id=agent_id).all())
    return ids


def _listing_json(listing: Listing) -> dict:
    item = db.session.get(Property, listing.property_id)
    if item is None:
        raise LookupError(f"Listing {listing.id} points to a missing property.")
    image = PropertyImage.query.filter_by(property_id=item.id).order_by(PropertyImage.sort_order, PropertyImage.id).first()
    return {
        "listing_id": listing.id,
        "property_id": item.id,
        "public_id": item.public_id,
        "title": item.title,
        "city": item.city.name,
        "locality": item.neighborhood.name,
        "property_type": item.property_type.name,
        "status": item.status.name,
        "asking_price_pkr": float(item.asking_price_pkr),
        "area_sqft": item.area_sqft,
        "bedrooms": item.bedrooms,
        "bathrooms": item.bathrooms,
        "condition": item.condition,
        "image_url": image.image_url if image else None,
        "created_at": item.created_at.isoformat() if item.created_at else None,
    }


def _owned_listing(property_id: int) -> Listing | None:
    return Listing.query.filter_by(agent_id=g.agent_profile.id, property_id=property_id).first()


def _client_name(client_id):
    if not client_id:
        return "Client not linked"
    from backend.db_models import ClientProfile

    client = db.session.get(ClientProfile, client_id)
    user = db.session.get(User, client.user_id) if client else None
    return user.full_name if user else "Client not linked"


def _validated_client_id(data: dict):
    value = data.get("client_id")
    if value in (None, ""):
        return None
    client_id = _integer(data, "client_id", minimum=1)
    from backend.db_models import ClientProfile

    if not db.session.get(ClientProfile, client_id):
        raise PayloadError("Client profile was not found.")
    return client_id


@agent_api.get("/csrf")
def csrf_token():
    return jsonify({"csrf_token": generate_csrf()})


@agent_api.post("/login")
def login():
    try:
        data = _payload()
        email = _text(data, "email", limit=254).casefold()
        password = _text(data, "password", limit=256)
    except PayloadError as exc:
        return _error(str(exc))

    user = User.query.filter(func.lower(User.email) == email).first()
    profile = AgentProfile.query.filter_by(user_id=user.id).first() if user else None
    if not user or not user.is_active or not profile or not user.password_hash:
        return _error("Invalid agent email or password.", 401)
    try:
        valid_password = check_password_hash(user.password_hash, password)
    except (ValueError, TypeError):
        valid_password = False
    if not valid_password:
        return _error("Invalid agent email or password.", 401)

    session.clear()
    session.permanent = True
    session["agent_profile_id"] = profile.id
    return jsonify({"authenticated": True, "name": user.full_name, "agency": profile.agency_name or "Independent Agent"})


@agent_api.post("/logout")
@_agent_required
def logout():
    session.clear()
    return jsonify({"authenticated": False})


@agent_api.get("/session")
@_agent_required
def get_session():
    return jsonify({
        "authenticated": True,
        "agent": {
            "id": g.agent_profile.id,
            "name": g.agent_user.full_name,
            "email": g.agent_user.email,
            "agency": g.agent_profile.agency_name or "Independent Agent",
            "license_number": g.agent_profile.license_number,
        },
        "synthetic_demo_enabled": os.getenv("HDRE_SYNTHETIC_DEMO", "false").casefold() == "true",
    })


@agent_api.get("/options")
@_agent_required
def listing_options():
    return jsonify({
        "cities": [{"id": city.id, "name": city.name} for city in City.query.order_by(City.name).all()],
        "neighborhoods": [{"id": area.id, "name": area.name, "city_id": area.city_id} for area in Neighborhood.query.order_by(Neighborhood.name).all()],
        "property_types": [{"id": kind.id, "name": kind.name} for kind in PropertyType.query.order_by(PropertyType.name).all()],
        "statuses": [{"id": status.id, "name": status.name} for status in PropertyStatus.query.order_by(PropertyStatus.name).all()],
    })


@agent_api.get("/overview")
@_agent_required
def overview():
    property_ids = _agent_property_ids(g.agent_profile.id)
    listings = Listing.query.filter_by(agent_id=g.agent_profile.id).count()
    inquiries = Inquiry.query.filter(Inquiry.property_id.in_(property_ids)).count() if property_ids else 0
    viewings = Viewing.query.filter_by(agent_id=g.agent_profile.id).filter(Viewing.status.in_(["requested", "confirmed"])).count()
    offers = Offer.query.filter(Offer.property_id.in_(property_ids), Offer.status.in_(["pending", "countered"])).count() if property_ids else 0
    recent_listings = Listing.query.filter_by(agent_id=g.agent_profile.id).order_by(Listing.id.desc()).limit(5).all()
    recent_inquiries = Inquiry.query.filter(Inquiry.property_id.in_(property_ids)).order_by(Inquiry.id.desc()).limit(5).all() if property_ids else []
    upcoming = Viewing.query.filter_by(agent_id=g.agent_profile.id).filter(
        Viewing.status.in_(["requested", "confirmed"]), Viewing.scheduled_at >= datetime.utcnow()
    ).order_by(Viewing.scheduled_at).limit(5).all()
    return jsonify({
        "counts": {"listings": listings, "inquiries": inquiries, "viewings": viewings, "offers": offers},
        "listings": [_listing_json(listing) for listing in recent_listings],
        "inquiries": [_inquiry_json(row) for row in recent_inquiries],
        "viewings": [_viewing_json(row) for row in upcoming],
        "data_source": "database",
    })


@agent_api.get("/listings")
@_agent_required
def get_listings():
    rows = Listing.query.filter_by(agent_id=g.agent_profile.id).order_by(Listing.id.desc()).all()
    return jsonify({"items": [_listing_json(row) for row in rows]})


@agent_api.post("/listings")
@_agent_required
def create_listing():
    try:
        data = _payload()
        title = _text(data, "title", limit=180)
        description = _text(data, "description", required=False, limit=4000)
        city_id = _integer(data, "city_id", minimum=1)
        neighborhood_id = _integer(data, "neighborhood_id", minimum=1)
        property_type_id = _integer(data, "property_type_id", minimum=1)
        price = _decimal(data, "asking_price_pkr", minimum=1)
        area_sqft = _integer(data, "area_sqft", minimum=50)
        bedrooms = _integer(data, "bedrooms", maximum=30)
        bathrooms = _integer(data, "bathrooms", maximum=30)
        condition = _text(data, "condition", limit=30).casefold()
        features = data.get("model_features")
        if not isinstance(features, dict):
            raise PayloadError("model_features is required so model tools have a complete feature record.")
        missing = MODEL_FEATURES - features.keys()
        if missing:
            raise PayloadError(f"Missing property details: {', '.join(sorted(missing))}.")
        city = db.session.get(City, city_id)
        neighborhood = db.session.get(Neighborhood, neighborhood_id)
        kind = db.session.get(PropertyType, property_type_id)
        status = PropertyStatus.query.filter_by(name="available").first()
        if not city or not neighborhood or neighborhood.city_id != city.id or not kind or not status:
            raise PayloadError("Choose valid city, neighborhood, property type and seeded listing status.")
        if condition not in {"good", "fair", "needs_repair"}:
            raise PayloadError("Condition must be good, fair or needs_repair.")

        checked_features = _validate_model_features(features)
        item = Property(
            public_id=f"HDRE-{uuid4().hex[:12].upper()}", title=title, description=description,
            city_id=city.id, neighborhood_id=neighborhood.id, property_type_id=kind.id,
            status_id=status.id, asking_price_pkr=price, area_sqft=area_sqft,
            bedrooms=bedrooms, bathrooms=bathrooms, condition=condition,
        )
        db.session.add(item)
        db.session.flush()
        listing = Listing(property_id=item.id, agent_id=g.agent_profile.id)
        db.session.add(listing)
        db.session.flush()
        db.session.add(PriceHistory(property_id=item.id, price_pkr=price))
        db.session.add(ListingStatusHistory(listing_id=listing.id, status_id=status.id))
        db.session.add_all([
            PropertyFeature(property_id=item.id, feature_name=key, feature_value=str(value))
            for key, value in checked_features.items()
        ])
        image_asset = data.get("image_asset")
        if image_asset:
            if image_asset not in IMAGE_ASSETS:
                raise PayloadError("Choose a supported local photo asset.")
            db.session.add(PropertyImage(property_id=item.id, image_url=f"assets/{image_asset}", caption="Agent selected listing photo"))
        db.session.commit()
        return jsonify({"item": _listing_json(listing), "saved": True}), 201
    except PayloadError as exc:
        db.session.rollback()
        return _error(str(exc))
    except Exception:
        db.session.rollback()
        raise


@agent_api.patch("/listings/<int:listing_id>")
@_agent_required
def update_listing(listing_id):
    listing = Listing.query.filter_by(id=listing_id, agent_id=g.agent_profile.id).first()
    if not listing:
        return _error("Listing was not found in your inventory.", 404)
    try:
        data = _payload()
        changed = False
        if "title" in data:
            listing.property.title = _text(data, "title", limit=180)
            changed = True
        if "asking_price_pkr" in data:
            price = _decimal(data, "asking_price_pkr", minimum=1)
            listing.property.asking_price_pkr = price
            db.session.add(PriceHistory(property_id=listing.property_id, price_pkr=price))
            changed = True
        if "status" in data:
            status_name = _text(data, "status", limit=40).casefold()
            status = PropertyStatus.query.filter_by(name=status_name).first()
            if not status or status_name not in {"available", "under_offer", "sold", "archived"}:
                raise PayloadError("Choose available, under_offer, sold or archived.")
            listing.property.status_id = status.id
            db.session.add(ListingStatusHistory(listing_id=listing.id, status_id=status.id))
            listing.published_at = datetime.utcnow() if status_name == "available" else listing.published_at
            changed = True
        if not changed:
            raise PayloadError("Provide a title, asking_price_pkr or status to update.")
        db.session.commit()
        return jsonify({"item": _listing_json(listing), "saved": True})
    except PayloadError as exc:
        db.session.rollback()
        return _error(str(exc))


def _validate_model_features(features: dict) -> dict:
    result = {}
    text_features = {"has_gas", "has_electricity", "has_water", "legal_status", "flood_zone"}
    for key in MODEL_FEATURES:
        value = features[key]
        if key in text_features:
            if not isinstance(value, str) or not value.strip():
                raise PayloadError(f"{key} is required.")
            value = value.strip().casefold()
            valid_values = {
                "has_gas": {"yes", "no"}, "has_electricity": {"yes", "no"}, "has_water": {"yes", "no"},
                "legal_status": {"verified", "pending", "disputed"}, "flood_zone": {"low", "medium", "high"},
            }
            if value not in valid_values[key]:
                raise PayloadError(f"{key} has an unsupported value.")
            result[key] = value
        else:
            temp = {key: value}
            minimum = 0 if key in {"floor", "parking_spaces", "distance_to_cbd_km", "monthly_rent_pkr", "annual_maintenance_pkr", "annual_property_tax_pkr", "crime_index_0_100"} else 0
            maximum = 100 if key == "document_completeness_pct" else 100 if key == "crime_index_0_100" else 2100 if key == "year_built" else 10**12
            value = _decimal(temp, key, minimum=minimum, maximum=maximum)
            if key in {"year_built", "floor", "parking_spaces"} and value != value.to_integral_value():
                raise PayloadError(f"{key} must be a whole number.")
            result[key] = int(value) if key in {"year_built", "floor", "parking_spaces"} else float(value)
    if result["year_built"] < 1700 or result["document_completeness_pct"] > 100:
        raise PayloadError("Year built or document completeness is outside the supported range.")
    return result


def _feature_map(property_id: int) -> dict:
    return {row.feature_name: row.feature_value for row in PropertyFeature.query.filter_by(property_id=property_id).all()}


def _listing_features(item: Property) -> dict:
    listing = {
        "property_id": item.public_id,
        "city": item.city.name,
        "locality": item.neighborhood.name,
        "property_type": item.property_type.name,
        "asking_price_pkr": float(item.asking_price_pkr),
        "sale_price_pkr": float(item.asking_price_pkr),
        "area_sqft": item.area_sqft,
        "bedrooms": item.bedrooms,
        "bathrooms": item.bathrooms,
        "condition": item.condition,
    }
    listing.update(_feature_map(item.id))
    for key in MODEL_FEATURES - {"has_gas", "has_electricity", "has_water", "legal_status", "flood_zone"}:
        if key in listing:
            listing[key] = float(listing[key])
            if key in {"year_built", "floor", "parking_spaces"}:
                listing[key] = int(listing[key])
    return listing


@agent_api.get("/inquiries")
@_agent_required
def get_inquiries():
    property_ids = _agent_property_ids(g.agent_profile.id)
    rows = Inquiry.query.filter(Inquiry.property_id.in_(property_ids)).order_by(Inquiry.id.desc()).all() if property_ids else []
    return jsonify({"items": [_inquiry_json(row) for row in rows]})


def _inquiry_json(row: Inquiry) -> dict:
    item = db.session.get(Property, row.property_id)
    return {
        "id": row.id, "property_id": row.property_id, "property": item.title if item else "Unavailable property",
        "client": _client_name(row.client_id), "subject": row.subject, "status": row.status,
    }


@agent_api.post("/inquiries")
@_agent_required
def create_inquiry():
    try:
        data = _payload()
        property_id = _integer(data, "property_id", minimum=1)
        subject = _text(data, "subject", limit=160)
        status = _text(data, "status", limit=30).casefold() if data.get("status") else "open"
        if status not in INQUIRY_STATUSES:
            raise PayloadError("Unsupported inquiry status.")
        if not _owned_listing(property_id):
            return _error("Inquiry must be for one of your assigned listings.", 403)
        client_id = _validated_client_id(data)
        row = Inquiry(property_id=property_id, client_id=client_id, subject=subject, status=status)
        db.session.add(row)
        db.session.flush()
        db.session.add(InquiryMessage(inquiry_id=row.id, sender_id=g.agent_user.id, message=subject))
        db.session.commit()
        return jsonify({"item": _inquiry_json(row), "saved": True}), 201
    except PayloadError as exc:
        db.session.rollback()
        return _error(str(exc))


@agent_api.patch("/inquiries/<int:inquiry_id>")
@_agent_required
def update_inquiry(inquiry_id):
    row = db.session.get(Inquiry, inquiry_id)
    if not row or not _owned_listing(row.property_id):
        return _error("Inquiry not found in your assigned listings.", 404)
    try:
        data = _payload()
        status = _text(data, "status", limit=30).casefold()
        if status not in INQUIRY_STATUSES:
            raise PayloadError("Unsupported inquiry status.")
        row.status = status
        db.session.commit()
        return jsonify({"item": _inquiry_json(row), "saved": True})
    except PayloadError as exc:
        db.session.rollback()
        return _error(str(exc))


@agent_api.get("/viewings")
@_agent_required
def get_viewings():
    rows = Viewing.query.filter_by(agent_id=g.agent_profile.id).order_by(Viewing.scheduled_at).all()
    return jsonify({"items": [_viewing_json(row) for row in rows]})


def _viewing_json(row: Viewing) -> dict:
    item = db.session.get(Property, row.property_id)
    return {
        "id": row.id, "property_id": row.property_id, "property": item.title if item else "Unavailable property",
        "location": f"{item.neighborhood.name}, {item.city.name}" if item else "",
        "client": _client_name(row.client_id), "scheduled_at": row.scheduled_at.isoformat(), "status": row.status,
    }


@agent_api.post("/viewings")
@_agent_required
def create_viewing():
    try:
        data = _payload()
        property_id = _integer(data, "property_id", minimum=1)
        if not _owned_listing(property_id):
            return _error("Viewing must be for one of your assigned listings.", 403)
        try:
            scheduled_at = datetime.fromisoformat(_text(data, "scheduled_at", limit=40))
        except ValueError:
            raise PayloadError("scheduled_at must be an ISO date and time.") from None
        if scheduled_at.tzinfo is not None:
            scheduled_at = scheduled_at.astimezone(timezone.utc).replace(tzinfo=None)
        if scheduled_at <= datetime.utcnow():
            raise PayloadError("Choose a future viewing time.")
        status = _text(data, "status", limit=30).casefold() if data.get("status") else "requested"
        if status not in VIEWING_STATUSES:
            raise PayloadError("Unsupported viewing status.")
        client_id = _validated_client_id(data)
        row = Viewing(property_id=property_id, client_id=client_id, agent_id=g.agent_profile.id, scheduled_at=scheduled_at, status=status)
        db.session.add(row)
        db.session.commit()
        return jsonify({"item": _viewing_json(row), "saved": True}), 201
    except PayloadError as exc:
        db.session.rollback()
        return _error(str(exc))


@agent_api.patch("/viewings/<int:viewing_id>")
@_agent_required
def update_viewing(viewing_id):
    row = db.session.get(Viewing, viewing_id)
    if not row or row.agent_id != g.agent_profile.id:
        return _error("Viewing was not found in your schedule.", 404)
    try:
        status = _text(_payload(), "status", limit=30).casefold()
        if status not in VIEWING_STATUSES:
            raise PayloadError("Unsupported viewing status.")
        row.status = status
        db.session.commit()
        return jsonify({"item": _viewing_json(row), "saved": True})
    except PayloadError as exc:
        db.session.rollback()
        return _error(str(exc))


@agent_api.get("/offers")
@_agent_required
def get_offers():
    property_ids = _agent_property_ids(g.agent_profile.id)
    rows = Offer.query.filter(Offer.property_id.in_(property_ids)).order_by(Offer.id.desc()).all() if property_ids else []
    return jsonify({"items": [_offer_json(row) for row in rows]})


def _offer_json(row: Offer) -> dict:
    item = db.session.get(Property, row.property_id)
    return {
        "id": row.id, "property_id": row.property_id, "property": item.title if item else "Unavailable property",
        "location": f"{item.neighborhood.name}, {item.city.name}" if item else "",
        "asking_price_pkr": float(item.asking_price_pkr) if item else 0, "amount_pkr": float(row.amount_pkr),
        "client": _client_name(row.client_id), "status": row.status,
    }


@agent_api.post("/offers")
@_agent_required
def create_offer():
    try:
        data = _payload()
        property_id = _integer(data, "property_id", minimum=1)
        if not _owned_listing(property_id):
            return _error("Offer must be for one of your assigned listings.", 403)
        amount = _decimal(data, "amount_pkr", minimum=1)
        status = _text(data, "status", limit=30).casefold() if data.get("status") else "pending"
        if status not in OFFER_STATUSES:
            raise PayloadError("Unsupported offer status.")
        client_id = _validated_client_id(data)
        row = Offer(property_id=property_id, client_id=client_id, amount_pkr=amount, status=status)
        db.session.add(row)
        db.session.commit()
        return jsonify({"item": _offer_json(row), "saved": True}), 201
    except PayloadError as exc:
        db.session.rollback()
        return _error(str(exc))


@agent_api.patch("/offers/<int:offer_id>")
@_agent_required
def update_offer(offer_id):
    row = db.session.get(Offer, offer_id)
    if not row or not _owned_listing(row.property_id):
        return _error("Offer not found in your assigned listings.", 404)
    try:
        data = _payload()
        status = _text(data, "status", limit=30).casefold()
        if status not in OFFER_STATUSES:
            raise PayloadError("Unsupported offer status.")
        if data.get("amount_pkr") is not None:
            row.amount_pkr = _decimal(data, "amount_pkr", minimum=1)
        row.status = status
        db.session.commit()
        return jsonify({"item": _offer_json(row), "saved": True})
    except PayloadError as exc:
        db.session.rollback()
        return _error(str(exc))


@agent_api.post("/analyze/<int:property_id>")
@_agent_required
def analyze_property(property_id):
    if os.getenv("HDRE_SYNTHETIC_DEMO", "false").casefold() != "true":
        return _error("AI analysis is disabled until an approved verified-real model version is configured. Synthetic demo mode is opt-in only.", 503)
    listing_row = _owned_listing(property_id)
    if not listing_row:
        return _error("Property was not found in your listings.", 404)
    property_row = db.session.get(Property, listing_row.property_id)
    if property_row is None:
        return _error("Property record was not found for this listing.", 404)
    listing_data = _listing_features(property_row)
    required = set()
    from hamza_don_real_estate.pipelines.data_quality.specs import SPECS
    for model_name in ("risk", "valuation", "profit"):
        required.update(set(SPECS[model_name].columns) - {"property_id", SPECS[model_name].target})
    missing = sorted(required - listing_data.keys())
    if missing:
        return _error(f"Add these property details before analysis: {', '.join(missing)}.")

    class OnePropertyProvider:
        synthetic_demo = False

        @staticmethod
        def fetch(_request):
            return [listing_data]

    try:
        from hamza_don_real_estate.pipelines.recommendation.contracts import RecommendationRequest
        from hamza_don_real_estate.pipelines.recommendation.model_clients import load_model_clients
        from hamza_don_real_estate.pipelines.recommendation.orchestrator import RecommendationPipeline

        models = load_model_clients()
        result = RecommendationPipeline(listing_provider=OnePropertyProvider(), model_loader=lambda: models).run(
            RecommendationRequest(city=listing_data["city"], limit=1)
        ).model_dump()
        recommendation = result["recommendations"][0]
        model_versions = {}
        for name in ("risk", "valuation", "profit"):
            bundle_version = models[name].version
            model_version = ModelVersion.query.filter_by(model_name=name, version=bundle_version).first()
            if not model_version:
                model_version = ModelVersion(model_name=name, version=bundle_version, approved_for_use=False)
                db.session.add(model_version)
                db.session.flush()
            model_versions[name] = model_version
            db.session.add(ModelRun(model_version_id=model_version.id, status="synthetic_demo_completed", completed_at=datetime.utcnow()))
        db.session.add(ValuationRecord(property_id=property_id, model_version_id=model_versions["valuation"].id, estimated_value_pkr=Decimal(str(recommendation["predicted_valuation_pkr"]))))
        db.session.add(RiskAssessmentRecord(property_id=property_id, model_version_id=model_versions["risk"].id, risk_level=str(recommendation["predicted_risk_level"]), evidence_note="Synthetic development prediction; not verified for real property use."))
        db.session.add(ProfitProjection(property_id=property_id, model_version_id=model_versions["profit"].id, horizon_years=3, net_roi_pct=Decimal(str(recommendation["predicted_roi_3yr_pct"]))))
        db.session.commit()
        return jsonify({
            "result": recommendation,
            "saved_to_history": True,
            "model_versions": {name: model.version for name, model in models.items()},
            "provenance": "synthetic",
            "production_approved": False,
            "disclaimer": "Synthetic development demo only. Do not use as a real valuation, risk assessment or investment recommendation.",
        })
    except Exception:
        db.session.rollback()
        return _error("Analysis could not run. Confirm the selected model bundles and required listing features.", 503)
