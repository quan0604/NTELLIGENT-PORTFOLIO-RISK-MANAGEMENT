"""SEC-01: Quản lý phiên đăng nhập và quyền truy cập trên PostgreSQL cô lập."""

from __future__ import annotations

import hashlib
import uuid
from collections.abc import Callable
from concurrent.futures import ThreadPoolExecutor
from datetime import date, timedelta
from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import func, select
from sqlalchemy.engine import Engine
from sqlalchemy.orm import Session, sessionmaker

from app.api.deps import SESSION_COOKIE_NAME
from app.api.v1.stream import get_session_factory, get_stream_clock, get_stream_timing
from app.core.security import hash_session_token
from app.db.models import AuditLog, ReportJob, User, UserSession
from app.services.stream import StreamTiming
from tests.conftest import PASSWORD_A, PASSWORD_B, START, TEST_ORIGIN, FakeClock
from tests.helpers import csrf_headers, login, register, register_and_login

pytestmark = pytest.mark.postgres

EMAIL_A = "sec01-a@example.com"
EMAIL_B = "sec01-b@example.com"


def _session_id_for_client(db_session: Session, client: TestClient) -> str:
    raw = client.cookies.get(SESSION_COOKIE_NAME)
    assert raw is not None
    row = db_session.scalar(select(UserSession).where(UserSession.token_hash == hash_session_token(raw)))
    assert row is not None
    return str(row.id)


def _stream_client(
    make_app: Callable[..., object],
    pg_schema: tuple[Engine, str],
    clock: FakeClock,
    *,
    report_dir: Path,
) -> TestClient:
    engine, _ = pg_schema
    factory = sessionmaker(bind=engine, expire_on_commit=False)
    app = make_app(report_dir=str(report_dir))
    app.dependency_overrides[get_session_factory] = lambda: factory  # type: ignore[attr-defined]
    app.dependency_overrides[get_stream_clock] = lambda: clock  # type: ignore[attr-defined]
    app.dependency_overrides[get_stream_timing] = lambda: StreamTiming(poll_seconds=0.02, ping_seconds=15.0, max_seconds=0.05)  # type: ignore[attr-defined]
    return TestClient(app, base_url="https://testserver", raise_server_exceptions=False)  # type: ignore[arg-type]


def test_revoking_one_session_blocks_its_next_write(
    make_app: Callable[..., object],
    pg_schema: tuple[Engine, str],
    db_session: Session,
    clock: FakeClock,
    tmp_path: Path,
) -> None:
    report_dir = tmp_path / "reports"
    report_dir.mkdir()
    c1 = _stream_client(make_app, pg_schema, clock, report_dir=report_dir)
    c2 = _stream_client(make_app, pg_schema, clock, report_dir=report_dir)

    assert register(c1, EMAIL_A, PASSWORD_A, origin=TEST_ORIGIN).status_code == 201
    r1 = login(c1, EMAIL_A, PASSWORD_A, origin=TEST_ORIGIN)
    r2 = login(c2, EMAIL_A, PASSWORD_A, origin=TEST_ORIGIN)
    assert r1.status_code == 200 and r2.status_code == 200
    csrf1 = str(r1.json()["csrf_token"])
    csrf2 = str(r2.json()["csrf_token"])
    sid1 = _session_id_for_client(db_session, c1)
    sid2 = _session_id_for_client(db_session, c2)

    created = c1.post(
        "/api/v1/portfolios",
        json={"name": "Danh mục SEC-01", "base_currency": "USD"},
        headers=csrf_headers(csrf1),
    )
    assert created.status_code == 201
    pid = created.json()["id"]

    # Tạo 1 báo cáo done thật để kiểm quyền tải tệp
    user = db_session.scalar(select(User).where(User.email == EMAIL_A))
    assert user is not None
    payload = b"%PDF-1.4\nsec01-report\n"
    rel_path = f"{pid}/sec01.pdf"
    file_path = report_dir / rel_path
    file_path.parent.mkdir(parents=True, exist_ok=True)
    file_path.write_bytes(payload)
    job = ReportJob(
        id=uuid.uuid4(),
        portfolio_id=uuid.UUID(pid),
        period_kind="month",
        period_start=date(2026, 10, 1),
        period_end=date(2026, 10, 31),
        format="pdf",
        include_ai_summary=False,
        status="done",
        file_path=rel_path,
        file_sha256=hashlib.sha256(payload).hexdigest(),
        created_by=user.id,
        created_at=START,
        finished_at=START,
    )
    db_session.add(job)
    db_session.commit()

    # Trước khi thu hồi, phiên 1 đọc/tải tệp/SSE đều hợp lệ
    assert c1.get(f"/api/v1/portfolios/{pid}/reports/{job.id}/file").status_code == 200
    assert c1.get("/api/v1/stream").status_code == 200

    # Từ phiên 2, liệt kê đúng 2 phiên và đánh dấu đúng phiên hiện tại
    listed = c2.get("/api/v1/auth/sessions")
    assert listed.status_code == 200
    assert listed.headers.get("cache-control") == "no-store"
    items = listed.json()["items"]
    assert len(items) == 2
    assert items[0]["id"] == sid2 and items[0]["is_current"] is True
    assert items[1]["id"] == sid1 and items[1]["is_current"] is False

    # Thu hồi phiên 1 từ phiên 2
    revoked = c2.delete(f"/api/v1/auth/sessions/{sid1}", headers=csrf_headers(csrf2))
    assert revoked.status_code == 204
    assert "ipr_session" not in revoked.headers.get("set-cookie", "")

    # Phiên 1 bị chặn ngay ở ghi API, đọc API, tải tệp báo cáo và mở SSE
    write_after = c1.post(
        f"/api/v1/portfolios/{pid}/transactions",
        json={"type": "deposit", "trade_date": "2026-10-13", "amount": "100.00"},
        headers=csrf_headers(csrf1),
    )
    assert write_after.status_code == 401
    assert write_after.json()["error"]["code"] == "session_expired"
    assert c1.get("/api/v1/auth/me").status_code == 401
    assert c1.get(f"/api/v1/portfolios/{pid}/reports/{job.id}/file").status_code == 401
    assert c1.get("/api/v1/stream").status_code == 401

    # Phiên 2 vẫn đọc, ghi và tải tệp bình thường
    assert c2.get("/api/v1/auth/me").status_code == 200
    assert c2.get(f"/api/v1/portfolios/{pid}/reports/{job.id}/file").status_code == 200
    write_c2 = c2.post(
        f"/api/v1/portfolios/{pid}/transactions",
        json={"type": "deposit", "trade_date": "2026-10-13", "amount": "50.00"},
        headers=csrf_headers(csrf2),
    )
    assert write_c2.status_code == 201


def test_user_cannot_list_or_revoke_other_users_sessions(
    new_client: Callable[..., TestClient],
    db_session: Session,
) -> None:
    ca = new_client()
    cb = new_client()
    csrf_a = register_and_login(ca, EMAIL_A, PASSWORD_A)
    csrf_b = register_and_login(cb, EMAIL_B, PASSWORD_B)
    sid_a = _session_id_for_client(db_session, ca)
    sid_b = _session_id_for_client(db_session, cb)

    list_a = ca.get("/api/v1/auth/sessions")
    list_b = cb.get("/api/v1/auth/sessions")
    assert list_a.status_code == 200 and list_b.status_code == 200
    assert [item["id"] for item in list_a.json()["items"]] == [sid_a]
    assert [item["id"] for item in list_b.json()["items"]] == [sid_b]

    # A không thu hồi được phiên của B (404, không lộ tồn tại)
    foreign = ca.delete(f"/api/v1/auth/sessions/{sid_b}", headers=csrf_headers(csrf_a))
    assert foreign.status_code == 404
    assert foreign.json()["error"]["code"] == "not_found"
    assert cb.get("/api/v1/auth/me").status_code == 200

    # Sai định dạng UUID và UUID không tồn tại đều trả 404
    assert ca.delete("/api/v1/auth/sessions/not-a-uuid", headers=csrf_headers(csrf_a)).status_code == 404
    assert ca.delete(f"/api/v1/auth/sessions/{uuid.uuid4()}", headers=csrf_headers(csrf_a)).status_code == 404

    # Chưa đăng nhập gọi danh sách/thu hồi trả 401
    anon = new_client()
    assert anon.get("/api/v1/auth/sessions").status_code == 401
    assert anon.delete(f"/api/v1/auth/sessions/{sid_a}").status_code == 401


def test_revoking_session_is_idempotent_and_preserves_first_timestamp(
    new_client: Callable[..., TestClient],
    db_session: Session,
    clock: FakeClock,
) -> None:
    c1 = new_client()
    c2 = new_client()
    assert register(c1, EMAIL_A, PASSWORD_A, origin=TEST_ORIGIN).status_code == 201
    assert login(c1, EMAIL_A, PASSWORD_A, origin=TEST_ORIGIN).status_code == 200
    csrf2 = str(login(c2, EMAIL_A, PASSWORD_A, origin=TEST_ORIGIN).json()["csrf_token"])
    sid1 = _session_id_for_client(db_session, c1)

    first = c2.delete(f"/api/v1/auth/sessions/{sid1}", headers=csrf_headers(csrf2))
    assert first.status_code == 204

    clock.advance(minutes=5)
    second = c2.delete(f"/api/v1/auth/sessions/{sid1}", headers=csrf_headers(csrf2))
    assert second.status_code == 204

    db_session.expire_all()
    row = db_session.get(UserSession, uuid.UUID(sid1))
    assert row is not None
    assert row.revoked_at == START

    audit_count = db_session.scalar(
        select(func.count())
        .select_from(AuditLog)
        .where(AuditLog.action == "auth.session_revoked", AuditLog.entity_id == sid1)
    )
    assert audit_count == 1

    # Kiểm 2 lời gọi DELETE song song trên một phiên khác còn hoạt động
    c3 = new_client()
    assert login(c3, EMAIL_A, PASSWORD_A, origin=TEST_ORIGIN).status_code == 200
    sid3 = _session_id_for_client(db_session, c3)

    def revoke_once(_: int) -> int:
        return c2.delete(f"/api/v1/auth/sessions/{sid3}", headers=csrf_headers(csrf2)).status_code

    with ThreadPoolExecutor(max_workers=2) as pool:
        statuses = list(pool.map(revoke_once, (0, 1)))
    assert statuses == [204, 204]
    audit_count_3 = db_session.scalar(
        select(func.count())
        .select_from(AuditLog)
        .where(AuditLog.action == "auth.session_revoked", AuditLog.entity_id == sid3)
    )
    assert audit_count_3 == 1


def test_revoke_session_requires_valid_csrf_token(
    new_client: Callable[..., TestClient],
    db_session: Session,
) -> None:
    c1 = new_client()
    c2 = new_client()
    assert register(c1, EMAIL_A, PASSWORD_A, origin=TEST_ORIGIN).status_code == 201
    csrf1 = str(login(c1, EMAIL_A, PASSWORD_A, origin=TEST_ORIGIN).json()["csrf_token"])
    assert login(c2, EMAIL_A, PASSWORD_A, origin=TEST_ORIGIN).status_code == 200
    sid1 = _session_id_for_client(db_session, c1)

    no_csrf = c2.delete(f"/api/v1/auth/sessions/{sid1}")
    assert no_csrf.status_code == 403
    assert no_csrf.json()["error"]["code"] == "csrf_failed"

    wrong_csrf = c2.delete(f"/api/v1/auth/sessions/{sid1}", headers=csrf_headers(csrf1))
    assert wrong_csrf.status_code == 403
    assert wrong_csrf.json()["error"]["code"] == "csrf_failed"

    db_session.expire_all()
    row = db_session.get(UserSession, uuid.UUID(sid1))
    assert row is not None and row.revoked_at is None


def test_revoke_current_session_clears_cookie_and_logs_out(
    new_client: Callable[..., TestClient],
    db_session: Session,
) -> None:
    client = new_client()
    csrf = register_and_login(client, EMAIL_A, PASSWORD_A)
    sid = _session_id_for_client(db_session, client)

    resp = client.delete(f"/api/v1/auth/sessions/{sid}", headers=csrf_headers(csrf))
    assert resp.status_code == 204
    set_cookie = resp.headers.get("set-cookie", "")
    assert "ipr_session=" in set_cookie
    assert "Max-Age=0" in set_cookie or "max-age=0" in set_cookie.lower()
    assert client.get("/api/v1/auth/me").status_code == 401


def test_list_sessions_excludes_revoked_and_expired_and_redacts_metadata(
    new_client: Callable[..., TestClient],
    db_session: Session,
    clock: FakeClock,
) -> None:
    active_c = new_client()
    revoked_c = new_client()
    abs_exp_c = new_client()
    idle_exp_c = new_client()

    csrf_active = register_and_login(active_c, EMAIL_A, PASSWORD_A)
    assert login(revoked_c, EMAIL_A, PASSWORD_A, origin=TEST_ORIGIN).status_code == 200
    assert login(abs_exp_c, EMAIL_A, PASSWORD_A, origin=TEST_ORIGIN).status_code == 200
    assert login(idle_exp_c, EMAIL_A, PASSWORD_A, origin=TEST_ORIGIN).status_code == 200

    sid_active = _session_id_for_client(db_session, active_c)
    sid_revoked = _session_id_for_client(db_session, revoked_c)
    sid_abs = _session_id_for_client(db_session, abs_exp_c)
    sid_idle = _session_id_for_client(db_session, idle_exp_c)

    # Thu hồi, hết hạn tuyệt đối, và hết hạn nhàn rỗi
    assert active_c.delete(f"/api/v1/auth/sessions/{sid_revoked}", headers=csrf_headers(csrf_active)).status_code == 204
    row_abs = db_session.get(UserSession, uuid.UUID(sid_abs))
    row_idle = db_session.get(UserSession, uuid.UUID(sid_idle))
    assert row_abs is not None and row_idle is not None
    row_abs.expires_at = clock.now - timedelta(seconds=1)
    row_idle.last_seen_at = clock.now - timedelta(minutes=30)
    db_session.commit()

    listed = active_c.get("/api/v1/auth/sessions")
    assert listed.status_code == 200
    items = listed.json()["items"]
    assert [item["id"] for item in items] == [sid_active]
    assert set(items[0]) == {"id", "created_at", "last_seen_at", "expires_at", "device", "is_current"}
    assert "token_hash" not in items[0]
    assert "ip_address" not in items[0]
    assert "user_agent" not in items[0]


def test_summarize_device_returns_safe_short_labels() -> None:
    from app.services.auth import summarize_device

    assert summarize_device(None) == "Không rõ thiết bị"
    assert summarize_device("   ") == "Không rõ thiết bị"
    assert (
        summarize_device("Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 Chrome/131.0.0.0 Safari/537.36")
        == "Chrome trên Windows"
    )
    assert (
        summarize_device("Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 Chrome/131.0.0.0 Edg/131.0.0.0")
        == "Edge trên macOS"
    )
    assert (
        summarize_device("Mozilla/5.0 (X11; Linux x86_64; rv:132.0) Gecko/20100101 Firefox/132.0")
        == "Firefox trên Linux"
    )
    assert (
        summarize_device("Mozilla/5.0 (iPhone; CPU iPhone OS 17_0 like Mac OS X) AppleWebKit/605.1.15 Version/17.0 Mobile/15E148 Safari/604.1")
        == "Safari trên iOS"
    )
    evil = "<script>alert(1)</script>" * 30
    label = summarize_device(evil)
    assert label == "Thiết bị khác"
    assert "<script>" not in label
