"""Chạy app thật bằng uvicorn trong tiến trình con cho test log (QA-202).

Dùng: python -m tests.uvicorn_driver <chế_độ> <cổng>
- forced: thay register_user bằng hàm ném DataError chứa chuỗi bí mật giả.
- db_outage: không thay gì, DATABASE_URL trỏ tới cổng không có dịch vụ, nên kết nối thật bị từ chối.

Không import tests.conftest để tiến trình con không kéo theo pytest. Các hằng số dưới đây trùng với test.
"""

from __future__ import annotations

import sys

import uvicorn
from sqlalchemy.exc import DataError

from app.core.config import Settings, get_settings
from app.main import create_app
from app.services import auth as auth_service

LEAK_MARKER = "SECRET_HASH_MARKER"
LEAK_HASH = "$argon2id$v=19$m=65536,t=3,p=4$SALT$" + LEAK_MARKER
LEAK_EMAIL = "leak@example.com"
DRIVER_SECRET = "driver-only-secret-key-0123456789abcdefghijklmnop"
DRIVER_ORIGIN = "http://127.0.0.1:5173"
CLOSED_DB_URL = "postgresql+psycopg://iprm:mat-khau-driver-khong-duoc-lo@127.0.0.1:1/iprm"


def _leaky_register_user(*_args: object, **_kwargs: object) -> None:
    raise DataError(
        f"INSERT INTO users (email, password_hash) VALUES (%(email)s, %(password_hash)s) -- {LEAK_EMAIL}",
        {"email": LEAK_EMAIL, "password_hash": LEAK_HASH},
        Exception(f"DETAIL: Key (email)=({LEAK_EMAIL}) {LEAK_HASH}"),
    )


def main(argv: list[str]) -> int:
    mode, port = argv[0], int(argv[1])
    if mode == "forced":
        auth_service.register_user = _leaky_register_user  # type: ignore[assignment]
    elif mode != "db_outage":
        raise SystemExit(f"chế độ không hợp lệ: {mode}")
    settings = Settings(
        _env_file=None,
        secret_key=DRIVER_SECRET,
        database_url=CLOSED_DB_URL,
        cookie_secure=True,
        allowed_origins=DRIVER_ORIGIN,
    )
    app = create_app(settings)
    app.dependency_overrides[get_settings] = lambda: settings
    uvicorn.run(app, host="127.0.0.1", port=port, log_level="info", access_log=False)
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
