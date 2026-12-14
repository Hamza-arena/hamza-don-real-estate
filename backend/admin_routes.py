from functools import wraps
from urllib.parse import urlsplit

from flask import Blueprint, abort, current_app, flash, redirect, render_template, request, session, url_for
from sqlalchemy import func
from sqlalchemy.exc import IntegrityError, SQLAlchemyError

from backend.admin_forms import make_admin_form
from backend.extensions import db

admin = Blueprint("admin", __name__, url_prefix="/admin")


def _models():
    from backend import db_models

    del db_models  # Import registers all mapped coursework tables.
    return {
        mapper.class_.__tablename__: mapper.class_
        for mapper in db.Model.registry.mappers
        if getattr(mapper.class_, "__module__", "").startswith("backend.db_models")
    }


def admin_required(view):
    @wraps(view)
    def wrapped(*args, **kwargs):
        if not session.get("is_admin"):
            flash("Sign in to manage database records.", "info")
            return redirect(url_for("admin.login", next=request.path))
        return view(*args, **kwargs)

    return wrapped


@admin.route("/login", methods=["GET", "POST"])
def login():
    from flask_wtf import FlaskForm
    from wtforms import EmailField, PasswordField, SubmitField
    from wtforms.validators import DataRequired, Email
    from werkzeug.security import check_password_hash
    from backend.db_models import Role, User, UserRole

    class LoginForm(FlaskForm):
        email = EmailField("Super admin email", validators=[DataRequired(), Email()])
        password = PasswordField("Admin password", validators=[DataRequired()])
        submit = SubmitField("Sign in")

    form = LoginForm()
    if form.validate_on_submit():
        email = form.email.data.strip().casefold()
        user = User.query.filter(func.lower(User.email) == email, User.is_active.is_(True)).first()
        has_role = bool(user and db.session.query(UserRole.id).join(Role, Role.id == UserRole.role_id).filter(
            UserRole.user_id == user.id, Role.name == "super_admin"
        ).first())
        password_valid = False
        if has_role and user.password_hash:
            try:
                password_valid = check_password_hash(user.password_hash, form.password.data)
            except (ValueError, TypeError):
                password_valid = False
        if password_valid:
            session.clear()
            session.permanent = True
            session["is_admin"] = True
            session["admin_user_id"] = user.id
            session["admin_name"] = user.full_name
            destination = request.args.get("next", "")
            parsed_destination = urlsplit(destination)
            if (
                not destination.startswith("/")
                or parsed_destination.scheme
                or parsed_destination.netloc
                or "\\" in destination
            ):
                destination = url_for("web.home")
            return redirect(destination)
        flash("Super admin email or password is incorrect, or the account is inactive.", "error")
    return render_template("admin_login.html", form=form)


@admin.post("/logout")
@admin_required
def logout():
    session.clear()
    flash("Signed out of record management.", "success")
    return redirect(url_for("web.home"))


@admin.get("")
@admin_required
def index():
    featured_keys = {
        "users", "agent_profiles", "properties", "listings", "cities",
        "valuation_records", "risk_assessment_records", "profit_projections",
        "recommendation_records", "inquiries", "viewings", "offers", "transactions",
        "verification_records", "model_versions", "model_runs", "audit_logs",
    }
    core_keys = {"users", "agent_profiles", "properties", "listings", "cities"}
    entities = []
    for key, model in sorted(_models().items()):
        count = model.query.count()
        entities.append({
            "key": key,
            "label": key.replace("_", " ").title(),
            "count": count,
            "featured": key in featured_keys,
            "core": key in core_keys,
        })
    return render_template(
        "admin_index.html",
        entities=entities,
        total_records=sum(entity["count"] for entity in entities),
        populated_tables=sum(entity["count"] > 0 for entity in entities),
    )


@admin.get("/<model_key>")
@admin_required
def list_records(model_key):
    model = _models().get(model_key)
    if model is None:
        abort(404)
    columns = [column for column in model.__table__.columns if column.name != "password_hash"][:7]
    records = model.query.order_by(model.id.desc()).limit(100).all()
    rows = [[getattr(record, column.name) for column in columns] for record in records]
    return render_template(
        "admin_list.html",
        model_key=model_key,
        model_label=model_key.replace("_", " ").title(),
        columns=columns,
        rows=rows,
    )


@admin.route("/<model_key>/new", methods=["GET", "POST"])
@admin_required
def create_record(model_key):
    model = _models().get(model_key)
    if model is None:
        abort(404)
    models = _models()
    form_class = make_admin_form(model, models)
    form = form_class()
    if form.validate_on_submit():
        values = _form_values(form, model)
        record = model(**values)
        db.session.add(record)
        return _save_record(record, model_key)
    return render_template("admin_form.html", form=form, model_label=model_key.replace("_", " ").title(), action="Create")


@admin.route("/<model_key>/<int:record_id>/edit", methods=["GET", "POST"])
@admin_required
def edit_record(model_key, record_id):
    model = _models().get(model_key)
    if model is None:
        abort(404)
    record = db.get_or_404(model, record_id)
    form_class = make_admin_form(model, _models(), instance=record)
    form = form_class(obj=record)
    if form.validate_on_submit():
        for column in model.__table__.columns:
            if column.name in form._fields:
                value = getattr(form, column.name).data
                if value is not None or column.nullable:
                    setattr(record, column.name, value)
        return _save_record(record, model_key)
    return render_template("admin_form.html", form=form, model_label=model_key.replace("_", " ").title(), action="Update")


@admin.post("/<model_key>/<int:record_id>/delete")
@admin_required
def delete_record(model_key, record_id):
    model = _models().get(model_key)
    if model is None:
        abort(404)
    record = db.get_or_404(model, record_id)
    db.session.delete(record)
    try:
        db.session.commit()
        flash("Database record deleted.", "success")
    except IntegrityError:
        db.session.rollback()
        flash("This record is referenced by other records and cannot be deleted yet.", "error")
    return redirect(url_for("admin.list_records", model_key=model_key))


def _save_record(record, model_key):
    try:
        db.session.commit()
        flash("Database record saved.", "success")
        return redirect(url_for("admin.list_records", model_key=model_key))
    except IntegrityError:
        db.session.rollback()
        flash("Record conflicts with a database constraint. Check required fields and unique values.", "error")
    except SQLAlchemyError:
        db.session.rollback()
        current_app.logger.exception("Database write failed for %s", model_key)
        flash("Database write failed. Please try again.", "error")
    return redirect(url_for("admin.create_record", model_key=model_key))


def _form_values(form, model):
    values = {}
    for column in model.__table__.columns:
        if column.name not in form._fields:
            continue
        value = getattr(form, column.name).data
        # Leave server/Python-defaulted values out of INSERTs instead of storing NULL.
        if value is None and not column.nullable and (column.default is not None or column.server_default is not None):
            continue
        values[column.name] = value
    return values
