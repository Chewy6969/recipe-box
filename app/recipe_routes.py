from flask import Blueprint, g, jsonify, request
from .models import Recipe
from .helpers import recipe_to_dict
from .auth_service import login_required
from .recipe_service import list_recipes_for_user
from .extensions import db, cache
from sqlalchemy.exc import IntegrityError


recipes_bp = Blueprint("recipes", __name__)

@recipes_bp.get("/recipes/mine")
@login_required
def list_my_recipes():
    user = g.current_user

    recipes = Recipe.query.filter_by(user_id=user["id"]).all()

    return jsonify([recipe_to_dict(r) for r in recipes])


@recipes_bp.get("/recipes")
def list_recipes():
    user = g.current_user  # may be None if anonymous

    recipes = list_recipes_for_user(db, user)

    return jsonify([recipe_to_dict(r) for r in recipes])


@recipes_bp.post("/recipes")
@login_required
def create_recipe():
    data = request.get_json(silent=True) or {}

    title = data.get("title")
    ingredients = data.get("ingredients")
    instructions = data.get("instructions", "")
    is_public = data.get("is_public", True)

    if not title or not ingredients:
        return jsonify({"error": "title and ingredients are required"}), 400
    if not isinstance(is_public, bool):
        return jsonify({"error": "is_public must be true or false"}), 400


    recipe = Recipe(
        title=title,
        ingredients=ingredients,
        instructions=instructions,
        is_public=1 if is_public else 0,
        user_id=g.current_user["id"],
    )

    try:
        db.session.add(recipe)
        db.session.commit()
    except IntegrityError:
        db.session.rollback()
        return jsonify({"error": "a recipe with that title already exists"}), 409

    cache.clear()

    return jsonify(recipe_to_dict(recipe)), 201

@recipes_bp.get("/recipes/public")
@cache.cached(timeout=60)
def list_public_recipes():
    recipes = (
        Recipe.query
        .filter_by(is_public=1)
        .order_by(Recipe.id)
        .all()
    )
    return jsonify([recipe_to_dict(r) for r in recipes])

@recipes_bp.get("/recipes/<int:recipe_id>")
def get_recipe(recipe_id):
    recipe = db.session.get(Recipe, recipe_id)

    if recipe is None:
        return jsonify({"error": "recipe not found"}), 404

    if not recipe.is_public:
        user = g.current_user
        if user is None:
            return jsonify({"error": "authentication required"}), 401
        if user["id"] != recipe.user_id and user["role"] != "admin":
            return jsonify({"error": "this recipe is private"}), 403

    return jsonify(recipe_to_dict(recipe))

@recipes_bp.delete("/recipes/<int:recipe_id>")
@login_required
def delete_recipe(recipe_id):
    recipe = db.session.get(Recipe, recipe_id)

    if recipe is None:
        return jsonify({"error": "recipe not found"}), 404

    user = g.current_user
    if user["id"] != recipe.user_id and user["role"] != "admin":
        return jsonify({"error": "you can only delete your own recipes"}), 403

    db.session.delete(recipe)
    db.session.commit()
    cache.clear()

    return "", 204

@recipes_bp.patch("/recipes/<int:recipe_id>")
@login_required
def update_recipe(recipe_id):
    recipe = db.session.get(Recipe, recipe_id)

    if recipe is None:
        return jsonify({"error": "recipe not found"}), 404

    user = g.current_user
    if user["id"] != recipe.user_id and user["role"] != "admin":
        return jsonify({"error": "you can only edit your own recipes"}), 403

    data = request.get_json(silent=True)
    if not isinstance(data, dict) or not data:
        return jsonify({"error": "a JSON object is required"}), 400

    fields = ("title", "ingredients", "instructions", "is_public")
    if not any(field in data for field in fields):
        return jsonify({"error": "nothing to update"}), 400

    if "is_public" in data and not isinstance(data["is_public"], bool):
        return jsonify({"error": "is_public must be true or false"}), 400

    for field in ("title", "ingredients", "instructions"):
        if field in data and not isinstance(data[field], str):
            return jsonify({"error": f"{field} must be a string"}), 400

    for field in ("title", "ingredients"):
        if field in data and not data[field].strip():
            return jsonify({"error": f"{field} cannot be empty"}), 400


    if "title" in data:
        recipe.title = data["title"]
    if "ingredients" in data:
        recipe.ingredients = data["ingredients"]
    if "instructions" in data:
        recipe.instructions = data["instructions"]
    if "is_public" in data:
        recipe.is_public = 1 if data["is_public"] else 0

    try:
        db.session.commit()
    except IntegrityError:
        db.session.rollback()
        return jsonify({"error": "a recipe with that title already exists"}), 409

    cache.clear()

    return jsonify(recipe_to_dict(recipe))
