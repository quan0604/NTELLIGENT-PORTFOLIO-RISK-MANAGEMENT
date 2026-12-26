from __future__ import annotations

import uuid
from concurrent.futures import ThreadPoolExecutor
from datetime import timedelta

import pytest
from sqlalchemy import select
from sqlalchemy.orm import sessionmaker

from app.core.config import Settings
from app.core.errors import ApiError
from app.db.models import PhoneChallenge, PhoneRateBucket, User
from app.services import phone_challenges
from tests.conftest import START, FakeClock, PG_URL, TEST_SECRET

pytestmark = pytest.mark.postgres

PHONE_A = "+84912345678"
PHONE_B = "+84987654321"
EMAIL_A = "otp.a@example.com"
IP_A = "203.0.113.10"
IP_B = "203.0.113.11"


def _settings(**overrides: object) -> Settings:
    values: dict[str, object] = {
        "secret_key": TEST_SECRET,
        "database_url": PG_URL,
        "cookie_secure": True,
    }
    values.update(overrides)
    return Settings(_env_file=None, **values)  # type: ignore[arg-type]


def _make_user(db_session, *, email: str, phone: str, now) -> User:
    user = User(
        id=uuid.uuid4(),
        email=email,
        phone_e164=phone,
        phone_verified_at=now,
        password_hash="argon2-placeholder",
        display_name="OTP User",
        role="user",
        is_active=True,
        failed_login_count=0,
        created_at=now,
        updated_at=now,
    )
    db_session.add(user)
    db_session.commit()
    return user


def test_registration_challenge_issue_verify_and_expiry(db_session) -> None:
    clock = FakeClock()
    settings = _settings()

    issued = phone_challenges.issue_challenge(
        db_session,
        purpose="registration",
        phone_e164=PHONE_A,
        email=EMAIL_A,
        user_id=None,
        ip_address=IP_A,
        now=clock(),
        settings=settings,
    )
    db_session.commit()

    assert len(issued.sms_code) == 6 and issued.sms_code.isdigit()
    assert len(issued.email_code) == 6 and issued.email_code.isdigit()

    # Cross-channel code must fail
    with pytest.raises(ApiError) as exc_cross:
        phone_challenges.verify_challenge(
            db_session,
            challenge_id=issued.challenge_id,
            purpose="registration",
            phone_e164=PHONE_A,
            email=EMAIL_A,
            user_id=None,
            sms_code=issued.email_code,
            email_code=issued.sms_code,
            ip_address=IP_A,
            now=clock(),
            settings=settings,
        )
    assert exc_cross.value.status_code == 400

    # Wrong purpose must fail
    with pytest.raises(ApiError):
        phone_challenges.verify_challenge(
            db_session,
            challenge_id=issued.challenge_id,
            purpose="password_reset",
            phone_e164=PHONE_A,
            email=None,
            user_id=uuid.uuid4(),
            sms_code=issued.sms_code,
            email_code=None,
            ip_address=IP_A,
            now=clock(),
            settings=settings,
        )

    # Just before expiry (4m59s) succeeds
    clock.advance(seconds=299)
    row = phone_challenges.verify_challenge(
        db_session,
        challenge_id=issued.challenge_id,
        purpose="registration",
        phone_e164=PHONE_A,
        email=EMAIL_A,
        user_id=None,
        sms_code=issued.sms_code,
        email_code=issued.email_code,
        ip_address=IP_A,
        now=clock(),
        settings=settings,
    )
    assert row.id == issued.challenge_id
    db_session.rollback()

    # At exactly 5 minutes -> expired
    clock.advance(seconds=1)
    with pytest.raises(ApiError) as exc_exp:
        phone_challenges.verify_challenge(
            db_session,
            challenge_id=issued.challenge_id,
            purpose="registration",
            phone_e164=PHONE_A,
            email=EMAIL_A,
            user_id=None,
            sms_code=issued.sms_code,
            email_code=issued.email_code,
            ip_address=IP_A,
            now=clock(),
            settings=settings,
        )
    assert exc_exp.value.status_code == 400


def test_resend_cooldown_replaces_old_and_keeps_verify_counters(db_session) -> None:
    clock = FakeClock()
    settings = _settings()

    first = phone_challenges.issue_challenge(
        db_session,
        purpose="registration",
        phone_e164=PHONE_A,
        email=EMAIL_A,
        user_id=None,
        ip_address=IP_A,
        now=clock(),
        settings=settings,
    )
    db_session.commit()

    # Fail 4 times on first challenge
    for _ in range(4):
        with pytest.raises(ApiError):
            phone_challenges.verify_challenge(
                db_session,
                challenge_id=first.challenge_id,
                purpose="registration",
                phone_e164=PHONE_A,
                email=EMAIL_A,
                user_id=None,
                sms_code="000000" if first.sms_code != "000000" else "999999",
                email_code=first.email_code,
                ip_address=IP_A,
                now=clock(),
                settings=settings,
            )

    # Cooldown blocks resend at 59s
    clock.advance(seconds=59)
    with pytest.raises(ApiError) as exc_cd:
        phone_challenges.issue_challenge(
            db_session,
            purpose="registration",
            phone_e164=PHONE_A,
            email=EMAIL_A,
            user_id=None,
            ip_address=IP_A,
            now=clock(),
            settings=settings,
        )
    assert exc_cd.value.status_code == 429

    # Resend allowed at 60s (simulating background worker died before sending first)
    clock.advance(seconds=1)
    second = phone_challenges.issue_challenge(
        db_session,
        purpose="registration",
        phone_e164=PHONE_A,
        email=EMAIL_A,
        user_id=None,
        ip_address=IP_A,
        now=clock(),
        settings=settings,
    )
    db_session.commit()
    assert second.challenge_id != first.challenge_id

    # Old challenge code rejected
    with pytest.raises(ApiError):
        phone_challenges.verify_challenge(
            db_session,
            challenge_id=first.challenge_id,
            purpose="registration",
            phone_e164=PHONE_A,
            email=EMAIL_A,
            user_id=None,
            sms_code=first.sms_code,
            email_code=first.email_code,
            ip_address=IP_A,
            now=clock(),
            settings=settings,
        )

    # New challenge works
    row = phone_challenges.verify_challenge(
        db_session,
        challenge_id=second.challenge_id,
        purpose="registration",
        phone_e164=PHONE_A,
        email=EMAIL_A,
        user_id=None,
        sms_code=second.sms_code,
        email_code=second.email_code,
        ip_address=IP_A,
        now=clock(),
        settings=settings,
    )
    assert row.id == second.challenge_id

    # Phone verify counter kept all prior attempts across resend (4 wrong + 1 old rejected + 1 valid on new)
    phone_bucket = db_session.scalar(
        select(PhoneRateBucket).where(PhoneRateBucket.scope == "verify_phone")
    )
    assert phone_bucket is not None
    assert phone_bucket.count == 6


def test_deliver_challenge_codes_updates_status_and_invalidates_only_on_reject(pg_schema, caplog) -> None:
    import logging

    engine, _ = pg_schema
    factory = sessionmaker(bind=engine, expire_on_commit=False)
    clock = FakeClock()
    settings = _settings(smtp_url="smtp://mailpit:1025")

    with factory() as session:
        issued_rej = phone_challenges.issue_challenge(
            session,
            purpose="registration",
            phone_e164=PHONE_A,
            email=EMAIL_A,
            user_id=None,
            ip_address=IP_A,
            now=clock(),
            settings=settings,
        )
        session.commit()

    sent_mail: list[tuple[str, str]] = []

    def fake_mail(**kwargs) -> int:
        sent_mail.append((kwargs["recipient"], kwargs["body"]))
        return 1

    with caplog.at_level(logging.INFO):
        phone_challenges.deliver_challenge_codes(
            session_factory=factory,
            issued=issued_rej,
            settings=settings,
            now=clock(),
            sms_sender=lambda **_kw: "rejected",
            email_sender=fake_mail,
        )

    # When SMS is definitively rejected, registration email OTP must be skipped.
    assert len(sent_mail) == 0
    assert issued_rej.sms_code not in caplog.text
    assert PHONE_A not in caplog.text

    with factory() as session:
        row_rej = session.get(PhoneChallenge, issued_rej.challenge_id)
        assert row_rej is not None
        assert row_rej.sms_status == "rejected"
        assert row_rej.email_status == "pending"
        assert row_rej.invalidated_at is not None

    # Timeout ("unknown") keeps challenge usable until expiry
    clock.advance(seconds=61)
    with factory() as session:
        issued_unk = phone_challenges.issue_challenge(
            session,
            purpose="registration",
            phone_e164=PHONE_A,
            email=EMAIL_A,
            user_id=None,
            ip_address=IP_A,
            now=clock(),
            settings=settings,
        )
        session.commit()

    phone_challenges.deliver_challenge_codes(
        session_factory=factory,
        issued=issued_unk,
        settings=settings,
        now=clock(),
        sms_sender=lambda **_kw: "unknown",
        email_sender=fake_mail,
    )

    with factory() as session:
        row_unk = session.get(PhoneChallenge, issued_unk.challenge_id)
        assert row_unk is not None
        assert row_unk.sms_status == "unknown"
        assert row_unk.invalidated_at is None
        verified = phone_challenges.verify_challenge(
            session,
            challenge_id=issued_unk.challenge_id,
            purpose="registration",
            phone_e164=PHONE_A,
            email=EMAIL_A,
            user_id=None,
            sms_code=issued_unk.sms_code,
            email_code=issued_unk.email_code,
            ip_address=IP_A,
            now=clock(),
            settings=settings,
        )
        assert verified.id == issued_unk.challenge_id


def test_fifth_wrong_attempt_invalidates_challenge(db_session) -> None:
    clock = FakeClock()
    settings = _settings()
    user = _make_user(db_session, email=EMAIL_A, phone=PHONE_A, now=clock())

    issued = phone_challenges.issue_challenge(
        db_session,
        purpose="password_reset",
        phone_e164=PHONE_A,
        email=None,
        user_id=user.id,
        ip_address=IP_A,
        now=clock(),
        settings=settings,
    )
    db_session.commit()

    wrong = "000000" if issued.sms_code != "000000" else "999999"
    for _ in range(5):
        with pytest.raises(ApiError):
            phone_challenges.verify_challenge(
                db_session,
                challenge_id=issued.challenge_id,
                purpose="password_reset",
                phone_e164=PHONE_A,
                email=None,
                user_id=user.id,
                sms_code=wrong,
                email_code=None,
                ip_address=IP_A,
                now=clock(),
                settings=settings,
            )

    # Even the real code now fails because challenge was invalidated on 5th wrong try
    with pytest.raises(ApiError):
        phone_challenges.verify_challenge(
            db_session,
            challenge_id=issued.challenge_id,
            purpose="password_reset",
            phone_e164=PHONE_A,
            email=None,
            user_id=user.id,
            sms_code=issued.sms_code,
            email_code=None,
            ip_address=IP_A,
            now=clock(),
            settings=settings,
        )


def test_email_and_ip_limits_across_different_phones(db_session) -> None:
    clock = FakeClock()
    settings = _settings()
    phones = [
        "+84912345601",
        "+84912345602",
        "+84912345603",
        "+84912345604",
        "+84912345605",
        "+84912345606",
    ]
    # 5 phones to the same email succeed
    for idx in range(5):
        phone_challenges.issue_challenge(
            db_session,
            purpose="registration",
            phone_e164=phones[idx],
            email=EMAIL_A,
            user_id=None,
            ip_address=f"203.0.113.{idx + 1}",
            now=clock(),
            settings=settings,
        )
        db_session.commit()

    # 6th phone to the same email is blocked by email send limit
    with pytest.raises(ApiError) as exc_email:
        phone_challenges.issue_challenge(
            db_session,
            purpose="registration",
            phone_e164=phones[5],
            email=EMAIL_A,
            user_id=None,
            ip_address="203.0.113.99",
            now=clock(),
            settings=settings,
        )
    assert exc_email.value.status_code == 429

    # Cleanup test ensures expired buckets/challenges are pruned
    removed = phone_challenges.cleanup_expired_records(
        db_session, now=clock() + timedelta(hours=2)
    )
    db_session.commit()
    assert removed["challenges"] == 5
    assert removed["buckets"] >= 1


def test_concurrent_issue_keeps_single_active_challenge(pg_schema) -> None:
    engine, _ = pg_schema
    factory = sessionmaker(bind=engine, expire_on_commit=False)
    settings = _settings()
    now = START

    def worker(idx: int) -> str:
        with factory() as session:
            try:
                phone_challenges.issue_challenge(
                    session,
                    purpose="registration",
                    phone_e164=PHONE_B,
                    email=f"conc{idx}@example.com",
                    user_id=None,
                    ip_address=f"198.51.100.{idx + 1}",
                    now=now,
                    settings=settings,
                )
                session.commit()
                return "ok"
            except ApiError as exc:
                session.rollback()
                return str(exc.status_code)

    with ThreadPoolExecutor(max_workers=2) as pool:
        results = sorted(pool.map(worker, [0, 1]))

    assert results == ["429", "ok"]
    with factory() as session:
        active = session.scalars(
            select(PhoneChallenge).where(
                PhoneChallenge.phone_e164 == PHONE_B,
                PhoneChallenge.purpose == "registration",
                PhoneChallenge.consumed_at.is_(None),
                PhoneChallenge.invalidated_at.is_(None),
            )
        ).all()
        assert len(active) == 1


def test_send_and_verify_hourly_caps_phone_and_ip(db_session) -> None:
    clock = FakeClock()
    settings = _settings(
        phone_send_limit_per_phone_hour=2,
        phone_send_limit_per_ip_hour=3,
        phone_verify_limit_per_phone_hour=2,
        phone_verify_limit_per_ip_hour=3,
    )

    # send_phone cap = 2
    phone_challenges.consume_send_limits(db_session, purpose="password_reset", phone_e164=PHONE_A, email=None, ip_address="10.0.0.1", now=clock(), settings=settings)
    db_session.commit()
    clock.advance(seconds=61)
    phone_challenges.consume_send_limits(db_session, purpose="password_reset", phone_e164=PHONE_A, email=None, ip_address="10.0.0.2", now=clock(), settings=settings)
    db_session.commit()
    clock.advance(seconds=61)
    with pytest.raises(ApiError) as exc_sp:
        phone_challenges.consume_send_limits(db_session, purpose="password_reset", phone_e164=PHONE_A, email=None, ip_address="10.0.0.3", now=clock(), settings=settings)
    assert exc_sp.value.status_code == 429

    # send_ip cap = 3
    phone_challenges.consume_send_limits(db_session, purpose="password_reset", phone_e164="+84912345611", email=None, ip_address=IP_B, now=clock(), settings=settings)
    phone_challenges.consume_send_limits(db_session, purpose="password_reset", phone_e164="+84912345612", email=None, ip_address=IP_B, now=clock(), settings=settings)
    phone_challenges.consume_send_limits(db_session, purpose="password_reset", phone_e164="+84912345613", email=None, ip_address=IP_B, now=clock(), settings=settings)
    db_session.commit()
    with pytest.raises(ApiError) as exc_si:
        phone_challenges.consume_send_limits(db_session, purpose="password_reset", phone_e164="+84912345614", email=None, ip_address=IP_B, now=clock(), settings=settings)
    assert exc_si.value.status_code == 429

    # verify_phone cap = 2 & verify_ip cap = 3
    phone_challenges.consume_verify_limits(db_session, phone_e164=PHONE_A, ip_address="10.0.1.1", now=clock(), settings=settings)
    phone_challenges.consume_verify_limits(db_session, phone_e164=PHONE_A, ip_address="10.0.1.2", now=clock(), settings=settings)
    db_session.commit()
    with pytest.raises(ApiError) as exc_vp:
        phone_challenges.consume_verify_limits(db_session, phone_e164=PHONE_A, ip_address="10.0.1.3", now=clock(), settings=settings)
    assert exc_vp.value.status_code == 429

    phone_challenges.consume_verify_limits(db_session, phone_e164="+84912345621", ip_address="10.0.2.1", now=clock(), settings=settings)
    phone_challenges.consume_verify_limits(db_session, phone_e164="+84912345622", ip_address="10.0.2.1", now=clock(), settings=settings)
    phone_challenges.consume_verify_limits(db_session, phone_e164="+84912345623", ip_address="10.0.2.1", now=clock(), settings=settings)
    db_session.commit()
    with pytest.raises(ApiError) as exc_vi:
        phone_challenges.consume_verify_limits(db_session, phone_e164="+84912345624", ip_address="10.0.2.1", now=clock(), settings=settings)
    assert exc_vi.value.status_code == 429


def test_deliver_skips_email_when_sms_rejected_and_handles_unexpected_error(pg_schema) -> None:
    engine, _ = pg_schema
    factory = sessionmaker(bind=engine, expire_on_commit=False)
    clock = FakeClock()
    settings = _settings(smtp_url="smtp://mailpit:1025")

    with factory() as session:
        issued_rej = phone_challenges.issue_challenge(
            session,
            purpose="registration",
            phone_e164=PHONE_A,
            email=EMAIL_A,
            user_id=None,
            ip_address=IP_A,
            now=clock(),
            settings=settings,
        )
        session.commit()

    mail_calls = 0

    def spy_mail(**_kw) -> int:
        nonlocal mail_calls
        mail_calls += 1
        return 1

    phone_challenges.deliver_challenge_codes(
        session_factory=factory,
        issued=issued_rej,
        settings=settings,
        now=clock(),
        sms_sender=lambda **_kw: "rejected",
        email_sender=spy_mail,
    )
    assert mail_calls == 0

    # Unexpected exception in SMS sender must NOT leave challenge pending
    clock.advance(seconds=61)
    with factory() as session:
        issued_err = phone_challenges.issue_challenge(
            session,
            purpose="registration",
            phone_e164=PHONE_A,
            email=EMAIL_A,
            user_id=None,
            ip_address=IP_A,
            now=clock(),
            settings=settings,
        )
        session.commit()

    def boom(**_kw):
        raise ValueError("bad template")

    phone_challenges.deliver_challenge_codes(
        session_factory=factory,
        issued=issued_err,
        settings=settings,
        now=clock(),
        sms_sender=boom,
        email_sender=spy_mail,
    )
    assert mail_calls == 0
    with factory() as session:
        row = session.get(PhoneChallenge, issued_err.challenge_id)
        assert row is not None
        assert row.sms_status == "rejected"
        assert row.invalidated_at is not None


def test_maintenance_purge_phone_auth_drains_expired_records(db_session) -> None:
    from app import maintenance

    clock = FakeClock()
    settings = _settings()
    phone_challenges.issue_challenge(
        db_session,
        purpose="registration",
        phone_e164=PHONE_A,
        email=EMAIL_A,
        user_id=None,
        ip_address=IP_A,
        now=clock(),
        settings=settings,
    )
    db_session.commit()

    result = maintenance.purge_phone_auth(db_session, now=clock() + timedelta(hours=2), batch_size=1)
    assert result["challenges"] == 1
    assert result["buckets"] >= 1
    assert db_session.scalars(select(PhoneChallenge)).all() == []
    assert db_session.scalars(select(PhoneRateBucket)).all() == []
