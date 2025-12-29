"""
Entry point for the FastAPI application.

The application is intentionally minimal and only exposes a simple
health-check endpoint. All business-specific routes should be placed
into the `app.api` package in future iterations.
"""

from __future__ import annotations

from fastapi import FastAPI

from app.api.agent import router as agent_router
from app.config import settings


def create_app() -> FastAPI:
    """
    Create and configure the FastAPI application instance.

    This function can be extended later to include:
    - middleware;
    - routers from the `api` package;
    - startup/shutdown event handlers.
    """

    app = FastAPI(
        title="AI Agent Backend",
        version="0.1.0",
    )

    # Подключаем роутеры
    app.include_router(agent_router)

    @app.get("/health", tags=["system"])
    async def health_check() -> dict[str, str]:
        """
        Basic liveness probe endpoint.

        Returns static information confirming that the service is running.
        """

        return {
            "status": "ok",
            "database_url": settings.database_url_async,
        }

    return app


app = create_app()



