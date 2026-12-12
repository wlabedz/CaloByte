from datetime import UTC, datetime
from uuid import UUID

from pydantic import AwareDatetime, BaseModel, ConfigDict, Field

from calobyte.meals.models import MealType

MIN_EATEN_AT = datetime(2000, 1, 1, tzinfo=UTC)
MAX_EATEN_AT = datetime(2100, 1, 1, tzinfo=UTC)


class MealItemIn(BaseModel):
    ingredient_name: str = Field(min_length=1, max_length=200)
    weight_g: float = Field(ge=0.01, lt=100000)
    kcal: float = Field(ge=0, lt=100000)
    protein: float = Field(ge=0, lt=100000)
    fat: float = Field(ge=0, lt=100000)
    carbs: float = Field(ge=0, lt=100000)
    fiber: float = Field(ge=0, lt=100000)


class MealIn(BaseModel):
    name: str = Field(min_length=1, max_length=200)
    meal_type: MealType
    # Must carry a time zone, so the meal lands on the right day.
    eaten_at: AwareDatetime = Field(ge=MIN_EATEN_AT, lt=MAX_EATEN_AT)
    raw_prompt: str | None = Field(default=None, max_length=4000)
    items: list[MealItemIn] = Field(min_length=1, max_length=50)


class MealItemOut(MealItemIn):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    meal_id: UUID


class MealOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    user_id: UUID
    name: str
    meal_type: MealType
    eaten_at: datetime
    total_kcal: float
    total_protein: float
    total_fat: float
    total_carbs: float
    total_fiber: float
    raw_prompt: str | None
    items: list[MealItemOut]


class MealParseRequest(BaseModel):
    description: str = Field(min_length=1, max_length=2000)


class MealParseResponse(BaseModel):
    """LLM estimate for the AddMeal form; nothing is saved until POST /meals."""

    name: str
    items: list[MealItemIn]
