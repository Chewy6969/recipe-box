"""Recipe Box API — secured (the state of the project at the end of BE104).

One Flask + SQLite file that does everything: users with hashed passwords,
registration and login, JSON Web Tokens, ownership and admin checks, and a
before_request hook plus decorators so every protected route is guarded in
one place.

It works. It is also one file, with its settings hard-coded, every query
written by hand, and every request handled one at a time. BE105 starts here.
"""

import os
import sqlite3
from datetime import datetime, timedelta, timezone
from functools import wraps

import jwt
from dotenv import load_dotenv
from flask import Flask, g, jsonify, request
from werkzeug.security import check_password_hash, generate_password_hash

load_dotenv()

DATABASE = "recipes.db"
JWT_SECRET = os.environ.get("JWT_SECRET")
JWT_ALGORITHM = "HS256"
TOKEN_TTL_MINUTES = 60

if not JWT_SECRET:
    raise RuntimeError(
        "JWT_SECRET is not set. Copy .env.example to .env and put a long random "
        "secret in it (the .env file is gitignored and must never be committed)."
    )

app = Flask(__name__)


# --- database -----------------------------------------------------------------


def get_db():
    if "db" not in g:
        g.db = sqlite3.connect(DATABASE)
        g.db.row_factory = sqlite3.Row
        g.db.execute("PRAGMA foreign_keys = ON")
    return g.db


@app.teardown_appcontext
def close_db(exception):
    db = g.pop("db", None)
    if db is not None:
        db.close()


def recipe_to_dict(row):
    return {
        "id": row["id"],
        "title": row["title"],
        "ingredients": row["ingredients"],
        "instructions": row["instructions"],
        "is_public": bool(row["is_public"]),
        "user_id": row["user_id"],
    }


def user_to_dict(row):
    # Never include password_hash in a response.
    return {"id": row["id"], "username": row["username"], "role": row["role"]}


# --- authentication: tokens and the request hook --------------------------------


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


@app.before_request
def load_current_user():
    """Runs before EVERY request. Reads the Authorization header once, verifies
    the token, and stores the identity on g so routes never repeat this code.
    A missing header is fine (anonymous request); a present-but-bad token is not.
    """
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
        user["id"] == recipe["user_id"] or user["role"] == "admin"
    )


# --- routes: accounts -----------------------------------------------------------


@app.get("/")
def hello():
    return jsonify(
        {
            "message": "Recipe Box API (secured)",
            "recipes": "/recipes",
            "register": "POST /register",
            "login": "POST /login",
        }
    )


@app.post("/register")
def register():
    data = request.get_json(silent=True) or {}
    username = (data.get("username") or "").strip()
    password = data.get("password") or ""
    if not username or not password:
        return jsonify({"error": "username and password are required"}), 400
    if len(password) < 8:
        return jsonify({"error": "password must be at least 8 characters"}), 400
    db = get_db()
    try:
        cur = db.execute(
            "INSERT INTO users (username, password_hash, role) VALUES (?, ?, 'user')",
            (username, generate_password_hash(password)),
        )
        db.commit()
    except sqlite3.IntegrityError:
        return jsonify({"error": "that username is taken"}), 409
    row = db.execute("SELECT * FROM users WHERE id = ?", (cur.lastrowid,)).fetchone()
    return jsonify(user_to_dict(row)), 201


@app.post("/login")
def login():
    data = request.get_json(silent=True) or {}
    username = (data.get("username") or "").strip()
    password = data.get("password") or ""
    if not username or not password:
        return jsonify({"error": "username and password are required"}), 400
    row = get_db().execute(
        "SELECT * FROM users WHERE username = ?", (username,)
    ).fetchone()
    # Same message whether the username or the password was wrong.
    if row is None or not check_password_hash(row["password_hash"], password):
        return jsonify({"error": "invalid username or password"}), 401
    return jsonify(
        {
            "token": issue_token(row),
            "token_type": "Bearer",
            "expires_in": TOKEN_TTL_MINUTES * 60,
            "user": user_to_dict(row),
        }
    )


@app.get("/me")
@login_required
def me():
    return jsonify(g.current_user)


@app.get("/users")
@admin_required
def list_users():
    rows = get_db().execute("SELECT * FROM users ORDER BY id").fetchall()
    return jsonify([user_to_dict(r) for r in rows])


# --- routes: recipes ------------------------------------------------------------


@app.get("/recipes")
def list_recipes():
    """Public recipes for everyone; a logged-in user also sees their own private
    ones; an admin sees everything."""
    db = get_db()
    user = g.current_user
    if user is None:
        rows = db.execute(
            "SELECT * FROM recipes WHERE is_public = 1 ORDER BY id"
        ).fetchall()
    elif user["role"] == "admin":
        rows = db.execute("SELECT * FROM recipes ORDER BY id").fetchall()
    else:
        rows = db.execute(
            "SELECT * FROM recipes WHERE is_public = 1 OR user_id = ? ORDER BY id",
            (user["id"],),
        ).fetchall()
    return jsonify([recipe_to_dict(r) for r in rows])


@app.get("/recipes/<int:recipe_id>")
def get_recipe(recipe_id):
    row = get_db().execute(
        "SELECT * FROM recipes WHERE id = ?", (recipe_id,)
    ).fetchone()
    if row is None:
        return jsonify({"error": "recipe not found"}), 404
    if not row["is_public"]:
        if g.current_user is None:
            return jsonify({"error": "authentication required"}), 401
        if not is_owner_or_admin(row):
            return jsonify({"error": "this recipe is private"}), 403
    return jsonify(recipe_to_dict(row))


@app.post("/recipes")
@login_required
def create_recipe():
    data = request.get_json(silent=True)
    if not data or not data.get("title") or not data.get("ingredients"):
        return jsonify({"error": "title and ingredients are required"}), 400
    db = get_db()
    try:
        cur = db.execute(
            "INSERT INTO recipes (title, ingredients, instructions, is_public, user_id)"
            " VALUES (?, ?, ?, ?, ?)",
            (
                data["title"],
                data["ingredients"],
                data.get("instructions", ""),
                1 if data.get("is_public", True) else 0,
                g.current_user["id"],
            ),
        )
        db.commit()
    except sqlite3.IntegrityError:
        return jsonify({"error": "a recipe with that title already exists"}), 409
    row = db.execute(
        "SELECT * FROM recipes WHERE id = ?", (cur.lastrowid,)
    ).fetchone()
    return jsonify(recipe_to_dict(row)), 201


@app.patch("/recipes/<int:recipe_id>")
@login_required
def update_recipe(recipe_id):
    db = get_db()
    row = db.execute("SELECT * FROM recipes WHERE id = ?", (recipe_id,)).fetchone()
    if row is None:
        return jsonify({"error": "recipe not found"}), 404
    if not is_owner_or_admin(row):
        return jsonify({"error": "you can only edit your own recipes"}), 403
    data = request.get_json(silent=True)
    if not data:
        return jsonify({"error": "a JSON body is required"}), 400
    fields, values = [], []
    for column in ("title", "ingredients", "instructions"):
        if column in data:
            fields.append(f"{column} = ?")
            values.append(data[column])
    if "is_public" in data:
        fields.append("is_public = ?")
        values.append(1 if data["is_public"] else 0)
    if not fields:
        return jsonify({"error": "nothing to update"}), 400
    values.append(recipe_id)
    try:
        db.execute(f"UPDATE recipes SET {', '.join(fields)} WHERE id = ?", values)
        db.commit()
    except sqlite3.IntegrityError:
        return jsonify({"error": "a recipe with that title already exists"}), 409
    row = db.execute("SELECT * FROM recipes WHERE id = ?", (recipe_id,)).fetchone()
    return jsonify(recipe_to_dict(row))


@app.delete("/recipes/<int:recipe_id>")
@login_required
def delete_recipe(recipe_id):
    db = get_db()
    row = db.execute("SELECT * FROM recipes WHERE id = ?", (recipe_id,)).fetchone()
    if row is None:
        return jsonify({"error": "recipe not found"}), 404
    if not is_owner_or_admin(row):
        return jsonify({"error": "you can only delete your own recipes"}), 403
    db.execute("DELETE FROM recipes WHERE id = ?", (recipe_id,))
    db.commit()
    return "", 204


if __name__ == "__main__":
    app.run(debug=True)
