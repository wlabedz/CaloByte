import uuid
from typing import Annotated

from fastapi import APIRouter, HTTPException, Query, Response
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from calobyte.catalog import service
from calobyte.catalog.models import Recipe, RecipeItem, RecipeSource
from calobyte.catalog.schemas import (
    CategoryCount,
    RecipeDetail,
    RecipeIn,
    RecipeItemOut,
    RecipePage,
    RecipeSummary,
)
from calobyte.core.db import DbSession
from calobyte.nutrition import item_macros
from calobyte.users.auth import CurrentUser, OptionalUser
from calobyte.users.models import User

router = APIRouter(prefix="/recipes", tags=["recipes"])


def _get_or_404(db: Session, recipe_id: uuid.UUID) -> Recipe:
    recipe = service.load_recipe(db, recipe_id)
    if recipe is None:
        raise HTTPException(404, "Nie znaleziono przepisu.")
    return recipe


def _get_editable(db: Session, recipe_id: uuid.UUID, user: User) -> Recipe:
    recipe = _get_or_404(db, recipe_id)
    if recipe.source != RecipeSource.user:
        raise HTTPException(403, "Przepisów z katalogu nie można zmieniać.")
    if recipe.user_id != user.id:
        raise HTTPException(403, "Możesz zmieniać tylko własne przepisy.")
    return recipe


def _item_out(item: RecipeItem) -> RecipeItemOut:
    m = item_macros(service.product_macros(item.product), item.weight_g)
    return RecipeItemOut(
        product_id=item.product_id,
        product_name=item.product.name,
        weight_g=item.weight_g,
        kcal=m.kcal,
        protein=m.protein,
        fat=m.fat,
        carbs=m.carbs,
        fiber=m.fiber,
    )


def _detail(recipe: Recipe) -> RecipeDetail:
    derived = {"items", "ingredients", "unit_weights"}
    fields = {n: getattr(recipe, n) for n in RecipeDetail.model_fields if n not in derived}
    items = [_item_out(i) for i in recipe.items] if recipe.source == RecipeSource.user else []
    return RecipeDetail(
        **fields,
        items=items,
        ingredients=service.recipe_ingredients(recipe),
        unit_weights=service.recipe_unit_weights(recipe),
    )


def _unknown_product(error: service.UnknownProductError) -> HTTPException:
    return HTTPException(422, f"Pozycja {error.position}: nie znaleziono produktu.")


@router.get("", response_model=RecipePage)
def list_recipes(
    db: DbSession,
    user: OptionalUser,
    q: str | None = None,
    category: str | None = None,
    source: RecipeSource | None = None,
    mine: bool = False,
    page: Annotated[int, Query(ge=1)] = 1,
    limit: Annotated[int, Query(ge=1, le=100)] = 20,
):
    conditions = []
    if q:
        conditions.append(func.lower(Recipe.name).contains(q.lower(), autoescape=True))
    if category:
        conditions.append(Recipe.category == category)
    if source:
        conditions.append(Recipe.source == source)
    if mine:
        if user is None:
            raise HTTPException(401, "Zaloguj się, aby zobaczyć swoje przepisy.")
        conditions.append(Recipe.user_id == user.id)
    total = db.scalar(select(func.count()).select_from(Recipe).where(*conditions)) or 0
    rows = db.scalars(
        select(Recipe)
        .where(*conditions)
        .order_by(Recipe.name, Recipe.id)
        .offset((page - 1) * limit)
        .limit(limit)
    ).all()
    return RecipePage(
        items=[RecipeSummary.model_validate(r) for r in rows],
        total=total,
        page=page,
        limit=limit,
    )


@router.get("/categories", response_model=list[CategoryCount])
def list_categories(db: DbSession):
    count = func.count()
    rows = db.execute(
        select(Recipe.category, count)
        .where(Recipe.category.is_not(None))
        .group_by(Recipe.category)
        .order_by(count.desc(), Recipe.category)
    ).all()
    return [CategoryCount(category=c, count=n) for c, n in rows if c is not None]


@router.get("/{recipe_id}", response_model=RecipeDetail)
def get_recipe(recipe_id: uuid.UUID, db: DbSession):
    return _detail(_get_or_404(db, recipe_id))


@router.post("", response_model=RecipeDetail, status_code=201)
def create_recipe(data: RecipeIn, db: DbSession, user: CurrentUser):
    try:
        recipe = service.create_recipe(db, user.id, data)
    except service.UnknownProductError as e:
        raise _unknown_product(e) from None
    return _detail(_get_or_404(db, recipe.id))


@router.put("/{recipe_id}", response_model=RecipeDetail)
def update_recipe(recipe_id: uuid.UUID, data: RecipeIn, db: DbSession, user: CurrentUser):
    recipe = _get_editable(db, recipe_id, user)
    try:
        service.update_recipe(db, recipe, data)
    except service.UnknownProductError as e:
        raise _unknown_product(e) from None
    return _detail(_get_or_404(db, recipe_id))


@router.delete("/{recipe_id}", status_code=204)
def delete_recipe(recipe_id: uuid.UUID, db: DbSession, user: CurrentUser):
    recipe = _get_editable(db, recipe_id, user)
    db.delete(recipe)
    db.commit()
    return Response(status_code=204)
