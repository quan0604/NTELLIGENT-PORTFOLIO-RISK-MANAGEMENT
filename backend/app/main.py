from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from typing import Literal

from fastapi import FastAPI
from pydantic import BaseModel

from app.api.v1.router import api_router
from app.core.config import Settings, check_secret_key_strength, get_settings
from app.core.errors import UnhandledErrorMiddleware, register_exception_handlers
from app.core.request_id import RequestIdMiddleware


class HealthResponse(BaseModel):
    status: Literal["ok"]


def create_app(settings: Settings | None = None) -> FastAPI:
    @asynccontextmanager
    async def lifespan(_app: FastAPI) -> AsyncIterator[None]:
        # Khóa yếu khi cookie Secure bật thì không khởi động (QA-103). Thiếu khóa thì vẫn khởi động,
        # các endpoint cần khóa sẽ báo lỗi rõ khi được gọi (test_config_app.py).
        current = settings if settings is not None else get_settings()
        if current.secret_key:
            check_secret_key_strength(current.secret_key, cookie_secure=current.cookie_secure)
        yield

    app = FastAPI(title="Intelligent Portfolio & Risk Management", lifespan=lifespan)
    # Middleware được thêm sau nằm ngoài. RequestIdMiddleware phải ngoài cùng để lỗi bắt được có request_id.
    app.add_middleware(UnhandledErrorMiddleware)
    app.add_middleware(RequestIdMiddleware)
    register_exception_handlers(app)
    app.include_router(api_router)

    # Health không cần DB và không cần SECRET_KEY (D20).
    @app.get("/api/v1/health", response_model=HealthResponse, tags=["system"])
    def health() -> HealthResponse:
        return HealthResponse(status="ok")

    return app


app = create_app()
