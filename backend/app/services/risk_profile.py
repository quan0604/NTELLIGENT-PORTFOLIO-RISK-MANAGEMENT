"""Hồ sơ rủi ro: tính risk_category theo docs/tv2/erd.md và lưu theo kiểu thay toàn bộ (D13, D14)."""

from __future__ import annotations

import uuid
from dataclasses import dataclass
from datetime import datetime
from decimal import ROUND_HALF_UP, Decimal

from sqlalchemy import select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.orm import Session

from app.core.errors import ApiError
from app.db.models import RiskProfile
from app.services import audit

_VOLATILITY_POINTS = {"low": 0, "medium": 1, "high": 2}
_CENT = Decimal("0.01")


@dataclass(frozen=True)
class RiskProfileData:
    goal: str
    horizon_years: int
    volatility_tolerance: str
    loss_tolerance_pct: Decimal
    liquidity_need: str
    investment_style: str


def _loss_points(loss_tolerance_pct: Decimal) -> int:
    if loss_tolerance_pct < 10:
        return 0
    if loss_tolerance_pct < 25:
        return 1
    return 2


def _horizon_points(horizon_years: int) -> int:
    if horizon_years < 3:
        return 0
    if horizon_years < 10:
        return 1
    return 2


def compute_risk_category(
    *, volatility_tolerance: str, loss_tolerance_pct: Decimal, horizon_years: int
) -> str:
    """Tổng điểm 0–2 là conservative, 3–4 là balanced, 5–6 là aggressive. Chỉ để tham khảo."""
    total = (
        _VOLATILITY_POINTS[volatility_tolerance]
        + _loss_points(loss_tolerance_pct)
        + _horizon_points(horizon_years)
    )
    if total <= 2:
        return "conservative"
    if total <= 4:
        return "balanced"
    return "aggressive"


def quantize_loss(value: Decimal) -> Decimal:
    return value.quantize(_CENT, rounding=ROUND_HALF_UP)


def get_risk_profile(db: Session, user_id: uuid.UUID) -> RiskProfile | None:
    return db.get(RiskProfile, user_id)


def save_risk_profile(
    db: Session,
    *,
    user_id: uuid.UUID,
    data: RiskProfileData,
    now: datetime,
    ip_address: str | None,
    request_id: str | None,
) -> RiskProfile:
    if not (Decimal("0") <= data.loss_tolerance_pct <= Decimal("100")):
        raise ApiError(422, "validation_error", "Dữ liệu không hợp lệ.")
    loss = quantize_loss(data.loss_tolerance_pct)
    category = compute_risk_category(
        volatility_tolerance=data.volatility_tolerance,
        loss_tolerance_pct=loss,
        horizon_years=data.horizon_years,
    )
    values = {
        "user_id": user_id,
        "goal": data.goal,
        "horizon_years": data.horizon_years,
        "volatility_tolerance": data.volatility_tolerance,
        "loss_tolerance_pct": loss,
        "liquidity_need": data.liquidity_need,
        "investment_style": data.investment_style,
        "risk_category": category,
        "updated_at": now,
    }
    # Upsert theo khóa chính user_id: an toàn khi hai yêu cầu PUT đến cùng lúc.
    statement = insert(RiskProfile).values(**values)
    statement = statement.on_conflict_do_update(
        index_elements=[RiskProfile.user_id],
        set_={key: getattr(statement.excluded, key) for key in values if key != "user_id"},
    )
    db.execute(statement)
    audit.record(
        db,
        action="risk_profile.saved",
        now=now,
        actor_user_id=user_id,
        entity_type="risk_profile",
        entity_id=str(user_id),
        ip_address=ip_address,
        request_id=request_id,
        details={"risk_category": category},
    )
    db.commit()
    profile = db.get(RiskProfile, user_id, populate_existing=True)
    assert profile is not None
    return profile
