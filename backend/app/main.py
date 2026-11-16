from typing import Literal

from fastapi import FastAPI
from pydantic import BaseModel

from app.api.v1.router import api_router
from app.core.errors import register_exception_handlers
from app.core.request_id import RequestIdMiddleware


class HealthResponse(BaseModel):
    status: Literal["ok"]


def create_app() -> FastAPI:
    app = FastAPI(title="Intelligent Portfolio & Risk Management")
    app.add_middleware(RequestIdMiddleware)
    register_exception_handlers(app)
    app.include_router(api_router)

    # Health không cần DB và không cần SECRET_KEY (D20).
    @app.get("/api/v1/health", response_model=HealthResponse, tags=["system"])
    def health() -> HealthResponse:
        return HealthResponse(status="ok")

    return app


app = create_app()
