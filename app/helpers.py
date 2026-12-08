def user_to_dict(user):
    return {
        "id": user.id,
        "username": user.username,
        "role": user.role,
    }

def recipe_to_dict(recipe):
    return {
        "id": recipe.id,
        "title": recipe.title,
        "ingredients": recipe.ingredients,
        "instructions": recipe.instructions,
        "is_public": bool(recipe.is_public),
        "user_id": recipe.user_id,
    }
