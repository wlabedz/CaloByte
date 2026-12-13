import uuid
from decimal import Decimal

from sqlalchemy.orm import Session

from calobyte.activities.models import Activity, ActivityType
from calobyte.activities.schemas import ActivityIn, ActivityRate

# Typical intensity in MET (1 MET = 1 kcal per kg per hour), rounded from the
# Compendium of Physical Activities.
_MET = {
    ActivityType.walking: 3.5,
    ActivityType.running: 8.3,
    ActivityType.cycling: 7.5,
    ActivityType.swimming: 5.8,
    ActivityType.strength: 3.5,
    ActivityType.yoga: 2.5,
    ActivityType.football: 7.0,
    ActivityType.other: 4.0,
}


def kcal_rates(weight_kg: float) -> list[ActivityRate]:
    """Estimated kcal per minute for each type.

    One MET is subtracted: energy burned at rest is already in the daily goal.
    """
    return [
        ActivityRate(activity_type=kind, kcal_per_min=round((met - 1) * weight_kg / 60, 3))
        for kind, met in _MET.items()
    ]


def create_activity(db: Session, user_id: uuid.UUID, data: ActivityIn) -> Activity:
    activity = Activity(
        user_id=user_id,
        activity_type=data.activity_type,
        duration_min=data.duration_min,
        kcal=Decimal(str(data.kcal)),
        performed_at=data.performed_at,
    )
    db.add(activity)
    db.commit()
    db.refresh(activity)
    return activity
