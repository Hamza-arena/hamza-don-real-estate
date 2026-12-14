"""Relational Flask/SQLAlchemy schema; distinct from the ML model packages."""

from datetime import datetime

from backend.extensions import db


class TimestampMixin:
    created_at = db.Column(db.DateTime, nullable=False, default=datetime.utcnow)
    updated_at = db.Column(db.DateTime, nullable=False, default=datetime.utcnow, onupdate=datetime.utcnow)


class User(TimestampMixin, db.Model):
    __tablename__ = "users"
    id = db.Column(db.Integer, primary_key=True)
    email = db.Column(db.String(254), unique=True, nullable=False, index=True)
    full_name = db.Column(db.String(140), nullable=False)
    password_hash = db.Column(db.String(255), nullable=True)
    is_active = db.Column(db.Boolean, nullable=False, default=True)


class Role(db.Model):
    __tablename__ = "roles"
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(40), unique=True, nullable=False)
    description = db.Column(db.String(240))


class UserRole(db.Model):
    __tablename__ = "user_roles"
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey("users.id", ondelete="CASCADE"), nullable=False)
    role_id = db.Column(db.Integer, db.ForeignKey("roles.id", ondelete="CASCADE"), nullable=False)
    __table_args__ = (db.UniqueConstraint("user_id", "role_id", name="uq_user_role"),)


class AgentProfile(TimestampMixin, db.Model):
    __tablename__ = "agent_profiles"
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey("users.id", ondelete="CASCADE"), unique=True, nullable=False)
    license_number = db.Column(db.String(80), unique=True)
    agency_name = db.Column(db.String(160))


class ClientProfile(TimestampMixin, db.Model):
    __tablename__ = "client_profiles"
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey("users.id", ondelete="CASCADE"), unique=True, nullable=False)
    phone = db.Column(db.String(40))
    preferred_city_id = db.Column(db.Integer, db.ForeignKey("cities.id", ondelete="SET NULL"))


class City(db.Model):
    __tablename__ = "cities"
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(100), unique=True, nullable=False)
    country = db.Column(db.String(80), nullable=False, default="Pakistan")
    neighborhoods = db.relationship("Neighborhood", back_populates="city", cascade="all, delete-orphan")
    properties = db.relationship("Property", back_populates="city")


class Neighborhood(db.Model):
    __tablename__ = "neighborhoods"
    id = db.Column(db.Integer, primary_key=True)
    city_id = db.Column(db.Integer, db.ForeignKey("cities.id", ondelete="CASCADE"), nullable=False)
    name = db.Column(db.String(120), nullable=False)
    city = db.relationship("City", back_populates="neighborhoods")
    properties = db.relationship("Property", back_populates="neighborhood")
    __table_args__ = (db.UniqueConstraint("city_id", "name", name="uq_neighborhood_city_name"),)


class PropertyType(db.Model):
    __tablename__ = "property_types"
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(60), unique=True, nullable=False)
    properties = db.relationship("Property", back_populates="property_type")


class PropertyStatus(db.Model):
    __tablename__ = "property_statuses"
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(40), unique=True, nullable=False)
    properties = db.relationship("Property", back_populates="status")


class Property(TimestampMixin, db.Model):
    __tablename__ = "properties"
    id = db.Column(db.Integer, primary_key=True)
    public_id = db.Column(db.String(24), unique=True, nullable=False, index=True)
    title = db.Column(db.String(180), nullable=False)
    description = db.Column(db.Text, nullable=False, default="")
    city_id = db.Column(db.Integer, db.ForeignKey("cities.id", ondelete="RESTRICT"), nullable=False)
    neighborhood_id = db.Column(db.Integer, db.ForeignKey("neighborhoods.id", ondelete="RESTRICT"), nullable=False)
    property_type_id = db.Column(db.Integer, db.ForeignKey("property_types.id", ondelete="RESTRICT"), nullable=False)
    status_id = db.Column(db.Integer, db.ForeignKey("property_statuses.id", ondelete="RESTRICT"), nullable=False)
    asking_price_pkr = db.Column(db.Numeric(16, 2), nullable=False)
    area_sqft = db.Column(db.Integer, nullable=False)
    bedrooms = db.Column(db.Integer, nullable=False, default=0)
    bathrooms = db.Column(db.Integer, nullable=False, default=0)
    condition = db.Column(db.String(30), nullable=False, default="fair")
    city = db.relationship("City", back_populates="properties")
    neighborhood = db.relationship("Neighborhood", back_populates="properties")
    property_type = db.relationship("PropertyType", back_populates="properties")
    status = db.relationship("PropertyStatus", back_populates="properties")


class Address(db.Model):
    __tablename__ = "addresses"
    id = db.Column(db.Integer, primary_key=True)
    property_id = db.Column(db.Integer, db.ForeignKey("properties.id", ondelete="CASCADE"), nullable=False)
    line_1 = db.Column(db.String(180), nullable=False)
    postal_code = db.Column(db.String(20))


class PropertyFeature(db.Model):
    __tablename__ = "property_features"
    id = db.Column(db.Integer, primary_key=True)
    property_id = db.Column(db.Integer, db.ForeignKey("properties.id", ondelete="CASCADE"), nullable=False)
    feature_name = db.Column(db.String(80), nullable=False)
    feature_value = db.Column(db.String(180), nullable=False)


class Amenity(db.Model):
    __tablename__ = "amenities"
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(80), unique=True, nullable=False)
    category = db.Column(db.String(60), nullable=False)


class PropertyAmenity(db.Model):
    __tablename__ = "property_amenities"
    id = db.Column(db.Integer, primary_key=True)
    property_id = db.Column(db.Integer, db.ForeignKey("properties.id", ondelete="CASCADE"), nullable=False)
    amenity_id = db.Column(db.Integer, db.ForeignKey("amenities.id", ondelete="CASCADE"), nullable=False)
    distance_km = db.Column(db.Numeric(7, 2))
    __table_args__ = (db.UniqueConstraint("property_id", "amenity_id", name="uq_property_amenity"),)


class PropertyImage(db.Model):
    __tablename__ = "property_images"
    id = db.Column(db.Integer, primary_key=True)
    property_id = db.Column(db.Integer, db.ForeignKey("properties.id", ondelete="CASCADE"), nullable=False)
    image_url = db.Column(db.String(500), nullable=False)
    caption = db.Column(db.String(180))
    sort_order = db.Column(db.Integer, nullable=False, default=0)


class Listing(db.Model):
    __tablename__ = "listings"
    id = db.Column(db.Integer, primary_key=True)
    property_id = db.Column(db.Integer, db.ForeignKey("properties.id", ondelete="CASCADE"), nullable=False)
    agent_id = db.Column(db.Integer, db.ForeignKey("agent_profiles.id", ondelete="SET NULL"))
    external_reference = db.Column(db.String(100), unique=True)
    published_at = db.Column(db.DateTime)
    property = db.relationship("Property")


class ListingStatusHistory(db.Model):
    __tablename__ = "listing_status_history"
    id = db.Column(db.Integer, primary_key=True)
    listing_id = db.Column(db.Integer, db.ForeignKey("listings.id", ondelete="CASCADE"), nullable=False)
    status_id = db.Column(db.Integer, db.ForeignKey("property_statuses.id"), nullable=False)
    changed_at = db.Column(db.DateTime, nullable=False, default=datetime.utcnow)


class PriceHistory(db.Model):
    __tablename__ = "price_history"
    id = db.Column(db.Integer, primary_key=True)
    property_id = db.Column(db.Integer, db.ForeignKey("properties.id", ondelete="CASCADE"), nullable=False)
    price_pkr = db.Column(db.Numeric(16, 2), nullable=False)
    recorded_at = db.Column(db.DateTime, nullable=False, default=datetime.utcnow)


class ValuationRecord(db.Model):
    __tablename__ = "valuation_records"
    id = db.Column(db.Integer, primary_key=True)
    property_id = db.Column(db.Integer, db.ForeignKey("properties.id", ondelete="CASCADE"), nullable=False)
    model_version_id = db.Column(db.Integer, db.ForeignKey("model_versions.id", ondelete="SET NULL"))
    estimated_value_pkr = db.Column(db.Numeric(16, 2), nullable=False)
    created_at = db.Column(db.DateTime, nullable=False, default=datetime.utcnow)


class RiskAssessmentRecord(db.Model):
    __tablename__ = "risk_assessment_records"
    id = db.Column(db.Integer, primary_key=True)
    property_id = db.Column(db.Integer, db.ForeignKey("properties.id", ondelete="CASCADE"), nullable=False)
    model_version_id = db.Column(db.Integer, db.ForeignKey("model_versions.id", ondelete="SET NULL"))
    risk_level = db.Column(db.String(20), nullable=False)
    evidence_note = db.Column(db.Text, nullable=False, default="")


class ProfitProjection(db.Model):
    __tablename__ = "profit_projections"
    id = db.Column(db.Integer, primary_key=True)
    property_id = db.Column(db.Integer, db.ForeignKey("properties.id", ondelete="CASCADE"), nullable=False)
    model_version_id = db.Column(db.Integer, db.ForeignKey("model_versions.id", ondelete="SET NULL"))
    horizon_years = db.Column(db.Integer, nullable=False)
    net_roi_pct = db.Column(db.Numeric(8, 3), nullable=False)


class ModelVersion(db.Model):
    __tablename__ = "model_versions"
    id = db.Column(db.Integer, primary_key=True)
    model_name = db.Column(db.String(40), nullable=False)
    version = db.Column(db.String(60), nullable=False)
    approved_for_use = db.Column(db.Boolean, nullable=False, default=False)
    __table_args__ = (db.UniqueConstraint("model_name", "version", name="uq_model_version"),)


class ModelRun(db.Model):
    __tablename__ = "model_runs"
    id = db.Column(db.Integer, primary_key=True)
    model_version_id = db.Column(db.Integer, db.ForeignKey("model_versions.id", ondelete="CASCADE"), nullable=False)
    status = db.Column(db.String(30), nullable=False)
    started_at = db.Column(db.DateTime, nullable=False, default=datetime.utcnow)
    completed_at = db.Column(db.DateTime)


class ModelFeedback(db.Model):
    __tablename__ = "model_feedback"
    id = db.Column(db.Integer, primary_key=True)
    model_run_id = db.Column(db.Integer, db.ForeignKey("model_runs.id", ondelete="CASCADE"), nullable=False)
    user_id = db.Column(db.Integer, db.ForeignKey("users.id", ondelete="SET NULL"))
    rating = db.Column(db.Integer)
    comment = db.Column(db.Text)


class RecommendationRecord(db.Model):
    __tablename__ = "recommendation_records"
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey("users.id", ondelete="SET NULL"))
    search_query_id = db.Column(db.Integer, db.ForeignKey("search_queries.id", ondelete="SET NULL"))
    created_at = db.Column(db.DateTime, nullable=False, default=datetime.utcnow)


class RecommendationItem(db.Model):
    __tablename__ = "recommendation_items"
    id = db.Column(db.Integer, primary_key=True)
    recommendation_id = db.Column(db.Integer, db.ForeignKey("recommendation_records.id", ondelete="CASCADE"), nullable=False)
    property_id = db.Column(db.Integer, db.ForeignKey("properties.id", ondelete="CASCADE"), nullable=False)
    rank = db.Column(db.Integer, nullable=False)
    score = db.Column(db.Numeric(7, 3), nullable=False)


class SearchQuery(TimestampMixin, db.Model):
    __tablename__ = "search_queries"
    id = db.Column(db.Integer, primary_key=True)
    query_text = db.Column(db.String(160), nullable=False, default="")
    city = db.Column(db.String(100))
    property_type = db.Column(db.String(60))
    min_price_pkr = db.Column(db.Numeric(16, 2))
    max_price_pkr = db.Column(db.Numeric(16, 2))
    min_bedrooms = db.Column(db.Integer)
    goal = db.Column(db.String(30), nullable=False, default="balanced")
    result_limit = db.Column(db.Integer, nullable=False, default=5)


class SavedSearch(db.Model):
    __tablename__ = "saved_searches"
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey("users.id", ondelete="CASCADE"), nullable=False)
    search_query_id = db.Column(db.Integer, db.ForeignKey("search_queries.id", ondelete="CASCADE"), nullable=False)
    label = db.Column(db.String(100), nullable=False)


class SavedProperty(db.Model):
    __tablename__ = "saved_properties"
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey("users.id", ondelete="CASCADE"), nullable=False)
    property_id = db.Column(db.Integer, db.ForeignKey("properties.id", ondelete="CASCADE"), nullable=False)
    __table_args__ = (db.UniqueConstraint("user_id", "property_id", name="uq_saved_property"),)


class Inquiry(db.Model):
    __tablename__ = "inquiries"
    id = db.Column(db.Integer, primary_key=True)
    property_id = db.Column(db.Integer, db.ForeignKey("properties.id", ondelete="CASCADE"), nullable=False)
    client_id = db.Column(db.Integer, db.ForeignKey("client_profiles.id", ondelete="SET NULL"))
    subject = db.Column(db.String(160), nullable=False)
    status = db.Column(db.String(30), nullable=False, default="open")


class InquiryMessage(TimestampMixin, db.Model):
    __tablename__ = "inquiry_messages"
    id = db.Column(db.Integer, primary_key=True)
    inquiry_id = db.Column(db.Integer, db.ForeignKey("inquiries.id", ondelete="CASCADE"), nullable=False)
    sender_id = db.Column(db.Integer, db.ForeignKey("users.id", ondelete="SET NULL"))
    message = db.Column(db.Text, nullable=False)


class Viewing(db.Model):
    __tablename__ = "viewings"
    id = db.Column(db.Integer, primary_key=True)
    property_id = db.Column(db.Integer, db.ForeignKey("properties.id", ondelete="CASCADE"), nullable=False)
    client_id = db.Column(db.Integer, db.ForeignKey("client_profiles.id", ondelete="SET NULL"))
    agent_id = db.Column(db.Integer, db.ForeignKey("agent_profiles.id", ondelete="SET NULL"))
    scheduled_at = db.Column(db.DateTime, nullable=False)
    status = db.Column(db.String(30), nullable=False, default="requested")


class Offer(db.Model):
    __tablename__ = "offers"
    id = db.Column(db.Integer, primary_key=True)
    property_id = db.Column(db.Integer, db.ForeignKey("properties.id", ondelete="CASCADE"), nullable=False)
    client_id = db.Column(db.Integer, db.ForeignKey("client_profiles.id", ondelete="SET NULL"))
    amount_pkr = db.Column(db.Numeric(16, 2), nullable=False)
    status = db.Column(db.String(30), nullable=False, default="pending")


class Transaction(db.Model):
    __tablename__ = "transactions"
    id = db.Column(db.Integer, primary_key=True)
    property_id = db.Column(db.Integer, db.ForeignKey("properties.id", ondelete="RESTRICT"), nullable=False)
    offer_id = db.Column(db.Integer, db.ForeignKey("offers.id", ondelete="SET NULL"))
    closed_price_pkr = db.Column(db.Numeric(16, 2), nullable=False)
    closed_at = db.Column(db.DateTime)


class Payment(db.Model):
    __tablename__ = "payments"
    id = db.Column(db.Integer, primary_key=True)
    transaction_id = db.Column(db.Integer, db.ForeignKey("transactions.id", ondelete="CASCADE"), nullable=False)
    amount_pkr = db.Column(db.Numeric(16, 2), nullable=False)
    paid_at = db.Column(db.DateTime)
    status = db.Column(db.String(30), nullable=False, default="pending")


class DocumentType(db.Model):
    __tablename__ = "document_types"
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(80), unique=True, nullable=False)


class Document(db.Model):
    __tablename__ = "documents"
    id = db.Column(db.Integer, primary_key=True)
    document_type_id = db.Column(db.Integer, db.ForeignKey("document_types.id", ondelete="RESTRICT"), nullable=False)
    uploaded_by_id = db.Column(db.Integer, db.ForeignKey("users.id", ondelete="SET NULL"))
    file_reference = db.Column(db.String(500), nullable=False)
    verification_status = db.Column(db.String(30), nullable=False, default="pending")


class PropertyDocument(db.Model):
    __tablename__ = "property_documents"
    id = db.Column(db.Integer, primary_key=True)
    property_id = db.Column(db.Integer, db.ForeignKey("properties.id", ondelete="CASCADE"), nullable=False)
    document_id = db.Column(db.Integer, db.ForeignKey("documents.id", ondelete="CASCADE"), nullable=False)


class Inspection(db.Model):
    __tablename__ = "inspections"
    id = db.Column(db.Integer, primary_key=True)
    property_id = db.Column(db.Integer, db.ForeignKey("properties.id", ondelete="CASCADE"), nullable=False)
    inspector_id = db.Column(db.Integer, db.ForeignKey("users.id", ondelete="SET NULL"))
    inspected_at = db.Column(db.DateTime, nullable=False, default=datetime.utcnow)
    summary = db.Column(db.Text, nullable=False, default="")


class InspectionFinding(db.Model):
    __tablename__ = "inspection_findings"
    id = db.Column(db.Integer, primary_key=True)
    inspection_id = db.Column(db.Integer, db.ForeignKey("inspections.id", ondelete="CASCADE"), nullable=False)
    category = db.Column(db.String(80), nullable=False)
    severity = db.Column(db.String(30), nullable=False)
    note = db.Column(db.Text, nullable=False)


class MaintenanceRequest(db.Model):
    __tablename__ = "maintenance_requests"
    id = db.Column(db.Integer, primary_key=True)
    property_id = db.Column(db.Integer, db.ForeignKey("properties.id", ondelete="CASCADE"), nullable=False)
    opened_by_id = db.Column(db.Integer, db.ForeignKey("users.id", ondelete="SET NULL"))
    description = db.Column(db.Text, nullable=False)
    status = db.Column(db.String(30), nullable=False, default="open")


class MortgageQuote(db.Model):
    __tablename__ = "mortgage_quotes"
    id = db.Column(db.Integer, primary_key=True)
    property_id = db.Column(db.Integer, db.ForeignKey("properties.id", ondelete="CASCADE"), nullable=False)
    provider_name = db.Column(db.String(120), nullable=False)
    principal_pkr = db.Column(db.Numeric(16, 2), nullable=False)
    annual_rate_pct = db.Column(db.Numeric(6, 3), nullable=False)


class AgentAssignment(db.Model):
    __tablename__ = "agent_assignments"
    id = db.Column(db.Integer, primary_key=True)
    property_id = db.Column(db.Integer, db.ForeignKey("properties.id", ondelete="CASCADE"), nullable=False)
    agent_id = db.Column(db.Integer, db.ForeignKey("agent_profiles.id", ondelete="CASCADE"), nullable=False)
    assigned_at = db.Column(db.DateTime, nullable=False, default=datetime.utcnow)


class Review(db.Model):
    __tablename__ = "reviews"
    id = db.Column(db.Integer, primary_key=True)
    property_id = db.Column(db.Integer, db.ForeignKey("properties.id", ondelete="CASCADE"), nullable=False)
    reviewer_id = db.Column(db.Integer, db.ForeignKey("users.id", ondelete="SET NULL"))
    rating = db.Column(db.Integer, nullable=False)
    comment = db.Column(db.Text, nullable=False, default="")


class Notification(db.Model):
    __tablename__ = "notifications"
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey("users.id", ondelete="CASCADE"), nullable=False)
    message = db.Column(db.String(300), nullable=False)
    read_at = db.Column(db.DateTime)


class AuditLog(db.Model):
    __tablename__ = "audit_logs"
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey("users.id", ondelete="SET NULL"))
    entity_type = db.Column(db.String(80), nullable=False)
    entity_id = db.Column(db.String(80), nullable=False)
    action = db.Column(db.String(40), nullable=False)
    created_at = db.Column(db.DateTime, nullable=False, default=datetime.utcnow)


class DataSource(db.Model):
    __tablename__ = "data_sources"
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(120), unique=True, nullable=False)
    provenance = db.Column(db.String(40), nullable=False)
    verified_at = db.Column(db.DateTime)


class MarketMetric(db.Model):
    __tablename__ = "market_metrics"
    id = db.Column(db.Integer, primary_key=True)
    city_id = db.Column(db.Integer, db.ForeignKey("cities.id", ondelete="CASCADE"), nullable=False)
    data_source_id = db.Column(db.Integer, db.ForeignKey("data_sources.id", ondelete="RESTRICT"), nullable=False)
    metric_name = db.Column(db.String(80), nullable=False)
    metric_value = db.Column(db.Numeric(16, 4), nullable=False)
    observed_at = db.Column(db.DateTime, nullable=False, default=datetime.utcnow)


class CurrencyRate(db.Model):
    __tablename__ = "currency_rates"
    id = db.Column(db.Integer, primary_key=True)
    data_source_id = db.Column(db.Integer, db.ForeignKey("data_sources.id", ondelete="RESTRICT"), nullable=False)
    base_code = db.Column(db.String(3), nullable=False)
    quote_code = db.Column(db.String(3), nullable=False)
    rate = db.Column(db.Numeric(16, 8), nullable=False)
    observed_at = db.Column(db.DateTime, nullable=False, default=datetime.utcnow)


class NeighborhoodAmenity(db.Model):
    __tablename__ = "neighborhood_amenities"
    id = db.Column(db.Integer, primary_key=True)
    neighborhood_id = db.Column(db.Integer, db.ForeignKey("neighborhoods.id", ondelete="CASCADE"), nullable=False)
    amenity_id = db.Column(db.Integer, db.ForeignKey("amenities.id", ondelete="CASCADE"), nullable=False)
    count_within_radius = db.Column(db.Integer, nullable=False, default=0)


class LeadEvent(db.Model):
    __tablename__ = "lead_events"
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey("users.id", ondelete="SET NULL"))
    property_id = db.Column(db.Integer, db.ForeignKey("properties.id", ondelete="CASCADE"))
    event_type = db.Column(db.String(50), nullable=False)
    occurred_at = db.Column(db.DateTime, nullable=False, default=datetime.utcnow)


class TaxRecord(db.Model):
    __tablename__ = "tax_records"
    id = db.Column(db.Integer, primary_key=True)
    property_id = db.Column(db.Integer, db.ForeignKey("properties.id", ondelete="CASCADE"), nullable=False)
    tax_year = db.Column(db.Integer, nullable=False)
    amount_pkr = db.Column(db.Numeric(16, 2), nullable=False)
    status = db.Column(db.String(30), nullable=False, default="unknown")


class UtilityRecord(db.Model):
    __tablename__ = "utility_records"
    id = db.Column(db.Integer, primary_key=True)
    property_id = db.Column(db.Integer, db.ForeignKey("properties.id", ondelete="CASCADE"), nullable=False)
    utility_type = db.Column(db.String(40), nullable=False)
    availability = db.Column(db.Boolean, nullable=False)
    verified_at = db.Column(db.DateTime)


class OwnershipRecord(db.Model):
    __tablename__ = "ownership_records"
    id = db.Column(db.Integer, primary_key=True)
    property_id = db.Column(db.Integer, db.ForeignKey("properties.id", ondelete="CASCADE"), nullable=False)
    owner_user_id = db.Column(db.Integer, db.ForeignKey("users.id", ondelete="SET NULL"))
    share_pct = db.Column(db.Numeric(5, 2), nullable=False, default=100)


class Contract(db.Model):
    __tablename__ = "contracts"
    id = db.Column(db.Integer, primary_key=True)
    transaction_id = db.Column(db.Integer, db.ForeignKey("transactions.id", ondelete="CASCADE"), nullable=False)
    document_id = db.Column(db.Integer, db.ForeignKey("documents.id", ondelete="SET NULL"))
    status = db.Column(db.String(30), nullable=False, default="draft")


class TransactionParty(db.Model):
    __tablename__ = "transaction_parties"
    id = db.Column(db.Integer, primary_key=True)
    transaction_id = db.Column(db.Integer, db.ForeignKey("transactions.id", ondelete="CASCADE"), nullable=False)
    user_id = db.Column(db.Integer, db.ForeignKey("users.id", ondelete="SET NULL"))
    party_role = db.Column(db.String(40), nullable=False)


class ServiceProvider(db.Model):
    __tablename__ = "service_providers"
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(140), nullable=False)
    city_id = db.Column(db.Integer, db.ForeignKey("cities.id", ondelete="SET NULL"))
    phone = db.Column(db.String(40))


class ServiceCategory(db.Model):
    __tablename__ = "service_categories"
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(80), unique=True, nullable=False)


class ServiceRequest(db.Model):
    __tablename__ = "service_requests"
    id = db.Column(db.Integer, primary_key=True)
    property_id = db.Column(db.Integer, db.ForeignKey("properties.id", ondelete="CASCADE"), nullable=False)
    provider_id = db.Column(db.Integer, db.ForeignKey("service_providers.id", ondelete="SET NULL"))
    category_id = db.Column(db.Integer, db.ForeignKey("service_categories.id", ondelete="RESTRICT"), nullable=False)
    requested_by_id = db.Column(db.Integer, db.ForeignKey("users.id", ondelete="SET NULL"))
    status = db.Column(db.String(30), nullable=False, default="open")


class VerificationRecord(db.Model):
    __tablename__ = "verification_records"
    id = db.Column(db.Integer, primary_key=True)
    property_id = db.Column(db.Integer, db.ForeignKey("properties.id", ondelete="CASCADE"), nullable=False)
    verifier_id = db.Column(db.Integer, db.ForeignKey("users.id", ondelete="SET NULL"))
    verification_type = db.Column(db.String(80), nullable=False)
    outcome = db.Column(db.String(30), nullable=False)
    verified_at = db.Column(db.DateTime, nullable=False, default=datetime.utcnow)


class UserConsent(db.Model):
    __tablename__ = "user_consents"
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey("users.id", ondelete="CASCADE"), nullable=False)
    consent_type = db.Column(db.String(80), nullable=False)
    granted = db.Column(db.Boolean, nullable=False)
    recorded_at = db.Column(db.DateTime, nullable=False, default=datetime.utcnow)


class ApiAccessLog(db.Model):
    __tablename__ = "api_access_logs"
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey("users.id", ondelete="SET NULL"))
    route = db.Column(db.String(200), nullable=False)
    method = db.Column(db.String(10), nullable=False)
    status_code = db.Column(db.Integer, nullable=False)
    occurred_at = db.Column(db.DateTime, nullable=False, default=datetime.utcnow)
