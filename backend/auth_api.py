"""Login endpoint shared by the general sign-in form and account roles."""

from functools import wraps

from flask import Blueprint, jsonify, request, session
from flask_wtf.csrf import generate_csrf
from sqlalchemy import func
from werkzeug.security import check_password_hash

from backend.db_models import AgentProfile, ClientProfile, Role, User, UserRole
from backend.extensions import db

auth_api = Blueprint("auth_api", __name__, url_prefix="/api/auth")


def _error(message: str, status: int = 400):
    return jsonify({"error": message}), status


@auth_api.get("/csrf")
def csrf_token():
    return jsonify({"csrf_token": generate_csrf()})


@auth_api.get("/session")
def get_session():
    if session.get("is_admin"):
        user = db.session.get(User, session.get("admin_user_id"))
        return jsonify({"authenticated": bool(user and user.is_active), "account_type": "super_admin", "name": user.full_name if user else ""})
    if session.get("agent_profile_id"):
        profile = db.session.get(AgentProfile, session["agent_profile_id"])
        user = db.session.get(User, profile.user_id) if profile else None
        return jsonify({"authenticated": bool(user and user.is_active), "account_type": "agent", "name": user.full_name if user else ""})
    if session.get("user_id"):
        user = db.session.get(User, session["user_id"])
        return jsonify({"authenticated": bool(user and user.is_active), "account_type": "user", "name": user.full_name if user else ""})
    return jsonify({"authenticated": False})


@auth_api.post("/logout")
def logout():
    session.clear()
    return jsonify({"authenticated": False})


@auth_api.post("/login")
def login():
    data = request.get_json(silent=True)
    if not isinstance(data, dict):
        return _error("Send an email and password as JSON.")
    email = data.get("email")
    password = data.get("password")
    if not isinstance(email, str) or not isinstance(password, str):
        return _error("Email and password are required.")
    email = email.strip().casefold()
    if len(email) > 254 or len(password) > 256 or not email or not password:
        return _error("Email or password is invalid.", 401)

    user = User.query.filter(func.lower(User.email) == email).first()
    if not user or not user.is_active or not user.password_hash:
        return _error("Email or password is incorrect.", 401)
    try:
        valid = check_password_hash(user.password_hash, password)
    except (TypeError, ValueError):
        valid = False
    if not valid:
        return _error("Email or password is incorrect.", 401)

    role_names = {
        row[0]
        for row in db.session.query(Role.name)
        .join(UserRole, UserRole.role_id == Role.id)
        .filter(UserRole.user_id == user.id)
        .all()
    }
    session.clear()
    session.permanent = bool(data.get("remember"))
    if "super_admin" in role_names:
        session["is_admin"] = True
        session["admin_user_id"] = user.id
        session["admin_name"] = user.full_name
        destination = "/portal/admin-portal.html"
        account_type = "super_admin"
    elif "agent" in role_names and AgentProfile.query.filter_by(user_id=user.id).first():
        profile = AgentProfile.query.filter_by(user_id=user.id).first()
        session["agent_profile_id"] = profile.id
        destination = "/portal/agent-dashboard.html"
        account_type = "agent"
    elif ClientProfile.query.filter_by(user_id=user.id).first():
        session["user_id"] = user.id
        destination = "/portal/user-dashboard.html"
        account_type = "user"
    else:
        session.clear()
        return _error("This account has no portal access role. Contact the project administrator.", 403)

    return jsonify({"authenticated": True, "name": user.full_name, "account_type": account_type, "redirect_url": destination})

