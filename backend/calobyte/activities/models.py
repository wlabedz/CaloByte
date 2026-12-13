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
    func,
    text,
)
from sqlalchemy.orm import Mapped, mapped_column

from calobyte.core.db import Base
from calobyte.users.models import User


class ActivityType(enum.Enum):
    walking = "walking"
    running = "running"
    cycling = "cycling"
    swimming = "swimming"
    strength = "strength"
    yoga = "yoga"
    football = "football"
    other = "other"


class Activity(Base):
    """A workout; unlike `User.activity`, which describes everyday movement."""

    __tablename__ = "activities"

    id: Mapped[uuid.UUID] = mapped_column(
        primary_key=True, server_default=text("gen_random_uuid()")
    )
    user_id: Mapped[uuid.UUID] = mapped_column(ForeignKey(User.id, ondelete="CASCADE"))
    activity_type: Mapped[ActivityType] = mapped_column(
        Enum(ActivityType, name="activity_type")
    )
    duration_min: Mapped[int] = mapped_column(Integer)
    kcal: Mapped[Decimal] = mapped_column(Numeric(7, 2))
    performed_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now()
    )

    __table_args__ = (
        CheckConstraint("duration_min > 0", name="activity_duration_pos"),
        CheckConstraint("kcal > 0", name="activity_kcal_pos"),
        Index("activities_user_performed_idx", "user_id", "performed_at"),
    )
