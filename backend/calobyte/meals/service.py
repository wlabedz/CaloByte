import uuid
from decimal import Decimal

from sqlalchemy.orm import Session

from calobyte.meals.models import Meal, MealItem
from calobyte.meals.schemas import MealIn

_MACROS = ("kcal", "protein", "fat", "carbs", "fiber")


def create_meal(db: Session, user_id: uuid.UUID, data: MealIn) -> Meal:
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
        user_id=user_id,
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
