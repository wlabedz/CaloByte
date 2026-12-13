import logging

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from sqlalchemy.exc import DataError

from calobyte.activities import router as activities_router
from calobyte.catalog import products_router, recipes_router
from calobyte.chat import router as chat_router
from calobyte.meals import router as meals_router
from calobyte.users import router as users_router

logger = logging.getLogger(__name__)

app = FastAPI()
app.include_router(users_router.router)
app.include_router(products_router.router)
app.include_router(recipes_router.router)
app.include_router(meals_router.router)
app.include_router(activities_router.router)
app.include_router(chat_router.router)

app.add_middleware(
    CORSMiddleware,
    allow_origins=[
        "https://wlabedz.github.io",
        "http://localhost:4200",
    ],
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.exception_handler(DataError)
def value_out_of_range(request: Request, error: DataError):
    logger.warning("Database rejected a value", exc_info=error)
    return JSONResponse({"detail": "Podane wartości są poza dozwolonym zakresem."}, status_code=422)


@app.get("/")
def home():
    return {"message": "/hello"}


@app.get("/hello")
def hello():
    return {"message": "Hello World!"}


@app.get("/health")
def health():
    return {"status": "ok"}
