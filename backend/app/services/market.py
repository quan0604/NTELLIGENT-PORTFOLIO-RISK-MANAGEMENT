"""Đọc giá của một mã và ráp thành nến, tóm tắt (v3)."""

from __future__ import annotations

import re
from datetime import datetime
from decimal import ROUND_HALF_UP, Decimal

from sqlalchemy import any_, literal, select
from sqlalchemy.orm import Session

from app.analytics.bars import Bar, normalize, percent_change, performance, resample, shift_months
from app.analytics.indicators import technical_summary
from app.analytics.seasonality import seasonality
from app.core.errors import ApiError
from app.db.models import Asset, NewsItem, PriceHistory
from app.schemas.market import (
    AssetNewsOut,
    AssetSummaryOut,
    CandleOut,
    CandleSeriesOut,
    GaugeOut,
    IndicatorOut,
    MonthCountOut,
    NewsOut,
    SeasonalityOut,
    SeasonPointOut,
    SeasonYearOut,
    TechnicalsOut,
)
from app.services.analytics import price_text

RANGE_MONTHS = {"1M": 1, "3M": 3, "6M": 6, "1Y": 12}
# Cùng khuôn với Asset.id trong hợp đồng. fullmatch ASCII: chữ số Unicode như '²' qua isdigit() nhưng int() lỗi.
_ASSET_ID = re.compile(r"[1-9][0-9]{0,17}")


def get_asset(db: Session, asset_id: str) -> Asset:
    asset = db.get(Asset, int(asset_id)) if _ASSET_ID.fullmatch(asset_id) else None
    if asset is None or not asset.is_active:
        raise ApiError(404, "not_found", "Không tìm thấy mã.")
    return asset


def _rows(db: Session, asset_id: int) -> list[PriceHistory]:
    query = select(PriceHistory).where(PriceHistory.asset_id == asset_id).order_by(PriceHistory.session_date)
    return list(db.scalars(query))


def _bar(row: PriceHistory) -> Bar:
    return normalize(Bar(row.session_date, row.open, row.high, row.low, row.close, row.volume))


def load_bars(db: Session, asset_id: int) -> list[Bar]:
    return [_bar(row) for row in _rows(db, asset_id)]


def _text(value: Decimal | None) -> str | None:
    return None if value is None else price_text(value)


def candles(db: Session, asset: Asset, *, range_code: str, interval: str) -> CandleSeriesOut:
    rows = _rows(db, asset.id)
    if rows and range_code != "ALL":
        cutoff = shift_months(rows[-1].session_date, RANGE_MONTHS[range_code])
        rows = [row for row in rows if row.session_date > cutoff]
    sources = {row.source for row in rows}
    return CandleSeriesOut(
        asset_id=str(asset.id),
        symbol=asset.symbol,
        currency=asset.currency,
        interval=interval,
        range=range_code,
        price_source=next(iter(sources)) if len(sources) == 1 else ("mixed" if sources else None),
        is_simulated=any(row.is_simulated for row in rows),
        bars=[
            CandleOut(
                date=bar.day, open=_text(bar.open), high=_text(bar.high), low=_text(bar.low),
                close=price_text(bar.close), volume=bar.volume,
            )
            for bar in resample([_bar(row) for row in rows], interval)
        ],
    )


def _number(value: Decimal | None) -> str | None:
    return None if value is None else str(value.quantize(Decimal("0.01"), rounding=ROUND_HALF_UP))


def technicals(db: Session, asset: Asset, *, interval: str) -> TechnicalsOut:
    rows = _rows(db, asset.id)
    bars = resample([_bar(row) for row in rows], interval)
    result = technical_summary(bars)

    def gauge(item) -> GaugeOut:
        return GaugeOut(up=item.up, neutral=item.neutral, down=item.down, label=item.label)

    return TechnicalsOut(
        asset_id=str(asset.id),
        interval=interval,
        as_of=bars[-1].day if bars else None,
        indicators=[
            IndicatorOut(key=i.key, label=i.label, group=i.group, value=_number(i.value), vote=i.vote)
            for i in result.indicators
        ],
        oscillators=gauge(result.oscillators),
        moving_averages=gauge(result.moving_averages),
        overall=gauge(result.overall),
        up_volume_share=None if result.up_volume_share is None else str(result.up_volume_share),
        is_simulated=any(row.is_simulated for row in rows),
    )


def summary(db: Session, asset: Asset) -> AssetSummaryOut:
    rows = _rows(db, asset.id)
    bars = [_bar(row) for row in rows]
    last = bars[-1] if bars else None
    change = percent_change(last.close, bars[-2].close) if len(bars) > 1 else None
    volumes = [bar.volume for bar in bars[-30:] if bar.volume is not None]
    return AssetSummaryOut(
        asset_id=str(asset.id),
        symbol=asset.symbol,
        name=asset.name,
        exchange=asset.exchange,
        currency=asset.currency,
        last_date=last.day if last else None,
        last_close=price_text(last.close) if last else None,
        change_percent=None if change is None else str(change),
        volume=last.volume if last else None,
        avg_volume_30=round(sum(volumes) / len(volumes)) if volumes else None,
        performance={key: None if value is None else str(value) for key, value in performance(bars).items()},
        is_simulated=any(row.is_simulated for row in rows),
    )


def seasonality_view(db: Session, asset: Asset, *, years: int) -> SeasonalityOut:
    rows = _rows(db, asset.id)
    result = seasonality([_bar(row) for row in rows], years)
    return SeasonalityOut(
        asset_id=str(asset.id),
        years=[
            SeasonYearOut(
                year=item.year,
                points=[SeasonPointOut(date=day, percent=str(value)) for day, value in item.points],
                monthly=[None if value is None else str(value) for value in item.monthly],
            )
            for item in result.years
        ],
        positive=[MonthCountOut(month=i + 1, positive=p, total=t) for i, (p, t) in enumerate(result.positive)],
        is_simulated=any(row.is_simulated for row in rows),
    )


def news(db: Session, asset: Asset, *, now: datetime, limit: int) -> AssetNewsOut:
    """Tin của một mã, chỉ tin đã đăng tới `now` (đồng hồ máy chủ), mới nhất trước."""
    query = (
        select(NewsItem)
        .where(literal(asset.symbol) == any_(NewsItem.symbols), NewsItem.published_at <= now)
        .order_by(NewsItem.published_at.desc(), NewsItem.id.desc())
        .limit(limit)
    )
    return AssetNewsOut(
        items=[
            NewsOut(
                id=str(row.id),
                title=row.title,
                source=row.source,
                published_at=row.published_at,
                excerpt=row.body_excerpt,
                is_simulated=row.is_simulated,
            )
            for row in db.scalars(query)
        ]
    )
