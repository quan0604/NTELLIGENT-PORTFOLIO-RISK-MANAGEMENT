from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from typing import Literal

from fastapi import FastAPI
from pydantic import BaseModel

from app.api.v1.router import api_router
from app.core.config import Settings, check_startup_configuration, get_settings
from app.core.errors import UnhandledErrorMiddleware, register_exception_handlers
from app.core.request_id import RequestIdMiddleware


class HealthResponse(BaseModel):
    status: Literal["ok"]


# Khớp info.version của docs/hop-dong/openapi.yaml (hợp đồng hiện hành). Đổi khi hợp đồng đổi.
API_VERSION = "0.1.0-t02"


def create_app(settings: Settings | None = None) -> FastAPI:
    @asynccontextmanager
    async def lifespan(_app: FastAPI) -> AsyncIterator[None]:
        # Khóa yếu khi cookie Secure bật (QA-103), hoặc có DATABASE_URL mà thiếu SECRET_KEY (QA-204),
        # thì không khởi động. Thiếu cả hai thì vẫn chạy chế độ chỉ có /health (test_config_app.py).
        current = settings if settings is not None else get_settings()
        check_startup_configuration(current)
        yield

    app = FastAPI(title="Intelligent Portfolio & Risk Management", version=API_VERSION, lifespan=lifespan)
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
