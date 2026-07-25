import logging
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.config import settings
from app.dependencies.db import create_db_and_tables
from app.middleware.app_secret import AppBackendSecretMiddleware
from app.routers.auth import router as auth_router
import app.routers.auth.endpoints  # noqa: F401 — registers route handlers

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s")
logger = logging.getLogger(__name__)

@asynccontextmanager
async def lifespan(_app: FastAPI):
    logger.info("Starting Doxxa Backend")
    if not settings.app_backend_secret:
        logger.warning("APP_BACKEND_SECRET is empty — X-App-Backend check is disabled")
    create_db_and_tables()
    yield
    logger.info("Stopping Doxxa Backend")

app = FastAPI(title="Doxxa Backend", lifespan=lifespan)

# Order matters: middleware added LAST is the outermost (runs first per request).
# We want CORS to wrap the secret check so OPTIONS preflights succeed.
app.add_middleware(AppBackendSecretMiddleware)
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_allow_origins,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(auth_router)