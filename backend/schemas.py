from datetime import date, datetime
from uuid import UUID

from pydantic import AwareDatetime, BaseModel, ConfigDict, EmailStr, Field

from auth import MIN_PASSWORD_LENGTH
from models import ActivityLevel, MealType, Sex


class UserBase(BaseModel):
    name: str = Field(min_length=1, max_length=100)
    surname: str = Field(min_length=1, max_length=100)
    email: EmailStr
    birth_date: date
    weight_kg: float = Field(gt=0, lt=500)
    height_cm: float = Field(gt=0, lt=300)
    activity: ActivityLevel = ActivityLevel.moderate
    sex: Sex


class UserCreate(UserBase):
    # Bytes, not characters, are what scrypt hashes; 128 keeps hashing cheap.
    password: str = Field(min_length=MIN_PASSWORD_LENGTH, max_length=128)


class UserOut(UserBase):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    bmi: float
    created_at: datetime


class LoginRequest(BaseModel):
    email: EmailStr
    password: str = Field(min_length=1, max_length=128)


class AuthResponse(BaseModel):
    token: str
    user: UserOut


class DailyTargets(BaseModel):
    kcal: int
    protein: int
    fat: int
    carbs: int


class MealItemIn(BaseModel):
    ingredient_name: str = Field(min_length=1, max_length=200)
    weight_g: float = Field(gt=0, lt=100000)
    kcal: float = Field(ge=0, lt=100000)
    protein: float = Field(ge=0, lt=100000)
    fat: float = Field(ge=0, lt=100000)
    carbs: float = Field(ge=0, lt=100000)
    fiber: float = Field(ge=0, lt=100000)


class MealIn(BaseModel):
    name: str = Field(min_length=1, max_length=200)
    meal_type: MealType
    # Must carry a time zone, so the meal lands on the right day.
    eaten_at: AwareDatetime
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


class ChatRequest(BaseModel):
    message: str = Field(min_length=1, max_length=4000)
    # Id of the previous Gemini interaction; None starts a new conversation.
    interaction_id: str | None = Field(default=None, max_length=200)


class RecipeOut(BaseModel):
    # A recipe from the `recipes` table; id links to /recipes/{id}, macros are per serving.
    id: UUID
    meal: str
    title: str
    original_title: str
    category: str | None
    url: str | None
    ready_in_minutes: int | None
    servings: int | None
    calories: int | None
    protein_g: int | None
    carbs_g: int | None
    fat_g: int | None


class ChatResponse(BaseModel):
    message: str
    recipes: list[RecipeOut]
    interaction_id: str
