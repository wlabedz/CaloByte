from datetime import date, datetime
from uuid import UUID

from pydantic import BaseModel, ConfigDict, EmailStr, Field

from calobyte.users.models import ActivityLevel, Sex
from calobyte.users.passwords import MIN_PASSWORD_LENGTH


class UserBase(BaseModel):
    name: str = Field(min_length=1, max_length=100)
    surname: str = Field(min_length=1, max_length=100)
    email: EmailStr
    birth_date: date
    weight_kg: float = Field(ge=0.01, le=499.99)
    height_cm: float = Field(ge=0.1, le=299.9)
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
