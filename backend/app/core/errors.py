"""Hình dạng lỗi thống nhất theo hợp đồng (D16).

Mọi lỗi trả về: {"error": {"code", "message", "details": [{"field", "code", "message"}], "request_id"}}.
Lỗi 429 thêm error.retry_after_seconds và header Retry-After.
Log chỉ ghi loại lỗi và request_id, không ghi thông điệp của ngoại lệ, vì thông điệp SQLAlchemy
có thể chứa tham số câu lệnh (kể cả hash mật khẩu).
"""

from __future__ import annotations

import logging
from collections.abc import MutableMapping
from typing import Any

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from starlette.exceptions import HTTPException as StarletteHTTPException

from app.core.config import ConfigurationError
from app.core.request_id import (
    REQUEST_ID_HEADER,
    REQUEST_ID_SCOPE_KEY,
    ASGIApp,
    Receive,
    Scope,
    Send,
    request_id_of,
)

logger = logging.getLogger("app.errors")

GENERIC_ERROR_MESSAGE = "Lỗi nội bộ. Vui lòng thử lại sau."


class ApiError(Exception):
    """Lỗi nghiệp vụ có mã ổn định. Router và service ném lỗi này, handler đổi thành JSON."""

    def __init__(
        self,
        status_code: int,
        code: str,
        message: str,
        *,
        details: list[dict[str, Any]] | None = None,
        retry_after_seconds: int | None = None,
    ) -> None:
        super().__init__(code)
        self.status_code = status_code
        self.code = code
        self.message = message
        self.details = details or []
        self.retry_after_seconds = retry_after_seconds


def field_detail(field: str, code: str, message: str) -> dict[str, str]:
    return {"field": field, "code": code, "message": message}


def error_body(
    code: str,
    message: str,
    request_id: str,
    details: list[dict[str, Any]] | None = None,
    retry_after_seconds: int | None = None,
) -> dict[str, Any]:
    error: dict[str, Any] = {
        "code": code,
        "message": message,
        "details": details or [],
        "request_id": request_id,
    }
    if retry_after_seconds is not None:
        error["retry_after_seconds"] = retry_after_seconds
    return {"error": error}


# Thông điệp tiếng Việt theo (trường, mã). Khớp các ví dụ trong docs/hop-dong/mau/.
FIELD_MESSAGES: dict[tuple[str, str], str] = {
    ("email", "invalid_format"): "Email không đúng định dạng.",
    ("phone", "invalid_format"): "Số điện thoại di động Việt Nam không hợp lệ (ví dụ: 0912345678 hoặc +84912345678).",
    ("sms_code", "invalid_format"): "Mã xác minh SMS phải gồm đúng 6 chữ số.",
    ("email_code", "invalid_format"): "Mã xác minh email phải gồm đúng 6 chữ số.",
    ("challenge_id", "invalid_format"): "Mã yêu cầu xác minh không hợp lệ.",
    ("password", "too_short"): "Mật khẩu cần tối thiểu 10 ký tự.",
    ("password", "too_long"): "Mật khẩu tối đa 128 ký tự.",
    ("password", "same_as_email"): "Mật khẩu không được trùng email.",
    ("limit", "out_of_range"): "Giới hạn từ 1 đến 100.",  # GET /admin/price-sync-runs (mẫu dinh-gia.json)
    ("display_name", "too_long"): "Tên hiển thị tối đa 100 ký tự.",
    ("display_name", "invalid_format"): "Tên hiển thị không được để trống.",
    ("name", "required"): "Tên danh mục là bắt buộc.",
    ("name", "too_long"): "Tên danh mục tối đa 100 ký tự.",
    ("description", "too_long"): "Mô tả tối đa 500 ký tự.",
    ("horizon_years", "out_of_range"): "Thời hạn đầu tư từ 1 đến 50 năm.",
    ("loss_tolerance_pct", "out_of_range"): "Mức tổn thất chấp nhận từ 0 đến 100.",
    ("loss_tolerance_pct", "invalid_format"): "Mức tổn thất chấp nhận là một số, ví dụ 20.00.",
    ("body", "required"): "Cần ít nhất một trường để sửa.",
    ("quantity", "too_many_decimals"): "Số lượng tối đa 6 chữ số sau dấu thập phân.",
    ("price", "too_many_decimals"): "Đơn giá tối đa 4 chữ số sau dấu thập phân.",
    ("amount", "too_many_decimals"): "Số tiền tối đa 2 chữ số sau dấu thập phân.",
    ("fee", "too_many_decimals"): "Phí tối đa 2 chữ số sau dấu thập phân.",
    ("symbol", "unknown_symbol"): "Mã chứng khoán không có trong danh mục.",
    ("trade_date", "in_future"): "Ngày giao dịch không được sau hôm nay theo giờ New York.",
    ("trade_date", "non_trading_session"): "Lệnh mua hoặc bán chỉ nhận trong phiên giao dịch.",
}

GENERIC_MESSAGES: dict[str, str] = {
    "required": "Trường này là bắt buộc.",
    "invalid_format": "Giá trị không đúng định dạng.",
    "too_short": "Giá trị quá ngắn.",
    "too_long": "Giá trị quá dài.",
    "out_of_range": "Giá trị ngoài khoảng cho phép.",
    "invalid_choice": "Lựa chọn không hợp lệ.",
    "unknown_field": "Trường này không được phép.",
    "invalid_characters": "Giá trị chứa ký tự không hợp lệ.",
    "too_many_decimals": "Giá trị có quá nhiều chữ số sau dấu thập phân.",
    "unknown_symbol": "Mã chứng khoán không có trong danh mục.",
    "in_future": "Ngày không được sau hôm nay theo giờ New York.",
    "non_trading_session": "Ngày này không phải phiên giao dịch.",
}

# Loại lỗi của Pydantic (hoặc PydanticCustomError) sang mã chi tiết của hợp đồng.
PYDANTIC_CODES: dict[str, str] = {
    "missing": "required",
    "required": "required",
    "string_too_short": "too_short",
    "too_short": "too_short",
    "string_too_long": "too_long",
    "too_long": "too_long",
    "greater_than_equal": "out_of_range",
    "less_than_equal": "out_of_range",
    "greater_than": "out_of_range",
    "less_than": "out_of_range",
    "out_of_range": "out_of_range",
    "same_as_email": "same_as_email",
    "extra_forbidden": "unknown_field",
    "literal_error": "invalid_choice",
    "enum": "invalid_choice",
    "invalid_characters": "invalid_characters",
    "too_many_decimals": "too_many_decimals",
    "unknown_symbol": "unknown_symbol",
    "in_future": "in_future",
    "non_trading_session": "non_trading_session",
}


_UNION_TAGS = frozenset({"v1", "v2"})  # nhãn của thân POST /transactions (v1 hoặc v2), không phải tên trường


def _field_of(loc: tuple[Any, ...]) -> str:
    # Tham số truy vấn và header (limit, as_of, Idempotency-Key) báo đúng tên trường.
    if len(loc) >= 2 and loc[0] == "body" and loc[1] in _UNION_TAGS:
        loc = (loc[0], *loc[2:])
    if len(loc) >= 2 and loc[0] in ("body", "query", "header") and isinstance(loc[1], str):
        return loc[1]
    return "body"


def map_validation_error(err: dict[str, Any]) -> dict[str, str]:
    field = _field_of(tuple(err.get("loc", ())))
    err_type = str(err.get("type", ""))
    raw_input = err.get("input")
    if err_type in ("string_too_short", "too_short") and isinstance(raw_input, str) and not raw_input.strip():
        code = "required"
    else:
        code = PYDANTIC_CODES.get(err_type, "invalid_format")
    message = FIELD_MESSAGES.get((field, code)) or GENERIC_MESSAGES.get(code, "Giá trị không hợp lệ.")
    return field_detail(field, code, message)


def _json(
    status_code: int,
    body: dict[str, Any],
    request_id: str,
    headers: dict[str, str] | None = None,
) -> JSONResponse:
    merged = {REQUEST_ID_HEADER: request_id}
    if headers:
        merged.update(headers)
    return JSONResponse(status_code=status_code, content=body, headers=merged)


async def _handle_api_error(request: Request, exc: ApiError) -> JSONResponse:
    rid = request_id_of(request)
    headers = None
    if exc.retry_after_seconds is not None:
        headers = {"Retry-After": str(exc.retry_after_seconds)}
    body = error_body(exc.code, exc.message, rid, exc.details, exc.retry_after_seconds)
    return _json(exc.status_code, body, rid, headers)


async def _handle_validation_error(request: Request, exc: RequestValidationError) -> JSONResponse:
    rid = request_id_of(request)
    details = [map_validation_error(dict(err)) for err in exc.errors()]
    body = error_body("validation_error", "Dữ liệu không hợp lệ.", rid, details)
    return _json(422, body, rid)


_HTTP_CODES = {404: "not_found", 405: "method_not_allowed"}
_HTTP_MESSAGES = {404: "Không tìm thấy tài nguyên.", 405: "Phương thức không được hỗ trợ."}


async def _handle_http_exception(request: Request, exc: StarletteHTTPException) -> JSONResponse:
    rid = request_id_of(request)
    code = _HTTP_CODES.get(exc.status_code, "http_error")
    message = _HTTP_MESSAGES.get(exc.status_code, "Yêu cầu không hợp lệ.")
    return _json(exc.status_code, error_body(code, message, rid), rid, dict(exc.headers or {}))


async def _handle_configuration_error(request: Request, exc: ConfigurationError) -> JSONResponse:
    rid = request_id_of(request)
    logger.error("Thiếu cấu hình (request_id=%s): %s", rid, exc)
    return _json(500, error_body("internal_error", GENERIC_ERROR_MESSAGE, rid), rid)


class UnhandledErrorMiddleware:
    """Bắt mọi lỗi không lường trước còn lại trong ứng dụng và trả 500 internal_error (QA-202).

    Đặt BÊN TRONG RequestIdMiddleware và BÊN TRONG ServerErrorMiddleware. Lỗi bắt ở đây không bao giờ tới
    ServerErrorMiddleware, nên không bị ném lại và uvicorn không in traceback kèm tham số SQL.
    Log chỉ ghi loại lỗi, request_id, phương thức và đường dẫn. Không ghi chuỗi truy vấn, thân yêu cầu,
    thông điệp của ngoại lệ hay traceback.
    """

    def __init__(self, app: ASGIApp) -> None:
        self.app = app

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] != "http":
            await self.app(scope, receive, send)
            return

        response_started = False

        async def tracking_send(message: MutableMapping[str, Any]) -> None:
            nonlocal response_started
            if message["type"] == "http.response.start":
                response_started = True
            await send(message)

        try:
            await self.app(scope, receive, tracking_send)
        except Exception as exc:
            rid = str(scope.get(REQUEST_ID_SCOPE_KEY, "req_unknown"))
            logger.error(
                "Lỗi không lường trước (request_id=%s, loại=%s, phương_thức=%s, đường_dẫn=%s)",
                rid,
                type(exc).__name__,
                scope.get("method"),
                scope.get("path"),
            )
            if response_started:
                # Phản hồi đã gửi một phần thì không thể đổi thành 500. Chỉ đóng kết nối, không ném lại.
                return
            response = _json(500, error_body("internal_error", GENERIC_ERROR_MESSAGE, rid), rid)
            await response(scope, receive, send)


def register_exception_handlers(app: FastAPI) -> None:
    app.add_exception_handler(ApiError, _handle_api_error)  # type: ignore[arg-type]
    app.add_exception_handler(RequestValidationError, _handle_validation_error)  # type: ignore[arg-type]
    app.add_exception_handler(StarletteHTTPException, _handle_http_exception)  # type: ignore[arg-type]
    app.add_exception_handler(ConfigurationError, _handle_configuration_error)  # type: ignore[arg-type]
    # Không đăng ký handler cho Exception: lỗi không lường trước do UnhandledErrorMiddleware xử lý.
