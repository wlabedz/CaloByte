from datetime import date

from fastapi import APIRouter, HTTPException, Response

from calobyte.core.db import DbSession
from calobyte.nutrition import age_on, daily_targets
from calobyte.users import service
from calobyte.users.auth import BearerToken, CurrentUser
from calobyte.users.schemas import AuthResponse, DailyTargets, LoginRequest, UserCreate, UserOut
from calobyte.users.sessions import create_session, delete_session

router = APIRouter(tags=["users"])


@router.post("/users", response_model=AuthResponse, status_code=201)
def create_user(data: UserCreate, db: DbSession):
    """Registration; the new account is logged in straight away."""
    try:
        user = service.register(db, data)
    except service.EmailTakenError:
        raise HTTPException(409, "Konto z tym adresem e-mail już istnieje.") from None
    return {"token": create_session(db, user), "user": user}


@router.post("/auth/login", response_model=AuthResponse)
def login(data: LoginRequest, db: DbSession):
    try:
        user = service.authenticate(db, data.email, data.password)
    except service.InvalidCredentialsError:
        # One message for an unknown e-mail and a wrong password, so accounts can't be probed.
        raise HTTPException(401, "Nieprawidłowy e-mail lub hasło.") from None
    return {"token": create_session(db, user), "user": user}


@router.post("/auth/logout", status_code=204)
def logout(token: BearerToken, db: DbSession):
    if token is not None:
        delete_session(db, token)
    return Response(status_code=204)


@router.get("/auth/me", response_model=UserOut)
def me(user: CurrentUser):
    return user


@router.get("/auth/me/targets", response_model=DailyTargets)
def my_targets(user: CurrentUser):
    return daily_targets(
        weight_kg=float(user.weight_kg),
        height_cm=float(user.height_cm),
        age=age_on(user.birth_date, date.today()),
        sex=user.sex.value,
        activity=user.activity.value,
    )
