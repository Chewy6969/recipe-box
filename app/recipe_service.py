from sqlalchemy import or_
from .models import Recipe


def list_recipes_for_user(db, user):
    if user is None:
        return (
            Recipe.query
            .filter(Recipe.is_public == 1)
            .order_by(Recipe.id)
            .all()
        )

    if user["role"] == "admin":
        return (
            Recipe.query
            .order_by(Recipe.id)
            .all()
        )

    return (
        Recipe.query
        .filter(
            or_(
                Recipe.is_public == 1,
                Recipe.user_id == user["id"],
            )
        )
        .order_by(Recipe.id)
        .all()
    )
