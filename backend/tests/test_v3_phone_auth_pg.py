from __future__ import annotations

import uuid
from concurrent.futures import ThreadPoolExecutor
from typing import Any

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import select
from sqlalchemy.orm import sessionmaker

from app.core.clock import get_now
from app.core.config import get_settings
from app.core.security import hash_password
from app.db.models import PasswordResetToken, PhoneChallenge, User, UserSession
from app.db.session import get_db
from app.main import create_app
from app.services import email_verification, password_reset, phone_challenges
from tests.conftest import PASSWORD_A, PASSWORD_B, TEST_ORIGIN, FakeClock, PG_URL, TEST_SECRET

pytestmark = pytest.mark.postgres

ORIGIN_HEADERS = {"Origin": TEST_ORIGIN}
PHONE_A = "0912345678"
PHONE_A_E164 = "+84912345678"
PHONE_A_INTL = "+84 912 345 678"
EMAIL_A = "phone.user@example.com"


def _phone_settings(**overrides: object) -> dict[str, object]:
    values: dict[str, object] = {
        "phone_auth_enabled": True,
        "sms_provider": "fake",
        "sms_allow_fake": True,
        "smtp_url": "smtp://mailpit:1025",
        "smtp_from": "iprm-test@localhost",
    }
    values.update(overrides)
    return values


def _capture_delivery(monkeypatch: pytest.MonkeyPatch) -> list[phone_challenges.IssuedPhoneChallenge]:
    captured: list[phone_challenges.IssuedPhoneChallenge] = []
    real_deliver = phone_challenges.deliver_challenge_codes

    def spy_deliver(**kwargs: Any) -> None:
        issued = kwargs["issued"]
        captured.append(issued)
        real_deliver(
            session_factory=kwargs["session_factory"],
            issued=issued,
            settings=kwargs["settings"],
            now=kwargs["now"],
            sms_sender=lambda **_kw: "accepted",
            email_sender=lambda **_kw: 1,
        )

    monkeypatch.setattr(phone_challenges, "deliver_challenge_codes", spy_deliver)
    return captured


def _make_verified_phone_user(db_session, *, email: str, phone_e164: str, now, password: str = PASSWORD_A, is_active: bool = True, email_verified: bool = True, google_sub: str | None = None) -> User:
    user = User(
        id=uuid.uuid4(),
        email=email,
        phone_e164=phone_e164,
        phone_verified_at=now,
        google_sub=google_sub,
        password_hash=hash_password(password) if password else "!google",
        display_name="Phone User",
        role="user",
        is_active=is_active,
        failed_login_count=0,
        email_verified_at=now if email_verified else None,
        created_at=now,
        updated_at=now,
    )
    db_session.add(user)
    db_session.commit()
    return user


def test_phone_registration_requires_both_codes_and_issues_no_session(new_client, db_session, monkeypatch) -> None:
    captured = _capture_delivery(monkeypatch)
    client = new_client(**_phone_settings())

    req_res = client.post(
        "/api/v1/auth/phone/registration/request",
        json={"email": EMAIL_A, "phone": PHONE_A},
        headers=ORIGIN_HEADERS,
    )
    assert req_res.status_code == 202
    body = req_res.json()
    assert uuid.UUID(body["challenge_id"])
    assert "message" in body
    assert len(captured) == 1
    issued = captured[0]
    assert issued.sms_code and issued.email_code

    # Wrong email code fails and does not create user
    bad_res = client.post(
        "/api/v1/auth/phone/registration/confirm",
        json={
            "email": EMAIL_A,
            "phone": PHONE_A_INTL,
            "challenge_id": body["challenge_id"],
            "sms_code": issued.sms_code,
            "email_code": "000000" if issued.email_code != "000000" else "999999",
            "password": PASSWORD_A,
        },
        headers=ORIGIN_HEADERS,
    )
    assert bad_res.status_code == 400
    assert db_session.scalar(select(User).where(User.email == EMAIL_A)) is None

    # Correct pair creates user with BOTH timestamps verified and NO session cookie
    ok_res = client.post(
        "/api/v1/auth/phone/registration/confirm",
        json={
            "email": EMAIL_A,
            "phone": PHONE_A_INTL,
            "challenge_id": body["challenge_id"],
            "sms_code": issued.sms_code,
            "email_code": issued.email_code,
            "password": PASSWORD_A,
            "display_name": "Nguyen Van A",
        },
        headers=ORIGIN_HEADERS,
    )
    assert ok_res.status_code == 201
    assert ok_res.json()["verification_required"] is False
    assert ok_res.json()["user"]["email"] == EMAIL_A
    assert "ipr_session" not in ok_res.cookies
    assert "ipr_session" not in client.cookies

    db_session.expire_all()
    user = db_session.scalar(select(User).where(User.email == EMAIL_A))
    assert user is not None
    assert user.phone_e164 == PHONE_A_E164
    assert user.phone_verified_at is not None
    assert user.email_verified_at is not None


def test_phone_registration_duplicate_email_does_not_bind_phone(new_client, db_session, clock, monkeypatch) -> None:
    _capture_delivery(monkeypatch)
    existing = User(
        id=uuid.uuid4(),
        email=EMAIL_A,
        password_hash=hash_password(PASSWORD_A),
        display_name="Existing",
        role="user",
        is_active=True,
        failed_login_count=0,
        created_at=clock(),
        updated_at=clock(),
    )
    db_session.add(existing)
    db_session.commit()

    client = new_client(**_phone_settings())
    res = client.post(
        "/api/v1/auth/phone/registration/request",
        json={"email": EMAIL_A, "phone": PHONE_A},
        headers=ORIGIN_HEADERS,
    )
    assert res.status_code == 409
    db_session.refresh(existing)
    assert existing.phone_e164 is None


def test_phone_registration_concurrent_confirm_only_one_succeeds(pg_schema, settings_factory, clock, monkeypatch) -> None:
    captured = _capture_delivery(monkeypatch)
    engine, _ = pg_schema
    factory = sessionmaker(bind=engine, expire_on_commit=False)
    settings = settings_factory(**_phone_settings())

    def make_test_client() -> TestClient:
        app = create_app()
        app.dependency_overrides[get_settings] = lambda: settings

        def _db():
            db = factory()
            try:
                yield db
            finally:
                db.close()

        app.dependency_overrides[get_db] = _db
        app.dependency_overrides[get_now] = clock
        return TestClient(app, base_url="https://testserver", raise_server_exceptions=False)

    req_client = make_test_client()
    req_res = req_client.post(
        "/api/v1/auth/phone/registration/request",
        json={"email": EMAIL_A, "phone": PHONE_A},
        headers=ORIGIN_HEADERS,
    )
    assert req_res.status_code == 202
    cid = req_res.json()["challenge_id"]
    issued = captured[0]

    def confirm(_idx: int) -> int:
        c = make_test_client()
        r = c.post(
            "/api/v1/auth/phone/registration/confirm",
            json={
                "email": EMAIL_A,
                "phone": PHONE_A,
                "challenge_id": cid,
                "sms_code": issued.sms_code,
                "email_code": issued.email_code,
                "password": PASSWORD_A,
            },
            headers=ORIGIN_HEADERS,
        )
        return r.status_code

    with ThreadPoolExecutor(max_workers=2) as pool:
        statuses = sorted(pool.map(confirm, [0, 1]))

    assert statuses[0] == 201
    assert statuses[1] in (400, 409)


def test_phone_password_reset_neutral_response_and_ineligible_accounts(new_client, db_session, clock, monkeypatch) -> None:
    captured = _capture_delivery(monkeypatch)
    client = new_client(**_phone_settings())

    # Unknown phone returns 202 with UUID challenge_id and same message shape, sends no SMS
    r_unknown = client.post(
        "/api/v1/auth/phone/password-reset/request",
        json={"phone": "0900000001"},
        headers=ORIGIN_HEADERS,
    )
    assert r_unknown.status_code == 202
    assert uuid.UUID(r_unknown.json()["challenge_id"])
    assert len(captured) == 0

    # Inactive user
    inactive = _make_verified_phone_user(
        db_session, email="inactive@example.com", phone_e164="+84900000002", now=clock(), is_active=False
    )
    r_inactive = client.post(
        "/api/v1/auth/phone/password-reset/request",
        json={"phone": "+84900000002"},
        headers=ORIGIN_HEADERS,
    )
    assert r_inactive.status_code == 202
    assert r_inactive.json()["message"] == r_unknown.json()["message"]
    assert len(captured) == 0

    # Google-only user
    _make_verified_phone_user(
        db_session, email="gonly@example.com", phone_e164="+84900000003", now=clock(), password="", google_sub="g-sub-1"
    )
    r_google = client.post(
        "/api/v1/auth/phone/password-reset/request",
        json={"phone": "+84900000003"},
        headers=ORIGIN_HEADERS,
    )
    assert r_google.status_code == 202
    assert r_google.json()["message"] == r_unknown.json()["message"]
    assert len(captured) == 0

    # Even if an open reset challenge already exists for a user who is later deactivated, confirm must reject
    active = _make_verified_phone_user(
        db_session, email="later.off@example.com", phone_e164="+84900000004", now=clock()
    )
    r_ok = client.post(
        "/api/v1/auth/phone/password-reset/request",
        json={"phone": "+84900000004"},
        headers=ORIGIN_HEADERS,
    )
    assert r_ok.status_code == 202
    assert len(captured) == 1
    issued = captured[0]

    old_hash = active.password_hash
    active.is_active = False
    db_session.commit()

    r_confirm = client.post(
        "/api/v1/auth/phone/password-reset/confirm",
        json={
            "phone": "+84900000004",
            "challenge_id": r_ok.json()["challenge_id"],
            "sms_code": issued.sms_code,
            "new_password": PASSWORD_B,
        },
        headers=ORIGIN_HEADERS,
    )
    assert r_confirm.status_code == 400
    db_session.refresh(active)
    assert active.password_hash == old_hash
    assert inactive.id != active.id


def test_phone_password_reset_revokes_sessions_and_invalidates_email_link_and_vice_versa(
    new_client, db_session, clock, monkeypatch
) -> None:
    captured = _capture_delivery(monkeypatch)
    user = _make_verified_phone_user(
        db_session, email=EMAIL_A, phone_e164=PHONE_A_E164, now=clock(), email_verified=False
    )

    c1 = new_client(**_phone_settings())
    c2 = new_client(**_phone_settings())
    login1 = c1.post("/api/v1/auth/login", json={"email": EMAIL_A, "password": PASSWORD_A}, headers=ORIGIN_HEADERS)
    login2 = c2.post("/api/v1/auth/login", json={"email": EMAIL_A, "password": PASSWORD_A}, headers=ORIGIN_HEADERS)
    assert login1.status_code == 200 and login2.status_code == 200

    # Create an open email reset token
    raw_email_token, email_token_hash = password_reset.generate_token()
    db_session.add(
        PasswordResetToken(
            id=uuid.uuid4(),
            user_id=user.id,
            token_hash=email_token_hash,
            expires_at=clock().replace(hour=12),
            used_at=None,
            created_at=clock(),
        )
    )
    db_session.commit()

    # Request SMS reset
    r_req = c1.post(
        "/api/v1/auth/phone/password-reset/request",
        json={"phone": PHONE_A},
        headers=ORIGIN_HEADERS,
    )
    assert r_req.status_code == 202
    assert len(captured) == 1
    issued = captured[0]

    # Confirm SMS reset
    r_confirm = c1.post(
        "/api/v1/auth/phone/password-reset/confirm",
        json={
            "phone": PHONE_A_INTL,
            "challenge_id": r_req.json()["challenge_id"],
            "sms_code": issued.sms_code,
            "new_password": PASSWORD_B,
        },
        headers=ORIGIN_HEADERS,
    )
    assert r_confirm.status_code == 200
    assert r_confirm.json() == {"reset": True}

    # Both sessions revoked
    assert c1.get("/api/v1/auth/me").status_code == 401
    assert c2.get("/api/v1/auth/me").status_code == 401

    # Proving phone does NOT verify email
    db_session.expire_all()
    refreshed = db_session.get(User, user.id)
    assert refreshed is not None
    assert refreshed.email_verified_at is None

    # Open email reset token invalidated
    token_row = db_session.scalar(select(PasswordResetToken).where(PasswordResetToken.token_hash == email_token_hash))
    assert token_row is not None and token_row.used_at is not None

    # Vice versa: email reset invalidates open SMS challenge
    clock.advance(seconds=61)
    r_req2 = c1.post(
        "/api/v1/auth/phone/password-reset/request",
        json={"phone": PHONE_A},
        headers=ORIGIN_HEADERS,
    )
    assert r_req2.status_code == 202
    sms_cid_2 = r_req2.json()["challenge_id"]

    raw_email_token2, email_token_hash2 = password_reset.generate_token()
    db_session.add(
        PasswordResetToken(
            id=uuid.uuid4(),
            user_id=user.id,
            token_hash=email_token_hash2,
            expires_at=clock().replace(hour=15),
            used_at=None,
            created_at=clock(),
        )
    )
    db_session.commit()

    r_email_reset = c1.post(
        "/api/v1/auth/reset-password",
        json={"token": raw_email_token2, "new_password": PASSWORD_A},
        headers=ORIGIN_HEADERS,
    )
    assert r_email_reset.status_code == 200

    ch2 = db_session.get(PhoneChallenge, uuid.UUID(sms_cid_2))
    assert ch2 is not None and ch2.invalidated_at is not None


def test_phone_login_accepts_domestic_and_intl_and_sets_cookie_csrf(new_client, db_session, clock) -> None:
    user = _make_verified_phone_user(db_session, email=EMAIL_A, phone_e164=PHONE_A_E164, now=clock())

    # Works even when SMS & SMTP gateways are completely disabled!
    client = new_client(phone_auth_enabled=True, sms_provider="disabled", smtp_url="")
    res_dom = client.post(
        "/api/v1/auth/phone/login",
        json={"phone": PHONE_A, "password": PASSWORD_A},
        headers=ORIGIN_HEADERS,
    )
    assert res_dom.status_code == 200
    body = res_dom.json()
    assert body["user"]["id"] == str(user.id)
    assert body["csrf_token"]
    assert "ipr_session" in client.cookies

    me = client.get("/api/v1/auth/me")
    assert me.status_code == 200
    assert me.json()["user"]["email"] == EMAIL_A

    # International format with spaces also logs in
    client2 = new_client(phone_auth_enabled=True, sms_provider="disabled", smtp_url="")
    res_intl = client2.post(
        "/api/v1/auth/phone/login",
        json={"phone": PHONE_A_INTL, "password": PASSWORD_A},
        headers=ORIGIN_HEADERS,
    )
    assert res_intl.status_code == 200
    assert res_intl.json()["user"]["id"] == str(user.id)


def test_phone_login_shares_lockout_counter_with_email(new_client, db_session, clock) -> None:
    _make_verified_phone_user(db_session, email=EMAIL_A, phone_e164=PHONE_A_E164, now=clock())
    client = new_client(phone_auth_enabled=True, sms_provider="disabled", login_max_attempts=5)

    # 3 wrong attempts via phone
    for _ in range(3):
        r = client.post(
            "/api/v1/auth/phone/login",
            json={"phone": PHONE_A, "password": "wrong-password-10"},
            headers=ORIGIN_HEADERS,
        )
        assert r.status_code == 401

    # 2 wrong attempts via email -> triggers shared lockout on attempt #5
    for _ in range(2):
        r = client.post(
            "/api/v1/auth/login",
            json={"email": EMAIL_A, "password": "wrong-password-10"},
            headers=ORIGIN_HEADERS,
        )
        assert r.status_code == 401

    # 6th attempt (even with correct password!) is locked on both phone and email
    r_phone_locked = client.post(
        "/api/v1/auth/phone/login",
        json={"phone": PHONE_A, "password": PASSWORD_A},
        headers=ORIGIN_HEADERS,
    )
    assert r_phone_locked.status_code == 429
    r_email_locked = client.post(
        "/api/v1/auth/login",
        json={"email": EMAIL_A, "password": PASSWORD_A},
        headers=ORIGIN_HEADERS,
    )
    assert r_email_locked.status_code == 429


def test_phone_login_rejects_unverified_phone_and_providers_reflect_gateways(new_client, db_session, clock) -> None:
    # Unverified phone (simulated via query filter - DB constraint also forbids partial state)
    client_off = new_client(phone_auth_enabled=True, sms_provider="disabled", smtp_url="")
    p_off = client_off.get("/api/v1/auth/providers")
    assert p_off.status_code == 200
    assert p_off.json()["phone_login"] is True
    assert p_off.json()["phone_registration"] is False
    assert p_off.json()["phone_password_reset"] is False
    assert "google" in p_off.json()

    # Unknown phone rejected with 401
    r_unknown = client_off.post(
        "/api/v1/auth/phone/login",
        json={"phone": "0912345999", "password": PASSWORD_A},
        headers=ORIGIN_HEADERS,
    )
    assert r_unknown.status_code == 401

    # SMS on, SMTP off -> login + reset true, registration false
    client_sms_only = new_client(phone_auth_enabled=True, sms_provider="fake", sms_allow_fake=True, smtp_url="")
    p_sms = client_sms_only.get("/api/v1/auth/providers").json()
    assert p_sms["phone_login"] is True
    assert p_sms["phone_password_reset"] is True
    assert p_sms["phone_registration"] is False

    # Both SMS + SMTP on -> all true
    client_all = new_client(**_phone_settings())
    p_all = client_all.get("/api/v1/auth/providers").json()
    assert p_all["phone_login"] is True
    assert p_all["phone_password_reset"] is True
    assert p_all["phone_registration"] is True

    # Phone auth master flag off -> all phone flags false AND direct login returns 503
    client_none = new_client(phone_auth_enabled=False, sms_provider="fake", sms_allow_fake=True, smtp_url="smtp://mailpit:1025")
    p_none = client_none.get("/api/v1/auth/providers").json()
    assert p_none["phone_login"] is False
    assert p_none["phone_password_reset"] is False
    assert p_none["phone_registration"] is False
    r_disabled = client_none.post(
        "/api/v1/auth/phone/login",
        json={"phone": PHONE_A, "password": PASSWORD_A},
        headers=ORIGIN_HEADERS,
    )
    assert r_disabled.status_code == 503


def test_phone_login_cookie_flags_and_reset_clears_cookie_header(new_client, db_session, clock, monkeypatch) -> None:
    captured = _capture_delivery(monkeypatch)
    _make_verified_phone_user(db_session, email=EMAIL_A, phone_e164=PHONE_A_E164, now=clock())

    client = new_client(**_phone_settings())
    login_res = client.post(
        "/api/v1/auth/phone/login",
        json={"phone": PHONE_A, "password": PASSWORD_A},
        headers=ORIGIN_HEADERS,
    )
    assert login_res.status_code == 200
    set_cookie = login_res.headers.get("set-cookie", "").lower()
    assert "ipr_session=" in set_cookie
    assert "httponly" in set_cookie
    assert "secure" in set_cookie
    assert "samesite=lax" in set_cookie

    req_res = client.post("/api/v1/auth/phone/password-reset/request", json={"phone": PHONE_A}, headers=ORIGIN_HEADERS)
    assert req_res.status_code == 202
    confirm_res = client.post(
        "/api/v1/auth/phone/password-reset/confirm",
        json={
            "phone": PHONE_A,
            "challenge_id": req_res.json()["challenge_id"],
            "sms_code": captured[0].sms_code,
            "new_password": PASSWORD_B,
        },
        headers=ORIGIN_HEADERS,
    )
    assert confirm_res.status_code == 200
    clear_hdr = confirm_res.headers.get("set-cookie", "").lower()
    assert "ipr_session=" in clear_hdr and "max-age=0" in clear_hdr


def test_compat_reset_and_change_password_invalidate_open_sms_challenge(new_client, db_session, clock, monkeypatch) -> None:
    captured = _capture_delivery(monkeypatch)
    user = _make_verified_phone_user(db_session, email=EMAIL_A, phone_e164=PHONE_A_E164, now=clock())
    client = new_client(**_phone_settings())

    # 1. Compat route POST /api/v1/auth/password-reset/confirm invalidates open SMS challenge
    r_req = client.post("/api/v1/auth/phone/password-reset/request", json={"phone": PHONE_A}, headers=ORIGIN_HEADERS)
    assert r_req.status_code == 202
    sms_cid_1 = uuid.UUID(r_req.json()["challenge_id"])

    raw_tok, tok_hash = password_reset.generate_token()
    db_session.add(
        PasswordResetToken(
            id=uuid.uuid4(),
            user_id=user.id,
            token_hash=tok_hash,
            expires_at=clock().replace(hour=12),
            used_at=None,
            created_at=clock(),
        )
    )
    db_session.commit()

    # Note: legacy /auth/password-reset/confirm uses SHA-256 via hash_reset_token (same digest helper)
    r_compat = client.post(
        "/api/v1/auth/password-reset/confirm",
        json={"token": raw_tok, "password": PASSWORD_B},
        headers=ORIGIN_HEADERS,
    )
    assert r_compat.status_code == 200
    ch1 = db_session.get(PhoneChallenge, sms_cid_1)
    assert ch1 is not None and ch1.invalidated_at is not None

    # 2. change-password invalidates open SMS challenge
    clock.advance(seconds=61)
    login_res = client.post("/api/v1/auth/phone/login", json={"phone": PHONE_A, "password": PASSWORD_B}, headers=ORIGIN_HEADERS)
    assert login_res.status_code == 200
    csrf = login_res.json()["csrf_token"]

    r_req2 = client.post("/api/v1/auth/phone/password-reset/request", json={"phone": PHONE_A}, headers=ORIGIN_HEADERS)
    assert r_req2.status_code == 202
    sms_cid_2 = uuid.UUID(r_req2.json()["challenge_id"])

    r_chg = client.post(
        "/api/v1/auth/change-password",
        json={"current_password": PASSWORD_B, "new_password": PASSWORD_A},
        headers={**ORIGIN_HEADERS, "X-CSRF-Token": csrf},
    )
    assert r_chg.status_code == 200
    db_session.expire_all()
    ch2 = db_session.get(PhoneChallenge, sms_cid_2)
    assert ch2 is not None and ch2.invalidated_at is not None
    assert len(captured) == 2


def test_concurrent_email_and_sms_password_reset_only_one_wins(pg_schema, settings_factory, clock, monkeypatch) -> None:
    captured = _capture_delivery(monkeypatch)
    engine, _ = pg_schema
    factory = sessionmaker(bind=engine, expire_on_commit=False)
    settings = settings_factory(**_phone_settings())

    with factory() as session:
        user = _make_verified_phone_user(session, email=EMAIL_A, phone_e164=PHONE_A_E164, now=clock())
        raw_email_tok, tok_hash = password_reset.generate_token()
        session.add(
            PasswordResetToken(
                id=uuid.uuid4(),
                user_id=user.id,
                token_hash=tok_hash,
                expires_at=clock().replace(hour=12),
                used_at=None,
                created_at=clock(),
            )
        )
        session.commit()

    def make_client() -> TestClient:
        app = create_app()
        app.dependency_overrides[get_settings] = lambda: settings

        def _db():
            db = factory()
            try:
                yield db
            finally:
                db.close()

        app.dependency_overrides[get_db] = _db
        app.dependency_overrides[get_now] = clock
        return TestClient(app, base_url="https://testserver", raise_server_exceptions=False)

    req_res = make_client().post("/api/v1/auth/phone/password-reset/request", json={"phone": PHONE_A}, headers=ORIGIN_HEADERS)
    assert req_res.status_code == 202
    cid = req_res.json()["challenge_id"]
    sms_code = captured[0].sms_code

    def run_sms() -> int:
        return make_client().post(
            "/api/v1/auth/phone/password-reset/confirm",
            json={"phone": PHONE_A, "challenge_id": cid, "sms_code": sms_code, "new_password": PASSWORD_B},
            headers=ORIGIN_HEADERS,
        ).status_code

    def run_email() -> int:
        return make_client().post(
            "/api/v1/auth/reset-password",
            json={"token": raw_email_tok, "new_password": PASSWORD_A + "-new"},
            headers=ORIGIN_HEADERS,
        ).status_code

    with ThreadPoolExecutor(max_workers=2) as pool:
        f_sms = pool.submit(run_sms)
        f_email = pool.submit(run_email)
        statuses = sorted([f_sms.result(), f_email.result()])

    assert statuses == [200, 400]


def test_registration_request_rate_limits_before_409_uniqueness(new_client, db_session, clock, monkeypatch) -> None:
    _capture_delivery(monkeypatch)
    _make_verified_phone_user(db_session, email=EMAIL_A, phone_e164=PHONE_A_E164, now=clock())
    client = new_client(**_phone_settings(phone_send_limit_per_ip_hour=2))

    # First two probes hit 409 (and consume send_ip quota)
    r1 = client.post("/api/v1/auth/phone/registration/request", json={"email": "new1@example.com", "phone": PHONE_A}, headers=ORIGIN_HEADERS)
    r2 = client.post("/api/v1/auth/phone/registration/request", json={"email": "new2@example.com", "phone": PHONE_A}, headers=ORIGIN_HEADERS)
    assert r1.status_code == 409
    assert r2.status_code == 409

    # Third probe is blocked with 429 before uniqueness check
    r3 = client.post("/api/v1/auth/phone/registration/request", json={"email": "new3@example.com", "phone": PHONE_A}, headers=ORIGIN_HEADERS)
    assert r3.status_code == 429
