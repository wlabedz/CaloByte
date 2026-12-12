from collections.abc import Sequence
from dataclasses import dataclass
from datetime import date
from decimal import ROUND_HALF_UP, Decimal

_HUNDRED = Decimal(100)
_KCAL_Q = Decimal(1)
_MACRO_Q = Decimal("0.01")


@dataclass(frozen=True)
class Macros:
    kcal: Decimal
    protein: Decimal
    fat: Decimal
    carbs: Decimal
    fiber: Decimal


def item_macros(per_100g: Macros, weight_g: Decimal) -> Macros:
    """Scale per-100g values to the given weight (unrounded)."""
    f = weight_g / _HUNDRED
    return Macros(
        kcal=per_100g.kcal * f,
        protein=per_100g.protein * f,
        fat=per_100g.fat * f,
        carbs=per_100g.carbs * f,
        fiber=per_100g.fiber * f,
    )


def recipe_per_serving(
    items: Sequence[tuple[Macros, Decimal]], servings: int
) -> Macros:
    """Sum per-100g items at their weights, divide by servings, round."""
    if not items:
        raise ValueError("recipe must have at least one item")
    if servings < 1:
        raise ValueError("servings must be >= 1")
    scaled = [item_macros(m, w) for m, w in items]
    n = Decimal(servings)

    def per(field: str, q: Decimal) -> Decimal:
        total = sum((getattr(m, field) for m in scaled), Decimal(0))
        return (total / n).quantize(q, rounding=ROUND_HALF_UP)

    return Macros(
        kcal=per("kcal", _KCAL_Q),
        protein=per("protein", _MACRO_Q),
        fat=per("fat", _MACRO_Q),
        carbs=per("carbs", _MACRO_Q),
        fiber=per("fiber", _MACRO_Q),
    )


def kcal_from_macros(protein: Decimal, carbs: Decimal, fat: Decimal) -> Decimal:
    return protein * 4 + carbs * 4 + fat * 9


# Mifflin-St Jeor: kcal/day at rest; the sex offset for "other" is the mean of both.
_SEX_OFFSET = {"male": 5, "female": -161, "other": -78}
_ACTIVITY_FACTOR = {
    "sedentary": 1.2,
    "light": 1.375,
    "moderate": 1.55,
    "active": 1.725,
    "very_active": 1.9,
}
# Share of energy: protein 20%, fat 30%, carbs 50% (4 / 9 / 4 kcal per gram).
_PROTEIN_SHARE, _FAT_SHARE, _CARBS_SHARE = 0.20, 0.30, 0.50


def daily_targets(
    *, weight_kg: float, height_cm: float, age: int, sex: str, activity: str
) -> dict[str, int]:
    """Daily goal to keep the current weight, computed from the profile."""
    bmr = 10 * weight_kg + 6.25 * height_cm - 5 * age + _SEX_OFFSET[sex]
    kcal = bmr * _ACTIVITY_FACTOR[activity]
    return {
        "kcal": round(kcal),
        "protein": round(kcal * _PROTEIN_SHARE / 4),
        "fat": round(kcal * _FAT_SHARE / 9),
        "carbs": round(kcal * _CARBS_SHARE / 4),
    }


def age_on(birth_date: date, today: date) -> int:
    had_birthday = (today.month, today.day) >= (birth_date.month, birth_date.day)
    return today.year - birth_date.year - (not had_birthday)
