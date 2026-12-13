from datetime import UTC, datetime
from uuid import UUID

from pydantic import AwareDatetime, BaseModel, ConfigDict, Field

from calobyte.activities.models import ActivityType

MIN_PERFORMED_AT = datetime(2000, 1, 1, tzinfo=UTC)
MAX_PERFORMED_AT = datetime(2100, 1, 1, tzinfo=UTC)


class ActivityIn(BaseModel):
    activity_type: ActivityType
    duration_min: int = Field(ge=1, le=1440)
    kcal: float = Field(ge=1, le=10000)
    # Must carry a time zone, so the activity lands on the right day.
    performed_at: AwareDatetime = Field(ge=MIN_PERFORMED_AT, lt=MAX_PERFORMED_AT)


class ActivityOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    user_id: UUID
    activity_type: ActivityType
    duration_min: int
    kcal: float
    performed_at: datetime


class ActivityRate(BaseModel):
    activity_type: ActivityType
    kcal_per_min: float
