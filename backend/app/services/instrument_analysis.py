"""Phân tích kỹ thuật, mùa vụ, thống kê và tin tức theo mã cho bàn biểu đồ v3 (Task 47)."""

from __future__ import annotations

import hashlib
from datetime import UTC, datetime, timedelta
from decimal import ROUND_HALF_UP, Decimal
from typing import Literal

from sqlalchemy import any_, literal, select
from sqlalchemy.dialects.postgresql import insert as pg_insert
from sqlalchemy.orm import Session

from app.analytics.bars import Bar
from app.analytics.bars import performance as bars_performance
from app.analytics.bars import performance_anchors as bars_performance_anchors
from app.analytics.bars import resample as resample_daily_bars
from app.analytics.indicators import technical_summary
from app.analytics.intraday import resample_candles
from app.analytics.seasonality import seasonality
from app.db.models import Instrument, InstrumentCandle, NewsItem
from app.market_data.intraday_synthetic import Candle
from app.schemas.instruments import (
    InstrumentSeasonalityOut,
    InstrumentStatsOut,
    InstrumentTechnicalsOut,
)
from app.schemas.market import (
    AssetNewsOut,
    GaugeOut,
    IndicatorOut,
    MonthCountOut,
    NewsOut,
    SeasonPointOut,
    SeasonYearOut,
)
from app.services import instruments as instruments_service

TechnicalsInterval = Literal["1m", "5m", "15m", "hour", "4hour", "day", "week", "month"]

_SIMULATED_NEWS_TEMPLATES: dict[str, tuple[tuple[str, str, str, int], ...]] = {
    "crypto": (
        (
            "Dòng tiền giao ngay tăng nhẹ trên nhóm tiền mã hóa vốn hóa lớn",
            "IPRM Wire (Mô phỏng)",
            "Khối lượng giao dịch 24 giờ trên các cặp tiền mã hóa chủ chốt cải thiện khi thanh khoản phiên Mỹ mở rộng.",
            2,
        ),
        (
            "Biến động ngụ ý quyền chọn BTC và ETH thu hẹp cuối tuần",
            "IPRM Wire (Mô phỏng)",
            "Độ lệch quyền chọn kỳ hạn ngắn cân bằng trở lại sau nhịp kiểm định vùng hỗ trợ gần nhất.",
            6,
        ),
        (
            "Tỷ lệ đòn bẩy hợp đồng vĩnh cửu duy trì ở mức trung tính",
            "IPRM Wire (Mô phỏng)",
            "Phí funding trên các sàn lớn ổn định quanh mức nền, phản ánh tâm lý thận trọng trước dữ liệu vĩ mô.",
            12,
        ),
    ),
    "commodity": (
        (
            "Kim loại quý giữ nhịp ổn định khi lợi suất trái phiếu đi ngang",
            "IPRM Wire (Mô phỏng)",
            "Giá vàng giao ngay dao động trong biên độ hẹp khi thị trường chờ phát biểu chính sách tiền tệ.",
            3,
        ),
        (
            "Tồn kho dầu thô thương mại biến động trái chiều với dự báo",
            "IPRM Wire (Mô phỏng)",
            "Báo cáo tồn kho hàng tuần cho thấy nguồn cung sản phẩm chưng cất giảm nhẹ trong khi tồn kho dầu thô tăng.",
            8,
        ),
        (
            "Nhu cầu phòng vệ hàng hóa duy trì ổn định trong phiên Á",
            "IPRM Wire (Mô phỏng)",
            "Khối lượng khớp lệnh hợp đồng vàng và năng lượng tăng nhẹ vào đầu phiên châu Á.",
            15,
        ),
    ),
    "forex": (
        (
            "Cặp tiền G10 giao dịch thận trọng trước loạt chỉ số lạm phát",
            "IPRM Wire (Mô phỏng)",
            "Chênh lệch lợi suất kỳ hạn 2 năm tiếp tục dẫn dắt biến động ngắn hạn trên các cặp tỷ giá chính.",
            2,
        ),
        (
            "Thanh khoản phiên London hỗ trợ biên độ ổn định cho EURUSD và GBPUSD",
            "IPRM Wire (Mô phỏng)",
            "Tỷ giá các đồng tiền châu Âu dao động sát vùng cân bằng tuần sau số liệu PMI sơ bộ.",
            7,
        ),
        (
            "Đồng Yên thu hẹp biên độ sau tín hiệu điều hành thị trường ngoại hối",
            "IPRM Wire (Mô phỏng)",
            "Tỷ giá USDJPY chững lại quanh ngưỡng kỹ thuật khi nhà đầu tư đánh giá triển vọng lãi suất thực.",
            14,
        ),
    ),
    "index": (
        (
            "Nhóm chỉ số vốn hóa lớn phân hóa theo nhóm ngành dẫn dắt",
            "IPRM Wire (Mô phỏng)",
            "Độ rộng thị trường cải thiện ở nhóm công nghệ và công nghiệp trong khi nhóm phòng thủ đi ngang.",
            4,
        ),
        (
            "Chỉ số đo lường biến động hàm ý lùi về vùng trung bình 3 tháng",
            "IPRM Wire (Mô phỏng)",
            "Áp lực phòng ngừa rủi ro ngắn hạn hạ nhiệt sau mùa công bố kết quả kinh doanh quý.",
            9,
        ),
        (
            "Dòng vốn quỹ chỉ số ghi nhận trạng thái cân bằng cuối phiên",
            "IPRM Wire (Mô phỏng)",
            "Thanh khoản rổ chỉ số chính tập trung vào phiên khớp lệnh định kỳ đóng cửa.",
            16,
        ),
    ),
    "stock": (
        (
            "Cổ phiếu công nghệ và ngân hàng thu hút thanh khoản vượt bình quân 20 phiên",
            "IPRM Wire (Mô phỏng)",
            "Báo cáo cập nhật biên lợi nhuận gộp tích cực hỗ trợ giao dịch ở nhóm cổ phiếu đầu ngành.",
            3,
        ),
        (
            "Triển vọng chi tiêu vốn hạ tầng dữ liệu tiếp tục là tâm điểm ngành bán dẫn",
            "IPRM Wire (Mô phỏng)",
            "Các doanh nghiệp thiết kế chip và phần cứng ghi nhận đơn hàng tồn đọng ổn định cho nửa cuối năm.",
            10,
        ),
        (
            "Nhóm cổ phiếu tiêu dùng thiết yếu duy trì đà tích lũy ổn định",
            "IPRM Wire (Mô phỏng)",
            "Biên độ dao động ngày thu hẹp khi dòng tiền dài hạn giữ tỷ trọng ổn định.",
            18,
        ),
    ),
    "etf": (
        (
            "Quỹ ETF theo dõi chỉ số rộng ghi nhận dòng vốn vào ròng phiên thứ ba liên tiếp",
            "IPRM Wire (Mô phỏng)",
            "Chênh lệch giá chứng chỉ quỹ và giá trị tài sản ròng (NAV) duy trì sát mức cân bằng.",
            4,
        ),
        (
            "Thanh khoản ETF nhóm công nghệ tăng mạnh đầu phiên Mỹ",
            "IPRM Wire (Mô phỏng)",
            "Tỷ trọng phân bổ vào các mã vốn hóa lớn không thay đổi đáng kể trong kỳ cơ cấu định kỳ.",
            11,
        ),
        (
            "Tỷ lệ nắm giữ tiền mặt trong các quỹ ETF phòng thủ giữ ở mức thấp",
            "IPRM Wire (Mô phỏng)",
            "Dữ liệu dòng tiền hàng tuần phản ánh nhu cầu duy trì trạng thái đầu tư cổ phiếu toàn phần.",
            19,
        ),
    ),
}


def _plain(value: Decimal) -> str:
    return format(value, "f")


def _number(value: Decimal | None) -> str | None:
    if value is None:
        return None
    return str(value.quantize(Decimal("0.01"), rounding=ROUND_HALF_UP))


def _load_candles(
    db: Session,
    instrument: Instrument,
    *,
    stored_interval: str,
    limit: int,
) -> tuple[list[InstrumentCandle], str | None]:
    source = instruments_service._choose_source(
        instruments_service._available_sources(db, instrument.id, stored_interval),
        instrument.source,
        feed_mode=instruments_service.read_feed_mode(db),
    )
    if source is None:
        return [], None
    rows = db.scalars(
        select(InstrumentCandle)
        .where(
            InstrumentCandle.instrument_id == instrument.id,
            InstrumentCandle.interval == stored_interval,
            InstrumentCandle.source == source,
        )
        .order_by(InstrumentCandle.open_time.desc())
        .limit(limit)
    ).all()
    rows.reverse()
    return rows, source


def _to_bar(open_time: datetime, open_p: Decimal, high_p: Decimal, low_p: Decimal, close_p: Decimal, volume: Decimal) -> Bar:
    return Bar(
        day=open_time.astimezone(UTC).date(),
        open=open_p,
        high=high_p,
        low=low_p,
        close=close_p,
        volume=int(volume),
    )


def technicals(db: Session, instrument: Instrument, *, interval: TechnicalsInterval) -> InstrumentTechnicalsOut:
    if interval in ("1m", "5m", "15m"):
        series = instruments_service.candles(db, instrument, interval=interval, limit=500)
        source = series.source
        bars = [
            _to_bar(
                datetime.fromtimestamp(item.open_time, UTC),
                Decimal(item.open),
                Decimal(item.high),
                Decimal(item.low),
                Decimal(item.close),
                Decimal(item.volume),
            )
            for item in series.bars
        ]
    elif interval in ("hour", "4hour"):
        raw_rows, source = _load_candles(db, instrument, stored_interval="1h", limit=1500)
        if interval == "4hour":
            candles = [
                Candle(
                    open_time=int(row.open_time.timestamp()),
                    open=row.open,
                    high=row.high,
                    low=row.low,
                    close=row.close,
                    volume=row.volume,
                )
                for row in raw_rows
            ]
            grouped = resample_candles(candles, 14400)
            bars = [
                _to_bar(
                    datetime.fromtimestamp(item.open_time, UTC),
                    item.open,
                    item.high,
                    item.low,
                    item.close,
                    item.volume,
                )
                for item in grouped
            ]
        else:
            bars = [_to_bar(r.open_time, r.open, r.high, r.low, r.close, r.volume) for r in raw_rows]
    else:
        raw_rows, source = _load_candles(db, instrument, stored_interval="1d", limit=1500)
        daily_bars = [_to_bar(r.open_time, r.open, r.high, r.low, r.close, r.volume) for r in raw_rows]
        bars = resample_daily_bars(daily_bars, interval)

    result = technical_summary(bars)

    def gauge(item) -> GaugeOut:
        return GaugeOut(up=item.up, neutral=item.neutral, down=item.down, label=item.label)

    return InstrumentTechnicalsOut(
        instrument_id=instrument.id,
        asset_id=str(instrument.asset_id) if instrument.asset_id is not None else None,
        source=source,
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
        is_simulated=source == instruments_service.SIMULATED if source is not None else True,
    )


def seasonality_view(db: Session, instrument: Instrument, *, years: int) -> InstrumentSeasonalityOut:
    raw_rows, source = _load_candles(db, instrument, stored_interval="1d", limit=2200)
    bars = [_to_bar(r.open_time, r.open, r.high, r.low, r.close, r.volume) for r in raw_rows]
    result = seasonality(bars, years)
    return InstrumentSeasonalityOut(
        instrument_id=instrument.id,
        asset_id=str(instrument.asset_id) if instrument.asset_id is not None else None,
        source=source,
        years=[
            SeasonYearOut(
                year=item.year,
                points=[SeasonPointOut(date=day, percent=str(value)) for day, value in item.points],
                monthly=[None if value is None else str(value) for value in item.monthly],
            )
            for item in result.years
        ],
        positive=[MonthCountOut(month=i + 1, positive=p, total=t) for i, (p, t) in enumerate(result.positive)],
        is_simulated=source == instruments_service.SIMULATED if source is not None else True,
    )


def news(db: Session, instrument: Instrument, *, now: datetime, limit: int = 20) -> AssetNewsOut:
    query = (
        select(NewsItem)
        .where(literal(instrument.symbol) == any_(NewsItem.symbols), NewsItem.published_at <= now)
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


def stats(db: Session, instrument: Instrument) -> InstrumentStatsOut:
    raw_rows, source = _load_candles(db, instrument, stored_interval="1d", limit=400)
    if not raw_rows:
        return InstrumentStatsOut(
            instrument_id=instrument.id,
            symbol=instrument.symbol,
            source=None,
            day_low=None,
            day_high=None,
            low_52w=None,
            high_52w=None,
            volume=None,
            performance={k: None for k in ("1w", "1m", "3m", "6m", "ytd", "1y")},
            anchor_closes={k: None for k in ("1w", "1m", "3m", "6m", "ytd", "1y")},
            is_simulated=True,
        )

    latest = raw_rows[-1]
    cutoff_52w = latest.open_time - timedelta(days=365)
    window_52w = [r for r in raw_rows if r.open_time >= cutoff_52w]
    bars = [_to_bar(r.open_time, r.open, r.high, r.low, r.close, r.volume) for r in raw_rows]
    perf_raw = bars_performance(bars)
    anchors_raw = bars_performance_anchors(bars)

    return InstrumentStatsOut(
        instrument_id=instrument.id,
        symbol=instrument.symbol,
        source=source,
        day_low=_plain(latest.low),
        day_high=_plain(latest.high),
        low_52w=_plain(min(r.low for r in window_52w)),
        high_52w=_plain(max(r.high for r in window_52w)),
        volume=_plain(latest.volume),
        performance={key.lower(): None if val is None else str(val) for key, val in perf_raw.items()},
        anchor_closes={key.lower(): None if val is None else _plain(val) for key, val in anchors_raw.items()},
        is_simulated=source == instruments_service.SIMULATED if source is not None else True,
    )


def seed_instrument_news(db: Session, *, now: datetime) -> dict[str, int]:
    """Seed ít nhất 3 tin mô phỏng cho mỗi nhóm mã trong bảng `instruments`, idempotent theo `content_sha256`."""
    rows = db.execute(
        select(Instrument.kind, Instrument.symbol).where(Instrument.is_active.is_(True))
    ).all()
    symbols_by_kind: dict[str, list[str]] = {}
    for kind, symbol in rows:
        symbols_by_kind.setdefault(kind, []).append(symbol)

    inserted = 0
    for kind, templates in _SIMULATED_NEWS_TEMPLATES.items():
        group_symbols = sorted(set(symbols_by_kind.get(kind, [])))
        if not group_symbols:
            continue
        for idx, (title, source, excerpt, hours_ago) in enumerate(templates):
            digest = hashlib.sha256(f"v3-inst-news:{kind}:{idx}:{title}".encode("utf-8")).hexdigest()
            stmt = (
                pg_insert(NewsItem)
                .values(
                    source=source,
                    source_url=None,
                    published_at=now - timedelta(hours=hours_ago),
                    title=title,
                    body_excerpt=excerpt,
                    symbols=group_symbols,
                    language="vi",
                    is_simulated=True,
                    content_sha256=digest,
                )
                .on_conflict_do_nothing(index_elements=[NewsItem.content_sha256])
                .returning(NewsItem.id)
            )
            inserted_id = db.scalar(stmt)
            if inserted_id is not None:
                inserted += 1

    return {"inserted": inserted, "groups": len(symbols_by_kind)}
