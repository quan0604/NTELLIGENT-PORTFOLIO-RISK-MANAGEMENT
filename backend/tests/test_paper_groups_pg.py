"""V2B3 · E8 trên PostgreSQL: nhóm giao dịch giấy, tham gia bằng mã, quyền xem.

Kiểm: tạo nhóm sinh danh mục `paper` gắn nhóm, tham gia idempotent, mã sai và nhóm đã kết thúc, người ngoài nhóm
không đọc được danh mục giấy (404), giới hạn số nhóm. Chưa có số dư ban đầu, bảng xếp hạng hay lệnh giấy (T31/T32).
"""

from __future__ import annotations

import re
from collections.abc import Callable
from datetime import UTC, datetime
from typing import Any
from uuid import UUID

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import text
from sqlalchemy.orm import Session

from app.core.errors import ApiError
from app.db.models import PaperGroup, Portfolio
from app.services import paper_groups
from tests.conftest import PASSWORD_A, PASSWORD_B
from tests.helpers import csrf_headers, register_and_login

pytestmark = pytest.mark.postgres

GROUPS = "/api/v1/paper-groups"
EMAIL_OWNER = "paper.e8.owner@example.com"
EMAIL_JOIN = "paper.e8.join@example.com"
EMAIL_OUT = "paper.e8.out@example.com"
JOIN_CODE = re.compile(r"^[ABCDEFGHJKMNPQRSTUVWXYZ23456789]{8}$")


def _body(**overrides: Any) -> dict[str, Any]:
    body: dict[str, Any] = {
        "name": "Lớp học",
        "start_cash": "100000000",
        "currency": "VND",
        "start_date": "2026-10-01",
        "end_date": "2026-12-31",
    }
    body.update(overrides)
    return body


@pytest.fixture
def owner(new_client: Callable[..., TestClient]) -> tuple[TestClient, str]:
    client = new_client()
    return client, register_and_login(client, EMAIL_OWNER, PASSWORD_A)


def _create(client: TestClient, token: str, **overrides: Any) -> dict[str, Any]:
    response = client.post(GROUPS, json=_body(**overrides), headers=csrf_headers(token))
    assert response.status_code == 201, response.text
    return response.json()


def test_create_group_makes_owner_paper_portfolio_linked_to_group(owner: tuple[TestClient, str], db_session: Session) -> None:
    client, token = owner
    group = _create(client, token)
    assert JOIN_CODE.match(group["join_code"]), group
    assert group["start_cash"] == "100000000.00"
    assert group["currency"] == "VND"

    portfolio = db_session.get(Portfolio, UUID(group["portfolio_id"]))
    assert portfolio is not None
    assert portfolio.kind == "paper"
    assert str(portfolio.paper_group_id) == group["id"]
    assert portfolio.base_currency == "VND"

    members = db_session.execute(
        text("SELECT count(*) FROM paper_group_members WHERE group_id = :g AND portfolio_id = :p"),
        {"g": UUID(group["id"]), "p": portfolio.id},
    ).scalar_one()
    assert members == 1


@pytest.mark.parametrize(
    ("overrides", "code"),
    [
        ({"name": "   "}, "blank"),
        ({"name": "x" * 81}, "too_long"),
        ({"start_cash": "0"}, "out_of_range"),
        ({"start_cash": "abc"}, "invalid_number"),
        ({"start_cash": "1.123456789"}, "too_many_decimals"),
        ({"currency": "EUR"}, "unsupported_currency"),
        ({"start_date": "2026-13-01"}, "invalid_date"),
        ({"end_date": "2026-09-30"}, "before_start"),
    ],
)
def test_create_group_validation(owner: tuple[TestClient, str], overrides: dict[str, Any], code: str) -> None:
    client, token = owner
    response = client.post(GROUPS, json=_body(**overrides), headers=csrf_headers(token))
    assert response.status_code == 422, response.text
    assert any(item.get("code") == code for item in response.json()["error"]["details"]), response.text


def test_writes_require_csrf_and_extra_fields_are_refused(owner: tuple[TestClient, str]) -> None:
    client, token = owner
    assert client.post(GROUPS, json=_body()).status_code == 403
    assert client.post(GROUPS, json={**_body(), "owner_user_id": "x"}, headers=csrf_headers(token)).status_code == 422


def test_join_is_idempotent_and_gives_the_joiner_their_own_portfolio(
    owner: tuple[TestClient, str], new_client: Callable[..., TestClient], db_session: Session
) -> None:
    owner_client, owner_token = owner
    group = _create(owner_client, owner_token)
    joiner = new_client()
    token = register_and_login(joiner, EMAIL_JOIN, PASSWORD_B)

    first = joiner.post(f"{GROUPS}/join", json={"join_code": group["join_code"]}, headers=csrf_headers(token))
    assert first.status_code == 200, first.text
    joined = first.json()
    assert joined["id"] == group["id"]
    assert joined["portfolio_id"] != group["portfolio_id"]

    second = joiner.post(f"{GROUPS}/join", json={"join_code": group["join_code"].lower()}, headers=csrf_headers(token))
    assert second.status_code == 200
    assert second.json()["portfolio_id"] == joined["portfolio_id"]

    portfolio = db_session.get(Portfolio, UUID(joined["portfolio_id"]))
    assert portfolio is not None and portfolio.kind == "paper"
    assert str(portfolio.paper_group_id) == group["id"]
    count = db_session.execute(
        text("SELECT count(*) FROM paper_group_members WHERE group_id = :g"), {"g": UUID(group["id"])}
    ).scalar_one()
    assert count == 2


def test_join_errors_unknown_malformed_and_ended(owner: tuple[TestClient, str], new_client: Callable[..., TestClient]) -> None:
    owner_client, owner_token = owner
    ended = _create(owner_client, owner_token, name="Đã kết thúc", start_date="2026-01-01", end_date="2026-02-01")
    joiner = new_client()
    token = register_and_login(joiner, EMAIL_JOIN, PASSWORD_B)

    unknown = joiner.post(f"{GROUPS}/join", json={"join_code": "ZZZZZZZZ"}, headers=csrf_headers(token))
    assert unknown.status_code == 404
    malformed = joiner.post(f"{GROUPS}/join", json={"join_code": "ABC"}, headers=csrf_headers(token))
    assert malformed.status_code == 422
    assert malformed.json()["error"]["details"][0]["code"] == "invalid_format"
    late = joiner.post(f"{GROUPS}/join", json={"join_code": ended["join_code"]}, headers=csrf_headers(token))
    assert late.status_code == 409
    assert late.json()["error"]["code"] == "group_ended"


def test_outsider_cannot_read_member_paper_portfolio(
    owner: tuple[TestClient, str], new_client: Callable[..., TestClient], db_session: Session
) -> None:
    owner_client, owner_token = owner
    group = _create(owner_client, owner_token)
    outsider = new_client()
    outsider_token = register_and_login(outsider, EMAIL_OUT, PASSWORD_B)
    assert outsider.get(f"/api/v1/portfolios/{group['portfolio_id']}").status_code == 404
    assert outsider.get(f"/api/v1/portfolios/{group['portfolio_id']}/transactions").status_code == 404
    assert outsider.get(f"/api/v1/portfolios/{group['portfolio_id']}/holdings").status_code == 404

    outsider_id = db_session.execute(text("SELECT id FROM users WHERE email = :e"), {"e": EMAIL_OUT}).scalar_one()
    with pytest.raises(ApiError) as excinfo:
        paper_groups.member_portfolio(db_session, user_id=outsider_id, group_id=group["id"])
    assert excinfo.value.status_code == 404
    assert outsider_token


def test_member_portfolio_lookup_for_members_only(owner: tuple[TestClient, str], db_session: Session) -> None:
    client, token = owner
    group = _create(client, token)
    owner_id = db_session.execute(text("SELECT id FROM users WHERE email = :e"), {"e": EMAIL_OWNER}).scalar_one()
    assert str(paper_groups.member_portfolio(db_session, user_id=owner_id, group_id=group["id"])) == group["portfolio_id"]
    with pytest.raises(ApiError) as excinfo:
        paper_groups.member_portfolio(db_session, user_id=owner_id, group_id="not-a-uuid")
    assert excinfo.value.status_code == 404


def test_group_limit_counts_owned_and_joined_groups(owner: tuple[TestClient, str]) -> None:
    client, token = owner
    for index in range(paper_groups.MAX_PAPER_GROUPS):
        _create(client, token, name=f"Lớp {index}")
    response = client.post(GROUPS, json=_body(name="Lớp thừa"), headers=csrf_headers(token))
    assert response.status_code == 422
    assert response.json()["error"]["details"][0]["code"] == "limit_reached"


def _paper_rows(db: Session, portfolio_id: str) -> list[Any]:
    return db.execute(
        text(
            "SELECT sequence, type, amount, currency, source, created_by FROM transactions"
            " WHERE portfolio_id = :p ORDER BY sequence"
        ),
        {"p": UUID(portfolio_id)},
    ).all()


def test_start_cash_is_the_first_paper_deposit_for_owner_and_joiner(
    owner: tuple[TestClient, str], new_client: Callable[..., TestClient], db_session: Session
) -> None:
    client, token = owner
    group = _create(client, token)
    rows = _paper_rows(db_session, group["portfolio_id"])
    assert len(rows) == 1
    row = rows[0]
    assert (row.sequence, row.type, row.source, row.currency) == (1, "deposit", "paper", "VND")
    assert str(row.amount) == "100000000.00000000"
    assert client.get(f"/api/v1/portfolios/{group['portfolio_id']}/holdings").status_code == 200

    joiner = new_client()
    joiner_token = register_and_login(joiner, EMAIL_JOIN, PASSWORD_B)
    joined = joiner.post(f"{GROUPS}/join", json={"join_code": group["join_code"]}, headers=csrf_headers(joiner_token))
    assert joined.status_code == 200
    joiner_rows = _paper_rows(db_session, joined.json()["portfolio_id"])
    assert [(r.sequence, r.type, r.source) for r in joiner_rows] == [(1, "deposit", "paper")]
    assert joiner.get(f"/api/v1/portfolios/{joined.json()['portfolio_id']}/holdings").status_code == 200


def test_paper_cash_stays_out_of_real_portfolio_totals(owner: tuple[TestClient, str], db_session: Session) -> None:
    client, token = owner
    real = client.post("/api/v1/portfolios", json={"name": "Thật", "base_currency": "USD"}, headers=csrf_headers(token))
    assert real.status_code == 201, real.text
    real_id = real.json()["id"]
    deposit = client.post(
        f"/api/v1/portfolios/{real_id}/transactions",
        json={"type": "deposit", "trade_date": "2026-10-01", "amount": "5000"},
        headers=csrf_headers(token),
    )
    assert deposit.status_code == 201, deposit.text
    before = client.get(f"/api/v1/portfolios/{real_id}/holdings?as_of=2026-10-15").json()

    group = _create(client, token, currency="USD", start_cash="250000")

    after = client.get(f"/api/v1/portfolios/{real_id}/holdings?as_of=2026-10-15").json()
    assert after == before
    real_rows = _paper_rows(db_session, real_id)
    assert [(r.type, r.source) for r in real_rows] == [("deposit", "manual")]
    assert all(row.source != "paper" for row in real_rows)

    listed = {item["id"]: item for item in client.get("/api/v1/portfolios").json()["items"]}
    assert listed[real_id]["kind"] == "real"
    assert listed[group["portfolio_id"]]["kind"] == "paper"
    assert listed[real_id]["kind"] != listed[group["portfolio_id"]]["kind"]


def _set_created_at(db: Session, group_id: str, when: datetime) -> None:
    group = db.get(PaperGroup, UUID(group_id))
    assert group is not None
    group.created_at = when
    db.commit()


def test_list_requires_session(new_client: Callable[..., TestClient]) -> None:
    anonymous = new_client()
    response = anonymous.get(GROUPS)
    assert response.status_code == 401, response.text


def test_owner_lists_own_group_in_the_same_shape_as_create(owner: tuple[TestClient, str]) -> None:
    client, token = owner
    created = _create(client, token)
    response = client.get(GROUPS)
    assert response.status_code == 200, response.text
    body = response.json()
    assert list(body.keys()) == ["items"]
    assert body["items"] == [created]
    assert body["items"][0]["join_code"] == created["join_code"]


def test_member_lists_group_with_own_portfolio_and_no_join_code(
    owner: tuple[TestClient, str], new_client: Callable[..., TestClient]
) -> None:
    owner_client, owner_token = owner
    group = _create(owner_client, owner_token)
    joiner = new_client()
    joiner_token = register_and_login(joiner, EMAIL_JOIN, PASSWORD_B)
    joined = joiner.post(f"{GROUPS}/join", json={"join_code": group["join_code"]}, headers=csrf_headers(joiner_token))
    assert joined.status_code == 200, joined.text

    response = joiner.get(GROUPS)
    assert response.status_code == 200, response.text
    items = response.json()["items"]
    assert len(items) == 1
    item = items[0]
    assert set(item.keys()) == set(group.keys())
    assert item["id"] == group["id"]
    assert item["portfolio_id"] == joined.json()["portfolio_id"]
    assert item["portfolio_id"] != group["portfolio_id"]
    assert item["join_code"] is None
    assert group["join_code"] not in response.text


def test_outsider_gets_empty_items(owner: tuple[TestClient, str], new_client: Callable[..., TestClient]) -> None:
    owner_client, owner_token = owner
    _create(owner_client, owner_token)
    outsider = new_client()
    register_and_login(outsider, EMAIL_OUT, PASSWORD_B)
    response = outsider.get(GROUPS)
    assert response.status_code == 200, response.text
    assert response.json() == {"items": []}


def test_list_is_newest_first_and_only_member_groups(
    owner: tuple[TestClient, str], new_client: Callable[..., TestClient], db_session: Session
) -> None:
    client, token = owner
    older = _create(client, token, name="Nhóm cũ")
    newer = _create(client, token, name="Nhóm mới")
    _set_created_at(db_session, older["id"], datetime(2026, 10, 1, 9, 0, tzinfo=UTC))
    _set_created_at(db_session, newer["id"], datetime(2026, 10, 2, 9, 0, tzinfo=UTC))

    owner_items = client.get(GROUPS).json()["items"]
    assert [item["id"] for item in owner_items] == [newer["id"], older["id"]]

    joiner = new_client()
    joiner_token = register_and_login(joiner, EMAIL_JOIN, PASSWORD_B)
    assert joiner.post(f"{GROUPS}/join", json={"join_code": older["join_code"]}, headers=csrf_headers(joiner_token)).status_code == 200
    joiner_items = joiner.get(GROUPS).json()["items"]
    assert [item["id"] for item in joiner_items] == [older["id"]]
    assert joiner_items[0]["join_code"] is None
