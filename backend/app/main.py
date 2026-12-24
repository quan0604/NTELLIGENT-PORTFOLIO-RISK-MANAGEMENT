import logging
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from typing import Literal

from fastapi import FastAPI
from pydantic import BaseModel

from app.api.v1.router import api_router
from app.core.config import Settings, check_startup_configuration, get_settings
from app.core.errors import UnhandledErrorMiddleware, register_exception_handlers
from app.core.request_id import RequestIdMiddleware
from app.core.version import API_VERSION


class AccessLogQueryFilter(logging.Filter):
    """Bỏ query string khỏi mọi bản ghi access log của Uvicorn (SEC-02).

    Query có thể chứa token OAuth, mã đặt lại mật khẩu hoặc dấu thử. Chỉ giữ phương thức, đường dẫn,
    mã trạng thái; thân yêu cầu và header không bao giờ được Uvicorn ghi.
    """
    def filter(self, record: logging.LogRecord) -> bool:
        args = record.args
        if isinstance(args, tuple) and len(args) == 5 and isinstance(args[2], str):
            record.args = (args[0], args[1], args[2].partition('?')[0], args[3], args[4])
        return True


_access_logger = logging.getLogger('uvicorn.access')
if not any(isinstance(f, AccessLogQueryFilter) for f in _access_logger.filters):
    _access_logger.addFilter(AccessLogQueryFilter())


class HealthResponse(BaseModel):
    status: Literal["ok"]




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
    current_settings = settings if settings is not None else get_settings()
    app.add_middleware(UnhandledErrorMiddleware)
    app.add_middleware(
        RequestIdMiddleware,
        trust_incoming_header=current_settings.trust_request_id_header,
    )
    register_exception_handlers(app)
    app.include_router(api_router)

    # Health không cần DB và không cần SECRET_KEY (D20).
    @app.get("/api/v1/health", response_model=HealthResponse, tags=["system"])
    def health() -> HealthResponse:
        return HealthResponse(status="ok")

    return app


app = create_app()
