import enum
import uuid
from datetime import datetime
from decimal import Decimal

from sqlalchemy import (
    CheckConstraint,
    DateTime,
    Enum,
    ForeignKey,
    Index,
    Integer,
    Numeric,
    String,
    Text,
    func,
    text,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from calobyte.core.db import Base
from calobyte.users.models import User


class MealType(enum.Enum):
    breakfast = "breakfast"
    lunch = "lunch"
    dinner = "dinner"


class Meal(Base):
    __tablename__ = "meals"

    id: Mapped[uuid.UUID] = mapped_column(
        primary_key=True, server_default=text("gen_random_uuid()")
    )
    user_id: Mapped[uuid.UUID] = mapped_column(ForeignKey(User.id, ondelete="CASCADE"))
    name: Mapped[str] = mapped_column(String(200))
    meal_type: Mapped[MealType] = mapped_column(Enum(MealType, name="meal_type"))
    eaten_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    # Sums of the items, computed by the API on save (meals/service.py).
    total_kcal: Mapped[Decimal] = mapped_column(Numeric(7, 2))
    total_protein: Mapped[Decimal] = mapped_column(Numeric(7, 2))
    total_fat: Mapped[Decimal] = mapped_column(Numeric(7, 2))
    total_carbs: Mapped[Decimal] = mapped_column(Numeric(7, 2))
    total_fiber: Mapped[Decimal] = mapped_column(Numeric(7, 2))
    raw_prompt: Mapped[str | None] = mapped_column(Text)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now()
    )

    items: Mapped[list["MealItem"]] = relationship(
        back_populates="meal",
        order_by="MealItem.position",
        cascade="all, delete-orphan",
    )

    __table_args__ = (Index("meals_user_eaten_idx", "user_id", "eaten_at"),)


class MealItem(Base):
    __tablename__ = "meal_items"

    id: Mapped[uuid.UUID] = mapped_column(
        primary_key=True, default=uuid.uuid4, server_default=text("gen_random_uuid()")
    )
    meal_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("meals.id", ondelete="CASCADE"))
    ingredient_name: Mapped[str] = mapped_column(String(200))
    weight_g: Mapped[Decimal] = mapped_column(Numeric(7, 2))
    kcal: Mapped[Decimal] = mapped_column(Numeric(7, 2))
    protein: Mapped[Decimal] = mapped_column(Numeric(7, 2))
    fat: Mapped[Decimal] = mapped_column(Numeric(7, 2))
    carbs: Mapped[Decimal] = mapped_column(Numeric(7, 2))
    fiber: Mapped[Decimal] = mapped_column(Numeric(7, 2))
    position: Mapped[int] = mapped_column(Integer)

    meal: Mapped["Meal"] = relationship(back_populates="items")

    __table_args__ = (
        CheckConstraint("weight_g > 0", name="meal_item_weight_pos"),
        CheckConstraint(
            "kcal >= 0 AND protein >= 0 AND fat >= 0 AND carbs >= 0 AND fiber >= 0",
            name="meal_item_macros_nonneg",
        ),
    )
