import uuid
from decimal import Decimal

from sqlalchemy.orm import Session

from calobyte.meals.models import Meal, MealItem
from calobyte.meals.schemas import MealIn

_MACROS = ("kcal", "protein", "fat", "carbs", "fiber")


def _apply(meal: Meal, data: MealIn) -> None:
    items = [
        MealItem(
            position=i,
            ingredient_name=item.ingredient_name.strip(),
            weight_g=Decimal(str(item.weight_g)),
            **{m: Decimal(str(getattr(item, m))) for m in _MACROS},
        )
        for i, item in enumerate(data.items)
    ]
    meal.name = data.name.strip()
    meal.meal_type = data.meal_type
    meal.eaten_at = data.eaten_at
    meal.raw_prompt = data.raw_prompt
    meal.items = items
    # Totals always come from the items, so they can't disagree with them.
    for m in _MACROS:
        setattr(meal, f"total_{m}", sum((getattr(it, m) for it in items), Decimal(0)))


def create_meal(db: Session, user_id: uuid.UUID, data: MealIn) -> Meal:
    meal = Meal(user_id=user_id)
    _apply(meal, data)
    db.add(meal)
    db.commit()
    db.refresh(meal)
    return meal


def update_meal(db: Session, meal: Meal, data: MealIn) -> Meal:
    _apply(meal, data)
    db.commit()
    db.refresh(meal)
    return meal
