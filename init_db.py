"""Create and seed recipes.db. Run once after cloning: python init_db.py

Seeds three demo accounts (see README) and three recipes, one of them private.
Passwords are stored ONLY as werkzeug hashes.
"""

import sqlite3

from werkzeug.security import generate_password_hash

SCHEMA = """
CREATE TABLE IF NOT EXISTS users (
    id INTEGER PRIMARY KEY,
    username TEXT NOT NULL UNIQUE,
    password_hash TEXT NOT NULL,
    role TEXT NOT NULL DEFAULT 'user'
);

CREATE TABLE IF NOT EXISTS recipes (
    id INTEGER PRIMARY KEY,
    title TEXT NOT NULL UNIQUE,
    ingredients TEXT NOT NULL,
    instructions TEXT NOT NULL DEFAULT '',
    is_public INTEGER NOT NULL DEFAULT 1,
    user_id INTEGER NOT NULL REFERENCES users(id)
);
"""

USERS = [
    ("admin", "admin-pass-123", "admin"),
    ("alice", "alice-pass-123", "user"),
    ("bob", "bob-pass-123", "user"),
]

RECIPES = [
    # (title, ingredients, instructions, is_public, owner username)
    (
        "Shakshuka",
        "eggs, tomatoes, peppers, onion, cumin, paprika",
        "Simmer the sauce, crack in the eggs, cover until just set.",
        1,
        "alice",
    ),
    (
        "Overnight oats",
        "rolled oats, milk, yogurt, chia seeds, honey",
        "Stir everything together and refrigerate overnight.",
        1,
        "bob",
    ),
    (
        "Secret family hot sauce",
        "habaneros, garlic, vinegar, a secret ingredient",
        "If we wrote it down here, it wouldn't be a secret.",
        0,
        "alice",
    ),
]

connection = sqlite3.connect("recipes.db")
connection.execute("PRAGMA foreign_keys = ON")
connection.executescript(SCHEMA)

existing_users = connection.execute("SELECT COUNT(*) FROM users").fetchone()[0]
if existing_users == 0:
    connection.executemany(
        "INSERT INTO users (username, password_hash, role) VALUES (?, ?, ?)",
        [(u, generate_password_hash(p), r) for (u, p, r) in USERS],
    )
    ids = {
        row[0]: row[1]
        for row in connection.execute("SELECT username, id FROM users")
    }
    connection.executemany(
        "INSERT INTO recipes (title, ingredients, instructions, is_public, user_id)"
        " VALUES (?, ?, ?, ?, ?)",
        [(t, i, s, p, ids[owner]) for (t, i, s, p, owner) in RECIPES],
    )
    connection.commit()
    print(f"Created recipes.db: {len(USERS)} users and {len(RECIPES)} recipes.")
    print("Demo logins: " + ", ".join(f"{u} / {p}" for (u, p, _) in USERS))
else:
    print(f"recipes.db already has {existing_users} users - nothing to do.")
connection.close()
