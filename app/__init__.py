import os

from .auth_service import load_current_user
from flask import Flask, g, jsonify, request, current_app
from datetime import datetime, timedelta, timezone
from functools import wraps
import jwt
from dotenv import load_dotenv
from .extensions import db, migrate, cache, limiter

from .config import (
    DevelopmentConfig,
    TestingConfig,
    ProductionConfig,
    FreshSchemaConfig,
)

from .auth_routes import auth_bp
from .recipe_routes import recipes_bp

load_dotenv()

JWT_SECRET = os.environ.get("JWT_SECRET")
if not JWT_SECRET:
    raise RuntimeError(
        "JWT_SECRET is not set. Copy .env.example to .env and put a long random secret in it..."
    )

JWT_ALGORITHM = "HS256"
TOKEN_TTL_MINUTES = 60

def recipe_to_dict(row):
    return {
        "id": row["id"],
        "title": row["title"],
        "ingredients": row["ingredients"],
        "instructions": row["instructions"],
        "is_public": bool(row["is_public"]),
        "user_id": row["user_id"],
    }

def issue_token(user):
    now = datetime.now(timezone.utc)
    claims = {
        "sub": str(user["id"]),
        "username": user["username"],
        "role": user["role"],
        "iat": now,
        "exp": now + timedelta(minutes=TOKEN_TTL_MINUTES),
    }
    return jwt.encode(claims, JWT_SECRET,
 algorithm=JWT_ALGORITHM)


def load_current_user():
    """Runs before EVERY request. Reads the Authorization header
 once, verifies
    the token, and stores the identity on g so routes never
 repeat this code.
    A missing header is fine (anonymous request); a present-but-
bad token is not.
    """
    g.current_user = None
    header = request.headers.get("Authorization", "")
    if not header:
        return None
    if not header.startswith("Bearer "):
        return jsonify({"error": "authorization header must be 'Bearer <token>'"}), 401
    token = header[len("Bearer "):]
    try:
        claims = jwt.decode(token, JWT_SECRET, algorithms=
[JWT_ALGORITHM])
    except jwt.ExpiredSignatureError:
        return jsonify({"error": "token expired, please log in  again"}), 401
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
        user["role"] == "admin" or user["id"] ==
 recipe["user_id"]
    )

def create_app(config_name=None):
    app = Flask(__name__)

    if config_name is None:
        config_name = os.getenv("FLASK_CONFIG", "development")

    if config_name == "development":
        config_class = DevelopmentConfig
    elif config_name == "testing":
        config_class = TestingConfig
    elif config_name == "production":
        config_class = ProductionConfig
    elif config_name == "fresh_schema":
        config_class = FreshSchemaConfig
    else:
        raise ValueError(f"Unknown config name: {config_name}")

    app.config.from_object(config_class)
    db.init_app(app)
    migrate.init_app(app, db)
    cache.init_app(app)
    limiter.init_app(app)

    app.before_request(load_current_user)

    app.register_blueprint(auth_bp)
    app.register_blueprint(recipes_bp)

    @app.get("/")
    def index():
        return jsonify({
            "message": "Recipe Box API",
            "recipes": "/recipes",
            "register": "POST /auth/register",
            "login": "POST /auth/login",
        })

    return app
