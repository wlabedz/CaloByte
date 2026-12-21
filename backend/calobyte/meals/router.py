import uuid
from datetime import datetime
from typing import Annotated

from fastapi import APIRouter, HTTPException, Query, Response
from sqlalchemy import select
from sqlalchemy.orm import Session, selectinload

from calobyte.core.db import DbSession, release_connection
from calobyte.core.gemini import AIServiceError
from calobyte.meals import service
from calobyte.meals.models import Meal
from calobyte.meals.parser import parse_meal
from calobyte.meals.schemas import MealIn, MealOut, MealParseRequest, MealParseResponse
from calobyte.users.auth import CurrentUser
from calobyte.users.models import User

router = APIRouter(tags=["meals"])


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
    return service.create_meal(db, user.id, data)


def _own_meal(db: Session, meal_id: uuid.UUID, user: User) -> Meal:
    meal = db.get(Meal, meal_id)
    # Someone else's meal looks the same as a missing one, so ids can't be probed.
    if meal is None or meal.user_id != user.id:
        raise HTTPException(404, "Nie znaleziono posiłku.")
    return meal


@router.get("/meals/{meal_id}", response_model=MealOut)
def get_meal(meal_id: uuid.UUID, user: CurrentUser, db: DbSession):
    return _own_meal(db, meal_id, user)


@router.put("/meals/{meal_id}", response_model=MealOut)
def update_meal(meal_id: uuid.UUID, data: MealIn, user: CurrentUser, db: DbSession):
    return service.update_meal(db, _own_meal(db, meal_id, user), data)


@router.delete("/meals/{meal_id}", status_code=204)
def delete_meal(meal_id: uuid.UUID, user: CurrentUser, db: DbSession):
    db.delete(_own_meal(db, meal_id, user))
    db.commit()
    return Response(status_code=204)


@router.post("/meals/parse-ai", response_model=MealParseResponse)
def parse_meal_ai(data: MealParseRequest, user: CurrentUser, db: DbSession):
    release_connection(db)
    try:
        return parse_meal(data.description)
    except AIServiceError:
        raise HTTPException(502, "Usługa AI jest chwilowo niedostępna.") from None
