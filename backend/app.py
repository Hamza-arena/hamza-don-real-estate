import os
import sys
from pathlib import Path

import click
from flask import Flask, jsonify, redirect, render_template, request, send_from_directory, session
from sqlalchemy import event, func
from sqlalchemy.engine import Engine
from sqlalchemy import text
from werkzeug.middleware.proxy_fix import ProxyFix

from backend.extensions import csrf, db


def _env_bool(name: str, default: bool) -> bool:
    value = os.getenv(name)
    if value is None:
        return default
    return value.strip().lower() in {"1", "true", "yes", "on"}


@event.listens_for(Engine, "connect")
def _enable_sqlite_foreign_keys(connection, _record):
    if connection.__class__.__module__.startswith("sqlite3"):
        cursor = connection.cursor()
        cursor.execute("PRAGMA foreign_keys=ON")
        cursor.close()


def create_app(test_config=None):
    source_dir = str(Path(__file__).resolve().parents[1] / "src")
    if source_dir not in sys.path:
        sys.path.insert(0, source_dir)
    app = Flask(__name__, instance_relative_config=True, template_folder="templates", static_folder="static")
    Path(app.instance_path).mkdir(parents=True, exist_ok=True)
    default_database_path = Path(app.instance_path) / "hamza_don_real_estate.sqlite3"
    environment = os.getenv("HDRE_ENV", "development").strip().lower()
    default_secret = "local-development-key-change-before-deploy"
    app.config.from_mapping(
        HDRE_ENV=environment,
        HDRE_DEMO_MODE=_env_bool("HDRE_DEMO_MODE", True),
        HDRE_AUTO_CREATE_SCHEMA=_env_bool("HDRE_AUTO_CREATE_SCHEMA", environment != "production"),
        HDRE_TRUST_PROXY=_env_bool("HDRE_TRUST_PROXY", False),
        SECRET_KEY=os.getenv("HDRE_SECRET_KEY", default_secret),
        SQLALCHEMY_DATABASE_URI=os.getenv(
            "HDRE_DATABASE_URL", f"sqlite:///{default_database_path.as_posix()}"
        ),
        SQLALCHEMY_TRACK_MODIFICATIONS=False,
        SESSION_COOKIE_HTTPONLY=True,
        SESSION_COOKIE_SAMESITE="Lax",
        SESSION_COOKIE_SECURE=os.getenv("HDRE_COOKIE_SECURE", "false").lower() == "true",
        PERMANENT_SESSION_LIFETIME=1800,
        WTF_CSRF_TIME_LIMIT=3600,
    )
    if test_config:
        app.config.update(test_config)

    if app.config["HDRE_ENV"] == "production":
        if app.config["SECRET_KEY"] == default_secret or len(str(app.config["SECRET_KEY"])) < 32:
            raise RuntimeError("HDRE_SECRET_KEY must be a random value of at least 32 characters in production.")
        app.config["SESSION_COOKIE_SECURE"] = True

    if app.config.get("HDRE_TRUST_PROXY", False):
        app.wsgi_app = ProxyFix(app.wsgi_app, x_for=1, x_proto=1, x_host=1)

    db.init_app(app)
    csrf.init_app(app)

    # Import model declarations before creating the schema.
    from backend import db_models  # noqa: F401
    from backend.routes import web
    from backend.admin_routes import admin
    from backend.agent_api import agent_api
    from backend.auth_api import auth_api
    from backend.user_api import user_api
    from backend.public_api import public_api

    app.register_blueprint(web)
    app.register_blueprint(admin)
    app.register_blueprint(agent_api)
    app.register_blueprint(auth_api)
    app.register_blueprint(user_api)
    app.register_blueprint(public_api)

    frontend_dir = Path(__file__).resolve().parents[1] / "frontend"
    app.config["HDRE_FRONTEND_DIR"] = str(frontend_dir)
    app.config["HDRE_SEARCH_CATALOG"] = str(Path(__file__).resolve().parents[1] / "data" / "incoming" / "property" / "search_catalog.csv")

    @app.get("/portal/")
    def frontend_portal_home():
        return send_from_directory(frontend_dir, "index.html")

    @app.get("/portal/<path:filename>")
    def frontend_portal_asset(filename):
        if filename == "admin-portal.html" and not session.get("is_admin"):
            return redirect(f"/admin/login?next={request.path}")
        return send_from_directory(frontend_dir, filename)

    @app.get("/healthz")
    def healthz():
        """Liveness probe: confirms the Flask process is serving requests."""
        return jsonify({"status": "ok", "service": "hamza-don-real-estate"})

    @app.get("/readyz")
    def readyz():
        """Readiness probe: verifies database connectivity without exposing records."""
        try:
            db.session.execute(text("SELECT 1"))
            db_status = "ok"
        except Exception:
            db.session.rollback()
            db_status = "error"
        ready = db_status == "ok"
        return jsonify({
            "status": "ready" if ready else "not_ready",
            "environment": app.config["HDRE_ENV"],
            "mode": "demo" if app.config["HDRE_DEMO_MODE"] else "verified_real_gate",
            "database": db_status,
            "production_recommendations_approved": False,
        }), (200 if ready else 503)

    @app.after_request
    def allow_configured_agent_portal_origins(response):
        origin = request.headers.get("Origin")
        allowed = {item.strip() for item in os.getenv("HDRE_CORS_ORIGINS", "").split(",") if item.strip()}
        if origin and origin in allowed and request.path.startswith("/api/agent/"):
            response.headers["Access-Control-Allow-Origin"] = origin
            response.headers["Access-Control-Allow-Credentials"] = "true"
            response.headers["Access-Control-Allow-Headers"] = "Content-Type, X-CSRFToken"
            response.headers["Access-Control-Allow-Methods"] = "GET, POST, PATCH, OPTIONS"
            response.headers.add("Vary", "Origin")
        return response

    @app.errorhandler(404)
    def not_found(_error):
        return render_template("404.html"), 404

    @app.errorhandler(500)
    def internal_error(_error):
        db.session.rollback()
        app.logger.error("Unhandled web request error: %s", _error)
        return "The request could not be completed. Please try again.", 500

    @app.cli.command("init-db")
    def init_db_command():
        """Create the project's SQLAlchemy tables in the configured database."""
        with app.app_context():
            db.create_all()
        click.echo("Database tables are ready.")

    @app.cli.command("seed-reference-data")
    def seed_reference_data_command():
        """Insert cities, neighborhoods, property types, and statuses idempotently."""
        from backend.db_models import City, Neighborhood, PropertyStatus, PropertyType

        cities = {
            "Lahore": ["DHA", "Gulberg", "Bahria Town", "Johar Town"],
            "Karachi": ["DHA", "Clifton", "Gulshan-e-Iqbal", "Scheme 33"],
            "Islamabad": ["F-10", "G-11", "DHA Phase 2", "Bahria Enclave"],
            "Rawalpindi": ["Bahria Town", "Satellite Town", "Chaklala"],
            "Faisalabad": ["D-Ground", "Canal Road", "Wapda City"],
            "Multan": ["Bosan Road", "Gulgasht", "DHA Multan"],
        }
        for city_name, neighborhood_names in cities.items():
            city = City.query.filter_by(name=city_name).first()
            if city is None:
                city = City(name=city_name, country="Pakistan")
                db.session.add(city)
                db.session.flush()
            for neighborhood_name in neighborhood_names:
                if not Neighborhood.query.filter_by(city_id=city.id, name=neighborhood_name).first():
                    db.session.add(Neighborhood(city_id=city.id, name=neighborhood_name))
        for name in ("house", "apartment", "plot", "commercial"):
            if not PropertyType.query.filter_by(name=name).first():
                db.session.add(PropertyType(name=name))
        for name in ("available", "under_offer", "sold", "archived"):
            if not PropertyStatus.query.filter_by(name=name).first():
                db.session.add(PropertyStatus(name=name))
        db.session.commit()
        click.echo("Reference data is ready.")

    @app.cli.command("create-agent")
    @click.option("--email", prompt=True)
    @click.option("--name", "full_name", prompt="Agent full name")
    @click.option("--agency", default="", prompt="Agency (optional)", show_default=False)
    @click.option("--license", "license_number", default="", prompt="License number (optional)", show_default=False)
    @click.option("--password", prompt=True, hide_input=True, confirmation_prompt=True)
    def create_agent_command(email, full_name, agency, license_number, password):
        """Create or update a password-protected agent account."""
        from werkzeug.security import generate_password_hash
        from backend.db_models import AgentProfile, Role, User, UserRole

        email = email.strip().casefold()
        full_name = full_name.strip()
        if not email or "@" not in email or not full_name:
            raise click.ClickException("Enter a valid email and a name.")
        if len(password) < 10:
            raise click.ClickException("Agent passwords must be at least 10 characters.")
        with app.app_context():
            user = User.query.filter(func.lower(User.email) == email).first()
            if user is None:
                user = User(email=email, full_name=full_name, password_hash=generate_password_hash(password), is_active=True)
                db.session.add(user)
                db.session.flush()
            else:
                user.full_name = full_name
                user.password_hash = generate_password_hash(password)
                user.is_active = True
            profile = AgentProfile.query.filter_by(user_id=user.id).first()
            if profile is None:
                profile = AgentProfile(user_id=user.id)
                db.session.add(profile)
            profile.agency_name = agency.strip() or None
            profile.license_number = license_number.strip() or None
            role = Role.query.filter_by(name="agent").first()
            if role is None:
                role = Role(name="agent", description="Property listing and client workflow access")
                db.session.add(role)
                db.session.flush()
            if not UserRole.query.filter_by(user_id=user.id, role_id=role.id).first():
                db.session.add(UserRole(user_id=user.id, role_id=role.id))
            db.session.commit()
        click.echo(f"Agent account ready for {email}. Sign in at /portal/agent-login.html.")

    @app.cli.command("create-super-admin")
    @click.option("--email", prompt=True)
    @click.option("--name", "full_name", prompt="Super admin full name")
    @click.option("--password", prompt=True, hide_input=True, confirmation_prompt=True)
    def create_super_admin_command(email, full_name, password):
        """Create a protected super-admin account for database administration."""
        from werkzeug.security import generate_password_hash
        from backend.db_models import Role, User, UserRole

        email = email.strip().casefold()
        full_name = full_name.strip()
        if not email or "@" not in email or not full_name:
            raise click.ClickException("Enter a valid email and a name.")
        if len(password) < 12:
            raise click.ClickException("Super admin passwords must be at least 12 characters.")
        with app.app_context():
            role = Role.query.filter_by(name="super_admin").first()
            if role is None:
                role = Role(name="super_admin", description="Full platform and database administration access")
                db.session.add(role)
                db.session.flush()
            user = User.query.filter(func.lower(User.email) == email).first()
            if user is not None:
                existing_super_admin = db.session.query(UserRole.id).filter_by(user_id=user.id, role_id=role.id).first()
                if not existing_super_admin:
                    raise click.ClickException("That email already belongs to another account. Choose a dedicated super-admin email.")
                user.full_name = full_name
                user.password_hash = generate_password_hash(password)
                user.is_active = True
            else:
                user = User(email=email, full_name=full_name, password_hash=generate_password_hash(password), is_active=True)
                db.session.add(user)
                db.session.flush()
                db.session.add(UserRole(user_id=user.id, role_id=role.id))
            db.session.commit()
        click.echo(f"Super admin account ready for {email}. Sign in at /admin/login.")

    if app.config.get("HDRE_AUTO_CREATE_SCHEMA", True):
        with app.app_context():
            db.create_all()

    return app
