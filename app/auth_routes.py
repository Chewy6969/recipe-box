from flask import Blueprint, request, jsonify, g
from werkzeug.security import generate_password_hash, check_password_hash
from sqlalchemy.exc import IntegrityError

from .extensions import db, cache, limiter
from .models import User
from .helpers import user_to_dict
from .auth_service import issue_token, login_required, admin_required

auth_bp = Blueprint("auth", __name__, url_prefix="/auth")

@auth_bp.post("/register")
@limiter.limit("5 per minute")
def register():
    data = request.get_json(silent=True) or {}
    username = (data.get("username") or "").strip()
    password = data.get("password") or ""

    if not username or not password:
        return jsonify({"error": "username and password are required"}), 400

    if len(password) < 8:
        return jsonify({"error": "password must be at least 8 characters"}), 400

    try:
        password_hash = generate_password_hash(password)

        user = User(
            username=username,
            password_hash=password_hash,
            role="user",
        )

        db.session.add(user)
        db.session.commit()
        cache.clear()

    except IntegrityError:
        db.session.rollback()
        return jsonify({"error": "that username is taken"}), 409

    return jsonify(user_to_dict(user)), 201

@auth_bp.post("/login")
@limiter.limit("5 per minute")
def login():
    data = request.get_json(silent=True) or {}
    username = (data.get("username") or "").strip()
    password = data.get("password") or ""

    if not username or not password:
        return jsonify({"error": "username and password are required"}), 400

    user_obj = User.query.filter_by(username=username).first()

    if user_obj is None or not check_password_hash(user_obj.password_hash, password):
        return jsonify({"error": "invalid username or password"}), 401

    user = {
        "id": user_obj.id,
        "username": user_obj.username,
        "role": user_obj.role,
    }

    token = issue_token(user)
    return jsonify({"token": token, "user": user}), 200

@auth_bp.get("/me")
@login_required
def me():
    return jsonify(g.current_user)

@auth_bp.get("/users")
@admin_required
def list_users():
    users = User.query.order_by(User.id).all()
    return jsonify([user_to_dict(user) for user in users])
