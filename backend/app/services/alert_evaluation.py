"""Đánh giá cảnh báo một lượt (V2B3 · E5, FX-7): quan sát, chống gửi lặp, thông báo và email.

Lớp dịch vụ đọc quan sát từ cơ sở dữ liệu hoặc từ tệp mô phỏng, gọi engine thuần `app.analytics.alert_eval`, rồi
ghi sự kiện bắn, thông báo trong ứng dụng và gửi email. Sự kiện bị chặn không được ghi vào `alert_events`; số lượng
được trả trong kết quả và job_runs.

- Chống trùng ở mức cơ sở dữ liệu: `alert_events.dedupe_key` duy nhất, ghi bằng ON CONFLICT DO NOTHING.
- Trạng thái quy tắc (`armed`, `last_fired_on`) được lưu trên `alert_rules` để hysteresis và cooldown đúng qua các lượt.
- Khóa advisory để hai lượt đồng thời không bắn trùng.
- Quan sát có `session` khác `as_of` bị bỏ qua trong lượt này. Đây là hành vi của lệnh `evaluate-alerts --as-of D`.
"""

from __future__ import annotations

import json
import uuid
from collections import defaultdict
from dataclasses import dataclass
from datetime import date, datetime
from decimal import Decimal, InvalidOperation
from pathlib import Path
from typing import Any

from sqlalchemy import select, text, update
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.orm import Session

from app.analytics import alert_eval
from app.analytics.alert_eval import RSI_KINDS, SMA_KINDS, AlertInputError, Observation, Rule, RuleState
from app.analytics.indicators import rsi, sma
from app.analytics.paper_matching import Fill, nav_series, performance
from app.core.config import ConfigurationError
from app.core.errors import ApiError
from app.db.models import (
    AlertEvent,
    AlertRule,
    Asset,
    JobRun,
    Notification,
    PaperGroup,
    PriceHistory,
    PriceSyncRun,
    Portfolio,
    Transaction,
    User,
)
from app.services import analytics_v2, paper_trading
from app.services.mailer import MailError, send_mail
from app.services.market import load_bars
from app.services.markets import list_sessions

ADVISORY_KEY = "iprm:evaluate-alerts"
JOB = "evaluate-alerts"
SYNC_FAILED_VALUES = ("failed", "partial", "success")


@dataclass(frozen=True, slots=True)
class FeedRow:
    rule_id: int
    session: date
    value: str


def load_simulated_feed(path: Path) -> list[FeedRow]:
    """Tệp mô phỏng: danh sách {rule_id, date, value}. Chỉ dùng cho QA và kiểm FX-7 trên DB thử."""
    raw = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(raw, list):
        raise AlertInputError("Tệp quan sát phải là danh sách JSON.")
    rows: list[FeedRow] = []
    for item in raw:
        try:
            rows.append(FeedRow(int(item["rule_id"]), date.fromisoformat(str(item["date"])), str(item["value"])))
        except (KeyError, TypeError, ValueError):
            raise AlertInputError("Mỗi quan sát cần rule_id, date và value hợp lệ.") from None
    return rows


def _state_of(rule: AlertRule, keys: set[str]) -> RuleState:
    return RuleState(armed=rule.armed, last_fired=rule.last_fired_on, fired_keys=frozenset(keys))


def _position_quantities(db: Session, portfolio_id: uuid.UUID, as_of: date) -> dict[int, Decimal]:
    positions: dict[int, Decimal] = defaultdict(lambda: Decimal("0"))
    rows = db.scalars(
        select(Transaction).where(Transaction.portfolio_id == portfolio_id, Transaction.trade_date <= as_of)
        .order_by(Transaction.sequence)
    )
    for row in rows:
        if row.asset_id is None or row.quantity is None:
            continue
        if row.type in ("buy", "stock_dividend"):
            positions[row.asset_id] += row.quantity
        elif row.type == "sell":
            positions[row.asset_id] -= row.quantity
    return {asset: qty for asset, qty in positions.items() if qty != 0}


def _previous_session(db: Session, as_of: date) -> date | None:
    _cutoff, calendar_id = paper_trading._exchange_context(db, paper_trading.PAPER_EXCHANGE)
    rows = list_sessions(db, calendar_id=calendar_id, start=date(2015, 1, 1), end=as_of)
    return rows[-2].session_date if len(rows) >= 2 else None


def _close(db: Session, asset_id: int, session: date) -> Decimal | None:
    return db.scalar(
        select(PriceHistory.close).where(PriceHistory.asset_id == asset_id, PriceHistory.session_date == session)
    )


def _indicator_value(db: Session, rule: AlertRule, as_of: date) -> str | None:
    """Loại SMA: % giá đóng cách đường trung bình. Loại RSI: RSI 14. None khi không có giá đúng phiên hoặc thiếu lịch sử.

    Chỉ dùng nến đến hết `as_of`. Giữ tám chữ số thập phân (đúng độ chính xác lưu trữ) để so sánh nghiêm ngặt,
    không làm tròn về hai chữ số trước khi so với ngưỡng.
    """
    bars = [bar for bar in load_bars(db, rule.asset_id) if bar.day <= as_of]
    if not bars or bars[-1].day != as_of:
        return None
    closes = [bar.close for bar in bars]
    if rule.kind in SMA_KINDS:
        average = sma(closes, rule.window_days) if rule.window_days else None
        number = None if average is None else (closes[-1] / average - Decimal("1")) * Decimal("100")
    else:
        number = rsi(closes)
    return None if number is None else format(number.quantize(Decimal("0.00000001")), "f")


def _alert_message(db: Session, rule: AlertRule, session: date, value: str) -> str:
    """Câu thông báo. Loại chỉ báo viết bằng tiếng Việt, có mã, ngày và giá trị (hai chữ số); loại cũ giữ nguyên câu."""
    if rule.kind not in (*SMA_KINDS, *RSI_KINDS):
        return f"Quy tắc {rule.kind} kích hoạt ngày {session.isoformat()} (giá trị {value})."
    symbol = db.scalar(select(Asset.symbol).where(Asset.id == rule.asset_id))
    day = session.strftime("%d/%m/%Y")
    shown = format(Decimal(value).quantize(Decimal("0.01")), "f")
    if rule.kind in SMA_KINDS:
        side = "trên" if rule.kind == "price_above_sma" else "dưới"
        return f"{symbol} đóng cửa {side} đường trung bình {rule.window_days} phiên ngày {day} (cách đường {shown}%)."
    side = "vượt" if rule.kind == "rsi_above" else "xuống dưới"
    return f"RSI 14 của {symbol} là {shown}, {side} mức {format(rule.threshold.normalize(), 'f')} ngày {day}."


def _db_observations(
    db: Session, rules: list[AlertRule], as_of: date, now: datetime
) -> tuple[list[Observation], list[int]]:
    """Quan sát lấy từ dữ liệu của hệ thống. Quy tắc không có quan sát được trả trong danh sách `skipped`."""
    observations: list[Observation] = []
    skipped: list[int] = []
    latest_sync = db.scalar(select(PriceSyncRun).order_by(PriceSyncRun.started_at.desc()).limit(1))
    previous = _previous_session(db, as_of)
    for rule in rules:
        rid = str(rule.id)
        if rule.kind == "sync_failed":
            status = latest_sync.status if latest_sync is not None else "success"
            observations.append(Observation(rid, as_of, status if status in ("failed", "partial") else "success"))
        elif rule.kind == "missing_price" and rule.portfolio_id is not None:
            portfolio = db.get(Portfolio, rule.portfolio_id)
            if portfolio is None:
                skipped.append(rule.id)
                continue
            missing = any(
                _close(db, asset, as_of) is None for asset in _position_quantities(db, portfolio.id, as_of)
            )
            observations.append(Observation(rid, as_of, "true" if missing else "false"))
        elif rule.kind == "price_change" and rule.asset_id is not None:
            now_close = _close(db, rule.asset_id, as_of)
            prev_close = _close(db, rule.asset_id, previous) if previous else None
            if now_close is None or prev_close is None or prev_close == 0:
                skipped.append(rule.id)
                continue
            change = (now_close / prev_close - Decimal("1")) * Decimal("100")
            observations.append(Observation(rid, as_of, format(change.quantize(Decimal("0.01")), "f")))
        elif rule.kind in (*SMA_KINDS, *RSI_KINDS) and rule.asset_id is not None:
            value = _indicator_value(db, rule, as_of)
            if value is None:
                skipped.append(rule.id)
            else:
                observations.append(Observation(rid, as_of, value))
        elif rule.kind in ("weight_above", "drawdown_below") and rule.portfolio_id is not None:
            value = _risk_value(db, rule, as_of, now)
            if value is None:
                skipped.append(rule.id)
            else:
                observations.append(Observation(rid, as_of, value))
        else:
            skipped.append(rule.id)
    return observations, skipped


def _risk_value(db: Session, rule: AlertRule, as_of: date, now: datetime) -> str | None:
    """Giá trị (%) của quy tắc `weight_above` hoặc `drawdown_below` tại `as_of`. None nghĩa là chưa đánh giá được.

    Danh mục thật dùng đúng API phân bổ (tỷ trọng theo mã) và chỉ số TWR của API rủi ro (MDD). Danh mục giấy dùng sổ.
    Mọi số đọc đều chỉ tính giao dịch có trade_date <= as_of.
    """
    portfolio = db.get(Portfolio, rule.portfolio_id)
    if portfolio is None:
        return None
    try:
        if portfolio.kind == "real":
            if rule.kind == "weight_above":
                return analytics_v2.max_symbol_weight_percent(db, portfolio=portfolio, as_of=as_of, now=now)
            return analytics_v2.max_drawdown_percent(db, portfolio=portfolio, as_of=as_of, now=now)
    except ApiError:
        # Thiếu tỷ giá trong phạm vi tra cứu: chưa đánh giá, không bắn cảnh báo sai.
        return None
    return _paper_risk_value(db, rule, as_of)


def _paper_risk_value(db: Session, rule: AlertRule, as_of: date) -> str | None:
    """Tỷ trọng lớn nhất (%) hoặc sụt giảm từ đỉnh (%) của danh mục giấy, tại `as_of`."""
    portfolio = db.get(Portfolio, rule.portfolio_id)
    if portfolio is None or portfolio.kind != "paper":
        return None
    state = paper_trading._ledger_state(db, portfolio.id, as_of=as_of)
    group = db.get(PaperGroup, portfolio.paper_group_id) if portfolio.paper_group_id else None
    if group is None:
        return None
    _cutoff, calendar_id = paper_trading._exchange_context(db, paper_trading.PAPER_EXCHANGE)
    sessions = [row.session_date for row in list_sessions(db, calendar_id=calendar_id, start=group.start_date,
                                                           end=as_of)]
    if rule.kind == "weight_above":
        values: dict[int, Decimal] = {}
        for asset_key, qty in state.positions.items():
            if qty == 0:
                continue
            close = _close(db, int(asset_key), as_of)
            if close is None:
                return None
            values[int(asset_key)] = qty * close
        if not values:
            return "0.00"
        total = state.cash + sum(values.values())
        if total <= 0:
            return None
        weight = max(values.values()) / total * Decimal("100")
        return format(weight.quantize(Decimal("0.01")), "f")
    if not sessions:
        return None
    fills, start_cash = _paper_fills(db, portfolio.id, as_of)
    asset_ids = {int(fill.asset) for fill in fills}
    closes = paper_trading._closes(db, asset_ids, sessions[0], as_of)
    navs = nav_series(
        sessions=sessions,
        closes=closes,
        fills=fills,
        start_cash=start_cash,
        start_session=sessions[0],
        as_of=as_of,
    )
    _twr, mdd = performance(navs)
    if mdd is None:
        return None
    return format((mdd * Decimal("100")).quantize(Decimal("0.01")), "f")


def _paper_fills(db: Session, portfolio_id: uuid.UUID, as_of: date) -> tuple[list[Fill], Decimal]:
    """Các lệnh đã khớp của danh mục giấy đến `as_of` và vốn ban đầu, theo sổ (chỉ trade_date <= as_of)."""
    ledger = list(
        db.scalars(
            select(Transaction)
            .where(Transaction.portfolio_id == portfolio_id, Transaction.trade_date <= as_of)
            .order_by(Transaction.sequence)
        )
    )
    start_cash = next((row.amount for row in ledger if row.type == "deposit"), None) or Decimal("0")
    fills = [
        Fill(
            order_id=str(row.id),
            user=str(portfolio_id),
            asset=str(row.asset_id),
            side=row.type,
            quantity=row.quantity or Decimal("0"),
            status="filled",
            target_session=row.trade_date,
            fill_session=row.trade_date,
            fill_price=row.price,
            fee=row.fee,
            tax=row.tax,
        )
        for row in ledger
        if row.type in ("buy", "sell") and row.source == "paper"
    ]
    return fills, start_cash


def _notify_and_deliver(
    db: Session,
    *,
    rule: AlertRule,
    event_session: date,
    value: str,
    user: User,
    now: datetime,
    smtp_url: str,
    smtp_from: str,
    smtp_username: str | None = None,
    smtp_password: str | None = None,
    smtp_starttls: bool = False,
) -> str:
    """Tạo thông báo trong ứng dụng và gửi email nếu quy tắc có kênh email. Trả về trường delivery."""
    title = "Cảnh báo danh mục"
    body = _alert_message(db, rule, event_session, value)
    delivery = "in_app"
    if "in_app" in rule.channels:
        db.add(Notification(user_id=user.id, kind="alert", title=title, body=body, link=None, created_at=now))
    if "email" in rule.channels:
        try:
            send_mail(
                smtp_url=smtp_url,
                sender=smtp_from,
                recipient=user.email,
                subject=title,
                body=body,
                username=smtp_username,
                password=smtp_password,
                starttls=smtp_starttls,
            )
            delivery = "email"
        except (MailError, ConfigurationError):
            delivery = "email_failed"
    return delivery


def evaluate_alerts(
    db: Session,
    *,
    as_of: date,
    now: datetime,
    feed: list[FeedRow] | None,
    smtp_url: str,
    smtp_from: str,
    smtp_username: str | None = None,
    smtp_password: str | None = None,
    smtp_starttls: bool = False,
    cooldown_hours_default: int = 24,
) -> dict[str, Any]:
    db.execute(text("SELECT pg_advisory_xact_lock(hashtext(:k))"), {"k": ADVISORY_KEY})
    _cutoff, calendar_id = paper_trading._exchange_context(db, paper_trading.PAPER_EXCHANGE)
    snapped = list_sessions(db, calendar_id=calendar_id, start=date(2015, 1, 1), end=as_of)
    if not snapped:
        raise ValueError("Không có phiên nào để đánh giá.")
    as_of = snapped[-1].session_date

    rules = list(db.scalars(select(AlertRule).where(AlertRule.is_active.is_(True)).order_by(AlertRule.id)))
    rule_by_id = {str(rule.id): rule for rule in rules}
    keys_by_rule: dict[int, set[str]] = defaultdict(set)
    for rule_id, key in db.execute(select(AlertEvent.rule_id, AlertEvent.dedupe_key)):
        keys_by_rule[rule_id].add(key)

    if feed is None:
        observations, skipped = _db_observations(db, rules, as_of, now)
        simulated = False
    else:
        observations = [
            Observation(str(row.rule_id), row.session, row.value)
            for row in feed
            if row.session == as_of and str(row.rule_id) in rule_by_id
        ]
        skipped = []
        simulated = True

    engine_rules = [
        Rule(
            rule_id=str(rule.id),
            kind=rule.kind,
            threshold=rule.threshold,
            cooldown_hours=rule.cooldown_hours,
        )
        for rule in rules
    ]
    states = {str(rule.id): _state_of(rule, keys_by_rule.get(rule.id, set())) for rule in rules}
    events, new_states = alert_eval.evaluate(engine_rules, observations, states, cooldown_hours=cooldown_hours_default)

    fired = suppressed = 0
    suppressed_reasons: dict[str, int] = defaultdict(int)
    for event in events:
        rule = rule_by_id[event.rule_id]
        if event.status == "suppressed":
            suppressed += 1
            suppressed_reasons[event.reason or "unknown"] += 1
            continue
        if event.status != "fired":
            continue
        value_number = None
        try:
            value_number = Decimal(event.value)
        except InvalidOperation:
            value_number = None
        inserted = db.execute(
            insert(AlertEvent)
            .values(
                rule_id=rule.id,
                session_date=event.session,
                observed_value=value_number,
                status="fired",
                delivery=None,
                dedupe_key=event.dedupe_key,
                created_at=now,
            )
            .on_conflict_do_nothing(index_elements=["dedupe_key"])
            .returning(AlertEvent.id)
        ).scalar()
        if inserted is None:
            suppressed += 1
            suppressed_reasons["duplicate_dedupe_key"] += 1
            continue
        user = db.get(User, rule.user_id)
        delivery = (
            _notify_and_deliver(
                db,
                rule=rule,
                event_session=event.session,
                value=event.value,
                user=user,
                now=now,
                smtp_url=smtp_url,
                smtp_from=smtp_from,
                smtp_username=smtp_username,
                smtp_password=smtp_password,
                smtp_starttls=smtp_starttls,
            )
            if user is not None
            else "in_app"
        )
        db.execute(
            update(AlertEvent)
            .where(AlertEvent.id == inserted)
            .values(delivery=delivery, status="sent" if delivery in ("in_app", "email") else "fired")
        )
        fired += 1

    for rule_key, new in new_states.items():
        rule = rule_by_id[rule_key]
        rule.armed = new.armed
        rule.last_fired_on = new.last_fired

    summary = {
        "as_of": as_of.isoformat(),
        "evaluated": len(observations),
        "fired": fired,
        "suppressed": suppressed,
        "suppressed_reasons": dict(suppressed_reasons),
        "skipped": len(skipped),
        "is_simulated": simulated,
    }
    db.add(JobRun(job=JOB, as_of=as_of, started_at=now, finished_at=now, status="success", detail=summary))
    db.commit()
    return summary
