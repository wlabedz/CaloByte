"""Registers every table on Base.metadata for Alembic and scripts outside the app."""

from calobyte.activities.models import Activity, ActivityType
from calobyte.catalog.models import (
    Product,
    ProductSource,
    Recipe,
    RecipeItem,
    RecipeSource,
)
from calobyte.meals.models import Meal, MealItem, MealType
from calobyte.users.models import ActivityLevel, AuthSession, Sex, User

__all__ = [
    "Activity",
    "ActivityLevel",
    "ActivityType",
    "AuthSession",
    "Meal",
    "MealItem",
    "MealType",
    "Product",
    "ProductSource",
    "Recipe",
    "RecipeItem",
    "RecipeSource",
    "Sex",
    "User",
]
