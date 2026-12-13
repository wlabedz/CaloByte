import uuid
from datetime import datetime
from typing import Annotated

from fastapi import APIRouter, HTTPException, Query, Response
from sqlalchemy import select

from calobyte.activities import service
from calobyte.activities.models import Activity
from calobyte.activities.schemas import ActivityIn, ActivityOut, ActivityRate
from calobyte.core.db import DbSession
from calobyte.users.auth import CurrentUser

router = APIRouter(tags=["activities"])


@router.get("/activities", response_model=list[ActivityOut])
def list_activities(
    user: CurrentUser,
    db: DbSession,
    date_from: Annotated[datetime | None, Query(alias="from")] = None,
    date_to: Annotated[datetime | None, Query(alias="to")] = None,
):
    """Activities of the logged-in user, oldest first; `from` inclusive, `to` exclusive."""
    stmt = select(Activity).where(Activity.user_id == user.id).order_by(Activity.performed_at)
    if date_from is not None:
        stmt = stmt.where(Activity.performed_at >= date_from)
    if date_to is not None:
        stmt = stmt.where(Activity.performed_at < date_to)
    return db.scalars(stmt).all()


@router.get("/activities/rates", response_model=list[ActivityRate])
def activity_rates(user: CurrentUser):
    """Kcal per minute for the user's weight, so the form can suggest a value."""
    return service.kcal_rates(float(user.weight_kg))


@router.post("/activities", response_model=ActivityOut, status_code=201)
def create_activity(data: ActivityIn, user: CurrentUser, db: DbSession):
    return service.create_activity(db, user.id, data)


@router.delete("/activities/{activity_id}", status_code=204)
def delete_activity(activity_id: uuid.UUID, user: CurrentUser, db: DbSession):
    activity = db.get(Activity, activity_id)
    # Someone else's activity looks the same as a missing one, so ids can't be probed.
    if activity is None or activity.user_id != user.id:
        raise HTTPException(404, "Nie znaleziono aktywności.")
    db.delete(activity)
    db.commit()
    return Response(status_code=204)
