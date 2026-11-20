"""Điểm vào riêng cho harness nguồn giá giả lập T18 (chỉ dùng trong kiểm thử).

Chạy bằng tệp chồng ``deploy/compose.t18-stub.yaml``::

    docker compose -f compose.yaml -f compose.t18-stub.yaml up -d

Ứng dụng dùng đúng ``create_app()`` của sản phẩm, chỉ thay dependency ``provider_hooks`` của
``app.api.v1.admin`` bằng transport giả lập. Điểm vào sản phẩm ``app.main:app`` không import mô-đun này.

Từ chối khởi động (mã thoát 2, thông báo rõ) nếu thiếu ``IPRM_PROVIDER_STUB=t18`` hoặc
``TWELVE_DATA_API_KEY`` không bắt đầu bằng ``stub-``. Thông báo không in giá trị khóa.
"""

from __future__ import annotations

import os
import sys

from app.api.v1.admin import provider_hooks
from app.main import create_app
from app.services.price_sync import ProviderHooks
from app.testing.stub_provider import StubTransport, no_sleep

REQUIRED_FLAG = "IPRM_PROVIDER_STUB"
REQUIRED_FLAG_VALUE = "t18"
FAKE_KEY_PREFIX = "stub-"


def _refuse(reason: str) -> None:
    print(f"Từ chối khởi động ứng dụng giả lập T18: {reason}", file=sys.stderr)
    raise SystemExit(2)


def build_app():  # type: ignore[no-untyped-def]
    """Tạo ứng dụng giả lập. Tách khỏi import để kiểm thử được phần từ chối khởi động."""
    if os.getenv(REQUIRED_FLAG) != REQUIRED_FLAG_VALUE:
        _refuse(f"thiếu {REQUIRED_FLAG}={REQUIRED_FLAG_VALUE}.")
    key = os.getenv("TWELVE_DATA_API_KEY", "").strip()
    if not key.startswith(FAKE_KEY_PREFIX):
        _refuse(f"TWELVE_DATA_API_KEY phải bắt đầu bằng '{FAKE_KEY_PREFIX}' (khóa giả, không dùng khóa thật).")

    app = create_app()
    app.dependency_overrides[provider_hooks] = lambda: ProviderHooks(
        transport=StubTransport(), sleeper=no_sleep
    )
    return app


app = build_app()
