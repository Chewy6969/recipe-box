from .extensions import db
from sqlalchemy.orm import relationship
from sqlalchemy import ForeignKey

class User(db.Model):
    __tablename__ = "users"

    id = db.Column(db.Integer, primary_key=True)
    username = db.Column(db.String, nullable=False, unique=True)
    password_hash = db.Column(db.String, nullable=False)
    role = db.Column(db.String, nullable=False, default="user")
    display_name = db.Column(db.String, nullable=True)

    recipes = relationship("Recipe", back_populates="owner")


class Recipe(db.Model):
    __tablename__ = "recipes"

    id = db.Column(db.Integer, primary_key=True)
    title = db.Column(db.String, nullable=False, unique=True)
    ingredients = db.Column(db.Text, nullable=False)
    instructions = db.Column(db.Text, nullable=False, default="")
    is_public = db.Column(db.Integer, nullable=False, default=1)
    user_id = db.Column(db.Integer, ForeignKey("users.id"), nullable=False)

    owner = relationship("User", back_populates="recipes")
