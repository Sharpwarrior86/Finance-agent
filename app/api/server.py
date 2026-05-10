"""
FastAPI application setup.

Configures the FastAPI app with CORS, routers, startup events,
and error handlers.
"""

import logging
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.api.routes import router
from app.models.database import init_database
from app.utils.config import get_settings

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s | %(levelname)-8s | %(name)s | %(message)s",
    datefmt="%Y-%m-%d %H:%M:%S",
)
logger = logging.getLogger(__name__)


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Application lifespan — startup and shutdown events."""
    # Startup
    logger.info("Initializing database...")
    init_database()
    logger.info("Database initialized successfully")
    logger.info("Finance Follow-Up Email Agent API is ready")

    yield

    # Shutdown
    logger.info("Shutting down...")


def create_app() -> FastAPI:
    """Create and configure the FastAPI application."""
    settings = get_settings()

    app = FastAPI(
        title="AI Finance Credit Follow-Up Email Agent",
        description=(
            "Intelligent workflow automation for overdue invoice follow-ups. "
            "Generates personalized, tone-escalated payment reminder emails "
            "using AI and maintains a complete audit trail."
        ),
        version="1.0.0",
        lifespan=lifespan,
    )

    # CORS middleware (for Streamlit dashboard)
    app.add_middleware(
        CORSMiddleware,
        allow_origins=["*"],
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    # Register routes
    app.include_router(router, prefix="/api")

    return app


# Create the app instance
app = create_app()
