import uuid
from datetime import date, datetime
from decimal import Decimal
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Query, Response
from sqlalchemy import select
from sqlalchemy.orm import Session, selectinload

from auth import CurrentUser
from chat import AIServiceError
from db import get_db
from meal_parser import parse_meal
from models import Meal, MealItem
from nutrition import age_on, daily_targets
from schemas import DailyTargets, MealIn, MealOut, MealParseRequest, MealParseResponse

DbSession = Annotated[Session, Depends(get_db)]

router = APIRouter(tags=["meals"])

_MACROS = ("kcal", "protein", "fat", "carbs", "fiber")


@router.get("/meals", response_model=list[MealOut])
def list_meals(
    user: CurrentUser,
    db: DbSession,
    date_from: Annotated[datetime | None, Query(alias="from")] = None,
    date_to: Annotated[datetime | None, Query(alias="to")] = None,
):
    """Meals of the logged-in user, oldest first; `from` inclusive, `to` exclusive."""
    stmt = (
        select(Meal)
        .where(Meal.user_id == user.id)
        .options(selectinload(Meal.items))
        .order_by(Meal.eaten_at)
    )
    if date_from is not None:
        stmt = stmt.where(Meal.eaten_at >= date_from)
    if date_to is not None:
        stmt = stmt.where(Meal.eaten_at < date_to)
    return db.scalars(stmt).all()


@router.post("/meals", response_model=MealOut, status_code=201)
def create_meal(data: MealIn, user: CurrentUser, db: DbSession):
    items = [
        MealItem(
            position=i,
            ingredient_name=item.ingredient_name.strip(),
            weight_g=Decimal(str(item.weight_g)),
            **{m: Decimal(str(getattr(item, m))) for m in _MACROS},
        )
        for i, item in enumerate(data.items)
    ]
    # Totals always come from the items, so they can't disagree with them.
    totals = {f"total_{m}": sum((getattr(it, m) for it in items), Decimal(0)) for m in _MACROS}
    meal = Meal(
        user_id=user.id,
        name=data.name.strip(),
        meal_type=data.meal_type,
        eaten_at=data.eaten_at,
        raw_prompt=data.raw_prompt,
        items=items,
        **totals,
    )
    db.add(meal)
    db.commit()
    db.refresh(meal)
    return meal


def _own_meal(db: Session, meal_id: uuid.UUID, user) -> Meal:
    meal = db.get(Meal, meal_id)
    # Someone else's meal looks the same as a missing one, so ids can't be probed.
    if meal is None or meal.user_id != user.id:
        raise HTTPException(404, "Nie znaleziono posiłku.")
    return meal


@router.get("/meals/{meal_id}", response_model=MealOut)
def get_meal(meal_id: uuid.UUID, user: CurrentUser, db: DbSession):
    return _own_meal(db, meal_id, user)


@router.delete("/meals/{meal_id}", status_code=204)
def delete_meal(meal_id: uuid.UUID, user: CurrentUser, db: DbSession):
    db.delete(_own_meal(db, meal_id, user))
    db.commit()
    return Response(status_code=204)


@router.post("/meals/parse-ai", response_model=MealParseResponse)
def parse_meal_ai(data: MealParseRequest, user: CurrentUser):
    try:
        return parse_meal(data.description)
    except AIServiceError:
        raise HTTPException(502, "AI service is unavailable") from None


@router.get("/auth/me/targets", response_model=DailyTargets)
def my_targets(user: CurrentUser):
    return daily_targets(
        weight_kg=float(user.weight_kg),
        height_cm=float(user.height_cm),
        age=age_on(user.birth_date, date.today()),
        sex=user.sex.value,
        activity=user.activity.value,
    )
