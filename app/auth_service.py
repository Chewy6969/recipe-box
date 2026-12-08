from datetime import datetime, timedelta, timezone
from functools import wraps
import os

import jwt
from flask import g, jsonify, request
from dotenv import load_dotenv

load_dotenv()

JWT_SECRET = os.environ.get("JWT_SECRET")
if not JWT_SECRET:
    raise RuntimeError(
        "JWT_SECRET is not set. Copy .env.example to .env and put a long random secret in it..."
    )

JWT_ALGORITHM = "HS256"
TOKEN_TTL_MINUTES = 60


def issue_token(user):
    now = datetime.now(timezone.utc)
    claims = {
        "sub": str(user["id"]),
        "username": user["username"],
        "role": user["role"],
        "iat": now,
        "exp": now + timedelta(minutes=TOKEN_TTL_MINUTES),
    }
    return jwt.encode(claims, JWT_SECRET, algorithm=JWT_ALGORITHM)


def load_current_user():
    g.current_user = None
    header = request.headers.get("Authorization", "")
    if not header:
        return None
    if not header.startswith("Bearer "):
        return jsonify({"error": "authorization header must be 'Bearer <token>'"}), 401
    token = header[len("Bearer "):]
    try:
        claims = jwt.decode(token, JWT_SECRET, algorithms=[JWT_ALGORITHM])
    except jwt.ExpiredSignatureError:
        return jsonify({"error": "token expired, please log in again"}), 401
    except jwt.InvalidTokenError:
        return jsonify({"error": "invalid token"}), 401
    g.current_user = {
        "id": int(claims["sub"]),
        "username": claims["username"],
        "role": claims["role"],
    }
    return None


def login_required(view):
    @wraps(view)
    def wrapper(*args, **kwargs):
        if g.current_user is None:
            return jsonify({"error": "authentication required"}), 401
        return view(*args, **kwargs)

    return wrapper


def admin_required(view):
    @wraps(view)
    @login_required
    def wrapper(*args, **kwargs):
        if g.current_user["role"] != "admin":
            return jsonify({"error": "admin role required"}), 403
        return view(*args, **kwargs)

    return wrapper


def is_owner_or_admin(recipe):
    user = g.current_user
    return user is not None and (
        user["role"] == "admin" or user["id"] == recipe["user_id"]
    )
