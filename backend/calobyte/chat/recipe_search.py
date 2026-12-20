"""Recipe search for the chat: the model's search_recipes tool runs on our `recipes` table."""

import re
import uuid
from decimal import ROUND_HALF_UP, Decimal
from typing import TypedDict

from sqlalchemy import and_, case, func, not_, or_, select
from sqlalchemy.orm import Session

from calobyte.catalog.constants import SWEET_CATEGORIES
from calobyte.catalog.models import Recipe
from calobyte.catalog.service import recipe_order
from calobyte.chat.diets import stems_for

DEFAULT_LIMIT = 8
SEPARATORS = (
    "()[]{}/\\\"'„”“«»‘’´,.;:-–—+*!?&|•…"
    "\u2009\u200a\u2010\u2011\u2212\u00a0\u2007\u202f \t\n\r\f\v"
)
SEPARATOR_PATTERN = "[" + "".join(f"\\u{ord(char):04x}" for char in SEPARATORS) + "]+"
SEPARATOR_RE = re.compile(SEPARATOR_PATTERN)


class FoundRecipe(TypedDict):
    id: str
    title: str
    category: str | None
    url: str | None
    ready_in_minutes: int | None
    servings: int
    calories: int | None
    protein_g: int | None
    carbs_g: int | None
    fat_g: int | None


def _int(value: Decimal | None) -> int | None:
    return None if value is None else int(value.quantize(Decimal(1), ROUND_HALF_UP))


def summary(recipe: Recipe) -> FoundRecipe:
    """What the model sees and what the chat card shows; macros are per serving."""
    return {
        "id": str(recipe.id),
        "title": recipe.name,
        "category": recipe.category,
        "url": recipe.source_url,
        "ready_in_minutes": recipe.total_min,
        "servings": recipe.servings,
        "calories": _int(recipe.kcal),
        "protein_g": _int(recipe.protein),
        "carbs_g": _int(recipe.carbs),
        "fat_g": _int(recipe.fat),
    }


def _contains(column, word: str):
    """Case-insensitive substring match; % and _ typed by the model are literal."""
    escaped = word.lower().replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")
    return column.like(f"%{escaped}%", escape="\\")


def search_recipes(
    db: Session,
    query: str = "",
    category: str = "",
    max_calories: int | None = None,
    min_protein: int | None = None,
    exclude_ingredients: list[str] | str | None = None,
    diets: list[str] | str | None = None,
    limit: int = DEFAULT_LIMIT,
) -> list[FoundRecipe]:
    ingredients = func.lower(func.array_to_string(Recipe.ingredients_text, " "))
    name = func.lower(Recipe.name)
    category = category.strip()
    diet_stems = stems_for(diets or [])
    words = query.split()
    if isinstance(exclude_ingredients, str):
        exclude_ingredients = [exclude_ingredients]
    conditions = [Recipe.kcal > 0]

    for word in words:
        conditions.append(or_(_contains(name, word), _contains(ingredients, word)))
    # There are no diet tags in the dataset, so diets and allergies exclude ingredients.
    typed = (SEPARATOR_RE.sub(" ", w.lower()).strip() for w in exclude_ingredients or [])
    excluded = [*filter(None, typed), *diet_stems]
    statement = select(Recipe)
    if excluded:
        ingredients_line = func.array_to_string(Recipe.ingredients_text, " ")
        text = func.concat(" ", Recipe.name, " ", ingredients_line)
        normalised = (
            select(
                Recipe.id.label("id"),
                func.regexp_replace(func.lower(text), SEPARATOR_PATTERN, " ", "g").label("text"),
            )
            .cte("normalised")
            .prefix_with("MATERIALIZED")
        )
        statement = statement.join(normalised, normalised.c.id == Recipe.id)
        conditions.extend(not_(_contains(normalised.c.text, word)) for word in excluded)

    if category:
        conditions.append(_contains(func.lower(Recipe.category), category))
    else:
        conditions.append(or_(Recipe.category.is_(None), Recipe.category.not_in(SWEET_CATEGORIES)))
    if max_calories is not None:
        conditions.append(Recipe.kcal <= max_calories)
    if min_protein is not None:
        conditions.append(Recipe.protein >= min_protein)

    order = list(recipe_order())
    if words:
        order.insert(0, case((and_(*(_contains(name, w) for w in words)), 0), else_=1))
    # The dataset repeats some recipes under different ids; show each name once.
    rows = db.scalars(statement.where(*conditions).order_by(*order).limit(limit * 2))
    unique: dict[str, Recipe] = {}
    for recipe in rows:
        unique.setdefault(recipe.name.lower(), recipe)
    return [summary(r) for r in list(unique.values())[:limit]]


def get_recipes(db: Session, ids: list[str]) -> list[FoundRecipe]:
    """Recipes picked in an earlier turn of the conversation; unknown or invalid ids are skipped."""
    uuids = []
    for value in ids:
        try:
            uuids.append(uuid.UUID(value))
        except ValueError:
            continue
    if not uuids:
        return []
    return [summary(r) for r in db.scalars(select(Recipe).where(Recipe.id.in_(uuids)))]
