from contextlib import asynccontextmanager
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.middleware.gzip import GZipMiddleware
from app.core.config import settings
from app.core.database import engine, Base, SessionLocal
from app.core.exceptions import register_exception_handlers
from app.core.middleware import RequestContextMiddleware
from app.core.init_db import seed_initial_data
import app.models  # Ensures all model tables are registered with Base metadata
from app.api.v1.router import api_router


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Application lifespan context manager: handles startup and shutdown logic."""
    # Create all database tables on startup if they do not exist
    Base.metadata.create_all(bind=engine)
    db = SessionLocal()
    try:
        seed_initial_data(db)
    finally:
        db.close()
    print(f"[*] {settings.PROJECT_NAME} initialized database and seeded demo records successfully.")
    if settings.ENVIRONMENT.lower() == "production" and "replace-with" in settings.SECRET_KEY:
        print("[!] WARNING: Using default SECRET_KEY in production! Set SECRET_KEY in environment before public deployment.")
    yield
    print(f"[*] {settings.PROJECT_NAME} shutting down cleanly.")


app = FastAPI(
    title=settings.PROJECT_NAME,
    description="Intelligent Personal Finance Assistant API — FinWise AI",
    version="1.0.0",
    lifespan=lifespan,
    docs_url="/docs",
    redoc_url="/redoc",
)

# Middleware pipeline: Compression, Observability & CORS
app.add_middleware(GZipMiddleware, minimum_size=500)
app.add_middleware(RequestContextMiddleware)
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.CORS_ORIGINS,
    allow_origin_regex=r"^https?://(localhost|127\.0\.0\.1)(:\d+)?$|^https://[a-zA-Z0-9-]+\.onrender\.com$",
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
    expose_headers=["X-Request-ID", "X-Process-Time-Ms"],
)

# Register unified domain exception handlers
register_exception_handlers(app)

# Mount API routers
app.include_router(api_router, prefix=settings.API_V1_STR)

# Also expose health endpoint at root /health for simple monitoring
from app.api.v1.endpoints.health import router as health_router
app.include_router(health_router, tags=["Health & Status"])


@app.get("/", summary="Root Status Endpoint")
def root():
    return {
        "message": "Welcome to FinWise AI — Intelligent Personal Finance Platform",
        "docs": "/docs",
        "health": f"{settings.API_V1_STR}/health",
        "version": "1.0.0",
    }
