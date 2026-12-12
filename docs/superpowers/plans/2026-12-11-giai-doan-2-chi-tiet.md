# Giai đoạn 2 · Phân tích được — Plan chi tiết

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Trang Thị trường có đủ bốn tab còn lại: Kỹ thuật, Mùa vụ, Lịch kinh tế, Tin tức.

**Architecture:** Hai engine thuần trong `app/analytics/` (chỉ báo, mùa vụ) đọc lại chuỗi nến của giai đoạn 1; lịch kinh tế là một bảng mới, số "thực tế" chỉ được trả ra sau giờ công bố; mỗi tab là một component riêng trong `frontend/src/v2/market/`.

**Tech Stack:** FastAPI, SQLAlchemy, Alembic, PostgreSQL 17, pytest · React 19, TypeScript, Vitest. Không thêm thư viện nào.

**Spec:** `docs/superpowers/specs/2026-12-11-man-hinh-thi-truong-design.md`. Plan tổng: `docs/superpowers/plans/2026-12-11-man-hinh-thi-truong.md`. Chỗ nào khác nhau thì **bản này đúng**.

**Bắt đầu từ:** nhánh `v3/thi-truong`, commit `9b54170` (giai đoạn 1 đã nghiệm thu, CI 6/6).

## Global Constraints

- Một nhánh duy nhất `v3/thi-truong`. Không merge `main`, không tạo nhánh, không đụng tag.
- v3: project `iprm-v3`, cổng 9443. Không ghi gì vào `iprm-nghiemthu`.
- Không khuyến nghị: nhãn chỉ gồm "Tăng mạnh", "Nghiêng tăng", "Trung tính", "Nghiêng giảm", "Giảm mạnh". Phản hồi kỹ thuật không chứa chữ "Mua" hay "Bán".
- Thiếu dữ liệu trả `null`, giao diện ghi "Chưa đủ dữ liệu".
- Dữ liệu mô phỏng gắn `is_simulated` và hiện nhãn.
- Mỗi route mới khai trong `docs/hop-dong/openapi.yaml` (`x-status: implemented`, `x-task: V3`) và có ví dụ trong `mau/v3.json`.
- Không thêm phụ thuộc mới. Không commit bí mật hay đường dẫn cá nhân.

## Review Focus

1. Mã chỉ có vài phiên giá → tab Kỹ thuật và Mùa vụ ghi "Chưa đủ dữ liệu", không lỗi 500. (Task 6, 8)
2. Số "thực tế" của sự kiện chưa tới giờ không được xuất hiện trong phản hồi JSON. (Task 9)
3. Không có chữ khuyến nghị trong phản hồi kỹ thuật. (Task 7)
4. Nạp lịch kinh tế hai lần không nhân đôi sự kiện. (Task 9)
5. Đổi mã hoặc đổi tab nhanh: phản hồi cũ không được ghi đè dữ liệu mới. (Task 7, 8, 10)

---

## Kết quả cuối giai đoạn

```
Tổng quan │ Tin tức │ Kỹ thuật │ Mùa vụ │ Lịch KT

Kỹ thuật     [Ngày][Tuần][Tháng]   ( Dao động )  ( Tổng hợp )  ( Đường TB )
             Bảng 14 chỉ báo · thanh khối lượng phiên tăng / phiên giảm
Mùa vụ       Ba đường % của ba năm chồng nhau · bảng ô màu 12 tháng · số năm tăng
Lịch KT      Giờ │ Nước │ Sự kiện │ Mức │ Thực tế │ Dự báo │ Kỳ trước   (tự cập nhật)
Tin tức      Danh sách tin của mã đang xem
```

## Thứ tự

```
5C (sửa ba điểm nhỏ) → 6 (bộ tính) → 7 (tab Kỹ thuật) → 8 (Mùa vụ) → 9 (lịch: backend) → 10 (hai tab cuối)
```

## Những điều phát hiện khi nghiệm thu giai đoạn 1 và đọc code

| # | Phát hiện | Xử lý ở |
|---|---|---|
| 1 | MA20 tính trên nến đang hiển thị, nên khung 1 tháng chỉ có vài điểm | Task 5C |
| 2 | Trục giá của biểu đồ ghi `70000.00` trong khi phần còn lại ghi `70.000` | Task 5C |
| 3 | Chú thích luôn ghi "▼ Bán" dù không có lệnh bán | Task 5C |
| 4 | `tests/test_migrations_cli_pg.py` liệt kê đủ tên bảng (`ALL_TABLES`) | Task 9 |
| 5 | Ba tệp test ghim phiên bản database `0011_ohlcv` | Task 9 |
| 6 | Tin mẫu chỉ gắn mã `MSA`; mã khác sẽ có danh sách rỗng | Task 10: trạng thái rỗng có lời giải thích |

## Lệnh kiểm

Như mục "Lệnh kiểm" của bản giai đoạn 1 (database thử cổng 5439, các biến môi trường). Frontend, trong `frontend/`: `npm test`, `npm run build`, `npm run build:v2`, `npm run check:offline`, `npm run test:e2e:typecheck`. Hợp đồng, trong `backend/`:

```powershell
uv run --locked --with pyyaml --with openapi-spec-validator --with jsonschema python ../docs/hop-dong/kiem_tra_mau.py
```

---

### Task 5C: Sửa ba điểm nhỏ của giai đoạn 1

**Diễn giải.** Ba chỗ hiển thị chưa gọn, phát hiện khi bấm thử: đường trung bình bị cụt ở khung ngắn, số trên trục giá khác kiểu với phần còn lại, chú thích ghi "Bán" khi chưa bán lần nào.

**Files:**
- Create: `frontend/src/v2/market/analysis-model.ts`, `analysis-model.test.ts`
- Modify: `frontend/src/v2/market/PriceChart.tsx`, `MarketPage.tsx`

**Interfaces:**
- Produces: `averageOnVisible(history, visible, n)`, `chartLegend(markers, hasAverageCost)`; `PriceChart` đổi prop `showMa` thành `averageLine: { time: string; value: number }[]` và thêm `priceDigits: 0 | 2`.

- [ ] **Step 1: Viết test**

```ts
import { describe, expect, it } from "vitest";
import { averageOnVisible, chartLegend } from "./analysis-model";

const bar = (date: string, close: string) => ({ date, open: null, high: null, low: null, close, volume: null });
const history = [bar("2026-01-01", "1"), bar("2026-01-02", "2"), bar("2026-01-05", "3"), bar("2026-01-06", "4")];

describe("sửa điểm nhỏ giai đoạn 1", () => {
  it("MA lấy từ cả lịch sử cho các ngày đang xem", () =>
    expect(averageOnVisible(history, history.slice(2), 3)).toEqual([
      { time: "2026-01-05", value: 2 },
      { time: "2026-01-06", value: 3 },
    ]));
  it("chú thích chỉ nêu thứ đang có", () => {
    expect(chartLegend([{ time: "2026-01-02", side: "buy", quantity: "1", price: "1" }], true)).toBe("▲ Mua · - - Giá vốn");
    expect(chartLegend([], false)).toBe("");
  });
});
```

- [ ] **Step 2:** `npm test -- analysis-model` → FAIL.

- [ ] **Step 3: Tạo `analysis-model.ts`**

```ts
import { movingAverage, type CandleBar, type TradeMarker } from "./market-model";

/** MA tính trên cả lịch sử rồi chỉ lấy các ngày đang hiển thị, để khung ngắn vẫn có đủ đường. */
export function averageOnVisible(history: readonly CandleBar[], visible: readonly CandleBar[], n: number) {
  const averages = movingAverage(history.map((bar) => Number(bar.close)), n);
  const byDate = new Map(history.map((bar, i) => [bar.date, averages[i]]));
  return visible.flatMap((bar) => {
    const value = byDate.get(bar.date);
    return value === undefined || value === null ? [] : [{ time: bar.date, value }];
  });
}

export function chartLegend(markers: readonly TradeMarker[], hasAverageCost: boolean): string {
  return [
    markers.some((m) => m.side === "buy") ? "▲ Mua" : null,
    markers.some((m) => m.side === "sell") ? "▼ Bán" : null,
    hasAverageCost ? "- - Giá vốn" : null,
  ]
    .filter((part) => part !== null)
    .join(" · ");
}
```

- [ ] **Step 4: Sửa `PriceChart.tsx`.** Đổi prop như phần Interfaces. Thêm định dạng giá dùng chung cho chuỗi chính và đường trung bình:

```ts
    const formatter = new Intl.NumberFormat("vi-VN", { maximumFractionDigits: priceDigits });
    const priceFormat = {
      type: "custom" as const,
      minMove: priceDigits === 0 ? 1 : 0.01,
      formatter: (price: number) => formatter.format(price),
    };
```

Đưa `priceFormat` vào tùy chọn của `CandlestickSeries`, `LineSeries` chính và đường trung bình. Khối `if (showMa)` thành `if (averageLine.length > 0) { … .setData(averageLine) }`. Cập nhật mảng phụ thuộc của `useEffect`.

- [ ] **Step 5: Sửa `MarketPage.tsx`.**
  - Khi `showMa` và `interval === "day"`, tải thêm `getCandles(assetId, "ALL", "day", signal)` vào state `history` (hủy bằng `AbortController`, đặt lại khi đổi mã). Lỗi thì dùng `bars`.
  - `averageLine = useMemo(() => showMa ? averageOnVisible(history ?? bars, bars, 20) : EMPTY_LINE, [showMa, history, bars])`, với `EMPTY_LINE` là hằng ngoài component.
  - `priceDigits = ready?.series.currency === "VND" ? 0 : 2`.
  - Dòng chú thích dùng `chartLegend(snapToBars(markers, bars.map((b) => b.date)), avgCost !== null)`; chuỗi rỗng thì không hiện.

- [ ] **Step 6:** Năm lệnh frontend → PASS.
- [ ] **Step 7:** Commit `fix(v3): MA theo cả lịch sử, định dạng giá và chú thích biểu đồ`.

---

### Task 6: Bộ tính 14 chỉ báo

**Diễn giải.** Phần toán, chưa có gì trên màn hình. Từ chuỗi giá tính 4 chỉ báo động lượng (RSI, Stochastic, MACD, Momentum) và 10 đường trung bình. Mỗi chỉ báo bỏ một phiếu tăng, giảm hoặc trung tính; cộng phiếu thành nhãn.

**Files:**
- Create: `backend/app/analytics/indicators.py`, `backend/tests/test_v3_indicators.py`

**Interfaces:**
- Consumes: `app.analytics.bars.Bar`.
- Produces: `sma`, `ema`, `rsi`, `macd`, `momentum`, `stochastic_k`, `label_for`, `technical_summary(bars) -> TechnicalSummary(indicators, oscillators, moving_averages, overall, up_volume_share)`; `Indicator(key, label, group, value, vote)`; `Gauge(up, neutral, down, label)`.

- [ ] **Step 1: Viết test**

```python
from datetime import date, timedelta
from decimal import Decimal as D

from app.analytics.bars import Bar
from app.analytics.indicators import label_for, momentum, rsi, sma, technical_summary

UP = [D(i) for i in range(1, 31)]


def test_sma():
    assert sma([D(1), D(2), D(3), D(4), D(5)], 5) == D(3)
    assert sma([D(1), D(2)], 5) is None


def test_rsi_extremes_flat_and_too_short():
    assert rsi(UP) == D(100)
    assert rsi(list(reversed(UP))) == D(0)
    assert rsi([D(5)] * 20) == D(50)
    assert rsi(UP[:14]) is None


def test_momentum():
    assert momentum([D(i) for i in range(1, 12)], 10) == D(10)


def test_labels():
    assert label_for(4, 9, 13) == "Nghiêng giảm"
    assert label_for(14, 0, 0) == "Tăng mạnh"
    assert label_for(0, 14, 0) == "Trung tính"
    assert label_for(0, 0, 14) == "Giảm mạnh"
    assert label_for(1, 0, 1) is None


def test_short_history_has_no_label_and_does_not_crash():
    result = technical_summary([Bar(date(2026, 1, d), None, None, None, D(d), None) for d in (1, 2)])
    assert result.overall.label is None and result.up_volume_share is None and len(result.indicators) == 14
    assert technical_summary([]).overall.label is None


def test_steadily_rising_series_votes_up():
    bars = [
        Bar(date(2025, 1, 1) + timedelta(days=i), D(100 + i) - D("0.5"), D(101 + i), D(99 + i), D(100 + i), 1000)
        for i in range(260)
    ]
    result = technical_summary(bars)
    assert all(item.vote is not None for item in result.indicators)
    assert result.overall.label == "Tăng mạnh" and result.up_volume_share == D("100.0")
```

- [ ] **Step 2:** `uv run --locked pytest -q tests/test_v3_indicators.py` → FAIL.

- [ ] **Step 3: Viết `indicators.py`**

```python
"""Chỉ báo kỹ thuật (v3). Thuần tính toán trên chuỗi nến tăng dần. Chỉ mô tả xu hướng, không khuyến nghị."""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass
from decimal import ROUND_HALF_UP, Decimal

from app.analytics.bars import Bar

MA_PERIODS = (10, 20, 50, 100, 200)
OSCILLATOR = "oscillator"
MOVING_AVERAGE = "moving_average"
ZERO = Decimal(0)
HUNDRED = Decimal(100)


def sma(values: Sequence[Decimal], n: int) -> Decimal | None:
    if len(values) < n:
        return None
    return sum(values[-n:], ZERO) / n


def _ema_series(values: Sequence[Decimal], n: int) -> list[Decimal]:
    """EMA từng phiên kể từ phiên thứ n; giá trị đầu là SMA của n phiên đầu."""
    if len(values) < n:
        return []
    k = Decimal(2) / (n + 1)
    out = [sum(values[:n], ZERO) / n]
    for value in values[n:]:
        out.append((value - out[-1]) * k + out[-1])
    return out


def ema(values: Sequence[Decimal], n: int) -> Decimal | None:
    series = _ema_series(values, n)
    return series[-1] if series else None


def rsi(values: Sequence[Decimal], n: int = 14) -> Decimal | None:
    """RSI làm mượt Wilder. Cần ít nhất n + 1 giá."""
    if len(values) <= n:
        return None
    changes = [after - before for before, after in zip(values, values[1:])]
    gain = sum((max(c, ZERO) for c in changes[:n]), ZERO) / n
    loss = sum((max(-c, ZERO) for c in changes[:n]), ZERO) / n
    for change in changes[n:]:
        gain = (gain * (n - 1) + max(change, ZERO)) / n
        loss = (loss * (n - 1) + max(-change, ZERO)) / n
    if loss == 0:
        return HUNDRED if gain > 0 else Decimal(50)
    return HUNDRED - HUNDRED / (1 + gain / loss)


def macd(values: Sequence[Decimal]) -> tuple[Decimal, Decimal] | None:
    """(đường MACD, đường tín hiệu) với 12-26-9. Cần ít nhất 34 giá."""
    slow = _ema_series(values, 26)
    if not slow:
        return None
    fast = _ema_series(values, 12)[-len(slow):]
    line = [f - s for f, s in zip(fast, slow)]
    signal = ema(line, 9)
    return None if signal is None else (line[-1], signal)


def momentum(values: Sequence[Decimal], n: int = 10) -> Decimal | None:
    return values[-1] - values[-1 - n] if len(values) > n else None


def stochastic_k(bars: Sequence[Bar], n: int = 14) -> Decimal | None:
    """%K của n nến cuối. Nến thiếu giá cao, thấp thì dùng giá đóng."""
    if len(bars) < n:
        return None
    window = bars[-n:]
    high = max(bar.high if bar.high is not None else bar.close for bar in window)
    low = min(bar.low if bar.low is not None else bar.close for bar in window)
    if high == low:
        return Decimal(50)
    return (window[-1].close - low) / (high - low) * HUNDRED


@dataclass(frozen=True, slots=True)
class Indicator:
    key: str
    label: str
    group: str
    value: Decimal | None
    vote: str | None  # "up" | "down" | "neutral" | None khi chưa đủ dữ liệu


@dataclass(frozen=True, slots=True)
class Gauge:
    up: int
    neutral: int
    down: int
    label: str | None


@dataclass(frozen=True, slots=True)
class TechnicalSummary:
    indicators: tuple[Indicator, ...]
    oscillators: Gauge
    moving_averages: Gauge
    overall: Gauge
    up_volume_share: Decimal | None


def label_for(up: int, neutral: int, down: int) -> str | None:
    total = up + neutral + down
    if total < 3:
        return None
    score = Decimal(up - down) / total
    if score < Decimal("-0.5"):
        return "Giảm mạnh"
    if score < Decimal("-0.1"):
        return "Nghiêng giảm"
    if score <= Decimal("0.1"):
        return "Trung tính"
    if score <= Decimal("0.5"):
        return "Nghiêng tăng"
    return "Tăng mạnh"


def _compare(left: Decimal, right: Decimal) -> str:
    return "up" if left > right else "down" if left < right else "neutral"


def _band(value: Decimal) -> str:
    """RSI và Stochastic: từ 55 trở lên là tăng, từ 45 trở xuống là giảm."""
    return "up" if value >= 55 else "down" if value <= 45 else "neutral"


def _gauge(items: Sequence[Indicator]) -> Gauge:
    votes = [item.vote for item in items if item.vote is not None]
    up, neutral, down = votes.count("up"), votes.count("neutral"), votes.count("down")
    return Gauge(up, neutral, down, label_for(up, neutral, down))


def _up_volume_share(bars: Sequence[Bar]) -> Decimal | None:
    """% khối lượng thuộc các nến đóng cao hơn mở, tính trên 20 nến cuối."""
    window = [bar for bar in bars[-20:] if bar.volume is not None and bar.open is not None]
    total = sum(bar.volume for bar in window)
    if total == 0:
        return None
    up = sum(bar.volume for bar in window if bar.close > bar.open)
    return (Decimal(up) / total * HUNDRED).quantize(Decimal("0.1"), rounding=ROUND_HALF_UP)


def technical_summary(bars: Sequence[Bar]) -> TechnicalSummary:
    closes = [bar.close for bar in bars]
    strength = rsi(closes)
    stoch = stochastic_k(bars)
    pair = macd(closes)
    change = momentum(closes)
    items = [
        Indicator("rsi14", "RSI (14)", OSCILLATOR, strength, None if strength is None else _band(strength)),
        Indicator("stoch14", "Stochastic %K (14)", OSCILLATOR, stoch, None if stoch is None else _band(stoch)),
        Indicator("macd", "MACD (12, 26, 9)", OSCILLATOR, pair[0] if pair else None, _compare(*pair) if pair else None),
        Indicator("momentum10", "Momentum (10)", OSCILLATOR, change, None if change is None else _compare(change, ZERO)),
    ]
    for n in MA_PERIODS:
        for key, name, value in (("sma", "SMA", sma(closes, n)), ("ema", "EMA", ema(closes, n))):
            vote = None if value is None else _compare(closes[-1], value)
            items.append(Indicator(f"{key}{n}", f"{name} {n}", MOVING_AVERAGE, value, vote))
    return TechnicalSummary(
        indicators=tuple(items),
        oscillators=_gauge([i for i in items if i.group == OSCILLATOR]),
        moving_averages=_gauge([i for i in items if i.group == MOVING_AVERAGE]),
        overall=_gauge(items),
        up_volume_share=_up_volume_share(bars),
    )
```

- [ ] **Step 4:** Chạy lại → PASS.
- [ ] **Step 5:** Commit `feat(v3): engine chỉ báo kỹ thuật`.

---

### Task 7: API và tab Kỹ thuật

**Diễn giải.** Đưa kết quả lên màn hình: ba đồng hồ, bảng chỉ báo kèm một câu "nghĩa là gì", thanh tỷ lệ khối lượng, nút đổi ngày, tuần, tháng.

**Files:**
- Modify: `backend/app/schemas/market.py`, `services/market.py`, `api/v1/market.py`, `docs/hop-dong/openapi.yaml`, `mau/v3.json`, `backend/tests/test_v3_market_api_pg.py`
- Modify: `frontend/src/api/market.ts`, `src/v2/market/analysis-model.ts`, `analysis-model.test.ts`, `MarketPage.tsx`, `market.css`
- Create: `frontend/src/v2/market/GaugeDial.tsx`, `TechnicalsTab.tsx`

**Interfaces:**
- `GET /api/v1/assets/{asset_id}/technicals?interval=day|week|month`, operationId `getAssetTechnicals` → `{asset_id, interval, as_of, indicators:[{key, label, group, value, vote}], oscillators, moving_averages, overall, up_volume_share, is_simulated}`; mỗi nhóm là `{up, neutral, down, label}`.
- Produces: `Gauge`, `Vote`, `needleAngle`, `voteText`, `indicatorMeaning`; `getTechnicals(assetId, interval, signal)`.

- [ ] **Step 1: Thêm test API** vào cuối `test_v3_market_api_pg.py` (dùng fixture `client`, `msa` đã có)

```python
def test_technicals_have_fourteen_indicators_and_no_advice_words(client, msa):
    response = client.get(f"/api/v1/assets/{msa}/technicals")
    assert response.status_code == 200
    assert_matches_contract("getAssetTechnicals", 200, response.json())
    assert len(response.json()["indicators"]) == 14
    assert "Mua" not in response.text and "Bán" not in response.text


def test_technicals_bad_interval_is_422(client, msa):
    assert client.get(f"/api/v1/assets/{msa}/technicals?interval=hour").status_code == 422
```

- [ ] **Step 2:** Chạy → FAIL (404).

- [ ] **Step 3: Backend.** Thêm vào `schemas/market.py`:

```python
class IndicatorOut(BaseModel):
    key: str
    label: str
    group: Literal["oscillator", "moving_average"]
    value: str | None
    vote: Literal["up", "down", "neutral"] | None


class GaugeOut(BaseModel):
    up: int
    neutral: int
    down: int
    label: str | None


class TechnicalsOut(BaseModel):
    asset_id: str
    interval: Interval
    as_of: dt.date | None
    indicators: list[IndicatorOut]
    oscillators: GaugeOut
    moving_averages: GaugeOut
    overall: GaugeOut
    up_volume_share: str | None
    is_simulated: bool
```

Thêm vào `services/market.py` (import `ROUND_HALF_UP`, `technical_summary`, ba schema mới):

```python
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
```

Thêm vào `api/v1/market.py`:

```python
@router.get("/technicals", response_model=TechnicalsOut, operation_id="getAssetTechnicals", responses=RESPONSES)
def get_technicals(asset_id: str, auth: CurrentAuth, db: DbSession, interval: Interval = "day") -> TechnicalsOut:
    return market_service.technicals(db, market_service.get_asset(db, asset_id), interval=interval)
```

- [ ] **Step 4: Hợp đồng.** Thêm đường dẫn theo đúng khuôn của `/api/v1/assets/{asset_id}/summary` (dòng 712), dùng `$ref` tới `Unauthenticated`, `NotFound`, `ValidationError`; thêm schema `Technicals` (kèm `Gauge`, `Indicator`) vào `components.schemas`; thêm một ví dụ vào `mau/v3.json` lấy từ phản hồi thật, rút còn hai chỉ báo.

- [ ] **Step 5:** Test và lệnh hợp đồng → PASS, thoát 0.

- [ ] **Step 6: Test frontend**, thêm vào `analysis-model.test.ts`:

```ts
describe("tab Kỹ thuật", () => {
  it("góc kim", () => {
    expect(needleAngle({ up: 0, neutral: 14, down: 0, label: "Trung tính" })).toBe(90);
    expect(needleAngle({ up: 14, neutral: 0, down: 0, label: "Tăng mạnh" })).toBe(180);
    expect(needleAngle({ up: 0, neutral: 0, down: 0, label: null })).toBeNull();
  });
  it("chữ phiếu và ý nghĩa", () => {
    expect(voteText(null)).toBe("—");
    expect(indicatorMeaning("sma20", "up")).toBe("Giá nằm trên đường");
    expect(indicatorMeaning("rsi14", "down")).toBe("Lực giảm đang trội");
    expect(indicatorMeaning("macd", null)).toBe("Chưa đủ dữ liệu");
  });
});
```

- [ ] **Step 7: Thêm vào `analysis-model.ts`**

```ts
export type Vote = "up" | "down" | "neutral";

export interface Gauge {
  up: number;
  neutral: number;
  down: number;
  label: string | null;
}

/** Góc kim: 0 là giảm hết, 90 là cân bằng, 180 là tăng hết. Chưa có nhãn thì không có kim. */
export function needleAngle(gauge: Gauge): number | null {
  const total = gauge.up + gauge.neutral + gauge.down;
  if (gauge.label === null || total === 0) return null;
  return 90 + (90 * (gauge.up - gauge.down)) / total;
}

export function voteText(vote: Vote | null): string {
  if (vote === "up") return "▲ Tăng";
  if (vote === "down") return "▼ Giảm";
  return vote === "neutral" ? "● Trung tính" : "—";
}

const MEANINGS: Record<string, Record<Vote, string>> = {
  band: { up: "Lực tăng đang trội", down: "Lực giảm đang trội", neutral: "Hai phía cân bằng" },
  macd: { up: "Đà tăng đang mạnh lên", down: "Đà tăng đang yếu đi", neutral: "Đà đi ngang" },
  momentum10: { up: "Cao hơn 10 phiên trước", down: "Thấp hơn 10 phiên trước", neutral: "Bằng 10 phiên trước" },
  average: { up: "Giá nằm trên đường", down: "Giá nằm dưới đường", neutral: "Giá chạm đường" },
};

export function indicatorMeaning(key: string, vote: Vote | null): string {
  if (vote === null) return "Chưa đủ dữ liệu";
  const group = key === "rsi14" || key === "stoch14" ? "band" : key === "macd" || key === "momentum10" ? key : "average";
  return MEANINGS[group][vote];
}
```

- [ ] **Step 8: `api/market.ts`**

```ts
export interface Technicals {
  asset_id: string;
  interval: CandleInterval;
  as_of: string | null;
  indicators: { key: string; label: string; group: "oscillator" | "moving_average"; value: string | null; vote: Vote | null }[];
  oscillators: Gauge;
  moving_averages: Gauge;
  overall: Gauge;
  up_volume_share: string | null;
  is_simulated: boolean;
}

export function getTechnicals(assetId: string, interval: CandleInterval, signal?: AbortSignal) {
  return apiRequest<Technicals>(`/assets/${encodeURIComponent(assetId)}/technicals?interval=${interval}`, { signal });
}
```

(`Gauge`, `Vote` import dạng `import type` từ `../v2/market/analysis-model`.)

- [ ] **Step 9: `GaugeDial.tsx`**

```tsx
import { needleAngle, type Gauge } from "./analysis-model";

const SEGMENTS = [[2, 34, "#a32d2d"], [38, 70, "#f09595"], [74, 106, "#888780"], [110, 142, "#85b7eb"], [146, 178, "#185fa5"]] as const;

function point(angle: number, radius: number): [number, number] {
  const r = Math.PI * (1 - angle / 180);
  return [80 + radius * Math.cos(r), 78 - radius * Math.sin(r)];
}

export function GaugeDial({ title, gauge }: { title: string; gauge: Gauge }) {
  const angle = needleAngle(gauge);
  const label = gauge.label ?? "Chưa đủ dữ liệu";
  const tip = angle === null ? null : point(angle, 50);
  return (
    <figure className="mk-gauge">
      <figcaption>{title}</figcaption>
      <svg viewBox="0 0 160 90" role="img" aria-label={`${title}: ${label}`}>
        {SEGMENTS.map(([from, to, color]) => {
          const [x1, y1] = point(from, 62);
          const [x2, y2] = point(to, 62);
          return <path key={from} d={`M${x1} ${y1} A62 62 0 0 1 ${x2} ${y2}`} fill="none" stroke={color} strokeWidth="9" />;
        })}
        {tip ? <line x1="80" y1="78" x2={tip[0]} y2={tip[1]} stroke="currentColor" strokeWidth="3" strokeLinecap="round" /> : null}
        <circle cx="80" cy="78" r="5" fill="currentColor" />
      </svg>
      <strong>{label}</strong>
      <span className="v2-muted">Giảm {gauge.down} · Trung tính {gauge.neutral} · Tăng {gauge.up}</span>
    </figure>
  );
}
```

- [ ] **Step 10: `TechnicalsTab.tsx`**, nhận `{ assetId: string }`:

| Phần | Nội dung |
|---|---|
| Nút khung | "Ngày", "Tuần", "Tháng" (`aria-pressed`), đổi thì tải lại, hủy yêu cầu cũ bằng `AbortController` |
| Trạng thái | `Skeleton` khi tải; `ErrorState` có "Thử lại" khi lỗi |
| Đồng hồ | Ba `GaugeDial`: "Dao động" (`oscillators`), "Tổng hợp" (`overall`), "Đường trung bình" (`moving_averages`); lưới ba cột, dưới 700px một cột |
| Bảng | Cột "Chỉ báo", "Giá trị" (`formatPrice`), "Nghĩa là" (`indicatorMeaning`), "Xu hướng" (`voteText`, lớp `mk-up` hoặc `mk-down`) |
| Khối lượng | Nếu `up_volume_share` khác null: "Khối lượng ở phiên tăng X% · phiên giảm (100−X)%" và một thanh hai màu |
| Cuối | "Chỉ mô tả diễn biến giá, không phải khuyến nghị đầu tư." và ngày `as_of` |

Trong `MarketPage.tsx`, thay nhánh `tab !== "tong-quan"` bằng: `tab === "ky-thuat"` → `<TechnicalsTab key={assetId} assetId={assetId} />`; các tab chưa làm vẫn hiện "Sắp có".

- [ ] **Step 11:** Năm lệnh frontend → PASS. Commit `feat(v3): tab Kỹ thuật`.

---

### Task 8: Mùa vụ

**Diễn giải.** Mỗi năm là một đường bắt đầu từ 0% hồi tháng 1, ba năm đặt chồng lên nhau để thấy quy luật có lặp lại không. Bên dưới là bảng từng tháng.

**Files:**
- Create: `backend/app/analytics/seasonality.py`, `backend/tests/test_v3_seasonality.py`, `frontend/src/v2/market/SeasonalsTab.tsx`
- Modify: `schemas/market.py`, `services/market.py`, `api/v1/market.py`, hợp đồng, `test_v3_market_api_pg.py`, `api/market.ts`, `analysis-model.ts` và test, `MarketPage.tsx`, `market.css`

**Interfaces:**
- Produces: `seasonality(bars, years=3) -> Seasonality(years, positive)`; `GET /api/v1/assets/{asset_id}/seasonality?years=1..5`, operationId `getAssetSeasonality` → `{asset_id, years:[{year, points:[{date, percent}], monthly:[12 phần tử]}], positive:[{month, positive, total}], is_simulated}`; `dayOfYear`, `seasonRange`, `seasonPath`, `getSeasonality(assetId, years, signal)`.

- [ ] **Step 1: Test engine** (`test_v3_seasonality.py`)

```python
from datetime import date
from decimal import Decimal as D

from app.analytics.bars import Bar
from app.analytics.seasonality import seasonality


def bar(day, close):
    return Bar(day, None, None, None, D(close), None)


def test_january_change_is_against_previous_year_close():
    result = seasonality([bar(date(2023, 12, 29), "100"), bar(date(2024, 1, 31), "110")], years=1)
    assert [y.year for y in result.years] == [2024]
    assert result.years[0].monthly[0] == D("10") and result.years[0].monthly[1] is None
    assert result.positive[0] == (1, 1) and len(result.positive) == 12


def test_first_year_uses_its_first_close():
    result = seasonality([bar(date(2024, 3, 1), "50"), bar(date(2024, 3, 29), "55")])
    assert result.years[0].points[0][1] == D("0.00") and result.years[0].monthly[2] == D("10.00")


def test_no_data_gives_empty_result():
    result = seasonality([])
    assert result.years == () and result.positive == ((0, 0),) * 12
```

- [ ] **Step 2:** Chạy → FAIL. **Step 3: Viết `seasonality.py`**

```python
"""Mùa vụ (v3): % biến động của giá đóng trong từng năm, để so các năm với nhau. Thuần tính toán."""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass
from datetime import date
from decimal import Decimal

from app.analytics.bars import Bar, percent_change


@dataclass(frozen=True, slots=True)
class YearSeries:
    year: int
    points: tuple[tuple[date, Decimal], ...]
    monthly: tuple[Decimal | None, ...]  # đúng 12 phần tử, tháng 1 đến 12


@dataclass(frozen=True, slots=True)
class Seasonality:
    years: tuple[YearSeries, ...]  # năm mới nhất trước
    positive: tuple[tuple[int, int], ...]  # mỗi tháng: (số năm tăng, số năm có số)


def _year_series(year: int, bars: Sequence[Bar], previous_close: Decimal | None) -> YearSeries:
    base = previous_close if previous_close is not None else bars[0].close
    points = tuple((bar.day, percent_change(bar.close, base)) for bar in bars)
    month_close = {bar.day.month: bar.close for bar in bars}  # giá đóng cuối cùng của mỗi tháng
    monthly: list[Decimal | None] = []
    last = base
    for month in range(1, 13):
        close = month_close.get(month)
        if close is None:
            monthly.append(None)
            continue
        monthly.append(percent_change(close, last))
        last = close
    return YearSeries(year, points, tuple(monthly))


def seasonality(bars: Sequence[Bar], years: int = 3) -> Seasonality:
    """`bars` tăng dần. Mốc 0% của một năm là giá đóng cuối năm trước; không có thì giá đóng đầu tiên của năm."""
    by_year: dict[int, list[Bar]] = {}
    for bar in bars:
        by_year.setdefault(bar.day.year, []).append(bar)
    chosen = sorted(by_year, reverse=True)[:years]
    series = tuple(
        _year_series(year, by_year[year], by_year[year - 1][-1].close if year - 1 in by_year else None)
        for year in chosen
    )
    positive = []
    for month in range(12):
        values = [item.monthly[month] for item in series if item.monthly[month] is not None]
        positive.append((sum(1 for value in values if value > 0), len(values)))
    return Seasonality(series, tuple(positive))
```

- [ ] **Step 4:** Chạy → PASS.

- [ ] **Step 5: Test API** (thêm vào `test_v3_market_api_pg.py`)

```python
def test_seasonality_shape(client, msa):
    response = client.get(f"/api/v1/assets/{msa}/seasonality?years=3")
    body = response.json()
    assert response.status_code == 200
    assert_matches_contract("getAssetSeasonality", 200, body)
    assert 1 <= len(body["years"]) <= 3 and len(body["positive"]) == 12
    assert all(len(year["monthly"]) == 12 for year in body["years"])


def test_seasonality_years_out_of_range_is_422(client, msa):
    assert client.get(f"/api/v1/assets/{msa}/seasonality?years=9").status_code == 422
```

- [ ] **Step 6: Backend.** Schema:

```python
class SeasonPointOut(BaseModel):
    date: dt.date
    percent: str


class SeasonYearOut(BaseModel):
    year: int
    points: list[SeasonPointOut]
    monthly: list[str | None]


class MonthCountOut(BaseModel):
    month: int
    positive: int
    total: int


class SeasonalityOut(BaseModel):
    asset_id: str
    years: list[SeasonYearOut]
    positive: list[MonthCountOut]
    is_simulated: bool
```

Service:

```python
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
```

Route:

```python
@router.get("/seasonality", response_model=SeasonalityOut, operation_id="getAssetSeasonality", responses=RESPONSES)
def get_seasonality(
    asset_id: str, auth: CurrentAuth, db: DbSession, years: Annotated[int, Query(ge=1, le=5)] = 3
) -> SeasonalityOut:
    return market_service.seasonality_view(db, market_service.get_asset(db, asset_id), years=years)
```

Khai hợp đồng như Task 7. Test và hợp đồng → PASS.

- [ ] **Step 7: Test frontend**

```ts
describe("tab Mùa vụ", () => {
  it("ngày trong năm", () => {
    expect(dayOfYear("2026-01-01")).toBe(1);
    expect(dayOfYear("2024-12-31")).toBe(366);
  });
  it("biên trục chứa 0 và tròn chục", () => {
    expect(seasonRange([{ points: [{ date: "2026-01-01", percent: "-3.5" }, { date: "2026-02-01", percent: "12" }] }])).toEqual([-10, 20]);
    expect(seasonRange([])).toEqual([-10, 10]);
  });
  it("đường vẽ", () => expect(seasonPath([{ date: "2026-01-01", percent: "0" }], [-10, 10], 365, 100)).toBe("M0.0 50.0"));
});
```

- [ ] **Step 8: Thêm vào `analysis-model.ts`**

```ts
export interface SeasonPoint {
  date: string;
  percent: string;
}

export function dayOfYear(iso: string): number {
  const [year, month, day] = iso.split("-").map(Number);
  return Math.round((Date.UTC(year, month - 1, day) - Date.UTC(year, 0, 1)) / 86_400_000) + 1;
}

/** Biên trục dọc, làm tròn ra bội số của 10 và luôn chứa mốc 0. */
export function seasonRange(years: readonly { points: readonly SeasonPoint[] }[]): [number, number] {
  const values = years.flatMap((year) => year.points.map((point) => Number(point.percent)));
  const low = Math.floor(Math.min(0, ...values) / 10) * 10;
  const high = Math.ceil(Math.max(0, ...values) / 10) * 10;
  return low === high ? [low - 10, high + 10] : [low, high];
}

export function seasonPath(points: readonly SeasonPoint[], range: [number, number], width: number, height: number): string {
  const [low, high] = range;
  return points
    .map((point, i) => {
      const x = ((dayOfYear(point.date) - 1) / 365) * width;
      const y = ((high - Number(point.percent)) / (high - low)) * height;
      return `${i === 0 ? "M" : "L"}${x.toFixed(1)} ${y.toFixed(1)}`;
    })
    .join("");
}
```

- [ ] **Step 9: `SeasonalsTab.tsx`**, nhận `{ assetId: string }`:

| Phần | Nội dung |
|---|---|
| Tải | `getSeasonality(assetId, 3, signal)`; `Skeleton`, `ErrorState`; `years` rỗng → `EmptyState title="Chưa đủ dữ liệu"` |
| Chú giải | Mỗi năm một nút bật tắt (`aria-pressed`). Kiểu theo thứ tự: `#257de0` liền; `#00b894` nét `2 3`; `#f47230` nét `12 4` |
| Biểu đồ | SVG `viewBox="0 0 640 220"`: vùng vẽ 590×190; đường kẻ mỗi 10%, mốc 0 đậm hơn, nhãn % bên phải; nhãn T1…T12 phía dưới; mỗi năm một `<path d={seasonPath(year.points, seasonRange(shown), 590, 190)}>` |
| Bảng | Hàng là năm, cột T1…T12; ô ghi số có dấu, nền xanh nếu dương, đỏ nếu âm, "—" nếu null |
| Hàng cuối | "Số năm tăng": `positive/total` mỗi tháng |
| Ghi chú | "Thống kê quá khứ, không phải dự báo." |

Nối vào `MarketPage.tsx` cho `tab === "mua-vu"` với `key={assetId}`.

- [ ] **Step 10:** Năm lệnh frontend → PASS. Commit `feat(v3): tab Mùa vụ`.

---

### Task 9: Lịch kinh tế, phần backend

**Diễn giải.** Một bảng sự kiện mới. Số "thực tế" lưu sẵn nhưng máy chủ giấu cho tới giờ công bố. Giờ của dữ liệu mẫu tính từ lúc nạp, nên khi demo luôn có một sự kiện sẽ công bố sau 3 phút.

**Files:**
- Create: `backend/migrations/versions/0012_economic_events.py`, `app/services/economic_calendar.py`, `app/schemas/economic.py`, `app/api/v1/economic.py`, `app/market_data/data/economic_events_demo.json`, `tests/test_v3_economic_pg.py`
- Modify: `app/db/models.py`, `app/cli.py`, `app/api/v1/router.py`, hợp đồng, `tests/test_migrations_cli_pg.py` (`ALL_TABLES` thêm `"economic_events"`, head), `tests/test_migration_0006_1_pg.py:29`, `tests/test_migration_0008_pg.py:28`

**Interfaces:**
- Produces: model `EconomicEvent`; `seed_economic_events(db, *, now) -> int`; `list_events(db, *, now, days_back, days_ahead, min_importance)`; CLI `seed-economic-events`; `GET /api/v1/economic-events?days_back=7&days_ahead=14&min_importance=1`, operationId `listEconomicEvents` → `{items:[{id, release_at, country, title, importance, unit, previous, forecast, actual, released, surprise, is_simulated}]}`.

- [ ] **Step 1: Test** (`test_v3_economic_pg.py`)

```python
from datetime import timedelta
from decimal import Decimal

import pytest
from sqlalchemy import func, select

from app.db.models import EconomicEvent
from app.services.economic_calendar import seed_economic_events
from tests.conftest import PASSWORD_A, START
from tests.contract import assert_matches_contract
from tests.helpers import register_and_login

pytestmark = pytest.mark.postgres
URL = "/api/v1/economic-events"


@pytest.fixture
def client(new_client):
    c = new_client()
    register_and_login(c, "v3.calendar@example.com", PASSWORD_A)
    return c


def add(db, *, minutes, code="X", importance=3):
    db.add(
        EconomicEvent(
            code=code, country="US", title="Sự kiện thử", importance=importance, unit="%",
            release_at=START + timedelta(minutes=minutes), previous=Decimal("3.1"), forecast=Decimal("3.0"),
            actual=Decimal("3.3"), is_simulated=True,
        )
    )
    db.commit()


def test_events_require_login(new_client):
    assert new_client().get(URL).status_code == 401


def test_actual_is_hidden_until_release(client, db_session, clock):
    add(db_session, minutes=10)
    before = client.get(URL)
    assert_matches_contract("listEconomicEvents", 200, before.json())
    [event] = before.json()["items"]
    assert (event["actual"], event["released"], event["surprise"]) == (None, False, None)
    assert "3.3" not in before.text
    clock.advance(minutes=20)
    [event] = client.get(URL).json()["items"]
    assert (event["actual"], event["released"], event["surprise"]) == ("3.3", True, "above")


def test_min_importance_filters(client, db_session):
    add(db_session, minutes=10, code="LOW", importance=1)
    add(db_session, minutes=11, code="HIGH", importance=3)
    items = client.get(f"{URL}?min_importance=3").json()["items"]
    assert [item["importance"] for item in items] == [3]


def test_seeding_twice_does_not_duplicate(db_session):
    count = seed_economic_events(db_session, now=START)
    db_session.commit()
    seed_economic_events(db_session, now=START + timedelta(hours=1))
    db_session.commit()
    assert db_session.scalar(select(func.count()).select_from(EconomicEvent)) == count
```

- [ ] **Step 2:** Chạy → FAIL.

- [ ] **Step 3: Migration và model**

```python
"""Bảng sự kiện lịch kinh tế (v3)."""

from alembic import op
import sqlalchemy as sa

revision: str = "0012_economic_events"
down_revision: str | None = "0011_ohlcv"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "economic_events",
        sa.Column("id", sa.BigInteger(), primary_key=True, autoincrement=True),
        sa.Column("code", sa.Text(), nullable=False),
        sa.Column("country", sa.CHAR(2), nullable=False),
        sa.Column("title", sa.Text(), nullable=False),
        sa.Column("importance", sa.SmallInteger(), nullable=False),
        sa.Column("release_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("unit", sa.Text(), nullable=False, server_default=""),
        sa.Column("previous", sa.Numeric(24, 8), nullable=True),
        sa.Column("forecast", sa.Numeric(24, 8), nullable=True),
        sa.Column("actual", sa.Numeric(24, 8), nullable=True),
        sa.Column("is_simulated", sa.Boolean(), nullable=False, server_default=sa.text("true")),
        sa.UniqueConstraint("code", "release_at", name="uq_economic_events_code_release"),
        sa.CheckConstraint("importance BETWEEN 1 AND 3", name="ck_economic_events_importance"),
    )
    op.create_index("ix_economic_events_release_at", "economic_events", ["release_at"])


def downgrade() -> None:
    op.drop_index("ix_economic_events_release_at", table_name="economic_events")
    op.drop_table("economic_events")
```

Trong `models.py` thêm class cùng cột, cùng ràng buộc (`SmallInteger`, `Index` đã được import sẵn):

```python
class EconomicEvent(Base):
    """Sự kiện lịch kinh tế (v3). `actual` chỉ được trả ra API sau `release_at`."""

    __tablename__ = "economic_events"
    __table_args__ = (
        UniqueConstraint("code", "release_at", name="uq_economic_events_code_release"),
        CheckConstraint("importance BETWEEN 1 AND 3", name="ck_economic_events_importance"),
        Index("ix_economic_events_release_at", "release_at"),
    )

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True, autoincrement=True)
    code: Mapped[str] = mapped_column(Text, nullable=False)
    country: Mapped[str] = mapped_column(CHAR(2), nullable=False)
    title: Mapped[str] = mapped_column(Text, nullable=False)
    importance: Mapped[int] = mapped_column(SmallInteger, nullable=False)
    release_at: Mapped[datetime] = mapped_column(_TZ, nullable=False)
    unit: Mapped[str] = mapped_column(Text, nullable=False, default="", server_default="")
    previous: Mapped[Decimal | None] = mapped_column(Numeric(24, 8), nullable=True)
    forecast: Mapped[Decimal | None] = mapped_column(Numeric(24, 8), nullable=True)
    actual: Mapped[Decimal | None] = mapped_column(Numeric(24, 8), nullable=True)
    is_simulated: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True, server_default=text("true"))
```

- [ ] **Step 4: Dữ liệu mẫu** `economic_events_demo.json` (`offset_minutes` âm là đã công bố):

```json
{
  "is_simulated": true,
  "events": [
    {"code": "CA_PERMITS", "country": "CA", "title": "Giấy phép xây dựng (so tháng trước)", "importance": 1, "unit": "%", "offset_minutes": -7200, "previous": "-4.1", "forecast": "1.2", "actual": "2.0"},
    {"code": "US_CPI", "country": "US", "title": "Lạm phát CPI Mỹ (so cùng kỳ)", "importance": 3, "unit": "%", "offset_minutes": -4320, "previous": "3.1", "forecast": "3.0", "actual": "3.3"},
    {"code": "VN_CPI", "country": "VN", "title": "Lạm phát CPI Việt Nam (so cùng kỳ)", "importance": 2, "unit": "%", "offset_minutes": -2880, "previous": "3.2", "forecast": "3.4", "actual": "3.4"},
    {"code": "US_RETAIL", "country": "US", "title": "Doanh số bán lẻ Mỹ (so tháng trước)", "importance": 3, "unit": "%", "offset_minutes": -1440, "previous": "0.2", "forecast": "0.4", "actual": "0.1"},
    {"code": "US_CONFIDENCE", "country": "US", "title": "Niềm tin người tiêu dùng Mỹ", "importance": 2, "unit": "điểm", "offset_minutes": -60, "previous": "72.2", "forecast": "73.0", "actual": "71.4"},
    {"code": "US_CLAIMS", "country": "US", "title": "Đơn xin trợ cấp thất nghiệp lần đầu", "importance": 3, "unit": "nghìn", "offset_minutes": 3, "previous": "221", "forecast": "225", "actual": "218"},
    {"code": "VN_PMI", "country": "VN", "title": "PMI sản xuất Việt Nam", "importance": 2, "unit": "điểm", "offset_minutes": 90, "previous": "50.4", "forecast": "50.8", "actual": "51.1"},
    {"code": "US_FED", "country": "US", "title": "Quyết định lãi suất của Fed", "importance": 3, "unit": "%", "offset_minutes": 1440, "previous": "4.25", "forecast": "4.00", "actual": "4.00"},
    {"code": "CA_CPI", "country": "CA", "title": "Lạm phát CPI Canada (so cùng kỳ)", "importance": 3, "unit": "%", "offset_minutes": 4320, "previous": "3.1", "forecast": "3.0", "actual": "2.9"},
    {"code": "VN_TRADE", "country": "VN", "title": "Cán cân thương mại Việt Nam", "importance": 1, "unit": "tỷ USD", "offset_minutes": 10080, "previous": "2.1", "forecast": "1.8", "actual": "2.4"}
  ]
}
```

- [ ] **Step 5: Schema, service, route, CLI**

```python
# schemas/economic.py
from __future__ import annotations

from typing import Literal

from pydantic import BaseModel

from app.schemas.common import Rfc3339


class EconomicEventOut(BaseModel):
    id: str
    release_at: Rfc3339
    country: str
    title: str
    importance: int
    unit: str
    previous: str | None
    forecast: str | None
    actual: str | None
    released: bool
    surprise: Literal["above", "below", "inline"] | None
    is_simulated: bool


class EconomicEventListOut(BaseModel):
    items: list[EconomicEventOut]
```

```python
# services/economic_calendar.py
"""Lịch kinh tế (v3). Số thực tế chỉ được trả ra sau giờ công bố."""

from __future__ import annotations

import json
from datetime import datetime, timedelta
from decimal import Decimal

from sqlalchemy import delete, select
from sqlalchemy.orm import Session

from app.db.models import EconomicEvent
from app.market_data.catalog import DATA_DIR
from app.schemas.economic import EconomicEventListOut, EconomicEventOut

FIXTURE = DATA_DIR / "economic_events_demo.json"


def seed_economic_events(db: Session, *, now: datetime) -> int:
    """Thay toàn bộ sự kiện mô phỏng; giờ công bố tính từ `now`. Không commit."""
    rows = json.loads(FIXTURE.read_text(encoding="utf-8"))["events"]
    db.execute(delete(EconomicEvent).where(EconomicEvent.is_simulated.is_(True)))
    base = now.replace(second=0, microsecond=0)
    for row in rows:
        db.add(
            EconomicEvent(
                code=row["code"], country=row["country"], title=row["title"], importance=row["importance"],
                unit=row["unit"], release_at=base + timedelta(minutes=row["offset_minutes"]),
                previous=Decimal(row["previous"]), forecast=Decimal(row["forecast"]), actual=Decimal(row["actual"]),
                is_simulated=True,
            )
        )
    db.flush()
    return len(rows)


def _text(value: Decimal | None) -> str | None:
    return None if value is None else format(value.normalize(), "f")


def _out(row: EconomicEvent, now: datetime) -> EconomicEventOut:
    released = row.release_at <= now
    actual = row.actual if released else None
    surprise = None
    if actual is not None and row.forecast is not None:
        surprise = "above" if actual > row.forecast else "below" if actual < row.forecast else "inline"
    return EconomicEventOut(
        id=str(row.id), release_at=row.release_at, country=row.country, title=row.title, importance=row.importance,
        unit=row.unit, previous=_text(row.previous), forecast=_text(row.forecast), actual=_text(actual),
        released=released, surprise=surprise, is_simulated=row.is_simulated,
    )


def list_events(
    db: Session, *, now: datetime, days_back: int, days_ahead: int, min_importance: int
) -> EconomicEventListOut:
    query = (
        select(EconomicEvent)
        .where(
            EconomicEvent.release_at >= now - timedelta(days=days_back),
            EconomicEvent.release_at <= now + timedelta(days=days_ahead),
            EconomicEvent.importance >= min_importance,
        )
        .order_by(EconomicEvent.release_at, EconomicEvent.id)
    )
    return EconomicEventListOut(items=[_out(row, now) for row in db.scalars(query)])
```

```python
# api/v1/economic.py
"""Lịch kinh tế (v3). Chỉ đọc, mọi người dùng đã đăng nhập đều xem được."""

from __future__ import annotations

from datetime import datetime
from typing import Annotated

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.api.deps import CurrentAuth
from app.core.clock import get_now
from app.db.session import get_db
from app.schemas.economic import EconomicEventListOut
from app.schemas.errors import error_response
from app.services import economic_calendar

router = APIRouter(prefix="/economic-events", tags=["market"])


@router.get(
    "",
    response_model=EconomicEventListOut,
    operation_id="listEconomicEvents",
    responses={401: error_response("Chưa đăng nhập hoặc phiên hết hạn."), 422: error_response("Tham số không hợp lệ.")},
)
def list_economic_events(
    auth: CurrentAuth,
    db: Annotated[Session, Depends(get_db)],
    now: Annotated[datetime, Depends(get_now)],
    days_back: Annotated[int, Query(ge=0, le=30)] = 7,
    days_ahead: Annotated[int, Query(ge=0, le=60)] = 14,
    min_importance: Annotated[int, Query(ge=1, le=3)] = 1,
) -> EconomicEventListOut:
    return economic_calendar.list_events(
        db, now=now, days_back=days_back, days_ahead=days_ahead, min_importance=min_importance
    )
```

`router.py`: `api_router.include_router(economic.router)`. `cli.py`: thêm `commands.add_parser("seed-economic-events", help="Nạp lịch kinh tế mô phỏng, giờ tính từ lúc chạy.")`, nhánh `if args.command == "seed-economic-events": return seed_events()` và:

```python
def seed_events() -> int:
    try:
        url = get_settings().require_database_url()
    except ConfigurationError as exc:
        print(str(exc), file=sys.stderr)
        return 2
    with session_factory_for(url)() as db:
        count = seed_economic_events(db, now=get_now())
        db.commit()
    print(json.dumps({"events": count}))
    return 0
```

(import `get_now` từ `app.core.clock`.)

- [ ] **Step 6: Cập nhật test cũ:** `ALL_TABLES` thêm `"economic_events"`; ba chỗ `"0011_ohlcv"` thành `"0012_economic_events"`.
- [ ] **Step 7:** Khai hợp đồng, ví dụ trong `mau/v3.json`.
- [ ] **Step 8:** Chạy `tests/test_v3_economic_pg.py tests/test_migrations_cli_pg.py tests/test_migration_0006_1_pg.py tests/test_migration_0008_pg.py` và lệnh hợp đồng → PASS.
- [ ] **Step 9:** Commit `feat(v3): lịch kinh tế`.

---

### Task 10: Tab Lịch kinh tế và tab Tin tức

**Diễn giải.** Hai tab cuối. Lịch tự tải lại mỗi phút, sự kiện vừa công bố được tô nổi. Tin lấy từ bảng tin đã có, lọc theo mã đang xem.

**Files:**
- Modify: `schemas/market.py`, `services/market.py`, `api/v1/market.py`, hợp đồng, `test_v3_market_api_pg.py`, `api/market.ts`, `analysis-model.ts` và test, `MarketPage.tsx`, `market.css`
- Create: `frontend/src/v2/market/CalendarTab.tsx`, `NewsList.tsx`

**Interfaces:**
- `GET /api/v1/assets/{asset_id}/news?limit=20`, operationId `getAssetNews` → `{items:[{id, title, source, published_at, excerpt, is_simulated}]}`, mới nhất trước.
- Produces: `surpriseText`, `eventTimeText`, `getAssetNews(assetId, signal)`, `getEconomicEvents(minImportance, signal)`.

- [ ] **Step 1: Test API** (thêm vào `test_v3_market_api_pg.py`; thêm `import hashlib`, `from datetime import timedelta`, `from app.db.models import NewsItem`)

```python
def add_news(db, title, symbols, days_ago):
    db.add(
        NewsItem(
            source="Thử", published_at=START - timedelta(days=days_ago), title=title, body_excerpt="",
            symbols=symbols, language="vi", is_simulated=True,
            content_sha256=hashlib.sha256(title.encode()).hexdigest(),
        )
    )
    db.commit()


def test_news_only_for_this_symbol_newest_first(client, msa, db_session):
    add_news(db_session, "MSA cũ", ["MSA"], 3)
    add_news(db_session, "Mã khác", ["FPT"], 1)
    add_news(db_session, "MSA mới", ["MSA"], 1)
    response = client.get(f"/api/v1/assets/{msa}/news")
    assert_matches_contract("getAssetNews", 200, response.json())
    assert [item["title"] for item in response.json()["items"]] == ["MSA mới", "MSA cũ"]


def test_news_empty_list_when_none(client, msa):
    assert client.get(f"/api/v1/assets/{msa}/news").json() == {"items": []}
```

- [ ] **Step 2:** Chạy → FAIL.

- [ ] **Step 3: Backend.** Schema (`Rfc3339` import từ `app.schemas.common`):

```python
class NewsOut(BaseModel):
    id: str
    title: str
    source: str
    published_at: Rfc3339
    excerpt: str
    is_simulated: bool


class AssetNewsOut(BaseModel):
    items: list[NewsOut]
```

Service:

```python
def news(db: Session, asset: Asset, *, now: datetime, limit: int) -> AssetNewsOut:
    query = (
        select(NewsItem)
        .where(NewsItem.symbols.any(asset.symbol), NewsItem.published_at <= now)
        .order_by(NewsItem.published_at.desc(), NewsItem.id.desc())
        .limit(limit)
    )
    return AssetNewsOut(
        items=[
            NewsOut(
                id=str(row.id), title=row.title, source=row.source, published_at=row.published_at,
                excerpt=row.body_excerpt, is_simulated=row.is_simulated,
            )
            for row in db.scalars(query)
        ]
    )
```

Route:

```python
@router.get("/news", response_model=AssetNewsOut, operation_id="getAssetNews", responses=RESPONSES)
def get_news(
    asset_id: str,
    auth: CurrentAuth,
    db: DbSession,
    now: Annotated[datetime, Depends(get_now)],
    limit: Annotated[int, Query(ge=1, le=50)] = 20,
) -> AssetNewsOut:
    return market_service.news(db, market_service.get_asset(db, asset_id), now=now, limit=limit)
```

Khai hợp đồng. Test và hợp đồng → PASS.

- [ ] **Step 4: Test frontend**

```ts
describe("lịch kinh tế", () => {
  it("chữ so với dự báo", () => {
    expect(surpriseText("above")).toBe("▲ cao hơn dự báo");
    expect(surpriseText(null)).toBe("");
  });
  it("giờ Việt Nam", () => expect(eventTimeText("2026-12-11T13:30:00Z")).toBe("11/12 20:30"));
});
```

- [ ] **Step 5: Thêm vào `analysis-model.ts`**

```ts
export type Surprise = "above" | "below" | "inline" | null;

export function surpriseText(surprise: Surprise): string {
  if (surprise === "above") return "▲ cao hơn dự báo";
  if (surprise === "below") return "▼ thấp hơn dự báo";
  return surprise === "inline" ? "● đúng dự báo" : "";
}

const EVENT_TIME = new Intl.DateTimeFormat("vi-VN", {
  day: "2-digit", month: "2-digit", hour: "2-digit", minute: "2-digit", hourCycle: "h23", timeZone: "Asia/Ho_Chi_Minh",
});

/** "dd/mm hh:mm" theo giờ Việt Nam. */
export function eventTimeText(iso: string): string {
  const parts = Object.fromEntries(EVENT_TIME.formatToParts(new Date(iso)).map((p) => [p.type, p.value]));
  return `${parts.day}/${parts.month} ${parts.hour}:${parts.minute}`;
}
```

- [ ] **Step 6: `api/market.ts`**

```ts
export interface AssetNews {
  items: { id: string; title: string; source: string; published_at: string; excerpt: string; is_simulated: boolean }[];
}

export interface EconomicEvent {
  id: string;
  release_at: string;
  country: string;
  title: string;
  importance: number;
  unit: string;
  previous: string | null;
  forecast: string | null;
  actual: string | null;
  released: boolean;
  surprise: Surprise;
  is_simulated: boolean;
}

export function getAssetNews(assetId: string, signal?: AbortSignal) {
  return apiRequest<AssetNews>(`/assets/${encodeURIComponent(assetId)}/news`, { signal });
}

export function getEconomicEvents(minImportance: 1 | 3, signal?: AbortSignal) {
  return apiRequest<{ items: EconomicEvent[] }>(`/economic-events?min_importance=${minImportance}`, { signal });
}
```

- [ ] **Step 7: `CalendarTab.tsx`**, không nhận prop (lịch chung cho mọi mã):

| Phần | Nội dung |
|---|---|
| Tải | `getEconomicEvents` ngay khi mở và **mỗi 60 giây** (`setInterval`); hủy cả hai khi rời tab |
| Bộ lọc | "Tất cả" / "Chỉ quan trọng cao" |
| Bảng | "Giờ (VN)" (`eventTimeText`), "Nước", "Sự kiện" (kèm đơn vị), "Mức" (1–3 vạch, có `aria-label`), "Thực tế", "Dự báo", "Kỳ trước" |
| Cột Thực tế | Đã công bố: số và `surpriseText` bên dưới. Chưa: sự kiện gần nhất ghi "Sắp công bố", còn lại "—" |
| Tô nổi | Sự kiện công bố trong 10 phút vừa qua |
| Điện thoại | Bảng cuộn ngang trong khung riêng, trang không tràn |

- [ ] **Step 8: `NewsList.tsx`**, nhận `{ assetId: string }`: mỗi tin có tiêu đề, nguồn, ngày, đoạn trích, nhãn "Mô phỏng"; rỗng → `EmptyState title="Chưa có tin cho mã này" body="Dữ liệu mẫu chỉ có tin của một số mã, ví dụ MSA."`.

- [ ] **Step 9:** Nối cả hai vào `MarketPage.tsx` (`tab === "lich"`, `tab === "tin-tuc"`); bỏ nhánh "Sắp có".
- [ ] **Step 10:** Năm lệnh frontend → PASS. Commit `feat(v3): tab Lịch kinh tế và Tin tức`, push.

---

## Kết thúc giai đoạn 2

- [ ] Push, CI 6/6 trên `v3/thi-truong`.
- [ ] Dựng lại v3 và nạp dữ liệu:

```powershell
cd C:\iprm-w\v3\deploy; docker compose -p iprm-v3 -f compose.yaml -f compose.mail.yaml -f compose.v3.yaml up -d --build --wait
```

```powershell
docker compose -p iprm-v3 -f compose.yaml -f compose.mail.yaml -f compose.v3.yaml exec -T backend python -m app.cli seed-economic-events
```

## Nghiệm thu giai đoạn 2

Chủ dự án mở `https://localhost:9443`, mục Thị trường:

- [ ] Khung 1 tháng bật MA20: đường chạy suốt biểu đồ.
- [ ] Trục giá mã Việt Nam ghi dạng `70.000`; chú thích không ghi "Bán" khi chưa bán.
- [ ] Tab Kỹ thuật: ba đồng hồ, bảng 14 chỉ báo.
- [ ] Đổi Ngày, Tuần, Tháng: đồng hồ thay đổi.
- [ ] Không có chữ khuyên mua hay bán.
- [ ] Tab Mùa vụ: ba đường ba năm, bấm tắt bật được từng năm.
- [ ] Bảng tháng có màu và hàng "Số năm tăng".
- [ ] Tab Lịch KT: có sự kiện "Sắp công bố".
- [ ] Chờ khoảng 3 phút: sự kiện đó tự hiện số thực tế, không cần tải lại trang.
- [ ] Lọc "Chỉ quan trọng cao" bớt dòng.
- [ ] Tab Tin tức của MSA có tin; mã khác hiện lời giải thích.
- [ ] Khổ điện thoại: không tab nào tràn ngang.
- [ ] `https://localhost:8443` (v2) vẫn như cũ.

## Rủi ro và cách xử lý

| Rủi ro | Dấu hiệu | Xử lý |
|---|---|---|
| Tab Tháng ít dữ liệu | MA 100, 200 ghi "Chưa đủ dữ liệu" | Đúng thiết kế (chỉ có khoảng 58 tháng), không sửa |
| Lúc demo sự kiện 3 phút đã qua | Không còn "Sắp công bố" gần | Chạy lại `seed-economic-events` ngay trước khi demo |
| Phiên đăng nhập hết hạn khi chờ | Lịch báo lỗi sau lâu không thao tác | Đăng nhập lại; không đổi cấu hình phiên |
| Bộ Playwright cũ chưa chạy với mục menu mới | Chỉ lộ ở giai đoạn 3 | Task 14 chạy toàn bộ |
