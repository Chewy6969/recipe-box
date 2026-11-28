# Recipe Box API

A FastAPI and SQLite REST API for users and recipes.

## Setup

```bash
python -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
pytest
uvicorn main:app --reload --port 5000
```

Open the interactive API documentation at `http://127.0.0.1:8000/docs`.

## Endpoints

- `POST /register` — register a user
- `POST /login` — verify user credentials
- `POST /recipes` — create a recipe
- `GET /recipes` — list recipes (optional `?search=chicken`)
- `GET /recipes/{id}` — get a recipe
- `PUT /recipes/{id}` — replace a recipe
- `DELETE /recipes/{id}` — delete a recipe

### Register a user

The `/register` endpoint requires `email` and `password`. `username` is not used.

```bash
curl -i -X POST http://localhost:5000/register \
  -H "Content-Type: application/json" \
  -d '{"email":"test1@example.com","password":"SuperSecret123"}'

The SQLite database is stored in `recipe_box.db` and is created automatically at startup.

Passwords are stored as secure Werkzeug hashes. Recipe endpoints are intentionally
unauthenticated for now; token authentication and ownership checks can be added next.

## Render deployment

The repository includes a Render blueprint. It creates a public web service and a
PostgreSQL database, with `DATABASE_URL` configured automatically.

Create or connect the repository in [Render](https://dashboard.render.com), choose
**New > Blueprint**, and select `Chewy6969/recipe-box`.
