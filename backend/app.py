from typing import Annotated

from fastapi import Depends, FastAPI, HTTPException, Response
from fastapi.middleware.cors import CORSMiddleware
from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from auth import (
    BearerToken,
    CurrentUser,
    create_session,
    delete_session,
    hash_password,
    verify_password,
)
from chat import AIServiceError, run_chat
from db import get_db
from models import User
from routers import meals, products, recipes
from schemas import (
    AuthResponse,
    ChatRequest,
    ChatResponse,
    LoginRequest,
    UserCreate,
    UserOut,
)

DbSession = Annotated[Session, Depends(get_db)]

app = FastAPI()
app.include_router(products.router)
app.include_router(recipes.router)
app.include_router(meals.router)

app.add_middleware(
    CORSMiddleware,
    allow_origins=[
        "https://wlabedz.github.io", 
        "http://localhost:4200",  
    ],
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.get("/")
def home():
    return {"message": "/hello"}


@app.get("/hello")
def hello():
    return {"message": "Hello World!"}


@app.get("/health")
def health():
    return {"status": "ok"}


@app.post("/users", response_model=AuthResponse, status_code=201)
def create_user(data: UserCreate, db: DbSession):
    """Registration; the new account is logged in straight away."""
    user = User(
        **data.model_dump(exclude={"password"}), password_hash=hash_password(data.password)
    )
    db.add(user)
    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        raise HTTPException(409, "User with this email already exists") from None
    db.refresh(user)
    return AuthResponse(token=create_session(db, user), user=user)


@app.post("/auth/login", response_model=AuthResponse)
def login(data: LoginRequest, db: DbSession):
    user = db.scalar(select(User).where(func.lower(User.email) == data.email.lower()))
    # One message for an unknown e-mail and a wrong password, so accounts can't be probed.
    invalid = HTTPException(401, "Nieprawidłowy e-mail lub hasło.")
    if user is None:
        raise invalid
    if user.password_hash is None:
        # Accounts from before passwords: the first login sets the password.
        user.password_hash = hash_password(data.password)
        db.commit()
    elif not verify_password(data.password, user.password_hash):
        raise invalid
    return AuthResponse(token=create_session(db, user), user=user)


@app.post("/auth/logout", status_code=204)
def logout(token: BearerToken, db: DbSession):
    if token is not None:
        delete_session(db, token)
    return Response(status_code=204)


@app.get("/auth/me", response_model=UserOut)
def me(user: CurrentUser):
    return user


@app.post("/chat", response_model=ChatResponse)
def chat(data: ChatRequest, db: DbSession):
    try:
        message, recipes, interaction_id = run_chat(db, data.message, data.interaction_id)
    except AIServiceError:
        # Includes free-tier rate limits (429) and expired conversations.
        raise HTTPException(502, "AI service is unavailable") from None
    return ChatResponse(message=message, recipes=recipes, interaction_id=interaction_id)