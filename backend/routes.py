from decimal import Decimal
from uuid import uuid4

from flask import Blueprint, current_app, flash, redirect, render_template, request, send_from_directory, session, url_for
from sqlalchemy.exc import IntegrityError, SQLAlchemyError

from backend.db_models import (
    City,
    Neighborhood,
    Property,
    PropertyStatus,
    PropertyType,
    SearchQuery,
)
from backend.extensions import db
from backend.forms import DeleteForm, PropertyForm, SearchForm
from backend.admin_routes import admin_required

web = Blueprint("web", __name__)


def _set_property_choices(form):
    form.city_id.choices = [(city.id, city.name) for city in City.query.order_by(City.name).all()]
    form.neighborhood_id.choices = [
        (area.id, f"{area.name} — {area.city.name}")
        for area in Neighborhood.query.join(City).order_by(City.name, Neighborhood.name).all()
    ]
    form.property_type_id.choices = [
        (kind.id, kind.name.title()) for kind in PropertyType.query.order_by(PropertyType.name).all()
    ]


@web.get("/")
def home():
    if not session.get("is_admin"):
        return redirect(url_for("admin.login", next="/"))
    frontend_dir = current_app.config.get("HDRE_FRONTEND_DIR")
    return send_from_directory(frontend_dir, "admin-portal.html")


@web.get("/properties")
def property_list():
    query = Property.query.order_by(Property.created_at.desc())
    search_text = request.args.get("q", "").strip()
    if search_text:
        query = query.filter(Property.title.ilike(f"%{search_text}%"))
    properties = query.limit(100).all()
    return render_template("properties.html", properties=properties, search_text=search_text)


@web.route("/properties/new", methods=["GET", "POST"])
@admin_required
def property_create():
    form = PropertyForm()
    _set_property_choices(form)
    if form.validate_on_submit():
        status = PropertyStatus.query.filter_by(name="available").first()
        if status is None:
            flash("Run the reference-data seed command before adding listings.", "error")
            return render_template("property_form.html", form=form, page_title="Add property"), 503
        item = Property(
            public_id=f"HDRE-{uuid4().hex[:12].upper()}",
            title=form.title.data.strip(),
            description=(form.description.data or "").strip(),
            city_id=form.city_id.data,
            neighborhood_id=form.neighborhood_id.data,
            property_type_id=form.property_type_id.data,
            status_id=status.id,
            asking_price_pkr=form.asking_price_pkr.data,
            area_sqft=form.area_sqft.data,
            bedrooms=form.bedrooms.data,
            bathrooms=form.bathrooms.data,
            condition=form.condition.data,
        )
        db.session.add(item)
        try:
            db.session.commit()
        except IntegrityError:
            db.session.rollback()
            flash("Listing could not be saved. Check its city, area, and property type.", "error")
            return render_template("property_form.html", form=form, page_title="Add property"), 400
        flash("Property listing created.", "success")
        return redirect(url_for("web.property_detail", property_id=item.id))
    return render_template("property_form.html", form=form, page_title="Add property")


@web.get("/properties/<int:property_id>")
def property_detail(property_id):
    item = db.get_or_404(Property, property_id)
    return render_template("property_detail.html", property_item=item, delete_form=DeleteForm())


@web.route("/properties/<int:property_id>/edit", methods=["GET", "POST"])
@admin_required
def property_edit(property_id):
    item = db.get_or_404(Property, property_id)
    form = PropertyForm(obj=item)
    _set_property_choices(form)
    if form.validate_on_submit():
        item.title = form.title.data.strip()
        item.description = (form.description.data or "").strip()
        item.city_id = form.city_id.data
        item.neighborhood_id = form.neighborhood_id.data
        item.property_type_id = form.property_type_id.data
        item.asking_price_pkr = form.asking_price_pkr.data
        item.area_sqft = form.area_sqft.data
        item.bedrooms = form.bedrooms.data
        item.bathrooms = form.bathrooms.data
        item.condition = form.condition.data
        try:
            db.session.commit()
        except IntegrityError:
            db.session.rollback()
            flash("Listing could not be updated. Recheck its related city and area.", "error")
            return render_template("property_form.html", form=form, page_title="Edit property"), 400
        flash("Property listing updated.", "success")
        return redirect(url_for("web.property_detail", property_id=item.id))
    return render_template("property_form.html", form=form, page_title="Edit property", property_item=item)


@web.post("/properties/<int:property_id>/delete")
@admin_required
def property_delete(property_id):
    item = db.get_or_404(Property, property_id)
    db.session.delete(item)
    try:
        db.session.commit()
    except IntegrityError:
        db.session.rollback()
        flash("This listing has linked transaction records and cannot be deleted.", "error")
        return redirect(url_for("web.property_detail", property_id=property_id))
    flash("Property listing deleted.", "success")
    return redirect(url_for("web.property_list"))


@web.route("/recommendations", methods=["GET", "POST"])
def recommendations():
    form = SearchForm()
    search_id = request.args.get("search_id", type=int)
    result = None
    service_error = None

    if form.validate_on_submit():
        saved = SearchQuery(
            query_text=(form.query_text.data or "").strip(),
            city=(form.city.data or "").strip() or None,
            property_type=form.property_type.data or None,
            min_price_pkr=form.min_price_pkr.data,
            max_price_pkr=form.max_price_pkr.data,
            min_bedrooms=form.min_bedrooms.data,
            goal=form.goal.data,
            result_limit=5,
        )
        db.session.add(saved)
        try:
            db.session.commit()
        except SQLAlchemyError:
            db.session.rollback()
            flash("Search could not be saved. Please try again.", "error")
            return render_template("recommendations.html", form=form), 503
        session["last_search_id"] = saved.id
        flash("Search saved. Loading model-ranked matches.", "info")
        return redirect(url_for("web.recommendations", search_id=saved.id))

    if search_id is not None:
        saved = db.session.get(SearchQuery, search_id)
        if saved is None:
            flash("That search was not found.", "error")
            return redirect(url_for("web.recommendations"))
        session["last_search_id"] = saved.id
        try:
            from hamza_don_real_estate.pipelines.recommendation.contracts import RecommendationRequest
            from hamza_don_real_estate.pipelines.recommendation.orchestrator import (
                RecommendationPipeline,
                RecommendationUnavailable,
            )

            recommendation_request = RecommendationRequest(
                query=saved.query_text,
                city=saved.city,
                property_type=saved.property_type,
                min_price_pkr=int(saved.min_price_pkr) if saved.min_price_pkr is not None else None,
                max_price_pkr=int(saved.max_price_pkr) if saved.max_price_pkr is not None else None,
                min_bedrooms=saved.min_bedrooms,
                goal=saved.goal,
                limit=saved.result_limit,
            )
            result = RecommendationPipeline().run(recommendation_request).model_dump()
        except RecommendationUnavailable as exc:
            current_app.logger.warning("Recommendation service unavailable: %s", exc)
            service_error = str(exc)
        except (TypeError, ValueError):
            service_error = "Saved search filters are invalid. Submit a new search."

        form.query_text.data = saved.query_text
        form.city.data = saved.city or ""
        form.property_type.data = saved.property_type or ""
        form.min_price_pkr.data = Decimal(saved.min_price_pkr) if saved.min_price_pkr is not None else None
        form.max_price_pkr.data = Decimal(saved.max_price_pkr) if saved.max_price_pkr is not None else None
        form.min_bedrooms.data = saved.min_bedrooms
        form.goal.data = saved.goal

    return render_template(
        "recommendations.html",
        form=form,
        result=result,
        service_error=service_error,
        search_id=search_id,
    )


@web.get("/health")
def health():
    return {"status": "ok"}
