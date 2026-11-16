"""Ký tự không hợp lệ trong chuỗi người dùng nhập (QA-201, QA-203, H2).

Quy tắc: từ chối C0 (U+0000 đến U+001F), C1 (U+007F đến U+009F), ký tự đảo chiều U+202A đến U+202E và
U+2066 đến U+2069, và surrogate U+D800 đến U+DFFF. Riêng description của danh mục cho phép \\t \\n \\r.
Kết quả: 422 validation_error với details[].code = "invalid_characters". Không bao giờ 500, không ghi DB.

Ca gửi JSON bằng json.dumps với ensure_ascii, để surrogate đi dưới dạng escape \\ud800 trong thân yêu cầu.
"""

from __future__ import annotations

import json
import uuid
from collections.abc import Callable
from pathlib import Path
from typing import Any

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import text
from sqlalchemy.orm import Session

from pydantic_core import PydanticCustomError

from app.core.config import Settings, get_settings
from app.main import create_app
from app.services import auth as auth_service
from tests.conftest import PASSWORD_A, TEST_ORIGIN, TEST_SECRET
from tests.contract import assert_matches_contract
from tests.helpers import csrf_headers, register_and_login

BAD_CHARACTERS = [
    "\u0000",
    "a\u0000b",
    "\u0001",
    "\x08",
    "\u007f",
    "\u0085",
    "\x9f",
    "\u202E",
    "\u202A",
    "\u2066",
    "\u2069",
    "\ud800",
    "\udfff",
]
ENUM_FIELDS = {
    "goal": "balanced_growth",
    "volatility_tolerance": "medium",
    "liquidity_need": "low",
    "investment_style": "passive",
}
# Tr\u01B0\u1EDDng enum tr\u1EA3 invalid_choice (Literal). Surrogate c\u00F3 th\u1EC3 tr\u1EA3 invalid_format. invalid_characters ch\u1EC9 d\u00E0nh cho v\u0103n b\u1EA3n t\u1EF1 do.
ENUM_CODES = {"invalid_choice", "invalid_format", "invalid_characters"}
MAU_DIR = Path(__file__).resolve().parents[2] / "docs" / "hop-dong" / "mau"
BASE_EMAIL = "ky-tu-{}@example.com"
ALLOWED_LAYOUT = ["\t", "\n", "\r\n"]
UNICODE_OK = ["Nguyễn Văn An", "Danh mục 📈 投資", "Tiếng Việt có dấu, emoji 🙂, 中文 한국어"]


def check_text_characters(value: str, *, allow_layout: bool = False) -> str:
    """Gọi hàm dùng chung ở app.schemas.common. Import trễ để lỗi import không che các ca khác."""
    from app.schemas.common import check_text_characters as shared_check

    return shared_check(value, allow_layout=allow_layout)


def _json_bytes(body: dict[str, Any]) -> bytes:
    # ensure_ascii giữ nguyên surrogate dưới dạng \ud800 trong thân yêu cầu. Đây là JSON hợp lệ về cú pháp.
    return json.dumps(body).encode("ascii")


def _post(client: TestClient, method: str, url: str, body: dict[str, Any], headers: dict[str, str]) -> Any:
    merged = {"Content-Type": "application/json", **headers}
    return client.request(method, url, content=_json_bytes(body), headers=merged)


def _details(response: Any) -> list[dict[str, str]]:
    return list(response.json()["error"]["details"])


def _assert_invalid_characters(response: Any, field: str) -> None:
    assert response.status_code == 422, response.text
    payload = response.json()["error"]
    assert payload["code"] == "validation_error"
    assert {"field": field, "code": "invalid_characters", "message": "Giá trị chứa ký tự không hợp lệ."} in _details(
        response
    ), payload
    assert response.status_code < 500


def _fail_if_called(name: str) -> Callable[..., Any]:
    def boom(*_args: object, **_kwargs: object) -> Any:
        raise AssertionError(f"Không được gọi {name} khi dữ liệu đã bị từ chối ở lớp schema")

    return boom


def _plain_client(url: str = "postgresql+psycopg://iprm:mat-khau-khong-dung@127.0.0.1:1/iprm") -> TestClient:
    """Ứng dụng thật không cần PostgreSQL cho ca bị từ chối ở schema (trước khi có truy vấn DB)."""
    app = create_app()
    settings = Settings(
        _env_file=None,
        secret_key=TEST_SECRET,
        database_url=url,
        cookie_secure=True,
        allowed_origins=TEST_ORIGIN,
    )
    app.dependency_overrides[get_settings] = lambda: settings
    return TestClient(app, base_url="https://testserver", raise_server_exceptions=False)


# ---------------------------------------------------------------- hàm dùng chung (không cần DB)


@pytest.mark.parametrize("bad", BAD_CHARACTERS)
def test_shared_check_rejects_each_forbidden_character(bad: str) -> None:
    with pytest.raises(PydanticCustomError) as info:
        check_text_characters("ab" + bad + "cd")
    assert info.value.type == "invalid_characters"


@pytest.mark.parametrize("allowed", ["\t", "\n", "\r", "\r\n"])
def test_shared_check_accepts_layout_only_when_allowed(allowed: str) -> None:
    text_value = "dòng" + allowed + "tiếp"
    assert check_text_characters(text_value, allow_layout=True) == text_value
    with pytest.raises(PydanticCustomError) as info:
        check_text_characters(text_value)
    assert info.value.type == "invalid_characters"


@pytest.mark.parametrize("value", UNICODE_OK + ["ăâđêôơư", "🚀🇻🇳", " nbsp", "a​b"])
def test_shared_check_keeps_normal_unicode(value: str) -> None:
    assert check_text_characters(value) == value


# ---------------------------------------------------------------- đăng ký và đăng nhập (không cần DB)


@pytest.mark.parametrize("field", ["email", "password", "display_name"])
@pytest.mark.parametrize("bad", BAD_CHARACTERS)
def test_register_rejects_invalid_characters_before_db(
    field: str, bad: str, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(auth_service, "register_user", _fail_if_called("register_user"))
    body: dict[str, Any] = {
        "email": BASE_EMAIL.format(uuid.uuid4().hex[:6]),
        "password": PASSWORD_A,
        "display_name": "Tên thử",
    }
    if field == "email":
        body["email"] = "ten" + bad + "@example.com"
    elif field == "password":
        body["password"] = PASSWORD_A + bad
    else:
        body["display_name"] = "Tên" + bad
    response = _post(_plain_client(), "POST", "/api/v1/auth/register", body, {"Origin": TEST_ORIGIN})
    _assert_invalid_characters(response, field)


@pytest.mark.parametrize("field", ["email", "password"])
@pytest.mark.parametrize("bad", BAD_CHARACTERS)
def test_login_rejects_invalid_characters_and_never_queries_db(
    field: str, bad: str, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(auth_service, "login", _fail_if_called("login"))
    body = {"email": "dang-nhap@example.com", "password": PASSWORD_A}
    if field == "email":
        body["email"] = "dang" + bad + "nhap@example.com"
    else:
        body["password"] = PASSWORD_A + bad
    response = _post(_plain_client(), "POST", "/api/v1/auth/login", body, {"Origin": TEST_ORIGIN})
    _assert_invalid_characters(response, field)


# ---------------------------------------------------------------- các thao tác cần phiên (PostgreSQL)


def _count(db: Session, table: str) -> int:
    return int(db.execute(text(f"select count(*) from {table}")).scalar_one())


@pytest.mark.postgres
@pytest.mark.parametrize("bad", BAD_CHARACTERS)
@pytest.mark.parametrize("field", ["name", "description"])
def test_create_portfolio_rejects_invalid_characters_and_writes_nothing(
    field: str, bad: str, new_client: Callable[..., TestClient], db_session: Session
) -> None:
    client = new_client()
    csrf = register_and_login(client, "danh-muc-ky-tu@example.com", PASSWORD_A)
    before = _count(db_session, "portfolios")
    body: dict[str, Any] = {"name": "Danh mục thử"}
    body[field] = ("mo ta" + bad) if field == "description" else ("Danh" + bad + "mục")
    response = _post(client, "POST", "/api/v1/portfolios", body, csrf_headers(csrf))
    _assert_invalid_characters(response, field)
    db_session.expire_all()
    assert _count(db_session, "portfolios") == before


@pytest.mark.postgres
@pytest.mark.parametrize("bad", BAD_CHARACTERS)
@pytest.mark.parametrize("field", ["name", "description"])
def test_update_portfolio_rejects_invalid_characters_and_keeps_old_values(
    field: str, bad: str, new_client: Callable[..., TestClient], db_session: Session
) -> None:
    client = new_client()
    csrf = register_and_login(client, "sua-danh-muc-ky-tu@example.com", PASSWORD_A)
    created = _post(client, "POST", "/api/v1/portfolios", {"name": "Gốc", "description": "Mô tả gốc"}, csrf_headers(csrf))
    assert created.status_code == 201, created.text
    pid = created.json()["id"]
    body = {field: ("mới" + bad) if field == "description" else ("Mới" + bad)}
    response = _post(client, "PATCH", f"/api/v1/portfolios/{pid}", body, csrf_headers(csrf))
    _assert_invalid_characters(response, field)
    db_session.expire_all()
    row = db_session.execute(text("select name, description from portfolios where id = :i"), {"i": uuid.UUID(pid)}).one()
    assert (row[0], row[1]) == ("Gốc", "Mô tả gốc")


@pytest.mark.postgres
@pytest.mark.parametrize("bad", BAD_CHARACTERS)
def test_put_risk_profile_rejects_invalid_characters_in_loss_tolerance(
    bad: str, new_client: Callable[..., TestClient], db_session: Session
) -> None:
    client = new_client()
    csrf = register_and_login(client, "ho-so-ky-tu@example.com", PASSWORD_A)
    body = {
        "goal": "balanced_growth",
        "horizon_years": 10,
        "volatility_tolerance": "medium",
        "loss_tolerance_pct": "20" + bad,
        "liquidity_need": "low",
        "investment_style": "passive",
    }
    before = _count(db_session, "risk_profiles")
    response = _post(client, "PUT", "/api/v1/profile/risk", body, csrf_headers(csrf))
    _assert_invalid_characters(response, "loss_tolerance_pct")
    db_session.expire_all()
    assert _count(db_session, "risk_profiles") == before


@pytest.mark.postgres
def test_invalid_portfolio_path_id_is_404_not_500(new_client: Callable[..., TestClient]) -> None:
    client = new_client()
    csrf = register_and_login(client, "duong-dan-ky-tu@example.com", PASSWORD_A)
    for raw in ["%00", "%01abc", "%C2%85", "%E2%80%AE"]:
        get_response = client.get(f"/api/v1/portfolios/{raw}")
        patch_response = client.request(
            "PATCH", f"/api/v1/portfolios/{raw}", json={"name": "Thử"}, headers=csrf_headers(csrf)
        )
        for response in (get_response, patch_response):
            assert response.status_code == 404, (raw, response.text)
            assert response.json()["error"]["code"] == "not_found"


# ---------------------------------------------------------------- ca hợp lệ vẫn được nhận (PostgreSQL)


@pytest.mark.postgres
@pytest.mark.parametrize("layout", ALLOWED_LAYOUT)
def test_description_allows_tab_and_newlines(layout: str, new_client: Callable[..., TestClient]) -> None:
    client = new_client()
    csrf = register_and_login(client, "mo-ta-xuong-dong@example.com", PASSWORD_A)
    response = _post(
        client,
        "POST",
        "/api/v1/portfolios",
        {"name": "Xuống dòng", "description": "dòng một" + layout + "dòng hai"},
        csrf_headers(csrf),
    )
    assert response.status_code == 201, response.text
    assert response.json()["description"] == "dòng một" + layout + "dòng hai"


@pytest.mark.postgres
@pytest.mark.parametrize("layout", ALLOWED_LAYOUT)
def test_description_of_only_layout_is_201_and_null(layout: str, new_client: Callable[..., TestClient]) -> None:
    client = new_client()
    csrf = register_and_login(client, "mo-ta-chi-xuong-dong@example.com", PASSWORD_A)
    response = _post(client, "POST", "/api/v1/portfolios", {"name": "Trống", "description": layout}, csrf_headers(csrf))
    assert response.status_code == 201, response.text
    assert response.json()["description"] is None


@pytest.mark.postgres
def test_normal_unicode_is_accepted_everywhere(new_client: Callable[..., TestClient]) -> None:
    client = new_client()
    csrf = register_and_login(client, "unicode-binh-thuong@example.com", PASSWORD_A)
    created = _post(
        client,
        "POST",
        "/api/v1/portfolios",
        {"name": UNICODE_OK[1], "description": UNICODE_OK[2]},
        csrf_headers(csrf),
    )
    assert created.status_code == 201, created.text
    assert created.json()["name"] == UNICODE_OK[1]
    assert created.json()["description"] == UNICODE_OK[2]

    registered = _post(
        new_client(),
        "POST",
        "/api/v1/auth/register",
        {"email": "ten-dep@example.com", "password": PASSWORD_A, "display_name": UNICODE_OK[0]},
        {"Origin": TEST_ORIGIN},
    )
    assert registered.status_code == 201, registered.text
    assert registered.json()["user"]["display_name"] == UNICODE_OK[0]


# ---------------------------------------------------------------- trường enum của hồ sơ rủi ro (PostgreSQL, QA vòng 4 K2)


def _risk_body(**overrides: str) -> dict[str, Any]:
    body: dict[str, Any] = {
        "goal": "balanced_growth",
        "horizon_years": 10,
        "volatility_tolerance": "medium",
        "loss_tolerance_pct": "20",
        "liquidity_need": "low",
        "investment_style": "passive",
    }
    body.update(overrides)
    return body


@pytest.mark.postgres
@pytest.mark.parametrize("bad", BAD_CHARACTERS)
@pytest.mark.parametrize("field", list(ENUM_FIELDS))
def test_put_risk_profile_enum_field_rejects_invalid_characters_and_keeps_data(
    field: str, bad: str, new_client: Callable[..., TestClient], db_session: Session
) -> None:
    client = new_client()
    csrf = register_and_login(client, f"ho-so-enum-{field}@example.com", PASSWORD_A)
    first = _post(client, "PUT", "/api/v1/profile/risk", _risk_body(), csrf_headers(csrf))
    assert first.status_code in (200, 201), first.text
    db_session.expire_all()
    rows_before = _count(db_session, "risk_profiles")
    old_read = client.get("/api/v1/profile/risk")
    assert old_read.status_code == 200, old_read.text

    response = _post(
        client,
        "PUT",
        "/api/v1/profile/risk",
        _risk_body(**{field: ENUM_FIELDS[field] + bad}),
        csrf_headers(csrf),
    )
    assert response.status_code == 422, response.text
    assert response.status_code < 500
    payload = response.json()["error"]
    assert payload["code"] == "validation_error"
    matching = [d for d in _details(response) if d["field"] == field]
    assert matching, payload
    assert all(d["code"] in ENUM_CODES for d in matching), payload
    # Đã kiểm: surrogate cho string_unicode, ánh xạ thành invalid_format. Ký tự khác cho literal_error, thành invalid_choice.
    expected_code = "invalid_format" if bad in ("\ud800", "\udfff") else "invalid_choice"
    assert all(d["code"] == expected_code for d in matching), payload

    db_session.expire_all()
    assert _count(db_session, "risk_profiles") == rows_before
    assert client.get("/api/v1/profile/risk").json() == old_read.json()


# ---------------------------------------------------------------- phản hồi 422 sống khớp hợp đồng và ví dụ mẫu (QA vòng 4 K3)


def _mau_example(name: str) -> dict[str, Any]:
    data = json.loads((MAU_DIR / "danh-muc.json").read_text(encoding="utf-8"))
    for example in data["examples"]:
        if example["name"] == name:
            return dict(example)
    raise KeyError(name)


def test_live_register_422_with_nul_in_display_name_matches_contract(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(auth_service, "register_user", _fail_if_called("register_user"))
    body = {"email": "hop-dong-ky-tu@example.com", "password": PASSWORD_A, "display_name": "Tên\u0000"}
    response = _post(_plain_client(), "POST", "/api/v1/auth/register", body, {"Origin": TEST_ORIGIN})
    assert response.status_code == 422, response.text
    assert_matches_contract("registerUser", 422, response)
    assert _details(response)[0]["code"] == "invalid_characters"


@pytest.mark.postgres
def test_live_portfolio_422_with_control_char_matches_contract_and_mau_example(
    new_client: Callable[..., TestClient],
) -> None:
    client = new_client()
    csrf = register_and_login(client, "hop-dong-danh-muc-ky-tu@example.com", PASSWORD_A)
    response = _post(client, "POST", "/api/v1/portfolios", {"name": "Danh\x01mục"}, csrf_headers(csrf))
    assert response.status_code == 422, response.text
    assert_matches_contract("createPortfolio", 422, response)
    assert _details(response)[0]["code"] == "invalid_characters"

    example = _mau_example("Tạo danh mục có ký tự điều khiển trong tên")
    assert example["status"] == 422
    sent = _post(client, "POST", "/api/v1/portfolios", example["request"], csrf_headers(csrf))
    assert sent.status_code == example["status"]
    expected = example["response"]["error"]
    actual = sent.json()["error"]
    assert set(actual) == set(expected)
    assert actual["code"] == expected["code"]
    assert actual["message"] == expected["message"]
    assert actual["details"] == expected["details"]
