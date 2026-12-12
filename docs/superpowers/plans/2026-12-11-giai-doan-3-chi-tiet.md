# Giai đoạn 3 · Khác biệt và chốt — Plan chi tiết

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Nối trang Thị trường với danh mục (thử trước khi mua, cảnh báo theo chỉ báo), rồi kiểm toàn bộ và chuẩn bị demo.

**Architecture:** "Thử trước khi mua" thêm một lệnh giả định vào bản sao trong bộ nhớ của sổ và chạy lại đúng engine đang dùng, không ghi gì. Cảnh báo theo chỉ báo là bốn loại quy tắc mới trong hệ cảnh báo đã có, dùng lại engine chỉ báo của giai đoạn 2.

**Tech Stack:** FastAPI, SQLAlchemy, Alembic, PostgreSQL 17, pytest · React 19, TypeScript, Vitest, Playwright · GitHub Actions. Không thêm thư viện.

**Spec:** `docs/superpowers/specs/2026-12-11-man-hinh-thi-truong-design.md`. Plan tổng: `docs/superpowers/plans/2026-12-11-man-hinh-thi-truong.md`. Chỗ nào khác nhau thì **bản này đúng**.

**Bắt đầu từ:** nhánh `v3/thi-truong`, commit `892023d` (giai đoạn 2 đã nghiệm thu, CI 6/6).

## Global Constraints

- Một nhánh duy nhất `v3/thi-truong`. Không merge `main`, không tạo nhánh, không đụng tag.
- v3: project `iprm-v3`, cổng 9443. Không ghi gì vào `iprm-nghiemthu`.
- "Thử trước khi mua" **không ghi bất cứ gì** vào database.
- Không khuyến nghị: không gợi ý nên mua hay bán. Chữ "Mua", "Bán" chỉ dùng để gọi tên lệnh của chính người dùng.
- Cảnh báo loại cũ giữ nguyên hành vi và nguyên câu thông báo.
- Mỗi route mới khai trong `docs/hop-dong/openapi.yaml` (`x-status: implemented`, `x-task: V3`) và có ví dụ trong `mau/v3.json`.
- Không thêm phụ thuộc mới. Không commit bí mật hay đường dẫn cá nhân.

## Review Focus

1. Thử mua quá số tiền hoặc bán quá số đang giữ → báo lỗi rõ, sổ giao dịch không đổi. (Task 11)
2. Danh mục của người khác → 404; thiếu CSRF → 403. (Task 11)
3. Cảnh báo loại cũ vẫn chạy đúng sau khi thêm loại mới. (Task 13)
4. Hạ cấp database khi đã có quy tắc loại mới không bị lỗi ràng buộc. (Task 13)
5. Đổi mã hoặc danh mục khi đang xem kết quả thử → kết quả cũ biến mất. (Task 12)

---

## Mã trong plan này đã được chạy thử

Trên một bản sao của repo tại `892023d`, không đụng nhánh:

| Phần | Kết quả chạy thử |
|---|---|
| Thử trước khi mua (backend) | 6/6 test với PostgreSQL |
| Cảnh báo theo chỉ báo (backend), cùng test cảnh báo cũ và migration | 61/61 |
| Giao diện Task 12 và 13 | Biên dịch kiểu sạch, 415/415 test frontend |
| Bộ kiểm trình duyệt mới | Biên dịch sạch; 4 ca đầu đạt trên website v3. Hai ca cuối **chưa chạy** vì cần Task 11–13 trên website |
| Job Playwright trong CI, kịch bản demo | **Chưa chạy** |

## Kết quả cuối giai đoạn

```
Cột phải trang Thị trường                 Trang Cảnh báo
┌ Thử trước khi mua ──────────┐           Loại: [RSI vượt mức ▾]
│ Lệnh [Mua ▾]  Số lượng [100]│           Mức RSI (0–100): [70]
│ [Xem thử]                   │           Tài sản: [MSA · XSTC ▾]
│ Chỉ số     Hiện tại  Sau    │
│ Tỷ trọng mã    0%     6%    │           Thông báo: "RSI 14 của MSA là 71.20,
│ Tiền mặt     ...      ...   │            vượt mức 70 ngày 23/10/2026."
│ Biến động      0%     1,2%  │
└ Không ghi vào sổ ───────────┘
```

Số trong hình là minh họa.

## Thứ tự

```
10C (hai điểm thẩm mỹ) → 11 (backend thử mua) → 12 (thẻ thử mua) → 13 (cảnh báo) → 14 (kiểm tổng, demo)
```

Nếu sát hạn báo cáo: bỏ Task 13 trước, rồi đến 11 và 12. Task 14 luôn làm, bỏ ca e2e của phần đã cắt.

## Lệnh kiểm

Như bản giai đoạn 1 (database thử cổng 5439 và các biến môi trường). Frontend: `npm test`, `npm run build`, `npm run build:v2`, `npm run check:offline`, `npm run test:e2e:typecheck`. Hợp đồng, trong `backend/`:

```powershell
uv run --locked --with pyyaml --with openapi-spec-validator --with jsonschema python ../docs/hop-dong/kiem_tra_mau.py
```

---

### Task 10C: Hai điểm thẩm mỹ của giai đoạn 2

**Diễn giải.** Phát hiện khi bấm thử: bảng mùa vụ bị che mất tháng 11 và 12 trên màn hình máy tính, và nhãn "Dữ liệu mô phỏng" hiện hai lần ở tab Kỹ thuật và Mùa vụ.

**Files:**
- Modify: `frontend/src/v2/market/market.css`, `TechnicalsTab.tsx`, `SeasonalsTab.tsx`

- [ ] **Step 1:** Thêm vào cuối `market.css`:

```css
.mk-season-table th,
.mk-season-table td { padding: 6px 3px; font-size: 12px; }
```

- [ ] **Step 2:** Bỏ dòng hiện `<span className="mk-badge">Dữ liệu mô phỏng</span>` trong `TechnicalsTab.tsx` và các dòng tương tự trong `SeasonalsTab.tsx` (nhãn ở đầu trang đã đủ). **Giữ** nhãn trong `CalendarTab.tsx`.
- [ ] **Step 3:** Chạy năm lệnh frontend → PASS.
- [ ] **Step 4:** Dựng lại v3, mở tab Mùa vụ ở cửa sổ rộng 1440: thấy đủ T1–T12 không phải cuộn.
- [ ] **Step 5:** Commit `fix(v3): bảng mùa vụ đủ 12 tháng, bỏ nhãn lặp`.

---

### Task 11: Backend "Thử trước khi mua"

**Diễn giải.** Nhận một lệnh giả định, ví dụ "mua 100 MSA". Hệ thống chép sổ giao dịch vào bộ nhớ, thêm lệnh đó vào bản chép, rồi tính hai lần: có và không có lệnh. Trả về bảng so sánh. Phí, thuế, kiểm đủ tiền đều do đúng bộ tính của sổ thật làm, nên số khớp với khi mua thật.

**Files:**
- Create: `backend/app/analytics/what_if.py`, `app/schemas/what_if.py`, `app/services/what_if.py`, `app/api/v1/what_if.py`, `tests/test_v3_what_if.py`, `tests/test_v3_what_if_pg.py`
- Modify: `app/api/v1/router.py`, `docs/hop-dong/openapi.yaml`, `mau/v3.json`

**Interfaces:**
- Consumes: `portfolio_v2._event_of`, `_build_book`, `_violation_error`, `_engine_input_error`, `_missing_fx_error`; `analytics_v2._Ledger`, `_prices`, `_fill_carry`, `_group_values`, `_cash_base_total`; `services.market.load_bars`.
- Produces: `POST /api/v1/portfolios/{portfolio_id}/what-if`, operationId `previewWhatIf`. Thân `{asset_id, side:"buy"|"sell", quantity, price?}` → `{as_of, trade_date, currency, symbol, price_currency, price_used, estimated_fee, estimated_tax, before:S, after:S}`, `S = {nav, cash, asset_weight, sector_weight, volatility}`.
- Lỗi: 401; 403 thiếu CSRF; 404 danh mục người khác; **409** `insufficient_cash` hoặc `insufficient_quantity` (cùng mã như khi ghi thật); 422 dữ liệu sai, thiếu tỷ giá, mã chưa có giá.

- [ ] **Step 1: Test phần tính** (`test_v3_what_if.py`)

```python
from datetime import date, timedelta
from decimal import Decimal as D

from app.analytics.what_if import aligned_returns, weighted_volatility

R = [D("0.01"), D("-0.01")] * 10


def test_two_identical_assets_have_the_volatility_of_one():
    one = weighted_volatility({"a": R}, {"a": D(1)})
    two = weighted_volatility({"a": R, "b": R}, {"a": D("0.5"), "b": D("0.5")})
    assert one == two and one > 0


def test_half_in_cash_halves_volatility():
    full = weighted_volatility({"a": R}, {"a": D(1)})
    half = weighted_volatility({"a": R}, {"a": D("0.5")})
    assert abs(half * 2 - full) <= D("0.01")


def test_too_few_returns_is_none_and_all_cash_is_zero():
    assert weighted_volatility({"a": [D("0.01")] * 19}, {"a": D(1)}) is None
    assert weighted_volatility({}, {}) == D("0.00")


def test_returns_use_only_common_days():
    start = date(2026, 1, 1)
    a = {start + timedelta(days=i): D(100 + i) for i in range(100)}
    b = {start + timedelta(days=i): D(50 + i) for i in range(0, 100, 2)}
    got = aligned_returns({"a": a, "b": b})
    assert len(got["a"]) == len(got["b"]) == 49
    assert len(aligned_returns({"a": a})["a"]) == 60 and aligned_returns({}) == {}
```

- [ ] **Step 2: Test API** (`test_v3_what_if_pg.py`)

```python
from datetime import date
from uuid import uuid4

import pytest
from sqlalchemy import func, select

from app.db.models import Asset, Transaction
from app.market_data.synthetic import seed_market_history
from app.services.markets import seed_market_demo
from tests.conftest import PASSWORD_A, START
from tests.contract import assert_matches_contract
from tests.helpers import csrf_headers, register_and_login

pytestmark = pytest.mark.postgres


@pytest.fixture
def msa(db_session) -> str:
    seed_market_demo(db_session, now=START)
    seed_market_history(db_session, start=date(2025, 1, 6))
    db_session.commit()
    return str(db_session.scalar(select(Asset.id).where(Asset.symbol == "MSA")))


@pytest.fixture
def owner(new_client, msa):
    client = new_client()
    token = register_and_login(client, "v3.whatif@example.com", PASSWORD_A)
    created = client.post("/api/v1/portfolios", json={"name": "Thử", "base_currency": "VND"}, headers=csrf_headers(token))
    assert created.status_code == 201, created.text
    pid = created.json()["id"]
    deposit = client.post(
        f"/api/v1/portfolios/{pid}/transactions",
        json={"type": "deposit", "trade_date": "2026-10-13", "amount": "100000000", "currency": "VND"},
        headers={**csrf_headers(token), "Idempotency-Key": str(uuid4())},
    )
    assert deposit.status_code == 201, deposit.text
    return client, token, pid


def preview(client, token, pid, **body):
    return client.post(f"/api/v1/portfolios/{pid}/what-if", json=body, headers=csrf_headers(token))


def test_buy_preview_changes_weights_and_writes_nothing(owner, msa, db_session):
    before_rows = db_session.scalar(select(func.count()).select_from(Transaction))
    response = preview(*owner, asset_id=msa, side="buy", quantity="100")
    assert response.status_code == 200, response.text
    body = response.json()
    assert_matches_contract("previewWhatIf", 200, body)
    assert float(body["after"]["cash"]) < float(body["before"]["cash"])
    assert float(body["before"]["asset_weight"]) == 0 < float(body["after"]["asset_weight"])
    assert float(body["before"]["volatility"]) == 0 < float(body["after"]["volatility"])
    assert db_session.scalar(select(func.count()).select_from(Transaction)) == before_rows


def test_buy_more_than_cash_is_409(owner, msa):
    response = preview(*owner, asset_id=msa, side="buy", quantity="1000000")
    assert response.status_code == 409 and response.json()["error"]["code"] == "insufficient_cash"


def test_sell_more_than_held_is_409(owner, msa):
    response = preview(*owner, asset_id=msa, side="sell", quantity="100")
    assert response.status_code == 409 and response.json()["error"]["code"] == "insufficient_quantity"


def test_zero_quantity_is_422(owner, msa):
    assert preview(*owner, asset_id=msa, side="buy", quantity="0").status_code == 422


def test_other_user_gets_404(owner, msa, new_client):
    other = new_client()
    token = register_and_login(other, "v3.other@example.com", PASSWORD_A)
    assert preview(other, token, owner[2], asset_id=msa, side="buy", quantity="100").status_code == 404


def test_missing_csrf_is_403(owner, msa):
    client, _, pid = owner
    body = {"asset_id": msa, "side": "buy", "quantity": "100"}
    assert client.post(f"/api/v1/portfolios/{pid}/what-if", json=body).status_code == 403
```

- [ ] **Step 3:** Chạy hai tệp → FAIL.
- [ ] **Step 4: `analytics/what_if.py`**

```python
"""Độ biến động của tổ hợp cho "Thử trước khi mua" (v3). Thuần tính toán, không đụng database."""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from datetime import date
from decimal import ROUND_HALF_UP, Decimal

MIN_RETURNS = 20
WINDOW = 60
ZERO = Decimal(0)


def aligned_returns(closes: Mapping[str, Mapping[date, Decimal]], window: int = WINDOW) -> dict[str, list[Decimal]]:
    """Lợi suất ngày trên các ngày mà mọi mã cùng có giá, lấy `window` lợi suất cuối."""
    if not closes:
        return {}
    common = sorted(set.intersection(*(set(series) for series in closes.values())))[-(window + 1):]
    return {
        key: [series[after] / series[before] - 1 for before, after in zip(common, common[1:])]
        for key, series in closes.items()
    }


def weighted_volatility(
    returns: Mapping[str, Sequence[Decimal]], weights: Mapping[str, Decimal]
) -> Decimal | None:
    """Độ lệch chuẩn mẫu của Σ tỷ trọng × lợi suất, quy ra năm (%). Tiền mặt có lợi suất 0.

    Không giữ mã nào thì 0. Dưới 20 lợi suất chung thì None.
    """
    if not weights:
        return Decimal("0.00")
    count = min(len(returns.get(key, ())) for key in weights)
    if count < MIN_RETURNS:
        return None
    series = [sum((weights[key] * returns[key][-count + i] for key in weights), ZERO) for i in range(count)]
    mean = sum(series, ZERO) / count
    variance = sum(((value - mean) ** 2 for value in series), ZERO) / (count - 1)
    return (variance.sqrt() * Decimal(252).sqrt() * 100).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
```

- [ ] **Step 5: `schemas/what_if.py`**

```python
from __future__ import annotations

import datetime as dt
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

_DECIMAL = r"^[0-9]{1,12}(\.[0-9]{1,8})?$"


class WhatIfIn(BaseModel):
    model_config = ConfigDict(extra="forbid")

    asset_id: str = Field(pattern=r"^[1-9][0-9]{0,17}$")
    side: Literal["buy", "sell"]
    quantity: str = Field(pattern=_DECIMAL)
    price: str | None = Field(default=None, pattern=_DECIMAL)


class WhatIfSnapshotOut(BaseModel):
    nav: str | None
    cash: str | None
    asset_weight: str | None
    sector_weight: str | None
    volatility: str | None


class WhatIfOut(BaseModel):
    as_of: dt.date
    trade_date: dt.date
    currency: Literal["USD", "VND"]
    symbol: str
    price_currency: Literal["USD", "VND"]
    price_used: str
    estimated_fee: str
    estimated_tax: str
    before: WhatIfSnapshotOut
    after: WhatIfSnapshotOut
```

- [ ] **Step 6: `services/what_if.py`**

```python
"""Thử trước khi mua (v3): tính danh mục sau một lệnh giả định, hoàn toàn trong bộ nhớ. Không ghi gì."""

from __future__ import annotations

from dataclasses import replace
from datetime import date, datetime
from decimal import ROUND_HALF_UP, Decimal

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.analytics.multicurrency import Event, MissingFxError, MultiCcyInputError, Violation
from app.analytics.what_if import aligned_returns, weighted_volatility
from app.db.models import Asset, Portfolio, Transaction
from app.schemas.what_if import WhatIfIn, WhatIfOut, WhatIfSnapshotOut
from app.services import analytics as analytics_service
from app.services import analytics_v2, portfolio_v2
from app.services.assets import is_tradable
from app.services.market import load_bars

ZERO = Decimal(0)


def _percent(amount: Decimal | None, nav: Decimal | None) -> str | None:
    if amount is None or nav is None or nav <= ZERO:
        return None
    return str((amount / nav * 100).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP))


def _volatility(db: Session, value, day: date) -> str | None:
    """Biến động theo tỷ trọng hiện có. Giá theo đồng tiền niêm yết, chưa tính biến động tỷ giá."""
    if value.nav is None or value.nav <= ZERO:
        return None
    weights: dict[str, Decimal] = {}
    closes: dict[str, dict[date, Decimal]] = {}
    for key, position in value.positions.items():
        market = position["market_value_base"]
        if market is None:
            return None
        weights[key] = market / value.nav
        bars = load_bars(db, portfolio_v2.asset_id_of(key))
        closes[key] = {bar.day: bar.close for bar in bars if bar.day <= day}
    result = weighted_volatility(aligned_returns(closes), weights)
    return None if result is None else str(result)


def _snapshot(db: Session, ledger, prices, day: date, asset: Asset, key: str) -> WhatIfSnapshotOut:
    value = ledger.book_on(day).valuate(day, prices)
    held = value.positions[key]["market_value_base"] if key in value.positions else ZERO
    sector = asset.sector or analytics_service.UNCLASSIFIED_KEY
    groups = analytics_v2._group_values(ledger, value, "sector")
    return WhatIfSnapshotOut(
        nav=analytics_v2.amount_or_none(value.nav, ledger.base),
        cash=analytics_v2.amount_or_none(analytics_v2._cash_base_total(ledger, value, day), ledger.base),
        asset_weight=_percent(held, value.nav),
        sector_weight=_percent(groups[sector][1] if sector in groups else ZERO, value.nav),
        volatility=_volatility(db, value, day),
    )


def preview(db: Session, *, portfolio: Portfolio, body: WhatIfIn, now: datetime) -> WhatIfOut:
    asset = db.get(Asset, int(body.asset_id))
    if not is_tradable(asset):
        raise portfolio_v2._invalid("asset_id", "unknown_asset", "Tài sản không có trong danh mục.")
    quantity = Decimal(body.quantity)
    if quantity <= ZERO:
        raise portfolio_v2._invalid("quantity", "out_of_range", "Số lượng phải lớn hơn 0.")

    rows = db.scalars(
        select(Transaction)
        .where(Transaction.portfolio_id == portfolio.id)
        .order_by(Transaction.trade_date, Transaction.sequence)
    )
    existing = [portfolio_v2._event_of(row) for row in rows]
    as_of = analytics_service.resolve_as_of(db, None, now=now)
    day = max([as_of, *(event.trade_date for event in existing)])

    bars = [bar for bar in load_bars(db, asset.id) if bar.day <= day]
    if body.price is not None:
        price = Decimal(body.price)
    elif bars:
        price = bars[-1].close
    else:
        raise portfolio_v2._invalid("price", "price_unavailable", "Mã chưa có giá, hãy nhập giá.")
    if price <= ZERO:
        raise portfolio_v2._invalid("price", "out_of_range", "Giá phải lớn hơn 0.")

    key = portfolio_v2.engine_key(asset.id)
    sequence = max((event.sequence for event in existing), default=0) + 1
    candidate = Event(
        sequence=sequence, trade_date=day, type=body.side, symbol=key, quantity=quantity, price=price, candidate=True
    )
    book, assets = portfolio_v2._build_book(
        db, base_currency=portfolio.base_currency, events=[*existing, candidate], through=day, now=now
    )
    # Lệnh giả định đặt vào phiên gần nhất của sàn, không sau ngày đang xem.
    sessions = [session for session in book.sessions[asset.exchange] if session <= day]
    if not sessions:
        raise portfolio_v2._invalid("asset_id", "price_unavailable", "Sàn của mã chưa có phiên nào.")
    candidate = replace(candidate, trade_date=max(sessions))

    ledger = analytics_v2._Ledger(
        base=portfolio.base_currency,
        events=(*existing, candidate),
        assets=assets,
        listings=dict(book.listings),
        fee_schedules=tuple(book.fee_schedules),
        rates=tuple(book.rates),
        sessions=dict(book.sessions),
    )
    try:
        after_book = ledger.book_on(day)
        prices, index = analytics_v2._prices(db, ledger, analytics_v2.CARRY_FLOOR, day)
        analytics_v2._fill_carry(ledger, analytics_v2.UNION_CALENDAR, [day], prices, index)
        before = _snapshot(db, replace(ledger, events=tuple(existing)), prices, day, asset, key)
        after = _snapshot(db, ledger, prices, day, asset, key)
    except Violation as exc:
        raise portfolio_v2._violation_error(exc, assets) from None
    except MultiCcyInputError as exc:
        raise portfolio_v2._engine_input_error(exc) from None
    except MissingFxError as exc:
        raise portfolio_v2._missing_fx_error(exc) from None

    applied = next(
        row for row in after_book.applied if row.sequence == sequence and row.trade_date == candidate.trade_date
    )
    return WhatIfOut(
        as_of=day,
        trade_date=candidate.trade_date,
        currency=portfolio.base_currency,
        symbol=asset.symbol,
        price_currency=asset.currency,
        price_used=analytics_service.price_text(price),
        estimated_fee=analytics_v2.amount_text(applied.fee, asset.currency),
        estimated_tax=analytics_v2.amount_text(applied.tax, asset.currency),
        before=before,
        after=after,
    )
```

- [ ] **Step 7: `api/v1/what_if.py`**, và trong `router.py` thêm `what_if` vào khối import rồi `api_router.include_router(what_if.router)` ở cuối.

```python
"""Thử trước khi mua (v3). Chủ danh mục gọi, kèm CSRF. Không ghi dữ liệu."""

from __future__ import annotations

from datetime import datetime
from typing import Annotated

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.api.deps import CsrfAuth
from app.api.v1.transactions import OwnedPortfolio
from app.core.clock import get_now
from app.db.session import get_db
from app.schemas.errors import error_response
from app.schemas.what_if import WhatIfIn, WhatIfOut
from app.services import what_if as what_if_service

router = APIRouter(prefix="/portfolios/{portfolio_id}", tags=["analytics"])


@router.post(
    "/what-if",
    response_model=WhatIfOut,
    operation_id="previewWhatIf",
    responses={
        401: error_response("Chưa đăng nhập hoặc phiên hết hạn."),
        403: error_response("Thiếu hoặc sai `X-CSRF-Token`."),
        404: error_response("Không có danh mục này."),
        409: error_response("Không đủ tiền (`insufficient_cash`) hoặc không đủ số lượng (`insufficient_quantity`)."),
        422: error_response("Dữ liệu không hợp lệ, thiếu tỷ giá hoặc mã chưa có giá."),
    },
)
def preview_what_if(
    body: WhatIfIn,
    auth: CsrfAuth,
    portfolio: OwnedPortfolio,
    db: Annotated[Session, Depends(get_db)],
    now: Annotated[datetime, Depends(get_now)],
) -> WhatIfOut:
    return what_if_service.preview(db, portfolio=portfolio, body=body, now=now)
```

- [ ] **Step 8: Hợp đồng.** Thêm `/api/v1/portfolios/{portfolio_id}/what-if` (post) theo khuôn của `POST /api/v1/alert-rules` (cách khai cookie, CSRF, mã lỗi); thêm schema `WhatIfRequest`, `WhatIfResult`, `WhatIfSnapshot`; một ví dụ trong `mau/v3.json` lấy từ phản hồi thật.
- [ ] **Step 9:** Chạy hai tệp test và lệnh hợp đồng → PASS, thoát 0.
- [ ] **Step 10:** Commit `feat(v3): API thử trước khi mua`.

---

### Task 12: Thẻ "Thử trước khi mua"

**Diễn giải.** Một thẻ ở cột phải của trang Thị trường: chọn mua hay bán, nhập số lượng, bấm "Xem thử", thấy bốn con số trước và sau.

**Files:**
- Create: `frontend/src/v2/market/what-if-model.ts`, `WhatIfCard.tsx`, `portfolio-link.test.ts`
- Modify: `src/api/market.ts`, `SymbolPanel.tsx`, `MarketPage.tsx`, `src/v2/App.tsx`, `market.css`

**Interfaces:**
- Consumes: `previewWhatIf` (API của Task 11).
- Produces: `whatIfRows(result)`; `SymbolPanel` nhận thêm `children`; `MarketPage` nhận thêm `csrfToken?: string | null`.

- [ ] **Step 1: Test** (`portfolio-link.test.ts`; phần cảnh báo thêm ở Task 13)

```ts
import { describe, expect, it } from "vitest";
import { whatIfRows } from "./what-if-model";

const snap = { nav: "1000", cash: "500", asset_weight: "12.00", sector_weight: "35.00", volatility: "18.40" };

describe("thử trước khi mua", () => {
  it("bốn dòng đúng thứ tự, thiếu số thì ghi rõ", () => {
    const rows = whatIfRows({ currency: "VND", before: snap, after: { ...snap, volatility: null } });
    expect(rows.map((r) => r.label)).toEqual(["Tỷ trọng mã", "Tỷ trọng ngành", "Tiền mặt", "Độ biến động (năm)"]);
    expect(rows[0].before).toBe("12%");
    expect(rows[2].before).toBe("500 VND");
    expect(rows[3].after).toBe("Chưa đủ dữ liệu");
  });
});
```

- [ ] **Step 2:** `npm test -- portfolio-link` → FAIL.
- [ ] **Step 3: `what-if-model.ts`**

```ts
export interface WhatIfSnapshot {
  nav: string | null;
  cash: string | null;
  asset_weight: string | null;
  sector_weight: string | null;
  volatility: string | null;
}

const NUMBER = new Intl.NumberFormat("vi-VN", { maximumFractionDigits: 2 });
const MISSING = "Chưa đủ dữ liệu";

const percent = (text: string | null) => (text === null ? MISSING : `${NUMBER.format(Number(text))}%`);
const money = (text: string | null, currency: string) => (text === null ? MISSING : `${NUMBER.format(Number(text))} ${currency}`);

export function whatIfRows(result: { currency: string; before: WhatIfSnapshot; after: WhatIfSnapshot }) {
  const { before, after, currency } = result;
  return [
    { label: "Tỷ trọng mã", before: percent(before.asset_weight), after: percent(after.asset_weight) },
    { label: "Tỷ trọng ngành", before: percent(before.sector_weight), after: percent(after.sector_weight) },
    { label: "Tiền mặt", before: money(before.cash, currency), after: money(after.cash, currency) },
    { label: "Độ biến động (năm)", before: percent(before.volatility), after: percent(after.volatility) },
  ];
}
```

- [ ] **Step 4: Sửa `api/market.ts`**

```diff
--- a/frontend/src/api/market.ts
+++ b/frontend/src/api/market.ts
@@ -1,2 +1,3 @@
+import type { WhatIfSnapshot } from "../v2/market/what-if-model";
 import type { Gauge, SeasonPoint, Surprise, Vote } from "../v2/market/analysis-model";
 import type { CandleBar } from "../v2/market/market-model";
@@ -105,2 +106,27 @@
   return apiRequest<{ items: EconomicEvent[] }>(`/economic-events?${query}`, { signal });
 }
+
+export interface WhatIfResult {
+  as_of: string;
+  trade_date: string;
+  currency: "USD" | "VND";
+  symbol: string;
+  price_currency: "USD" | "VND";
+  price_used: string;
+  estimated_fee: string;
+  estimated_tax: string;
+  before: WhatIfSnapshot;
+  after: WhatIfSnapshot;
+}
+
+export function previewWhatIf(
+  portfolioId: string,
+  body: { asset_id: string; side: "buy" | "sell"; quantity: string; price: string | null },
+  csrfToken: string,
+) {
+  return apiRequest<WhatIfResult>(`/portfolios/${encodeURIComponent(portfolioId)}/what-if`, {
+    method: "POST",
+    body,
+    csrfToken,
+  });
+}
```

- [ ] **Step 5: `WhatIfCard.tsx`**

```tsx
import { useState, type FormEvent } from "react";
import { ApiError, fieldErrorsFrom, messageWithRequestId } from "../../api/client";
import { previewWhatIf, type WhatIfResult } from "../../api/market";
import { whatIfRows } from "./what-if-model";

function errorText(reason: unknown): string {
  if (reason instanceof ApiError) {
    if (reason.code === "insufficient_cash") return "Không đủ tiền mặt cho lệnh này.";
    if (reason.code === "insufficient_quantity") return "Danh mục không nắm đủ số lượng để bán.";
    return Object.values(fieldErrorsFrom(reason))[0] ?? reason.message;
  }
  return messageWithRequestId(reason, "Không tính được. Thử lại.");
}

/**
 * "Thử trước khi mua": gửi một lệnh giả định và hiện danh mục trước, sau. Không ghi gì vào sổ.
 * Trang gắn `key` theo mã và danh mục, nên đổi một trong hai là thẻ làm lại từ đầu.
 */
export function WhatIfCard({
  assetId,
  portfolioId,
  csrfToken,
}: {
  assetId: string;
  portfolioId: string | null;
  csrfToken: string | null;
}) {
  const [side, setSide] = useState<"buy" | "sell">("buy");
  const [quantity, setQuantity] = useState("100");
  const [busy, setBusy] = useState(false);
  const [result, setResult] = useState<WhatIfResult | null>(null);
  const [error, setError] = useState<string | null>(null);

  const clear = () => {
    setResult(null);
    setError(null);
  };

  async function submit(event: FormEvent) {
    event.preventDefault();
    if (portfolioId === null || csrfToken === null || busy) return;
    setBusy(true);
    clear();
    try {
      const body = { asset_id: assetId, side, quantity: quantity.trim(), price: null };
      setResult(await previewWhatIf(portfolioId, body, csrfToken));
    } catch (reason) {
      setError(errorText(reason));
    } finally {
      setBusy(false);
    }
  }

  return (
    <section className="mk-card mk-whatif" aria-labelledby="mk-whatif-title">
      <h2 id="mk-whatif-title" className="mk-card-title">Thử trước khi mua</h2>
      {portfolioId === null ? (
        <p className="v2-muted">Chọn một danh mục để thử.</p>
      ) : (
        <form className="mk-whatif-form" onSubmit={(event) => { void submit(event); }}>
          <label className="v2-field">
            <span className="v2-label">Lệnh</span>
            <select
              className="v2-select"
              value={side}
              disabled={busy}
              onChange={(event) => { setSide(event.currentTarget.value as "buy" | "sell"); clear(); }}
            >
              <option value="buy">Mua</option>
              <option value="sell">Bán</option>
            </select>
          </label>
          <label className="v2-field">
            <span className="v2-label">Số lượng</span>
            <input
              className="v2-input"
              inputMode="decimal"
              required
              value={quantity}
              disabled={busy}
              aria-invalid={error !== null}
              onChange={(event) => { setQuantity(event.currentTarget.value); clear(); }}
            />
          </label>
          <button type="submit" className="v2-button" disabled={busy || csrfToken === null}>Xem thử</button>
        </form>
      )}
      {error !== null ? <p className="v2-notice v2-notice-err" role="alert">{error}</p> : null}
      {result !== null ? (
        <>
          <table className="mk-whatif-table">
            <thead>
              <tr>
                <th scope="col">Chỉ số</th>
                <th scope="col">Hiện tại</th>
                <th scope="col">Sau lệnh</th>
              </tr>
            </thead>
            <tbody>
              {whatIfRows(result).map((row) => (
                <tr key={row.label}>
                  <th scope="row">{row.label}</th>
                  <td>{row.before}</td>
                  <td>{row.after}</td>
                </tr>
              ))}
            </tbody>
          </table>
          <p className="v2-muted mk-legend">
            Giá {result.price_used} {result.price_currency} · phí ước tính {result.estimated_fee}. Không ghi vào sổ.
          </p>
        </>
      ) : null}
    </section>
  );
}
```

- [ ] **Step 6: Gắn thẻ vào trang**

```diff
--- a/frontend/src/v2/market/SymbolPanel.tsx
+++ b/frontend/src/v2/market/SymbolPanel.tsx
@@ -1,2 +1,3 @@
+import type { ReactNode } from "react";
 import type { AssetSummary } from "../../api/market";
 
@@ -45,4 +46,5 @@
   currentId,
   onPick,
+  children,
 }: {
   summary: AssetSummary | null;
@@ -52,4 +54,6 @@
   currentId: string;
   onPick: (assetId: string) => void;
+  /** Thẻ thêm ở cuối cột phải. */
+  children?: ReactNode;
 }) {
   return (
@@ -103,4 +107,5 @@
         </section>
       ) : null}
+      {children}
     </aside>
   );
```

```diff
--- a/frontend/src/v2/market/MarketPage.tsx
+++ b/frontend/src/v2/market/MarketPage.tsx
@@ -30,4 +30,5 @@
 import { SeasonalsTab } from "./SeasonalsTab";
 import { TechnicalsTab } from "./TechnicalsTab";
+import { WhatIfCard } from "./WhatIfCard";
 import { SymbolPanel, formatCount, formatPercent, formatPrice, percentTone } from "./SymbolPanel";
 import "./market.css";
@@ -130,5 +131,13 @@
  * Thiếu mã thì chọn mã đầu của danh sách theo dõi đầu tiên, rồi mới đến mã đầu của danh sách mã.
  */
-export function MarketPage({ hash, portfolioId }: { hash: string; portfolioId: string | null }) {
+export function MarketPage({
+  hash,
+  portfolioId,
+  csrfToken = null,
+}: {
+  hash: string;
+  portfolioId: string | null;
+  csrfToken?: string | null;
+}) {
   const { assetId, tab } = parseMarketHash(hash);
   const [range, setRange] = useState<CandleRange>("3M");
@@ -423,5 +432,7 @@
           currentId={assetId}
           onPick={selectAsset}
-        />
+        >
+          <WhatIfCard key={`${assetId}:${portfolioId}`} assetId={assetId} portfolioId={portfolioId} csrfToken={csrfToken} />
+        </SymbolPanel>
       </div>
     </div>
```

```diff
--- a/frontend/src/v2/App.tsx
+++ b/frontend/src/v2/App.tsx
@@ -452,5 +452,5 @@
             />
           ) : null}
-          {!adminRoute && current?.id === "ma" ? <MarketPage key={userId} hash={hash} portfolioId={selectedId} /> : null}
+          {!adminRoute && current?.id === "ma" ? <MarketPage key={userId} hash={hash} portfolioId={selectedId} csrfToken={csrfToken} /> : null}
           {!adminRoute && current?.id === "theo-doi" ? <WatchlistPage csrfToken={csrfToken} /> : null}
           {!adminRoute && current?.id === "bo-loc" ? <ScreenerPage /> : null}
```

- [ ] **Step 7:** Thêm vào `market.css`:

```css
.mk-whatif-form { display: grid; gap: 8px; }
.mk-whatif-table { width: 100%; border-collapse: collapse; margin-top: 8px; font-size: 12px; }
.mk-whatif-table th, .mk-whatif-table td { padding: 4px 2px; text-align: right; }
.mk-whatif-table th:first-child { text-align: left; }
```

- [ ] **Step 8:** Năm lệnh frontend → PASS. Dựng lại v3, thử mua 100 MSA ở "Danh mục VN mẫu 2026": thấy bảng; vào trang Giao dịch không có dòng mới.
- [ ] **Step 9:** Commit `feat(v3): thẻ thử trước khi mua`.

---

### Task 13: Cảnh báo theo chỉ báo

**Diễn giải.** Thêm bốn loại vào trang Cảnh báo đã có: giá đóng **trên** hoặc **dưới** đường trung bình 20, 50, 200 phiên; RSI **vượt** hoặc **xuống dưới** một mức. Chuông và email dùng nguyên, câu thông báo viết tiếng Việt.

**Files:**
- Create: `backend/migrations/versions/0013_alert_indicator_kinds.py`, `backend/tests/test_v3_alerts_pg.py`, `frontend/src/v2/market/alert-form.ts`
- Modify: `app/db/models.py`, `app/analytics/alert_eval.py`, `app/services/alerts.py`, `app/services/alert_evaluation.py`, `docs/hop-dong/openapi.yaml`, ba tệp test ghim head, `frontend/src/v2/pages/AlertsPage.tsx`, `portfolio-link.test.ts`

**Interfaces:**
- Loại mới: `price_above_sma`, `price_below_sma` (`window_days` là 20, 50 hoặc 200; `threshold` gửi `"0"`), `rsi_above`, `rsi_below` (`threshold` 0–100). Cả bốn cần `asset_id`.
- Giá trị quan sát: loại SMA là `(close / SMA − 1) × 100`; loại RSI là RSI 14. Không có giá đúng phiên hoặc thiếu dữ liệu thì bỏ qua quy tắc.

- [ ] **Step 1: Test** (`test_v3_alerts_pg.py`)

```python
from datetime import date
from decimal import Decimal as D

import pytest
from sqlalchemy import func, select

from app.analytics.alert_eval import is_active
from app.db.models import Asset, Notification, PriceHistory
from app.market_data.synthetic import seed_market_history
from app.services.alert_evaluation import evaluate_alerts
from app.services.markets import seed_market_demo
from tests.conftest import PASSWORD_A, START
from tests.helpers import csrf_headers, register_and_login

pytestmark = pytest.mark.postgres


def test_indicator_conditions():
    assert is_active("price_below_sma", D("0"), "-0.50") is True
    assert is_active("price_above_sma", D("0"), "-0.50") is False
    assert is_active("rsi_above", D("70"), "70") is False
    assert is_active("rsi_above", D("70"), "70.01") is True
    assert is_active("rsi_below", D("30"), "29.99") is True


@pytest.fixture
def msa(db_session) -> str:
    seed_market_demo(db_session, now=START)
    seed_market_history(db_session, start=date(2025, 1, 6))
    db_session.commit()
    return str(db_session.scalar(select(Asset.id).where(Asset.symbol == "MSA")))


@pytest.fixture
def user(new_client):
    client = new_client()
    return client, register_and_login(client, "v3.alerts@example.com", PASSWORD_A)


def create(client, token, **body):
    payload = {"channels": ["in_app"], "enabled": True, "cooldown_hours": 24, **body}
    return client.post("/api/v1/alert-rules", json=payload, headers=csrf_headers(token))


def test_sma_rule_needs_asset_and_supported_window(user, msa):
    assert create(*user, kind="price_below_sma", threshold="0", window_days=200).status_code == 422
    assert create(*user, kind="price_below_sma", threshold="0", window_days=33, asset_id=msa).status_code == 422
    assert create(*user, kind="price_below_sma", threshold="0", asset_id=msa).status_code == 422
    created = create(*user, kind="price_below_sma", threshold="0", window_days=200, asset_id=msa)
    assert created.status_code == 201, created.text
    assert created.json()["window_days"] == 200


def test_rsi_threshold_range(user, msa):
    assert create(*user, kind="rsi_above", threshold="101", asset_id=msa).status_code == 422
    assert create(*user, kind="rsi_above", threshold="70", asset_id=msa).status_code == 201


def test_fires_once_per_session_with_vietnamese_message(user, msa, db_session):
    assert create(*user, kind="rsi_above", threshold="0", asset_id=msa).status_code == 201
    latest = db_session.scalar(select(func.max(PriceHistory.session_date)).where(PriceHistory.asset_id == int(msa)))
    for _ in range(2):
        evaluate_alerts(db_session, as_of=latest, now=START, feed=None, smtp_url="", smtp_from="qa@example.com")
        db_session.commit()
    notes = list(db_session.scalars(select(Notification)))
    assert len(notes) == 1
    assert notes[0].body.startswith("RSI 14 của MSA là ") and "rsi_above" not in notes[0].body
```

- [ ] **Step 2:** Chạy → FAIL.
- [ ] **Step 3: Migration**

```python
"""Thêm bốn loại cảnh báo theo chỉ báo (v3)."""

from alembic import op

revision: str = "0013_alert_indicator_kinds"
down_revision: str | None = "0012_economic_events"
branch_labels = None
depends_on = None

OLD = "'weight_above', 'drawdown_below', 'price_change', 'missing_price', 'sync_failed'"
NEW = "'price_above_sma', 'price_below_sma', 'rsi_above', 'rsi_below'"


def upgrade() -> None:
    op.drop_constraint("ck_alert_rules_kind", "alert_rules", type_="check")
    op.create_check_constraint("ck_alert_rules_kind", "alert_rules", f"kind IN ({OLD}, {NEW})")


def downgrade() -> None:
    # Quy tắc loại mới không tồn tại ở phiên bản cũ: xóa trước, lịch sử của chúng xóa theo (ON DELETE CASCADE).
    op.execute(f"DELETE FROM alert_rules WHERE kind IN ({NEW})")
    op.drop_constraint("ck_alert_rules_kind", "alert_rules", type_="check")
    op.create_check_constraint("ck_alert_rules_kind", "alert_rules", f"kind IN ({OLD})")
```

- [ ] **Step 4: Model và engine**

```diff
--- a/backend/app/db/models.py
+++ b/backend/app/db/models.py
@@ -623,5 +623,6 @@
     __table_args__ = (
         CheckConstraint(
-            "kind IN ('weight_above', 'drawdown_below', 'price_change', 'missing_price', 'sync_failed')",
+            "kind IN ('weight_above', 'drawdown_below', 'price_change', 'missing_price', 'sync_failed', "
+            "'price_above_sma', 'price_below_sma', 'rsi_above', 'rsi_below')",
             name="ck_alert_rules_kind",
         ),
```

```diff
--- a/backend/app/analytics/alert_eval.py
+++ b/backend/app/analytics/alert_eval.py
@@ -25,5 +25,7 @@
 from decimal import Decimal, InvalidOperation
 
-KINDS = ("weight_above", "drawdown_below", "price_change", "missing_price", "sync_failed")
+SMA_KINDS = ("price_above_sma", "price_below_sma")
+RSI_KINDS = ("rsi_above", "rsi_below")
+KINDS = ("weight_above", "drawdown_below", "price_change", "missing_price", "sync_failed", *SMA_KINDS, *RSI_KINDS)
 ACTIVE_SYNC_STATUSES = frozenset({"failed", "partial"})
 
@@ -82,4 +84,12 @@
         return value in ACTIVE_SYNC_STATUSES
     number = _decimal(value)
+    if kind == "price_above_sma":
+        return number > 0
+    if kind == "price_below_sma":
+        return number < 0
+    if kind == "rsi_above":
+        return number > threshold
+    if kind == "rsi_below":
+        return number < threshold
     if kind == "weight_above":
         return number > threshold
```

- [ ] **Step 5: Kiểm dữ liệu vào** (`services/alerts.py`)

```diff
--- a/backend/app/services/alerts.py
+++ b/backend/app/services/alerts.py
@@ -23,9 +23,10 @@
 from sqlalchemy.orm import Session
 
+from app.analytics.alert_eval import KINDS, RSI_KINDS, SMA_KINDS
 from app.core.errors import ApiError, field_detail
 from app.db.models import Asset, AlertEvent, AlertRule, Notification, Portfolio
 from app.services import audit
 
-KINDS = ("weight_above", "drawdown_below", "price_change", "missing_price", "sync_failed")
+SMA_WINDOWS = (20, 50, 200)
 CHANNELS = ("in_app", "email")
 MAX_ALERT_RULES = 20
@@ -124,7 +125,7 @@
         if portfolio_id is None or asset_id is not None:
             raise _invalid("portfolio_id", "scope_required", "Loại quy tắc này cần portfolio_id và không nhận asset_id.")
-    elif kind == "price_change":
+    elif kind == "price_change" or kind in SMA_KINDS or kind in RSI_KINDS:
         if asset_id is None or portfolio_id is not None:
-            raise _invalid("asset_id", "scope_required", "Loại price_change cần asset_id và không nhận portfolio_id.")
+            raise _invalid("asset_id", "scope_required", f"Loại {kind} cần asset_id và không nhận portfolio_id.")
     elif portfolio_id is not None or asset_id is not None:
         raise _invalid("kind", "scope_not_allowed", "sync_failed không có phạm vi danh mục hay mã.")
@@ -188,4 +189,9 @@
     if kind == "weight_above" and threshold > 100:
         raise _invalid("threshold", "out_of_range", "Ngưỡng tỷ trọng từ 0 đến 100.")
+    if kind in RSI_KINDS and threshold > 100:
+        raise _invalid("threshold", "out_of_range", "Mức RSI từ 0 đến 100.")
+    window_days = _clean_window(body.get("window_days"))
+    if kind in SMA_KINDS and window_days not in SMA_WINDOWS:
+        raise _invalid("window_days", "out_of_range", "Đường trung bình nhận 20, 50 hoặc 200 phiên.")
     portfolio_id, asset_id = _scope(db, user_id, kind, body.get("portfolio_id"), body.get("asset_id"))
     row = AlertRule(
@@ -195,5 +201,5 @@
         kind=kind,
         threshold=threshold,
-        window_days=_clean_window(body.get("window_days")),
+        window_days=window_days,
         channels=_clean_channels(body.get("channels")),
         is_active=bool(body.get("enabled", True)),
@@ -236,4 +242,6 @@
         if row.kind == "weight_above" and threshold > 100:
             raise _invalid("threshold", "out_of_range", "Ngưỡng tỷ trọng từ 0 đến 100.")
+        if row.kind in RSI_KINDS and threshold > 100:
+            raise _invalid("threshold", "out_of_range", "Mức RSI từ 0 đến 100.")
         row.threshold = threshold
     if "channels" in body:
```

- [ ] **Step 6: Quan sát và câu thông báo** (`services/alert_evaluation.py`)

```diff
--- a/backend/app/services/alert_evaluation.py
+++ b/backend/app/services/alert_evaluation.py
@@ -27,5 +27,6 @@
 
 from app.analytics import alert_eval
-from app.analytics.alert_eval import AlertInputError, Observation, Rule, RuleState
+from app.analytics.alert_eval import RSI_KINDS, SMA_KINDS, AlertInputError, Observation, Rule, RuleState
+from app.analytics.indicators import rsi, sma
 from app.analytics.paper_matching import Fill, nav_series, performance
 from app.core.config import ConfigurationError
@@ -34,4 +35,5 @@
     AlertEvent,
     AlertRule,
+    Asset,
     JobRun,
     Notification,
@@ -45,4 +47,5 @@
 from app.services import analytics_v2, paper_trading
 from app.services.mailer import MailError, send_mail
+from app.services.market import load_bars
 from app.services.markets import list_sessions
 
@@ -103,4 +106,31 @@
         select(PriceHistory.close).where(PriceHistory.asset_id == asset_id, PriceHistory.session_date == session)
     )
+
+
+def _indicator_value(db: Session, rule: AlertRule, as_of: date) -> str | None:
+    """Loại SMA: % giá đóng cách đường trung bình. Loại RSI: RSI 14. Không có giá đúng phiên hoặc thiếu dữ liệu: None."""
+    bars = [bar for bar in load_bars(db, rule.asset_id) if bar.day <= as_of]
+    if not bars or bars[-1].day != as_of:
+        return None
+    closes = [bar.close for bar in bars]
+    if rule.kind in SMA_KINDS:
+        average = sma(closes, rule.window_days) if rule.window_days else None
+        number = None if average is None else (closes[-1] / average - 1) * 100
+    else:
+        number = rsi(closes)
+    return None if number is None else format(number.quantize(Decimal("0.01")), "f")
+
+
+def _alert_message(db: Session, rule: AlertRule, session: date, value: str) -> str:
+    """Câu thông báo. Loại chỉ báo viết bằng tiếng Việt; các loại cũ giữ nguyên câu cũ."""
+    if rule.kind not in (*SMA_KINDS, *RSI_KINDS):
+        return f"Quy tắc {rule.kind} kích hoạt ngày {session.isoformat()} (giá trị {value})."
+    symbol = db.scalar(select(Asset.symbol).where(Asset.id == rule.asset_id))
+    day = session.strftime("%d/%m/%Y")
+    if rule.kind in SMA_KINDS:
+        side = "trên" if rule.kind == "price_above_sma" else "dưới"
+        return f"{symbol} đóng cửa {side} đường trung bình {rule.window_days} phiên ngày {day} (cách đường {value}%)."
+    side = "vượt" if rule.kind == "rsi_above" else "xuống dưới"
+    return f"RSI 14 của {symbol} là {value}, {side} mức {format(rule.threshold.normalize(), 'f')} ngày {day}."
 
 
@@ -135,4 +165,10 @@
             change = (now_close / prev_close - Decimal("1")) * Decimal("100")
             observations.append(Observation(rid, as_of, format(change.quantize(Decimal("0.01")), "f")))
+        elif rule.kind in (*SMA_KINDS, *RSI_KINDS) and rule.asset_id is not None:
+            value = _indicator_value(db, rule, as_of)
+            if value is None:
+                skipped.append(rule.id)
+            else:
+                observations.append(Observation(rid, as_of, value))
         elif rule.kind in ("weight_above", "drawdown_below") and rule.portfolio_id is not None:
             value = _risk_value(db, rule, as_of, now)
@@ -247,5 +283,5 @@
     """Tạo thông báo trong ứng dụng và gửi email nếu quy tắc có kênh email. Trả về trường delivery."""
     title = "Cảnh báo danh mục"
-    body = f"Quy tắc {rule.kind} kích hoạt ngày {event_session.isoformat()} (giá trị {value})."
+    body = _alert_message(db, rule, event_session, value)
     delivery = "in_app"
     if "in_app" in rule.channels:
```

- [ ] **Step 7: Ba test ghim head:** đổi `0012_economic_events` thành `0013_alert_indicator_kinds` trong `tests/test_migrations_cli_pg.py`, `tests/test_migration_0006_1_pg.py`, `tests/test_migration_0008_pg.py`.
- [ ] **Step 8: Hợp đồng.** Trong `openapi.yaml`, mọi `enum` của `kind` đang liệt kê `weight_above … sync_failed` (tìm `- weight_above`) thêm bốn giá trị mới.
- [ ] **Step 9:** Chạy

```powershell
uv run --locked pytest -q tests/test_v3_alerts_pg.py tests/test_alert_fx7_pg.py tests/test_v2_engine_fx.py tests/test_migrations_cli_pg.py tests/test_migration_0006_1_pg.py tests/test_migration_0008_pg.py
```

và lệnh hợp đồng → PASS.

- [ ] **Step 10: Test frontend**, thêm vào `portfolio-link.test.ts` (import `newRuleBody`, `ruleDetail`, `ruleScope` từ `./alert-form`):

```ts
describe("cảnh báo theo chỉ báo", () => {
  it("phạm vi theo loại", () => {
    expect(ruleScope("rsi_above", "9", "p")).toEqual({ asset_id: "9", portfolio_id: null });
    expect(ruleScope("weight_above", "9", "p")).toEqual({ asset_id: null, portfolio_id: "p" });
  });
  it("loại đường trung bình gửi ngưỡng 0 và số phiên", () => {
    const body = newRuleBody({ kind: "price_below_sma", threshold: "", windowDays: 200, assetId: "9", portfolioId: null, channels: ["in_app"] });
    expect(body).toMatchObject({ threshold: "0", window_days: 200 });
    const rsi = newRuleBody({ kind: "rsi_above", threshold: "70", windowDays: 20, assetId: "9", portfolioId: null, channels: ["in_app"] });
    expect(rsi).not.toHaveProperty("window_days");
  });
  it("chữ chi tiết", () => {
    expect(ruleDetail({ kind: "price_below_sma", threshold: "0", window_days: 200 })).toBe("200 phiên");
    expect(ruleDetail({ kind: "rsi_above", threshold: "70" })).toBe("70");
  });
});
```

- [ ] **Step 11: `alert-form.ts`**

```ts
export const SMA_KINDS = ["price_above_sma", "price_below_sma"];
export const RSI_KINDS = ["rsi_above", "rsi_below"];
export const ASSET_KINDS = ["price_change", ...SMA_KINDS, ...RSI_KINDS];

/** Phạm vi của quy tắc: theo mã, không phạm vi, hoặc theo danh mục. */
export function ruleScope(kind: string, assetId: string, portfolioId: string | null) {
  if (ASSET_KINDS.includes(kind)) return { asset_id: assetId || null, portfolio_id: null };
  if (kind === "sync_failed") return { asset_id: null, portfolio_id: null };
  return { asset_id: null, portfolio_id: portfolioId };
}

/** Thân yêu cầu tạo quy tắc. Loại SMA không dùng ngưỡng (gửi "0") và cần số phiên. */
export function newRuleBody(input: {
  kind: string; threshold: string; windowDays: number; assetId: string; portfolioId: string | null; channels: string[];
}) {
  const sma = SMA_KINDS.includes(input.kind);
  return {
    kind: input.kind,
    threshold: sma ? "0" : input.threshold,
    channels: input.channels,
    ...(sma ? { window_days: input.windowDays } : {}),
    ...ruleScope(input.kind, input.assetId, input.portfolioId),
    enabled: true,
    cooldown_hours: 24,
  };
}

export function ruleDetail(rule: { kind: string; threshold: string; window_days?: number | null }): string {
  return SMA_KINDS.includes(rule.kind) ? `${rule.window_days ?? "?"} phiên` : rule.threshold;
}
```

- [ ] **Step 12: Sửa `AlertsPage.tsx`**

```diff
--- a/frontend/src/v2/pages/AlertsPage.tsx
+++ b/frontend/src/v2/pages/AlertsPage.tsx
@@ -4,11 +4,12 @@
 import type { Asset, Portfolio } from "../../api/types";
 import { EmptyState, Skeleton } from "../components/States";
+import { ASSET_KINDS, RSI_KINDS, SMA_KINDS, newRuleBody, ruleDetail } from "../market/alert-form";
 import "../b2.css";
 import "./paper-alerts.css";
 
-export interface Rule { id: string; kind: string; threshold: string; channels: string[]; enabled: boolean; portfolio_id?: string | null; asset_id?: string | null; cooldown_hours: number }
+export interface Rule { id: string; kind: string; threshold: string; channels: string[]; enabled: boolean; portfolio_id?: string | null; asset_id?: string | null; window_days?: number | null; cooldown_hours: number }
 interface Event { id: string; session_date?: string | null; fired_at?: string; created_at?: string; status: string; value?: string | null; observed_value?: string | null }
 
-export const kinds: Record<string, string> = { weight_above: "Tỷ trọng vượt ngưỡng", drawdown_below: "Sụt giảm", price_change: "Biến động giá", missing_price: "Thiếu giá", sync_failed: "Đồng bộ thất bại" };
+export const kinds: Record<string, string> = { weight_above: "Tỷ trọng vượt ngưỡng", drawdown_below: "Sụt giảm", price_change: "Biến động giá", missing_price: "Thiếu giá", sync_failed: "Đồng bộ thất bại", price_above_sma: "Giá trên đường trung bình", price_below_sma: "Giá dưới đường trung bình", rsi_above: "RSI vượt mức", rsi_below: "RSI xuống dưới mức" };
 const channelNames: Record<string, string> = { in_app: "Trong ứng dụng", email: "Email" };
 
@@ -50,5 +51,5 @@
         <li key={rule.id} className="pa-item">
           <div className="pa-item-head">
-            <strong className="pa-item-title">{`${ruleTitle(rule, assets)} · ${rule.threshold}`}</strong>
+            <strong className="pa-item-title">{`${ruleTitle(rule, assets)} · ${ruleDetail(rule)}`}</strong>
             <span className="b2-badge">{rule.enabled ? "Đang bật" : "Đã tắt"}</span>
           </div>
@@ -66,14 +67,14 @@
 
 export function AlertsPage({ csrfToken, portfolioId }: { csrfToken: string | null; portfolioId: string | null }) {
-  const [rules, setRules] = useState<Rule[] | null>(null); const [assets, setAssets] = useState<Asset[]>([]); const [portfolios, setPortfolios] = useState<Portfolio[] | null>(null); const [kind, setKind] = useState("weight_above"); const [threshold, setThreshold] = useState(""); const [assetId, setAssetId] = useState(""); const [inApp, setInApp] = useState(true); const [email, setEmail] = useState(false); const [edit, setEdit] = useState<Rule | null>(null); const [events, setEvents] = useState<Event[] | null>(null); const [eventRule, setEventRule] = useState<string | null>(null); const [error, setError] = useState<string | null>(null); const [version, setVersion] = useState(0); const [busy, setBusy] = useState(false);
+  const [rules, setRules] = useState<Rule[] | null>(null); const [assets, setAssets] = useState<Asset[]>([]); const [portfolios, setPortfolios] = useState<Portfolio[] | null>(null); const [kind, setKind] = useState("weight_above"); const [threshold, setThreshold] = useState(""); const [assetId, setAssetId] = useState(""); const [inApp, setInApp] = useState(true); const [email, setEmail] = useState(false); const [edit, setEdit] = useState<Rule | null>(null); const [events, setEvents] = useState<Event[] | null>(null); const [eventRule, setEventRule] = useState<string | null>(null); const [error, setError] = useState<string | null>(null); const [version, setVersion] = useState(0); const [busy, setBusy] = useState(false); const [windowDays, setWindowDays] = useState(200);
   useEffect(() => { const c = new AbortController(); apiRequest<{ items: Rule[] }>("/alert-rules", { signal: c.signal }).then((data) => { if (!c.signal.aborted) setRules(data.items); }, (e: unknown) => { if (!c.signal.aborted) setError(errorText(e)); }); return () => c.abort(); }, [version]);
   useEffect(() => { const c = new AbortController(); getAssets("", c.signal).then((data) => { if (!c.signal.aborted) setAssets(data.items.filter((a) => !!a.id)); }, (e: unknown) => { if (!c.signal.aborted) setError(errorText(e)); }); return () => c.abort(); }, []);
   useEffect(() => { const c = new AbortController(); getPortfolios(c.signal).then((data) => { if (!c.signal.aborted) setPortfolios(data.items); }, () => { if (!c.signal.aborted) setPortfolios([]); }); return () => c.abort(); }, []);
   useEffect(() => { setEvents(null); if (!eventRule) return; const c = new AbortController(); apiRequest<{ items: Event[] }>(`/alert-rules/${encodeURIComponent(eventRule)}/events`, { signal: c.signal }).then((data) => { if (!c.signal.aborted) setEvents(data.items); }, (e: unknown) => { if (!c.signal.aborted) setError(errorText(e)); }); return () => c.abort(); }, [eventRule, version]);
-  async function save(e: FormEvent) { e.preventDefault(); if (!csrfToken || busy) return; setBusy(true); setError(null); const channels = [...(inApp ? ["in_app"] : []), ...(email ? ["email"] : [])]; const scope = kind === "price_change" ? { asset_id: assetId || null, portfolio_id: null } : kind === "sync_failed" ? { portfolio_id: null, asset_id: null } : { portfolio_id: portfolioId, asset_id: null }; try { await apiRequest(edit ? `/alert-rules/${encodeURIComponent(edit.id)}` : "/alert-rules", { method: edit ? "PATCH" : "POST", csrfToken, body: edit ? { threshold, channels } : { kind, threshold, channels, ...scope, enabled: true, cooldown_hours: 24 } }); setEdit(null); setVersion((v) => v + 1); } catch (reason) { setError(errorText(reason)); } finally { setBusy(false); } }
+  async function save(e: FormEvent) { e.preventDefault(); if (!csrfToken || busy) return; setBusy(true); setError(null); const channels = [...(inApp ? ["in_app"] : []), ...(email ? ["email"] : [])]; try { await apiRequest(edit ? `/alert-rules/${encodeURIComponent(edit.id)}` : "/alert-rules", { method: edit ? "PATCH" : "POST", csrfToken, body: edit ? (SMA_KINDS.includes(kind) ? { channels } : { threshold, channels }) : newRuleBody({ kind, threshold, windowDays, assetId, portfolioId, channels }) }); setEdit(null); setVersion((v) => v + 1); } catch (reason) { setError(errorText(reason)); } finally { setBusy(false); } }
   async function toggle(rule: Rule) { if (!csrfToken || busy) return; setBusy(true); setError(null); try { await apiRequest(`/alert-rules/${encodeURIComponent(rule.id)}`, { method: "PATCH", csrfToken, body: { enabled: !rule.enabled } }); setVersion((v) => v + 1); } catch (reason) { setError(errorText(reason)); } finally { setBusy(false); } }
-  function startEdit(rule: Rule) { setEdit(rule); setKind(rule.kind); setThreshold(rule.threshold); setInApp(rule.channels.includes("in_app")); setEmail(rule.channels.includes("email")); }
+  function startEdit(rule: Rule) { setEdit(rule); setKind(rule.kind); setThreshold(rule.threshold); setWindowDays(rule.window_days ?? 200); setInApp(rule.channels.includes("in_app")); setEmail(rule.channels.includes("email")); }
 
-  const needsPortfolio = kind !== "price_change" && kind !== "sync_failed";
+  const needsPortfolio = !ASSET_KINDS.includes(kind) && kind !== "sync_failed";
   const historyRule = eventRule === null ? null : rules?.find((item) => item.id === eventRule) ?? null;
 
@@ -92,8 +93,17 @@
             </select>
           </label>
-          <label className="v2-field">
-            <span className="v2-label">Ngưỡng</span>
-            <input required className="v2-input" value={threshold} onChange={(e) => setThreshold(e.target.value)} />
-          </label>
+          {SMA_KINDS.includes(kind) ? (
+            <label className="v2-field">
+              <span className="v2-label">Số phiên</span>
+              <select className="v2-select" disabled={!!edit} value={windowDays} onChange={(e) => setWindowDays(Number(e.target.value))}>
+                {[20, 50, 200].map((n) => <option key={n} value={n}>{n} phiên</option>)}
+              </select>
+            </label>
+          ) : (
+            <label className="v2-field">
+              <span className="v2-label">{RSI_KINDS.includes(kind) ? "Mức RSI (0–100)" : "Ngưỡng"}</span>
+              <input required className="v2-input" value={threshold} onChange={(e) => setThreshold(e.target.value)} />
+            </label>
+          )}
           <label className="v2-field">
             <span className="v2-label">Tài sản</span>
@@ -135,5 +145,5 @@
         <section className="v2-panel" aria-labelledby="pa-history-title">
           <h2 id="pa-history-title" className="b2-subhead">Lịch sử quy tắc</h2>
-          <p className="b2-note">{historyRule ? `${ruleTitle(historyRule, assets)} · ${historyRule.threshold}` : "Quy tắc đã chọn"}</p>
+          <p className="b2-note">{historyRule ? `${ruleTitle(historyRule, assets)} · ${ruleDetail(historyRule)}` : "Quy tắc đã chọn"}</p>
           {events === null ? <Skeleton label="Đang tải lịch sử" /> : null}
           {events !== null && events.length === 0 ? <EmptyState title="Chưa có sự kiện" body="Quy tắc này chưa phát sinh cảnh báo nào." /> : null}
```

- [ ] **Step 13:** Năm lệnh frontend → PASS.
- [ ] **Step 14:** Commit `feat(v3): cảnh báo theo chỉ báo`.

---

### Task 14: Kiểm toàn bộ và chuẩn bị demo

**Diễn giải.** Cho trình duyệt tự động bấm qua mọi chức năng, cả cũ lẫn mới, ngay trên GitHub (máy bạn thiếu RAM). Rồi viết kịch bản demo và đoạn hướng dẫn.

**Files:**
- Create: `frontend/e2e/v2-thi-truong.e2e.ts`, `docs/v3/kich-ban-demo.md`
- Modify: `.github/workflows/ci.yml`, `README.md`

- [ ] **Step 1: `e2e/v2-thi-truong.e2e.ts`**

```ts
/**
 * Trang Thị trường (v3). Cần stack v2 và IPRM_E2E_PROVISION_VIA=host, IPRM_E2E_COMPOSE_PROJECT.
 * Tệp này nạp lịch sử giá và lịch kinh tế mô phỏng, nên chạy SAU các tệp v2 khác.
 */
import { randomUUID } from "node:crypto";
import { execFileSync } from "node:child_process";
import { expect, test, type BrowserContext } from "@playwright/test";
import { stackConfig } from "./v2-b3-stack";

const origin = new URL(process.env.IPRM_E2E_BASE_URL ?? "https://localhost:8443").origin;
let storageState: Awaited<ReturnType<BrowserContext["storageState"]>>;
let msa = "";
let portfolioId = "";

function cli(command: string): void {
  const cfg = stackConfig();
  if (!cfg) throw new Error("Cần IPRM_E2E_PROVISION_VIA=host và IPRM_E2E_COMPOSE_PROJECT.");
  execFileSync("docker", ["compose", "-p", cfg.project, "-f", cfg.composeFile, "exec", "-T", "backend", "python", "-m", "app.cli", command], {
    cwd: cfg.repoRoot,
    encoding: "utf8",
    timeout: 300_000,
  });
}

test.beforeAll(async ({ playwright }) => {
  test.setTimeout(360_000);
  cli("seed-market-history");
  cli("seed-economic-events");
  const email = process.env.IPRM_E2E_ADMIN_EMAIL;
  const password = process.env.IPRM_E2E_ADMIN_PASSWORD;
  if (!email || !password) throw new Error("Đặt IPRM_E2E_ADMIN_EMAIL và IPRM_E2E_ADMIN_PASSWORD.");
  const api = await playwright.request.newContext({ baseURL: origin, ignoreHTTPSErrors: true });
  try {
    const login = await api.post("/api/v1/auth/login", { data: { email, password }, headers: { Origin: origin } });
    expect(login.status(), "đăng nhập API").toBe(200);
    const csrf = ((await login.json()) as { csrf_token: string }).csrf_token;
    const headers = { Origin: origin, "X-CSRF-Token": csrf };
    const assets = (await (await api.get("/api/v1/assets?q=MSA")).json()) as { items: { id: string; symbol: string }[] };
    msa = assets.items.find((item) => item.symbol === "MSA")!.id;
    const created = await api.post("/api/v1/portfolios", { data: { name: `V3 e2e ${Date.now().toString(36)}`, base_currency: "VND" }, headers });
    expect(created.status(), await created.text()).toBe(201);
    portfolioId = ((await created.json()) as { id: string }).id;
    const deposit = await api.post(`/api/v1/portfolios/${portfolioId}/transactions`, {
      data: { type: "deposit", trade_date: "2026-10-13", amount: "100000000", currency: "VND" },
      headers: { ...headers, "Idempotency-Key": randomUUID() },
    });
    expect(deposit.status(), await deposit.text()).toBe(201);
    storageState = await api.storageState();
  } finally {
    await api.dispose();
  }
});

async function open(browser: import("@playwright/test").Browser, hash: string) {
  const context = await browser.newContext({ baseURL: origin, ignoreHTTPSErrors: true, storageState });
  const page = await context.newPage();
  await page.goto(`/${hash}`);
  return { context, page };
}

const market = (tab: string) => `#/ma?a=${msa}&tab=${tab}&p=${portfolioId}`;

test("V3 · trang mã có biểu đồ và nhãn dữ liệu mô phỏng", async ({ browser }) => {
  const { context, page } = await open(browser, market("tong-quan"));
  await expect(page.locator(".mk-chart canvas").first()).toBeVisible({ timeout: 20_000 });
  await expect(page.getByText("Dữ liệu mô phỏng").first()).toBeVisible();
  await context.close();
});

test("V3 · tab Kỹ thuật có ba đồng hồ và 14 chỉ báo", async ({ browser }) => {
  const { context, page } = await open(browser, market("ky-thuat"));
  await expect(page.locator("figure.mk-gauge")).toHaveCount(3, { timeout: 20_000 });
  await expect(page.locator(".mk-tech-table tbody tr")).toHaveCount(14);
  await context.close();
});

test("V3 · tab Mùa vụ có ba năm", async ({ browser }) => {
  const { context, page } = await open(browser, market("mua-vu"));
  await expect(page.getByRole("group", { name: "Năm hiển thị" }).getByRole("button")).toHaveCount(3, { timeout: 20_000 });
  await context.close();
});

test("V3 · lịch kinh tế có sự kiện sắp công bố", async ({ browser }) => {
  const { context, page } = await open(browser, market("lich"));
  await expect(page.getByText("Sắp công bố")).toBeVisible({ timeout: 20_000 });
  await context.close();
});

test("V3 · thử trước khi mua hiện bảng và không ghi giao dịch", async ({ browser }) => {
  const { context, page } = await open(browser, market("tong-quan"));
  const card = page.getByRole("region", { name: "Thử trước khi mua" });
  await card.getByLabel("Số lượng").fill("100");
  await card.getByRole("button", { name: "Xem thử" }).click();
  await expect(card.getByRole("row", { name: /Tỷ trọng mã/ })).toBeVisible({ timeout: 20_000 });
  const ledger = (await (await context.request.get(`/api/v1/portfolios/${portfolioId}/transactions`)).json()) as { total: number };
  expect(ledger.total).toBe(1);
  await context.close();
});

test("V3 · tạo cảnh báo RSI", async ({ browser }) => {
  const { context, page } = await open(browser, `#/canh-bao?p=${portfolioId}`);
  await page.getByLabel("Loại").selectOption("rsi_above");
  await page.getByLabel("Mức RSI (0–100)").fill("70");
  await page.getByLabel("Tài sản").selectOption(msa);
  await page.getByRole("button", { name: "Lưu" }).click();
  await expect(page.getByText("RSI vượt mức · MSA · 70").first()).toBeVisible({ timeout: 20_000 });
  await context.close();
});
```

- [ ] **Step 2:** `npm run test:e2e:typecheck` → PASS.

- [ ] **Step 3: Thêm job vào `ci.yml`** (ngang hàng các job khác, dưới `jobs:`)

```yaml
  playwright:
    name: Playwright (${{ matrix.suite }})
    if: github.ref == 'refs/heads/v3/thi-truong'
    runs-on: ubuntu-24.04
    timeout-minutes: 45
    strategy:
      fail-fast: false
      matrix:
        suite: [v1, v2]
    steps:
      - uses: actions/checkout@v4
      - uses: actions/setup-node@v4
        with:
          node-version: "24"
      - name: Chạy từng tệp Playwright trên stack sạch
        shell: bash
        env:
          SUITE: ${{ matrix.suite }}
        run: |
          set -euo pipefail
          private_dir=$(mktemp -d)
          project="iprm-qa-$SUITE"
          export IPRM_AI_PROVIDER=stub IPRM_E2E_CAPTURE=0 IPRM_E2E_TRACE=off
          export IPRM_E2E_BASE_URL=https://localhost:8443
          if [ "$SUITE" = v2 ]; then
            unset VITE_UI_V2; export IPRM_E2E_V2=on
          else
            export VITE_UI_V2=false IPRM_E2E_V2=off
          fi
          export IPRM_E2E_COMPOSE_PROJECT="$project" IPRM_E2E_PROVISION_VIA=host
          export IPRM_E2E_REPO_ROOT="$PWD" IPRM_E2E_COMPOSE_FILE=deploy/compose.yaml
          export IPRM_E2E_OUTPUT_DIR="$private_dir/test-results"
          export IPRM_E2E_ADMIN_EMAIL="qa-admin-$(openssl rand -hex 6)@example.com"
          export IPRM_E2E_ADMIN_PASSWORD="Aa7!$(openssl rand -hex 18)"
          echo "::add-mask::$IPRM_E2E_ADMIN_PASSWORD"
          export ADMIN_PASSWORD="$IPRM_E2E_ADMIN_PASSWORD"
          dc() { docker compose -p "$project" -f deploy/compose.yaml "$@"; }
          trap 'dc down -v >/dev/null 2>&1 || true' EXIT

          sh deploy/gen-secrets.sh >"$private_dir/gen-secrets.log" 2>&1
          set -a; source deploy/.env; set +a
          dc build >"$private_dir/build.log" 2>&1
          dc up -d --wait >"$private_dir/up.log" 2>&1
          sh deploy/demo-seed.sh -p "$project" "$IPRM_E2E_ADMIN_EMAIL" >"$private_dir/seed.log" 2>&1
          dc exec -T backend python - < frontend/e2e/provision-portfolio.py >"$private_dir/seed-portfolio.log" 2>&1
          (cd frontend && npm ci >/dev/null && npx playwright install --with-deps chromium >/dev/null)

          cd frontend
          if [ "$SUITE" = v2 ]; then
            # Tệp v3 nạp thêm lịch sử giá nên chạy cuối, không làm đổi dữ liệu của các tệp cũ.
            files="$(ls e2e/v2-*.e2e.ts | grep -v v2-thi-truong) e2e/v2-thi-truong.e2e.ts"
          else
            files=$(ls e2e/*.e2e.ts | grep -v '/v2-')
          fi
          failed=""
          for f in $files; do
            (cd .. && dc restart edge >/dev/null 2>&1 && dc up -d --wait >/dev/null 2>&1)
            echo "::group::$f"
            npx playwright test "$(basename "$f")" --reporter=list || failed="$failed $(basename "$f")"
            echo "::endgroup::"
          done
          echo "TEP_DO:${failed:- khong co}"
          test -z "$failed"
```

- [ ] **Step 4:** Commit, push, chờ CI. Mốc so sánh: trước v3, v1 đạt 14/14 và v2 đạt 62/62.

  Nếu ca **cũ** đỏ, đọc lỗi trước: do giao diện thêm mục "Thị trường" hoặc thẻ mới thì sửa cách ca đó tìm phần tử; do hành vi sản phẩm đổi thì **dừng và báo Chủ dự án**. Không xóa ca, không đánh dấu bỏ qua.

- [ ] **Step 5: `docs/v3/kich-ban-demo.md`**

```markdown
# Kịch bản demo màn hình Thị trường (khoảng 8 phút)

## Chuẩn bị, làm ngay trước giờ demo

Trong `deploy/`:

1. `docker compose -p iprm-v3 -f compose.yaml -f compose.mail.yaml -f compose.v3.yaml up -d --wait`
2. `docker compose -p iprm-v3 -f compose.yaml -f compose.v3.yaml exec -T backend python -m app.cli seed-market-history`
3. `docker compose -p iprm-v3 -f compose.yaml -f compose.v3.yaml exec -T backend python -m app.cli seed-economic-events`

Bước 3 đặt một sự kiện công bố sau 3 phút. Mở https://localhost:9443, chọn "Danh mục VN mẫu 2026".

| Phút | Làm | Nói |
|---|---|---|
| 0–1 | Thị trường → MSA | Một mã, một màn hình. Dữ liệu là mô phỏng. |
| 1–2 | Đổi 1T, 1N; bật MA20; rê chuột | Nến cho biết mở, cao, thấp, đóng của từng phiên. |
| 2–3 | Chỉ mũi tên mua và đường giá vốn | Biểu đồ biết mình đã mua ở đâu. Đây là điểm khác công cụ xem biểu đồ thông thường. |
| 3–4 | Kỹ thuật: Ngày rồi Tuần | 14 chỉ báo bỏ phiếu. Hệ thống mô tả xu hướng, không khuyên mua bán. |
| 4–5 | Mùa vụ, tắt bật từng năm | So ba năm để xem tháng nào thường tăng. |
| 5–6 | Lịch KT: chờ sự kiện tự công bố | Số thực tế chỉ hiện sau giờ công bố, kèm so với dự báo. |
| 6–7 | Thử trước khi mua 100 MSA | Xem rủi ro thay đổi trước khi quyết định. Không ghi vào sổ. |
| 7–8 | Cảnh báo: RSI vượt 50 cho MSA, rồi chạy đánh giá | Hệ thống tự báo khi điều kiện xảy ra. |

Chạy đánh giá cảnh báo ngay (không chờ 5 phút):
`docker compose -p iprm-v3 -f compose.yaml -f compose.v3.yaml exec -T backend python -m app.cli evaluate-alerts`

Phương án dự phòng: bản v2 vẫn chạy ở https://localhost:8443.
```

- [ ] **Step 6: Thêm vào cuối `README.md`**

```markdown
## Bản mở rộng v3: màn hình Thị trường (nhánh `v3/thi-truong`)

Mỗi mã có biểu đồ nến, chỉ báo kỹ thuật, mùa vụ, tin tức và lịch kinh tế; nối với danh mục qua giao dịch trên biểu đồ, "Thử trước khi mua" và cảnh báo theo chỉ báo. Dữ liệu giá và lịch là mô phỏng.

Nạp dữ liệu sau khi dựng và seed demo:

- `python -m app.cli seed-market-history` (chạy lại không đổi gì)
- `python -m app.cli seed-economic-events` (giờ công bố tính từ lúc chạy)

Giới hạn: không có giá thời gian thực hay nến trong ngày; độ biến động ở "Thử trước khi mua" chưa tính biến động tỷ giá.
```

- [ ] **Step 7:** Push. Expected: CI cũ 6/6 và hai job Playwright đạt.
- [ ] **Step 8:** Commit `docs(v3): kịch bản demo, README và e2e`. **Không** gắn tag, không merge `main` khi Chủ dự án chưa yêu cầu.

---

## Nghiệm thu giai đoạn 3

Chủ dự án mở `https://localhost:9443`:

- [ ] Tab Mùa vụ thấy đủ 12 tháng.
- [ ] Trang Thị trường có thẻ "Thử trước khi mua".
- [ ] Mua 100 MSA: bảng hiện bốn dòng, tiền mặt giảm, tỷ trọng tăng.
- [ ] Vào Giao dịch: không có dòng mới.
- [ ] Mua số rất lớn: báo "Không đủ tiền mặt".
- [ ] Bán mã chưa có: báo không đủ số lượng.
- [ ] Đổi mã: kết quả cũ biến mất.
- [ ] Tạo được cảnh báo "RSI vượt mức" và "Giá dưới đường trung bình 200 phiên".
- [ ] Chạy đánh giá: chuông hiện thông báo tiếng Việt.
- [ ] Cảnh báo loại cũ vẫn tạo được.
- [ ] CI: 6 job cũ và 2 job Playwright đạt.
- [ ] `https://localhost:8443` (v2) vẫn như cũ.

## Rủi ro và cách xử lý

| Rủi ro | Dấu hiệu | Xử lý |
|---|---|---|
| Ca Playwright cũ vỡ vì giao diện thêm mục | Job `Playwright (v2)` đỏ ở tệp cũ | Sửa cách tìm phần tử; không nới điều được kiểm |
| Thử mua mã USD trong danh mục VND | Báo không đủ tiền dù còn nhiều VND | Đúng: phải đổi sang USD trước, như khi mua thật |
| Cảnh báo không bắn khi demo | Chuông không đổi | Chạy `evaluate-alerts`; chọn mức RSI thấp (ví dụ 50) |
| Sát hạn | Task 13 chưa xong | Bỏ Task 13 và ca e2e cảnh báo, vẫn làm Task 14 |
