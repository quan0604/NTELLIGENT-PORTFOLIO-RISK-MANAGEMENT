"""Gửi email cảnh báo giá (v3 Task 24) trên PostgreSQL: người nhận, nguồn, ngân sách thử, trạng thái, đồng thời.

Người gửi là bản giả: ghi lại đối số và có thể ném MailError theo kịch bản. Không có kết nối SMTP ngoài.
"""

from __future__ import annotations

import smtplib
import threading
import uuid
from collections.abc import Callable
from functools import partial
from datetime import timedelta
from decimal import Decimal
from typing import Any

import pytest
from pydantic import SecretStr
from sqlalchemy import func, select
from sqlalchemy.orm import Session, sessionmaker

from app.core.config import Settings
from app.db.models import Instrument, Notification, PriceAlert, User
from app.market_data.instruments import sync_catalog
from app.services.mailer import MailError, send_mail
from app.services.price_alert_mail import send_pending
from app.services.price_alerts import evaluate_price
from tests.conftest import START

pytestmark = pytest.mark.postgres

MAILPIT = "smtp://mailpit:1025"
SENDER = "iprm-demo@localhost"
SECRET = "mat-khau-thu-nghiem-khong-that"


class FakeSender:
    """Ghi lại từng lần gửi. Kịch bản: mỗi phần tử là None (gửi được) hoặc MailError cần ném, theo thứ tự."""

    def __init__(self, outcomes: list[BaseException | None] | None = None, before_return: Callable[[], None] | None = None) -> None:
        self.outcomes = list(outcomes or [])
        self.calls: list[dict[str, Any]] = []
        self._before_return = before_return

    def __call__(self, **kwargs: Any) -> int:
        self.calls.append(kwargs)
        if self._before_return is not None:
            hook, self._before_return = self._before_return, None
            hook()
        outcome = self.outcomes.pop(0) if self.outcomes else None
        if isinstance(outcome, BaseException):
            raise outcome
        return 1


def _ids(db: Session) -> dict[str, int]:
    sync_catalog(db)
    db.commit()
    return dict(db.execute(select(Instrument.symbol, Instrument.id)).all())  # type: ignore[arg-type]


def _user(db: Session, email: str) -> uuid.UUID:
    user_id = uuid.uuid4()
    db.add(User(id=user_id, email=email, password_hash="khong-dung", display_name="Test"))
    db.commit()
    return user_id


def _fire(
    db: Session, *, user_id: uuid.UUID, instrument_id: int, source: str, target: str, prev: str, price: str
) -> int:
    """Tạo cảnh báo đang chạy rồi cho giá cắt qua mức bằng đường đánh giá thật của Task 23 (có thông báo trong app)."""
    row = PriceAlert(
        user_id=user_id,
        instrument_id=instrument_id,
        source=source,
        target_price=Decimal(target),
        direction="cross_up",
        status="active",
        created_at=START,
        email_attempts=0,
    )
    db.add(row)
    db.commit()
    fired = evaluate_price(db, instrument_id=instrument_id, source=source, prev=Decimal(prev),
                           price=Decimal(price), now=START)
    db.commit()
    assert fired == [row.id]
    return row.id


def _triggered(
    db: Session,
    *,
    user_id: uuid.UUID,
    instrument_id: int,
    target: str = "50000",
    seconds: int = 0,
    email_status: str = "pending",
    attempts: int = 0,
) -> int:
    row = PriceAlert(
        user_id=user_id,
        instrument_id=instrument_id,
        source="binance_spot",
        target_price=Decimal(target),
        direction="cross_up",
        status="triggered",
        triggered_at=START + timedelta(seconds=seconds),
        triggered_price=Decimal("50100"),
        email_status=email_status,
        email_attempts=attempts,
        created_at=START,
    )
    db.add(row)
    db.commit()
    return row.id


def _settings(settings_factory: Callable[..., Settings], **overrides: Any) -> Settings:
    values: dict[str, Any] = {"smtp_url": MAILPIT, "smtp_from": SENDER}
    values.update(overrides)
    return settings_factory(**values)


def _row(db: Session, alert_id: int) -> tuple[str, int, str]:
    """Đọc các cột kiểm tra bằng truy vấn cột (không qua bộ nhớ đệm đối tượng): (email_status, attempts, source)."""
    status, attempts, source = db.execute(
        select(PriceAlert.email_status, PriceAlert.email_attempts, PriceAlert.source).where(PriceAlert.id == alert_id)
    ).one()
    return status, attempts, source


def _notes(db: Session, user_id: uuid.UUID) -> int:
    return int(db.scalar(select(func.count()).select_from(Notification).where(Notification.user_id == user_id)) or 0)


@pytest.fixture
def ids(db_session: Session) -> dict[str, int]:
    return _ids(db_session)


# --- nội dung, người nhận, nguồn ----------------------------------------------------------------


@pytest.mark.parametrize(
    ("symbol", "source", "prev", "price", "target", "label"),
    [
        ("BTCUSDT", "binance_spot", "100", "110", "105", "Binance Spot"),
        ("XAUUSD", "binance_futures", "3700", "3751", "3750", "Hợp đồng Binance XAUUSDT"),
        ("EURUSD", "simulated", "1.07", "1.09", "1.08", "Mô phỏng"),
    ],
)
def test_pending_alert_goes_to_its_owner_with_its_own_source_and_becomes_sent(
    db_session: Session,
    ids: dict[str, int],
    settings_factory: Callable[..., Settings],
    symbol: str,
    source: str,
    prev: str,
    price: str,
    target: str,
    label: str,
) -> None:
    owner = _user(db_session, "chu.so.huu@example.test")
    alert_id = _fire(db_session, user_id=owner, instrument_id=ids[symbol], source=source,
                     target=target, prev=prev, price=price)
    sender = FakeSender()

    processed = send_pending(db_session, now=START, settings=_settings(settings_factory), send=sender)

    assert processed == 1
    assert len(sender.calls) == 1
    call = sender.calls[0]
    assert call["recipient"] == "chu.so.huu@example.test"
    assert call["sender"] == SENDER
    assert call["smtp_url"] == MAILPIT
    assert symbol in call["subject"]
    assert label in call["body"]
    assert f"{symbol} đã chạm {target}" in call["body"]
    assert f"kích hoạt: {price}" in call["body"]
    assert "UTC" in call["body"]
    status, attempts, stored_source = _row(db_session, alert_id)
    assert (status, attempts, stored_source) == ("sent", 1, source)


def test_send_uses_one_attempt_per_pass_so_the_counter_is_real(
    db_session: Session, ids: dict[str, int], settings_factory: Callable[..., Settings]
) -> None:
    owner = _user(db_session, "mot.lan.thu@example.test")
    _triggered(db_session, user_id=owner, instrument_id=ids["BTCUSDT"])
    sender = FakeSender()

    send_pending(db_session, now=START, settings=_settings(settings_factory), send=sender)

    assert [call["max_attempts"] for call in sender.calls] == [1]


# --- ngân sách thử, trạng thái cuối -------------------------------------------------------------


def test_two_transient_failures_then_success_marks_sent_after_three_attempts(
    db_session: Session, ids: dict[str, int], settings_factory: Callable[..., Settings]
) -> None:
    owner = _user(db_session, "thu.lai@example.test")
    alert_id = _triggered(db_session, user_id=owner, instrument_id=ids["BTCUSDT"])
    sender = FakeSender([MailError("smtp_unavailable", 1), MailError("smtp_unavailable", 1), None])
    settings = _settings(settings_factory)

    send_pending(db_session, now=START, settings=settings, send=sender)
    assert _row(db_session, alert_id)[:2] == ("pending", 1)
    send_pending(db_session, now=START, settings=settings, send=sender)
    assert _row(db_session, alert_id)[:2] == ("pending", 2)
    send_pending(db_session, now=START, settings=settings, send=sender)

    assert _row(db_session, alert_id)[:2] == ("sent", 3)
    assert len(sender.calls) == 3


def test_three_transient_failures_mark_failed_keep_the_app_notice_and_stop_retrying(
    db_session: Session, ids: dict[str, int], settings_factory: Callable[..., Settings]
) -> None:
    owner = _user(db_session, "ba.lan.loi@example.test")
    alert_id = _fire(db_session, user_id=owner, instrument_id=ids["BTCUSDT"], source="binance_spot",
                     target="105", prev="100", price="110")
    sender = FakeSender([MailError("smtp_unavailable", 1)] * 3)
    settings = _settings(settings_factory)

    for _ in range(3):
        send_pending(db_session, now=START, settings=settings, send=sender)
    assert _row(db_session, alert_id)[:2] == ("failed", 3)

    send_pending(db_session, now=START, settings=settings, send=sender)

    assert len(sender.calls) == 3
    assert _row(db_session, alert_id)[:2] == ("failed", 3)
    assert _notes(db_session, owner) == 1


def test_auth_failure_is_permanent_and_stops_the_pass_at_once(
    db_session: Session, ids: dict[str, int], settings_factory: Callable[..., Settings]
) -> None:
    owner = _user(db_session, "xac.thuc.loi@example.test")
    first = _triggered(db_session, user_id=owner, instrument_id=ids["BTCUSDT"], target="50000", seconds=0)
    second = _triggered(db_session, user_id=owner, instrument_id=ids["BTCUSDT"], target="50001", seconds=1)
    third = _triggered(db_session, user_id=owner, instrument_id=ids["BTCUSDT"], target="50002", seconds=2)
    sender = FakeSender([MailError("smtp_auth_failed", 1)])

    processed = send_pending(db_session, now=START, settings=_settings(settings_factory), send=sender)

    assert processed == 1
    assert len(sender.calls) == 1
    assert _row(db_session, first)[:2] == ("failed", 1)
    assert _row(db_session, second)[:2] == ("pending", 0)
    assert _row(db_session, third)[:2] == ("pending", 0)


def test_recipient_refusal_fails_only_that_alert_and_the_pass_continues(
    db_session: Session, ids: dict[str, int], settings_factory: Callable[..., Settings]
) -> None:
    owner = _user(db_session, "tu.choi@example.test")
    first = _triggered(db_session, user_id=owner, instrument_id=ids["BTCUSDT"], target="50000", seconds=0)
    second = _triggered(db_session, user_id=owner, instrument_id=ids["BTCUSDT"], target="50001", seconds=1)
    sender = FakeSender([MailError("recipient_refused", 1), None])

    processed = send_pending(db_session, now=START, settings=_settings(settings_factory), send=sender)

    assert processed == 2
    assert _row(db_session, first)[:2] == ("failed", 1)
    assert _row(db_session, second)[:2] == ("sent", 1)


def test_empty_smtp_url_marks_skipped_without_calling_smtp_and_skipped_is_terminal(
    db_session: Session, ids: dict[str, int], settings_factory: Callable[..., Settings]
) -> None:
    owner = _user(db_session, "chua.cau.hinh@example.test")
    alert_id = _fire(db_session, user_id=owner, instrument_id=ids["BTCUSDT"], source="binance_spot",
                     target="105", prev="100", price="110")
    sender = FakeSender()

    send_pending(db_session, now=START, settings=_settings(settings_factory, smtp_url=""), send=sender)

    assert sender.calls == []
    assert _row(db_session, alert_id)[:2] == ("skipped", 0)
    assert _notes(db_session, owner) == 1

    send_pending(db_session, now=START, settings=_settings(settings_factory), send=sender)
    assert sender.calls == []
    assert _row(db_session, alert_id)[:2] == ("skipped", 0)


@pytest.mark.parametrize(
    ("user", "password", "starttls"),
    [("svc", SECRET, False), ("svc", "", True), ("", SECRET, True)],
)
def test_incomplete_or_unsafe_auth_config_touches_no_row_and_sends_nothing(
    db_session: Session,
    ids: dict[str, int],
    settings_factory: Callable[..., Settings],
    user: str,
    password: str,
    starttls: bool,
) -> None:
    owner = _user(db_session, "cau.hinh.xau@example.test")
    alert_id = _triggered(db_session, user_id=owner, instrument_id=ids["BTCUSDT"])
    sender = FakeSender()
    settings = _settings(settings_factory, smtp_user=user, smtp_password=SecretStr(password), smtp_starttls=starttls)

    processed = send_pending(db_session, now=START, settings=settings, send=sender)

    assert processed == 0
    assert sender.calls == []
    assert _row(db_session, alert_id)[:2] == ("pending", 0)


def test_rows_in_a_final_state_are_never_sent_again(
    db_session: Session, ids: dict[str, int], settings_factory: Callable[..., Settings]
) -> None:
    owner = _user(db_session, "da.xong@example.test")
    for status in ("sent", "failed", "skipped"):
        _triggered(db_session, user_id=owner, instrument_id=ids["BTCUSDT"], target=str(50000 + len(status)),
                   email_status=status)
    sender = FakeSender()

    processed = send_pending(db_session, now=START, settings=_settings(settings_factory), send=sender)

    assert processed == 0
    assert sender.calls == []


def _login_script(outcomes: list[BaseException | None]) -> tuple[type, list[str]]:
    """SMTP giả: mỗi lần đăng nhập lấy một kết quả (None là đăng nhập được). Trả lớp và danh sách các lần mở kết nối."""
    queue = list(outcomes)
    opened: list[str] = []

    class LoginScriptSMTP:
        def __init__(self, host: str, port: int, timeout: float) -> None:
            opened.append(host)

        def __enter__(self) -> "LoginScriptSMTP":
            return self

        def __exit__(self, *exc: object) -> bool:
            return False

        def starttls(self, *, context: Any = None) -> None:
            return None

        def login(self, user: str, password: str) -> None:
            outcome = queue.pop(0) if queue else None
            if outcome is not None:
                raise outcome

        def send_message(self, message: Any) -> None:
            return None

    return LoginScriptSMTP, opened


def _authenticated(settings_factory: Callable[..., Settings]) -> Settings:
    return _settings(settings_factory, smtp_user="dich-vu-thu-nghiem", smtp_password=SECRET, smtp_starttls=True)


def test_login_454_then_success_is_pending_after_pass_one_and_sent_after_pass_two(
    db_session: Session, ids: dict[str, int], settings_factory: Callable[..., Settings]
) -> None:
    owner = _user(db_session, "dang.nhap.tam@example.test")
    alert_id = _triggered(db_session, user_id=owner, instrument_id=ids["BTCUSDT"])
    factory, opened = _login_script([smtplib.SMTPAuthenticationError(454, b"4.7.0 temporary")])
    sender = partial(send_mail, smtp_factory=factory, sleep=lambda _seconds: None)
    settings = _authenticated(settings_factory)

    send_pending(db_session, now=START, settings=settings, send=sender)
    assert _row(db_session, alert_id)[:2] == ("pending", 1)

    send_pending(db_session, now=START, settings=settings, send=sender)
    assert _row(db_session, alert_id)[:2] == ("sent", 2)
    assert len(opened) == 2


def test_login_454_three_passes_mark_failed_keep_the_notice_and_stop_sending(
    db_session: Session, ids: dict[str, int], settings_factory: Callable[..., Settings]
) -> None:
    owner = _user(db_session, "dang.nhap.ba.lan@example.test")
    alert_id = _fire(db_session, user_id=owner, instrument_id=ids["BTCUSDT"], source="binance_spot",
                     target="105", prev="100", price="110")
    # Lần thứ tư thành công nếu còn bị gọi: phải không xảy ra.
    factory, opened = _login_script([smtplib.SMTPAuthenticationError(454, b"4.7.0 temporary")] * 3 + [None])
    sender = partial(send_mail, smtp_factory=factory, sleep=lambda _seconds: None)
    settings = _authenticated(settings_factory)

    for _ in range(3):
        send_pending(db_session, now=START, settings=settings, send=sender)
    assert _row(db_session, alert_id)[:2] == ("failed", 3)

    send_pending(db_session, now=START, settings=settings, send=sender)

    assert len(opened) == 3
    assert _row(db_session, alert_id)[:2] == ("failed", 3)
    assert _notes(db_session, owner) == 1


def test_login_535_stops_the_pass_marks_that_alert_failed_and_leaves_untried_rows_pending(
    db_session: Session, ids: dict[str, int], settings_factory: Callable[..., Settings]
) -> None:
    owner = _user(db_session, "dang.nhap.sai@example.test")
    first = _triggered(db_session, user_id=owner, instrument_id=ids["BTCUSDT"], target="50000", seconds=0)
    second = _triggered(db_session, user_id=owner, instrument_id=ids["BTCUSDT"], target="50001", seconds=1)
    third = _triggered(db_session, user_id=owner, instrument_id=ids["BTCUSDT"], target="50002", seconds=2)
    factory, opened = _login_script([smtplib.SMTPAuthenticationError(535, b"5.7.8 rejected")])
    sender = partial(send_mail, smtp_factory=factory, sleep=lambda _seconds: None)

    processed = send_pending(db_session, now=START, settings=_authenticated(settings_factory), send=sender)

    assert processed == 1
    assert len(opened) == 1
    assert _row(db_session, first)[:2] == ("failed", 1)
    assert _row(db_session, second)[:2] == ("pending", 0)
    assert _row(db_session, third)[:2] == ("pending", 0)


# --- giới hạn lượt và đồng thời ----------------------------------------------------------------


def test_one_pass_takes_at_most_twenty_and_the_next_pass_takes_the_rest(
    db_session: Session, ids: dict[str, int], settings_factory: Callable[..., Settings]
) -> None:
    owner = _user(db_session, "nhieu.canh.bao@example.test")
    alert_ids = [
        _triggered(db_session, user_id=owner, instrument_id=ids["BTCUSDT"], target=str(50000 + index), seconds=index)
        for index in range(25)
    ]
    sender = FakeSender()
    settings = _settings(settings_factory)

    assert send_pending(db_session, now=START, settings=settings, send=sender) == 20
    assert send_pending(db_session, now=START, settings=settings, send=sender) == 5

    assert len(sender.calls) == 25
    attempts = db_session.execute(select(PriceAlert.email_attempts).where(PriceAlert.id.in_(alert_ids))).scalars().all()
    assert sum(attempts) == len(sender.calls) == 25
    assert set(db_session.execute(select(PriceAlert.email_status).where(PriceAlert.id.in_(alert_ids))).scalars()) == {"sent"}


def test_a_second_session_running_inside_the_first_sends_nothing_for_rows_the_first_holds(
    pg_schema: Any, ids: dict[str, int], settings_factory: Callable[..., Settings]
) -> None:
    """Thứ tự cố định: phiên B chạy đúng lúc phiên A đang giữ khóa dòng ở lượt gửi đầu tiên. Không dùng sleep."""
    engine, _schema = pg_schema
    factory = sessionmaker(bind=engine, expire_on_commit=False)
    setup = factory()
    owner = _user(setup, "song.song@example.test")
    alert_ids = [
        _triggered(setup, user_id=owner, instrument_id=ids["BTCUSDT"], target=str(50000 + index), seconds=index)
        for index in range(2)
    ]
    setup.close()
    settings = _settings(settings_factory)
    other = FakeSender()
    inner: list[int] = []

    def second_session_pass() -> None:
        session_b = factory()
        try:
            inner.append(send_pending(session_b, now=START, settings=settings, send=other))
        finally:
            session_b.close()

    first = FakeSender(before_return=second_session_pass)
    session_a = factory()
    try:
        processed = send_pending(session_a, now=START, settings=settings, send=first)
    finally:
        session_a.close()

    assert processed == 2
    assert inner == [0]
    assert other.calls == []
    assert len(first.calls) == 2
    check = factory()
    try:
        assert set(check.execute(select(PriceAlert.email_status).where(PriceAlert.id.in_(alert_ids))).scalars()) == {"sent"}
    finally:
        check.close()


def test_two_threads_send_each_alert_exactly_once(
    pg_schema: Any, ids: dict[str, int], settings_factory: Callable[..., Settings]
) -> None:
    engine, _schema = pg_schema
    factory = sessionmaker(bind=engine, expire_on_commit=False)
    setup = factory()
    owner = _user(setup, "dong.thoi@example.test")
    alert_ids = [
        _triggered(setup, user_id=owner, instrument_id=ids["BTCUSDT"], target=str(50000 + index), seconds=index)
        for index in range(3)
    ]
    setup.close()
    settings = _settings(settings_factory)
    sender = FakeSender()
    barrier = threading.Barrier(2)
    errors: list[BaseException] = []

    def worker() -> None:
        db = factory()
        try:
            barrier.wait(timeout=10)
            send_pending(db, now=START, settings=settings, send=sender)
        except BaseException as exc:  # noqa: BLE001 - đưa lỗi của luồng về luồng kiểm tra
            errors.append(exc)
        finally:
            db.close()

    threads = [threading.Thread(target=worker) for _ in range(2)]
    for thread in threads:
        thread.start()
    for thread in threads:
        thread.join(timeout=30)

    assert errors == []
    assert len(sender.calls) == 3
    check = factory()
    try:
        rows = check.execute(select(PriceAlert.email_status, PriceAlert.email_attempts).where(PriceAlert.id.in_(alert_ids))).all()
        assert [(status, attempts) for status, attempts in rows] == [("sent", 1)] * 3
    finally:
        check.close()
