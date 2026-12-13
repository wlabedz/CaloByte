import uuid
from decimal import ROUND_HALF_UP, Decimal
from typing import Any

from sqlalchemy import ColumnElement, and_, func, not_, or_, select
from sqlalchemy.orm import Session, selectinload

from calobyte.catalog.constants import CATEGORIES, DEFAULT_RATING, SWEET_CATEGORIES
from calobyte.catalog.models import Product, Recipe, RecipeItem, RecipeSource
from calobyte.catalog.schemas import RecipeIn
from calobyte.nutrition import Macros, recipe_per_serving

_WITH_PRODUCTS = selectinload(Recipe.items).selectinload(RecipeItem.product)


class UnknownProductError(Exception):
    def __init__(self, position: int):
        super().__init__(position)
        self.position = position


def product_macros(product: Product) -> Macros:
    return Macros(product.kcal, product.protein, product.fat, product.carbs, product.fiber)


def load_recipe(db: Session, recipe_id: uuid.UUID) -> Recipe | None:
    """Fresh recipe with its items and products, in a constant number of queries."""
    return db.get(Recipe, recipe_id, options=[_WITH_PRODUCTS], populate_existing=True)


def update_recipe_macros(recipe: Recipe) -> None:
    """Set per-serving macros computed from the recipe's items."""
    macros = recipe_per_serving(
        [(product_macros(i.product), i.weight_g) for i in recipe.items],
        recipe.servings,
    )
    recipe.kcal, recipe.protein, recipe.fat = macros.kcal, macros.protein, macros.fat
    recipe.carbs, recipe.fiber = macros.carbs, macros.fiber


def recalculate_recipes_for_product(db: Session, product_id: uuid.UUID) -> int:
    """Recompute macros of user recipes using the product. Does not commit."""
    db.flush()
    recipes = db.scalars(
        select(Recipe)
        .where(
            Recipe.source == RecipeSource.user,
            Recipe.items.any(RecipeItem.product_id == product_id),
        )
        .options(_WITH_PRODUCTS)
        .execution_options(populate_existing=True)
    ).all()
    for recipe in recipes:
        update_recipe_macros(recipe)
    return len(recipes)


def create_recipe(db: Session, user_id: uuid.UUID, data: RecipeIn) -> Recipe:
    recipe = Recipe(source=RecipeSource.user, user_id=user_id)
    _apply(db, recipe, data)
    db.add(recipe)
    db.commit()
    return recipe


def update_recipe(db: Session, recipe: Recipe, data: RecipeIn) -> None:
    _apply(db, recipe, data)
    db.commit()


def _format_weight(weight: Decimal) -> str:
    return format(weight.normalize(), "f")


def _total_minutes(data: RecipeIn) -> int | None:
    if data.prep_min is None and data.cook_min is None:
        return None
    return (data.prep_min or 0) + (data.cook_min or 0)


def _apply(db: Session, recipe: Recipe, data: RecipeIn) -> None:
    ids = {i.product_id for i in data.items}
    products = {p.id: p for p in db.scalars(select(Product).where(Product.id.in_(ids)))}
    for position, item in enumerate(data.items, start=1):
        if item.product_id not in products:
            raise UnknownProductError(position)

    recipe.name = data.name
    recipe.servings = data.servings
    recipe.category = data.category
    recipe.prep_min = data.prep_min
    recipe.cook_min = data.cook_min
    recipe.total_min = _total_minutes(data)
    recipe.directions = data.directions
    recipe.items = [
        RecipeItem(product=products[i.product_id], weight_g=i.weight_g, position=position)
        for position, i in enumerate(data.items)
    ]
    recipe.ingredients_text = [
        f"{_format_weight(i.weight_g)} g {i.product.name}" for i in recipe.items
    ]
    update_recipe_macros(recipe)


def recipe_unit_weights(recipe: Recipe) -> dict[str, float]:
    if recipe.source != RecipeSource.user:
        return recipe.unit_weights
    total = sum((i.weight_g for i in recipe.items), Decimal(0))
    portion = (total / recipe.servings).quantize(Decimal("0.1"), rounding=ROUND_HALF_UP)
    return {"portion": float(portion)}


def recipe_ingredients(recipe: Recipe) -> list[dict]:
    if recipe.source != RecipeSource.user:
        return recipe.ingredients
    return [
        {"amount": float(i.weight_g), "unit": "g", "name": i.product.name}
        for i in recipe.items
    ]


def list_conditions(
    *,
    q: str | None = None,
    category: str | None = None,
    source: RecipeSource | None = None,
    user_id: uuid.UUID | None = None,
    meal_type: str | None = None,
    max_kcal: int | None = None,
    max_total_min: int | None = None,
    min_protein: int | None = None,
) -> list[ColumnElement[bool]]:
    conditions: list[ColumnElement[bool]] = []
    needle = q.strip().lower() if q else ""
    if needle:
        ingredient = func.unnest(Recipe.ingredients_text).column_valued("ingredient")
        in_ingredients = (
            select(1).where(func.lower(ingredient).contains(needle, autoescape=True)).exists()
        )
        conditions.append(
            or_(func.lower(Recipe.name).contains(needle, autoescape=True), in_ingredients)
        )
    if category:
        conditions.append(Recipe.category == category)
    if source:
        conditions.append(Recipe.source == source)
    if user_id is not None:
        conditions.append(Recipe.user_id == user_id)
    if meal_type:
        conditions.append(
            or_(
                Recipe.meal_types.contains([meal_type]),
                and_(
                    Recipe.source == RecipeSource.user,
                    func.cardinality(Recipe.meal_types) == 0,
                ),
            )
        )
    if max_kcal is not None:
        conditions.append(Recipe.kcal <= max_kcal)
    if max_total_min is not None:
        conditions.append(Recipe.total_min <= max_total_min)
    if min_protein is not None:
        conditions.append(Recipe.protein >= min_protein)
    reveals_sweets = (
        bool(needle) or bool(category) or user_id is not None or source == RecipeSource.user
    )
    if not reveals_sweets:
        conditions.append(
            or_(Recipe.category.is_(None), not_(Recipe.category.in_(SWEET_CATEGORIES)))
        )
    return conditions


def recipe_order() -> tuple[Any, ...]:
    return (
        func.coalesce(Recipe.rating, DEFAULT_RATING).desc(),
        Recipe.name,
        Recipe.id,
    )


def category_counts(db: Session) -> list[tuple[str, int]]:
    count = func.count()
    rows = db.execute(
        select(Recipe.category, count)
        .where(Recipe.category.in_(CATEGORIES))
        .group_by(Recipe.category)
    ).all()
    found = {c: n for c, n in rows}
    return [(c, found[c]) for c in CATEGORIES if c in found]
