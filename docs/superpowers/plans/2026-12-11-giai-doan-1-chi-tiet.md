# Giai đoạn 1 · Xem được — Plan chi tiết

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Website v3 chạy riêng, có trang Thị trường với biểu đồ nến, thông tin mã và giao dịch của người dùng trên biểu đồ.

**Architecture:** Thêm cột OHLCV vào `price_history`, sinh lịch sử mô phỏng bằng lệnh CLI riêng, trả nến và tóm tắt qua hai API đọc, vẽ bằng `lightweight-charts` trong một trang mới của giao diện v2.

**Tech Stack:** FastAPI, SQLAlchemy, Alembic, PostgreSQL 17, pytest · React 19, TypeScript, Vitest, lightweight-charts · Docker Compose.

**Spec:** `docs/superpowers/specs/2026-12-11-man-hinh-thi-truong-design.md`. Plan tổng: `docs/superpowers/plans/2026-12-11-man-hinh-thi-truong.md`. Chỗ nào hai plan khác nhau thì **bản này đúng**.

## Global Constraints

- Một nhánh duy nhất `v3/thi-truong` từ tag `v2.0`. Không merge `main`.
- v3: project `iprm-v3`, cổng 9443/9080, hộp thư 9025, subnet `10.97.0.0/24`, ảnh `iprm-v3-*:local`. Không ghi gì vào `iprm-nghiemthu`.
- Không đổi kết quả v2; `price_history.close` giữ nguyên ý nghĩa.
- Thiếu dữ liệu trả `null`. Dữ liệu mô phỏng gắn nhãn "Dữ liệu mô phỏng".
- Giá tính bằng `Decimal`, API trả chuỗi.
- Phụ thuộc mới duy nhất: `lightweight-charts`, không tắt ghi công.
- Repo công khai: không commit `.env`, mật khẩu, đường dẫn cá nhân.

## Review Focus

1. Dòng giá cũ chỉ có giá đóng → biểu đồ vẫn vẽ (nến phẳng), không có cột khối lượng. (Task 4, 5)
2. Nhập lại CSV 4 cột không được xóa giá mở, cao, thấp đã có. (Task 2)
3. Nạp lịch sử hai lần không nhân đôi, không đổi giá đóng, không đẩy ngày chốt mặc định về sau. (Task 3)
4. Danh mục kiểu cũ trả giao dịch không có `asset_id` → dấu mua bán vẫn hiện đúng mã. (Task 5)
5. Đổi danh mục khi đang ở trang Thị trường không được làm mất mã đang xem. (Task 5)

---

## Kết quả cuối giai đoạn

```
┌ Thị trường ───────────────────────────────────────────┬──────────────────────┐
│ [Chọn mã ▾]  MSA · HOSE            10.200  +0,49%     │ Danh sách theo dõi   │
│ Tổng quan │ Tin tức │ Kỹ thuật │ Mùa vụ │ Lịch KT     │  MSA                 │
│ [1T] [3T] [6T] [1N] [Tất cả]        [Đường] [MA20]    │  FPT                 │
│ Mở 10.150 · Cao 10.260 · Thấp 10.100 · Đóng 10.200    ├──────────────────────┤
│                                                       │ Thông tin mã         │
│        biểu đồ nến  ▲ Mua 100      - - Giá vốn        │  Khối lượng          │
│        cột khối lượng                                 │  Trung bình 30 phiên │
│ 1 tuần │ 1 tháng │ 3 tháng │ 6 tháng │ Đầu năm │ 1 năm│  Giá đóng ngày …     │
└───────────────────────────────────────────────────────┴──────────────────────┘
 Dữ liệu mô phỏng
```

Bốn tab còn lại hiện "Sắp có ở giai đoạn 2". Số trong hình là minh họa.

## Thứ tự

```
Task 1 (môi trường) → Task 2 (database) → Task 3 (dữ liệu) → Task 4 (API) → Task 5 (giao diện)
```

Làm lần lượt, mỗi task một hoặc vài commit.

## Những điều phát hiện khi đọc code

| # | Phát hiện | Xử lý ở |
|---|---|---|
| 1 | Ba tệp test ghim phiên bản database mới nhất là `0010_price_rules` | Task 2, bước 6 |
| 2 | Nhập lại giá ghi đè cả dòng, sẽ xóa mất giá mở, cao, thấp nếu không xử lý | Task 2, bước 4 |
| 3 | Sinh dữ liệu tới hôm nay sẽ đổi ngày chốt mặc định, làm danh mục đa tiền thiếu tỷ giá | Task 3: mặc định dừng ở phiên có giá mới nhất |
| 4 | Danh mục kiểu cũ trả giao dịch chỉ có `symbol`, không có `asset_id` | Task 5, `isSameAsset` |
| 5 | `App.test.tsx` khóa đúng danh sách menu | Task 5, bước 7 |
| 6 | Đổi danh mục ghi lại địa chỉ trang, làm mất tham số mã | Task 5, bước 6 |

## Lệnh kiểm

Database thử cho test (chạy một lần):

```powershell
docker run -d --name iprm-v3-pgtest -e POSTGRES_USER=iprm -e POSTGRES_PASSWORD=iprm -e POSTGRES_DB=iprm_test -p 127.0.0.1:5439:5432 postgres:17
```

Mỗi cửa sổ lệnh mới, trong `C:\iprm-w\v3\backend`:

```powershell
$env:PYTHONUTF8="1"; $env:SECRET_KEY="test-only-secret-key-0123456789abcdef"; $env:DATABASE_URL="postgresql+psycopg://iprm:iprm@127.0.0.1:5439/iprm_test"; $env:DATABASE_URL_TEST=$env:DATABASE_URL; uv sync --locked --group dev
```

---

### Task 1: Nhánh v3 và website chạy riêng

**Diễn giải.** Dựng "phòng làm việc" mới. Xong task này bạn có hai website: v2 ở cổng 8443, v3 ở cổng 9443, dữ liệu hoàn toàn tách nhau. Chưa có chức năng mới nào.

**Files:**
- Create: `deploy/compose.v3.yaml`, hai tệp trong `docs/superpowers/`
- Modify: `.github/workflows/ci.yml`

**Interfaces:**
- Produces: thư mục `C:\iprm-w\v3`; bộ tham số compose `-p iprm-v3 -f compose.yaml -f compose.mail.yaml -f compose.v3.yaml`, viết tắt là `$v3` trong các lệnh dưới.

- [ ] **Step 1: Sao lưu database v2.** Docker đang chạy và `iprm-nghiemthu` đang bật.

```powershell
New-Item -ItemType Directory -Force C:\iprm-w\sao-luu-v2 | Out-Null; docker exec iprm-nghiemthu-postgres-1 pg_dump -U iprm -d iprm -Fc -f /tmp/v2.dump; docker cp iprm-nghiemthu-postgres-1:/tmp/v2.dump C:\iprm-w\sao-luu-v2\iprm-v2.dump; (Get-Item C:\iprm-w\sao-luu-v2\iprm-v2.dump).Length
```

Expected: in ra một số lớn hơn 0.

- [ ] **Step 2: Tạo nhánh và thư mục**, chạy trong thư mục repo:

```powershell
git fetch origin --tags; git worktree add -b v3/thi-truong C:\iprm-w\v3 v2.0; git -C C:\iprm-w\v3 log -1 --format=%h
```

Expected: `d093ed1`.

- [ ] **Step 3: Chép** `docs/superpowers/` (spec và hai plan) vào `C:\iprm-w\v3\docs\superpowers\`.

- [ ] **Step 4: Tạo `deploy/compose.v3.yaml`**

```yaml
# Chồng thêm cho bản v3: ảnh có tên riêng để không ghi đè ảnh của v2.
services:
  migrate:
    image: iprm-v3-backend:local
  backend:
    image: iprm-v3-backend:local
  maintenance:
    image: iprm-v3-backend:local
  worker:
    image: iprm-v3-backend:local
  frontend:
    image: iprm-v3-frontend:local
  edge:
    image: iprm-v3-edge:local
```

- [ ] **Step 5: Tạo `deploy/.env`** (tệp này đã nằm trong `.gitignore`)

```powershell
cd C:\iprm-w\v3\deploy; .\gen-secrets.ps1; Add-Content -Encoding ascii .env "`nEDGE_HTTP_PORT=9080`nEDGE_HTTPS_PORT=9443`nIPRM_API_SUBNET=10.97.0.0/24`nMAILPIT_UI_PORT=9025`nIPRM_AI_PROVIDER=stub"
```

- [ ] **Step 6: Dựng và chạy**

```powershell
docker compose -p iprm-v3 -f compose.yaml -f compose.mail.yaml -f compose.v3.yaml up -d --build --wait
```

Expected: mọi dịch vụ `Healthy`. Nếu thiếu RAM: `docker compose -p iprm-nghiemthu stop` rồi chạy lại (dữ liệu v2 còn nguyên).

- [ ] **Step 7: Nạp dữ liệu mẫu**, trong Git Bash tại `deploy/`. Lệnh hỏi mật khẩu quản trị, người dùng tự nhập.

```bash
IPRM_COMPOSE_EXTRA=compose.v3.yaml sh demo-seed.sh -p iprm-v3 admin@example.com
```

Expected: năm bước chạy xong, không lỗi.

- [ ] **Step 8: Bật CI cho nhánh.** Trong `.github/workflows/ci.yml` đổi `branches: [main]` thành `branches: [main, v3/thi-truong]`.

- [ ] **Step 9: Commit và push**

```powershell
cd C:\iprm-w\v3; git add deploy/compose.v3.yaml .github/workflows/ci.yml docs/superpowers; git commit -m "chore(v3): môi trường riêng và plan"; git push -u origin v3/thi-truong
```

**Xong khi:** `https://localhost:9443` đăng nhập được; `git -C C:\iprm-w\v3 diff v2.0 --stat` chỉ có tệp cấu hình và tài liệu; CI trên nhánh chạy.

---

### Task 2: Database nhận giá mở, cao, thấp, khối lượng

**Diễn giải.** Một cây nến cần bốn giá, database hiện chỉ lưu giá đóng. Thêm bốn cột cho phép để trống, nên dữ liệu cũ không phải sửa. Dạy trình nhập CSV đọc thêm bốn cột này, đó cũng là cửa để sau này nạp dữ liệu thật.

**Files:**
- Create: `backend/migrations/versions/0011_ohlcv.py`, `backend/tests/test_v3_ohlcv.py`, `backend/tests/test_v3_ohlcv_pg.py`
- Modify: `backend/app/db/models.py` (`PriceHistory`), `app/market_data/types.py`, `csv_importer.py`, `sql_repository.py`; ba tệp test ghim head

**Interfaces:**
- Produces: `PriceRecord(symbol, session_date, close, source, is_simulated, open=None, high=None, low=None, volume=None)`; cột `PriceHistory.open|high|low: Decimal | None`, `PriceHistory.volume: int | None`.

- [ ] **Step 1: Viết test đọc CSV** (`test_v3_ohlcv.py`, không cần database)

```python
from decimal import Decimal

from app.market_data.calendar import load_demo_calendar
from app.market_data.catalog import load_demo_catalog
from app.market_data.csv_importer import parse_price_csv


def parse(text: str):
    return parse_price_csv(text, catalog=load_demo_catalog(), calendar=load_demo_calendar(), is_simulated=True)


def test_four_column_csv_still_works_with_null_ohlc():
    batch = parse("symbol,session_date,close,source\nAAPL,2026-10-13,100.00,fixture\n")
    [row] = batch.records
    assert (row.close, row.open, row.volume) == (Decimal("100.00"), None, None)


def test_eight_column_csv_reads_ohlcv():
    batch = parse(
        "symbol,session_date,close,source,open,high,low,volume\nAAPL,2026-10-13,100,fixture,99,101,98,1500000\n"
    )
    [row] = batch.records
    assert (row.open, row.high, row.low, row.volume) == (Decimal("99"), Decimal("101"), Decimal("98"), 1500000)


def test_inconsistent_or_partial_ohlc_is_rejected():
    header = "symbol,session_date,close,source,open,high,low,volume\n"
    for line, code in [
        ("AAPL,2026-10-13,100,fixture,99,97,98,1\n", "inconsistent_ohlc"),
        ("AAPL,2026-10-13,100,fixture,99,,,1\n", "incomplete_ohlc"),
        ("AAPL,2026-10-13,100,fixture,99,101,98,-5\n", "invalid_volume"),
    ]:
        batch = parse(header + line)
        assert batch.records == () and code in {issue.code for issue in batch.errors}, line
```

- [ ] **Step 2: Chạy** `uv run --locked pytest -q tests/test_v3_ohlcv.py` → FAIL.

- [ ] **Step 3: Sửa kiểu và trình đọc CSV.** Trong `types.py`, thêm vào cuối `PriceRecord`:

```python
    open: Decimal | None = None
    high: Decimal | None = None
    low: Decimal | None = None
    volume: int | None = None
```

Trong `csv_importer.py`: thêm `OHLCV_FIELDS = ("open", "high", "low", "volume")`; chấp nhận header đúng bằng `CSV_FIELDS` hoặc `CSV_FIELDS + OHLCV_FIELDS`. Thêm hàm và gọi nó sau khối kiểm `close`:

```python
def _parse_ohlcv(row, close, add_issue) -> tuple[Decimal | None, Decimal | None, Decimal | None, int | None]:
    text = {name: str(row.get(name) or "").strip() for name in OHLCV_FIELDS}
    prices: list[Decimal] = []
    given = [text[name] for name in ("open", "high", "low")]
    if any(given) and not all(given):
        add_issue("incomplete_ohlc", "open, high and low must be given together")
    elif all(given):
        try:
            prices = [Decimal(value) for value in given]
        except InvalidOperation:
            add_issue("invalid_ohlc", "open, high and low must be decimal numbers")
        else:
            if not all(p.is_finite() and 0 < p < MAX_CLOSE_VALUE_EXCLUSIVE for p in prices):
                add_issue("invalid_ohlc", "open, high and low must be positive")
                prices = []
            elif close is not None and (prices[1] < max(prices[0], close) or prices[2] > min(prices[0], close)):
                add_issue("inconsistent_ohlc", "high must cover open and close, low must not exceed them")
                prices = []
    volume = None
    if text["volume"]:
        if text["volume"].isdigit():
            volume = int(text["volume"])
        else:
            add_issue("invalid_volume", "volume must be a non-negative integer")
    open_, high, low = prices if prices else (None, None, None)
    return open_, high, low, volume
```

- [ ] **Step 4: Sửa model, migration và lớp lưu.**

`models.py`, trong `PriceHistory` thêm bốn cột (`Numeric(24, 8)` cho ba giá, `BigInteger` cho `volume`, đều `nullable=True`) và ba `CheckConstraint` cùng tên, cùng biểu thức như migration:

```python
"""Giá mở, cao, thấp và khối lượng cho biểu đồ nến (v3)."""

from alembic import op
import sqlalchemy as sa

revision: str = "0011_ohlcv"
down_revision: str | None = "0010_price_rules"
branch_labels = None
depends_on = None

CHECKS = {
    "ck_price_history_ohlc_positive": "(open IS NULL OR open > 0) AND (high IS NULL OR high > 0) AND (low IS NULL OR low > 0)",
    "ck_price_history_high_low": "high IS NULL OR low IS NULL OR high >= low",
    "ck_price_history_volume_nonneg": "volume IS NULL OR volume >= 0",
}


def upgrade() -> None:
    for name in ("open", "high", "low"):
        op.add_column("price_history", sa.Column(name, sa.Numeric(24, 8), nullable=True))
    op.add_column("price_history", sa.Column("volume", sa.BigInteger(), nullable=True))
    for name, expression in CHECKS.items():
        op.create_check_constraint(name, "price_history", expression)


def downgrade() -> None:
    for name in CHECKS:
        op.drop_constraint(name, "price_history", type_="check")
    for name in ("volume", "low", "high", "open"):
        op.drop_column("price_history", name)
```

`sql_repository.py`: thêm `open=record.open, high=record.high, low=record.low, volume=record.volume` vào `.values(...)`. Trong `set_` thêm, và thêm bốn điều kiện tương ứng vào `where=or_(...)`:

```python
                        **{
                            name: func.coalesce(getattr(excluded, name), getattr(PriceHistory, name))
                            for name in ("open", "high", "low", "volume")
                        },
```

```python
                        *[
                            func.coalesce(getattr(excluded, name), getattr(PriceHistory, name))
                            .is_distinct_from(getattr(PriceHistory, name))
                            for name in ("open", "high", "low", "volume")
                        ],
```

`coalesce` giữ giá trị cũ khi bản nhập mới không có cột đó.

- [ ] **Step 5: Viết test database** (`test_v3_ohlcv_pg.py`)

```python
from datetime import date
from decimal import Decimal

import pytest
from sqlalchemy import select

from app.db.models import Asset, PriceHistory
from app.market_data.sql_repository import SqlPriceHistoryRepository
from app.market_data.types import PriceRecord
from app.services.markets import seed_market_demo
from tests.conftest import START

pytestmark = pytest.mark.postgres


def test_reimport_without_ohlc_keeps_existing_ohlc(db_session):
    seed_market_demo(db_session, now=START)
    db_session.commit()
    repo = SqlPriceHistoryRepository(db_session, sync_run_id=None, updated_at=START)
    day = date(2026, 12, 1)
    repo.upsert_by_symbol_and_session_date(
        [PriceRecord("MSA", day, Decimal("100"), "fixture", True, Decimal("99"), Decimal("101"), Decimal("98"), 500)]
    )
    counts = repo.upsert_by_symbol_and_session_date([PriceRecord("MSA", day, Decimal("100.5"), "fixture", True)])
    db_session.commit()
    row = db_session.scalar(
        select(PriceHistory).join(Asset).where(Asset.symbol == "MSA", PriceHistory.session_date == day)
    )
    assert counts.updated == 1
    assert (row.close, row.open, row.volume) == (Decimal("100.5"), Decimal("99"), 500)
```

- [ ] **Step 6: Cập nhật ba chỗ ghim head** từ `"0010_price_rules"` thành `"0011_ohlcv"`: `tests/test_migrations_cli_pg.py:101`, `tests/test_migration_0006_1_pg.py:29`, `tests/test_migration_0008_pg.py:28`.

- [ ] **Step 7: Chạy**

```powershell
uv run --locked pytest -q tests/test_v3_ohlcv.py tests/test_v3_ohlcv_pg.py tests/test_market_data_importer.py tests/test_migrations_cli_pg.py tests/test_migration_0006_1_pg.py tests/test_migration_0008_pg.py
```

Expected: tất cả PASS.

- [ ] **Step 8: Commit** `feat(v3): price_history nhận OHLCV`.

---

### Task 3: Sinh lịch sử giá mô phỏng

**Diễn giải.** Dữ liệu mẫu chỉ có vài tuần, biểu đồ sẽ trống trơn. Lệnh mới sinh giá giả từ năm 2022. "Cố định" nghĩa là chạy ở máy nào cũng ra đúng chuỗi đó, nên lúc demo số không nhảy. Giá đóng đã có không bị sửa.

**Files:**
- Create: `backend/app/market_data/synthetic.py`, `backend/tests/test_v3_synthetic.py`, `backend/tests/test_v3_seed_history_pg.py`
- Modify: `backend/app/cli.py`

**Interfaces:**
- Consumes: bốn cột của Task 2.
- Produces: `weekdays(start, end)`, `generate_ohlcv(symbol, day, close)`, `walk_closes(symbol, days, anchor, *, backward)`, `seed_market_history(db, *, start, end=None) -> SeedResult(inserted, filled)`.

- [ ] **Step 1: Test phần thuần** (`test_v3_synthetic.py`)

```python
from datetime import date
from decimal import Decimal

from app.market_data.synthetic import generate_ohlcv, walk_closes, weekdays

D = Decimal


def test_same_input_gives_same_bar():
    assert generate_ohlcv("AAPL", date(2026, 1, 5), D("100")) == generate_ohlcv("AAPL", date(2026, 1, 5), D("100"))


def test_bar_is_consistent_for_usd_and_vnd():
    for symbol, close in (("AAPL", D("100")), ("MSA", D("10000"))):
        for n in range(1, 29):
            o, h, low, v = generate_ohlcv(symbol, date(2026, 2, n), close)
            assert 0 < low <= min(o, close) and h >= max(o, close) and v > 0


def test_weekdays_skip_weekends():
    assert weekdays(date(2026, 1, 9), date(2026, 1, 12)) == [date(2026, 1, 9), date(2026, 1, 12)]


def test_backward_walk_ends_near_anchor_and_stays_positive():
    days = weekdays(date(2022, 1, 3), date(2026, 10, 12))
    closes = walk_closes("AAPL", days, D("100"), backward=True)
    assert len(closes) == len(days) and min(closes) > 0 and abs(closes[-1] - D("100")) < D("3")
```

- [ ] **Step 2: Test phần database** (`test_v3_seed_history_pg.py`)

```python
from datetime import date

import pytest
from sqlalchemy import func, select

from app.db.models import Asset, PriceHistory
from app.market_data.synthetic import seed_market_history
from app.services.markets import seed_market_demo
from tests.conftest import START

pytestmark = pytest.mark.postgres
FROM = date(2026, 1, 5)


@pytest.fixture
def db(db_session):
    seed_market_demo(db_session, now=START)
    db_session.commit()
    return db_session


def rows(db, symbol="MSA"):
    query = select(PriceHistory).join(Asset).where(Asset.symbol == symbol).order_by(PriceHistory.session_date)
    return list(db.scalars(query))


def run(db):
    result = seed_market_history(db, start=FROM)
    db.commit()
    return result


def test_adds_history_with_ohlcv(db):
    assert run(db).inserted > 0
    got = rows(db)
    assert got[0].session_date == FROM and all(r.open is not None and r.volume > 0 for r in got)


def test_second_run_changes_nothing(db):
    run(db)
    again = run(db)
    assert (again.inserted, again.filled) == (0, 0)


def test_existing_closes_and_latest_date_are_untouched(db):
    before = {r.session_date: r.close for r in rows(db)}
    latest = db.scalar(select(func.max(PriceHistory.session_date)))
    run(db)
    after = {r.session_date: r.close for r in rows(db)}
    assert {day: after[day] for day in before} == before
    assert db.scalar(select(func.max(PriceHistory.session_date))) == latest


def test_asset_with_any_real_price_is_skipped(db):
    first = rows(db)[0]
    first.is_simulated, first.source = False, "csv"
    db.commit()
    count = len(rows(db))
    run(db)
    assert len(rows(db)) == count and rows(db)[0].open is None
```

- [ ] **Step 3: Chạy** hai tệp → FAIL (`ModuleNotFoundError`).

- [ ] **Step 4: Viết `synthetic.py`**

```python
"""Lịch sử giá mô phỏng cho biểu đồ (v3). Cùng đầu vào luôn cho cùng kết quả. Không phải dữ liệu thị trường."""

from __future__ import annotations

import random
from collections.abc import Sequence
from dataclasses import dataclass
from datetime import date, timedelta
from decimal import ROUND_HALF_UP, Decimal

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.db.models import Asset, PriceHistory


def _step(price: Decimal) -> Decimal:
    """Giá từ 1.000 trở lên coi là VND (bước 1), còn lại bước 0,01."""
    return Decimal("1") if price >= 1000 else Decimal("0.01")


def _times(price: Decimal, factor: float, step: Decimal) -> Decimal:
    return (price * Decimal(str(round(factor, 6)))).quantize(step, rounding=ROUND_HALF_UP)


def weekdays(start: date, end: date) -> list[date]:
    days = (start + timedelta(days=n) for n in range((end - start).days + 1))
    return [day for day in days if day.weekday() < 5]


def generate_ohlcv(symbol: str, day: date, close: Decimal) -> tuple[Decimal, Decimal, Decimal, int]:
    """(open, high, low, volume) quanh `close`."""
    rng = random.Random(f"ohlcv:{symbol}:{day.isoformat()}")
    step = _step(close)
    open_ = _times(close, 1 + rng.uniform(-0.015, 0.015), step)
    high = max(open_, close, _times(close, 1 + rng.uniform(0.002, 0.02), step))
    low = min(open_, close, _times(close, 1 - rng.uniform(0.002, 0.02), step))
    return open_, high, low, rng.randrange(100_000, 5_000_000, 100)


def walk_closes(symbol: str, days: Sequence[date], anchor: Decimal, *, backward: bool) -> list[Decimal]:
    """Giá đóng cho `days` (tăng dần). backward=True: đi lùi từ `anchor` về quá khứ; False: đi tới."""
    step = _step(anchor)
    price = anchor
    out: list[Decimal] = []
    for day in reversed(days) if backward else days:
        rng = random.Random(f"walk:{symbol}:{day.isoformat()}")
        factor = Decimal(str(round(1 + rng.uniform(-0.02, 0.0205), 6)))
        price = max((price / factor if backward else price * factor).quantize(step, rounding=ROUND_HALF_UP), step)
        out.append(price)
    return out[::-1] if backward else out


@dataclass(frozen=True, slots=True)
class SeedResult:
    inserted: int
    filled: int


def seed_market_history(db: Session, *, start: date, end: date | None = None) -> SeedResult:
    """Lấp lịch sử cho mọi mã đang hoạt động. Không sửa `close`; bỏ qua mã có bất kỳ giá thật nào. Không commit.

    `end` mặc định là phiên có giá mới nhất trong kho, để ngày chốt mặc định của hệ thống không đổi.
    """
    latest = db.scalar(select(func.max(PriceHistory.session_date)))
    if latest is None:
        return SeedResult(0, 0)
    days = weekdays(start, end or latest)
    inserted = filled = 0
    for asset in db.scalars(select(Asset).where(Asset.is_active.is_(True)).order_by(Asset.id)):
        rows = {
            row.session_date: row
            for row in db.scalars(select(PriceHistory).where(PriceHistory.asset_id == asset.id))
        }
        if not rows or any(not row.is_simulated for row in rows.values()):
            continue
        for row in rows.values():
            if row.open is None:
                row.open, row.high, row.low, row.volume = generate_ohlcv(asset.symbol, row.session_date, row.close)
                filled += 1
        first = min(rows)
        before = [day for day in days if day < first]
        new = list(zip(before, walk_closes(asset.symbol, before, rows[first].close, backward=True)))
        previous = rows[first].close
        for day in (d for d in days if d >= first):
            if day in rows:
                previous = rows[day].close
                continue
            previous = walk_closes(asset.symbol, [day], previous, backward=False)[0]
            new.append((day, previous))
        for day, close in new:
            open_, high, low, volume = generate_ohlcv(asset.symbol, day, close)
            db.add(
                PriceHistory(
                    asset_id=asset.id, session_date=day, close=close, open=open_, high=high, low=low,
                    volume=volume, currency=asset.currency, source="fixture", is_simulated=True,
                )
            )
        inserted += len(new)
    db.flush()
    return SeedResult(inserted, filled)
```

- [ ] **Step 5: Thêm lệnh vào `cli.py`.** Cạnh các `add_parser` khác:

```python
    history = commands.add_parser("seed-market-history", help="Sinh lịch sử giá mô phỏng (chạy lại không đổi gì).")
    history.add_argument("--from", dest="start", type=date.fromisoformat, default=date(2022, 1, 3))
    history.add_argument("--to", dest="end", type=date.fromisoformat, default=None, help="Mặc định: phiên mới nhất.")
```

trong phần phân nhánh: `if args.command == "seed-market-history": return seed_history(args.start, args.end)`, và hàm:

```python
def seed_history(start: date, end: date | None) -> int:
    try:
        url = get_settings().require_database_url()
    except ConfigurationError as exc:
        print(str(exc), file=sys.stderr)
        return 2
    with session_factory_for(url)() as db:
        result = seed_market_history(db, start=start, end=end)
        db.commit()
    print(json.dumps({"inserted": result.inserted, "filled": result.filled}))
    return 0
```

- [ ] **Step 6: Chạy** hai tệp test → PASS.
- [ ] **Step 7: Commit** `feat(v3): sinh lịch sử giá mô phỏng`.

---

### Task 4: Hai API: nến và tóm tắt mã

**Diễn giải.** Giao diện cần hai thứ: chuỗi nến để vẽ, và thẻ thông tin (giá mới nhất, khối lượng, hiệu suất). Cả hai chỉ đọc, ai đăng nhập cũng xem được.

**Files:**
- Create: `backend/app/analytics/bars.py`, `app/services/market.py`, `app/schemas/market.py`, `app/api/v1/market.py`, `tests/test_v3_bars.py`, `tests/test_v3_market_api_pg.py`, `docs/hop-dong/mau/v3.json`
- Modify: `app/api/v1/router.py`, `docs/hop-dong/openapi.yaml`

**Interfaces:**
- Produces: `Bar`, `normalize`, `resample`, `shift_months`, `percent_change`, `performance`; `load_bars(db, asset_id: int) -> list[Bar]`; operationId `getAssetCandles`, `getAssetSummary`.

- [ ] **Step 1: Test phần tính** (`test_v3_bars.py`)

```python
from datetime import date
from decimal import Decimal as D

from app.analytics.bars import Bar, normalize, performance, resample, shift_months


def close_only(day, close):
    return Bar(day, None, None, None, D(close), None)


def test_week_takes_first_open_max_high_min_low_last_close():
    [week] = resample(
        [Bar(date(2026, 1, 5), D(10), D(12), D(9), D(11), 100), Bar(date(2026, 1, 6), D(11), D(15), D(10), D(14), 200)],
        "week",
    )
    assert (week.open, week.high, week.low, week.close, week.volume) == (D(10), D(15), D(9), D(14), 300)


def test_normalize_widens_high_when_close_was_corrected():
    assert normalize(Bar(date(2026, 1, 5), D(10), D(12), D(9), D(13), 1)).high == D(13)


def test_close_only_rows_stay_null():
    for interval in ("day", "month"):
        assert resample([close_only(date(2026, 1, 5), 11)], interval)[0].open is None


def test_performance():
    assert performance([close_only(date(2026, 1, 5), 11)])["1Y"] is None
    two = [close_only(date(2026, 1, 2), 100), close_only(date(2026, 1, 12), 110)]
    assert performance(two)["1W"] == D("10.00")


def test_shift_months_clamps_to_month_end():
    assert shift_months(date(2026, 3, 31), 1) == date(2026, 2, 28)
```

- [ ] **Step 2: Test API** (`test_v3_market_api_pg.py`)

```python
from datetime import date

import pytest
from sqlalchemy import select

from app.db.models import Asset
from app.market_data.synthetic import seed_market_history
from app.services.markets import seed_market_demo
from tests.conftest import PASSWORD_A, START
from tests.contract import assert_matches_contract
from tests.helpers import register_and_login

pytestmark = pytest.mark.postgres


@pytest.fixture
def msa(db_session) -> int:
    seed_market_demo(db_session, now=START)
    seed_market_history(db_session, start=date(2025, 1, 6))
    db_session.commit()
    return db_session.scalar(select(Asset.id).where(Asset.symbol == "MSA"))


@pytest.fixture
def client(new_client):
    c = new_client()
    register_and_login(c, "v3.market@example.com", PASSWORD_A)
    return c


def test_candles_require_login(new_client, msa):
    assert new_client().get(f"/api/v1/assets/{msa}/candles").status_code == 401


def test_unknown_asset_is_404(client, msa):
    response = client.get("/api/v1/assets/999999/candles")
    assert response.status_code == 404
    assert_matches_contract("getAssetCandles", 404, response.json())


def test_candles_are_ascending_and_marked_simulated(client, msa):
    response = client.get(f"/api/v1/assets/{msa}/candles?range=1Y")
    body = response.json()
    assert response.status_code == 200
    assert_matches_contract("getAssetCandles", 200, body)
    days = [bar["date"] for bar in body["bars"]]
    assert len(days) > 200 and days == sorted(days) and body["is_simulated"] is True


def test_bad_range_is_422(client, msa):
    assert client.get(f"/api/v1/assets/{msa}/candles?range=9Y").status_code == 422


def test_summary_has_all_periods(client, msa):
    body = client.get(f"/api/v1/assets/{msa}/summary").json()
    assert_matches_contract("getAssetSummary", 200, body)
    assert set(body["performance"]) == {"1W", "1M", "3M", "6M", "YTD", "1Y"}
    assert body["performance"]["1Y"] is not None and body["avg_volume_30"] > 0
```

- [ ] **Step 3: Chạy** hai tệp → FAIL.

- [ ] **Step 4: Viết `analytics/bars.py`**

```python
"""Nến giá: chuẩn hóa, gộp theo tuần hoặc tháng, hiệu suất theo kỳ. Thuần tính toán, không đụng database."""

from __future__ import annotations

from calendar import monthrange
from collections.abc import Sequence
from dataclasses import dataclass, replace
from datetime import date, timedelta
from decimal import ROUND_HALF_UP, Decimal

INTERVALS = ("day", "week", "month")
PERIOD_KEYS = ("1W", "1M", "3M", "6M", "YTD", "1Y")


@dataclass(frozen=True, slots=True)
class Bar:
    day: date
    open: Decimal | None
    high: Decimal | None
    low: Decimal | None
    close: Decimal
    volume: int | None


def normalize(bar: Bar) -> Bar:
    """Giá đóng có thể được đồng bộ sửa sau khi đã có OHLC: nới high/low cho bao trùm open và close."""
    if bar.open is None or bar.high is None or bar.low is None:
        return replace(bar, open=None, high=None, low=None)
    return replace(bar, high=max(bar.high, bar.open, bar.close), low=min(bar.low, bar.open, bar.close))


def resample(bars: Sequence[Bar], interval: str) -> list[Bar]:
    """`bars` tăng dần theo ngày. Tuần là tuần ISO; ngày của nến gộp là ngày cuối cùng trong nhóm."""
    if interval not in INTERVALS:
        raise ValueError(f"interval không hỗ trợ: {interval}")
    if interval == "day":
        return list(bars)
    groups: dict[tuple[int, int], list[Bar]] = {}
    for bar in bars:
        iso = bar.day.isocalendar()
        key = (iso.year, iso.week) if interval == "week" else (bar.day.year, bar.day.month)
        groups.setdefault(key, []).append(bar)
    return [_merge(group) for group in groups.values()]


def _merge(group: list[Bar]) -> Bar:
    first, last = group[0], group[-1]
    volumes = [bar.volume for bar in group if bar.volume is not None]
    has_ohlc = any(bar.open is not None for bar in group)
    return Bar(
        day=last.day,
        open=(first.open if first.open is not None else first.close) if has_ohlc else None,
        high=max(bar.high if bar.high is not None else bar.close for bar in group) if has_ohlc else None,
        low=min(bar.low if bar.low is not None else bar.close for bar in group) if has_ohlc else None,
        close=last.close,
        volume=sum(volumes) if volumes else None,
    )


def shift_months(day: date, months: int) -> date:
    """Lùi `months` tháng; ngày 31 lùi về tháng ngắn thì lấy ngày cuối tháng."""
    year, month = divmod(day.year * 12 + day.month - 1 - months, 12)
    return date(year, month + 1, min(day.day, monthrange(year, month + 1)[1]))


def percent_change(now: Decimal, then: Decimal | None) -> Decimal | None:
    if then is None or then == 0:
        return None
    return ((now / then - 1) * 100).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)


def performance(bars: Sequence[Bar]) -> dict[str, Decimal | None]:
    """% thay đổi của giá đóng cuối so với giá đóng gần nhất tại hoặc trước mốc của mỗi kỳ."""
    if not bars:
        return dict.fromkeys(PERIOD_KEYS)
    last = bars[-1]
    targets = {
        "1W": last.day - timedelta(days=7),
        "1M": shift_months(last.day, 1),
        "3M": shift_months(last.day, 3),
        "6M": shift_months(last.day, 6),
        "YTD": date(last.day.year - 1, 12, 31),
        "1Y": shift_months(last.day, 12),
    }
    result: dict[str, Decimal | None] = {}
    for key in PERIOD_KEYS:
        then = next((bar.close for bar in reversed(bars) if bar.day <= targets[key]), None)
        result[key] = percent_change(last.close, then)
    return result
```

- [ ] **Step 5: Viết `schemas/market.py` và `services/market.py`**

```python
# schemas/market.py
from __future__ import annotations

import datetime as dt
from typing import Literal

from pydantic import BaseModel

Range = Literal["1M", "3M", "6M", "1Y", "ALL"]
Interval = Literal["day", "week", "month"]


class CandleOut(BaseModel):
    date: dt.date
    open: str | None
    high: str | None
    low: str | None
    close: str
    volume: int | None


class CandleSeriesOut(BaseModel):
    asset_id: str
    symbol: str
    currency: Literal["USD", "VND"]
    interval: Interval
    range: Range
    price_source: str | None
    is_simulated: bool
    bars: list[CandleOut]


class AssetSummaryOut(BaseModel):
    asset_id: str
    symbol: str
    name: str
    exchange: str
    currency: Literal["USD", "VND"]
    last_date: dt.date | None
    last_close: str | None
    change_percent: str | None
    volume: int | None
    avg_volume_30: int | None
    performance: dict[str, str | None]
    is_simulated: bool
```

```python
# services/market.py
"""Đọc giá của một mã và ráp thành nến, tóm tắt (v3)."""

from __future__ import annotations

from decimal import Decimal

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.analytics.bars import Bar, normalize, percent_change, performance, resample, shift_months
from app.core.errors import ApiError
from app.db.models import Asset, PriceHistory
from app.schemas.market import AssetSummaryOut, CandleOut, CandleSeriesOut
from app.services.analytics import price_text

RANGE_MONTHS = {"1M": 1, "3M": 3, "6M": 6, "1Y": 12}


def get_asset(db: Session, asset_id: str) -> Asset:
    asset = db.get(Asset, int(asset_id)) if asset_id.isdigit() and len(asset_id) <= 18 else None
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
```

- [ ] **Step 6: Viết `api/v1/market.py`** và thêm `api_router.include_router(market.router)` vào cuối `router.py`.

```python
"""Dữ liệu thị trường theo mã (v3). Chỉ đọc, mọi người dùng đã đăng nhập đều xem được."""

from __future__ import annotations

from typing import Annotated

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.api.deps import CurrentAuth
from app.db.session import get_db
from app.schemas.errors import error_response
from app.schemas.market import AssetSummaryOut, CandleSeriesOut, Interval, Range
from app.services import market as market_service

router = APIRouter(prefix="/assets/{asset_id}", tags=["market"])
DbSession = Annotated[Session, Depends(get_db)]
RESPONSES = {
    401: error_response("Chưa đăng nhập hoặc phiên hết hạn."),
    404: error_response("Không tìm thấy mã."),
    422: error_response("Tham số không hợp lệ."),
}


@router.get("/candles", response_model=CandleSeriesOut, operation_id="getAssetCandles", responses=RESPONSES)
def get_candles(
    asset_id: str,
    auth: CurrentAuth,
    db: DbSession,
    range_code: Annotated[Range, Query(alias="range")] = "3M",
    interval: Interval = "day",
) -> CandleSeriesOut:
    asset = market_service.get_asset(db, asset_id)
    return market_service.candles(db, asset, range_code=range_code, interval=interval)


@router.get("/summary", response_model=AssetSummaryOut, operation_id="getAssetSummary", responses=RESPONSES)
def get_summary(asset_id: str, auth: CurrentAuth, db: DbSession) -> AssetSummaryOut:
    return market_service.summary(db, market_service.get_asset(db, asset_id))
```

- [ ] **Step 7: Khai hợp đồng.** Trong `openapi.yaml` thêm hai đường dẫn `/api/v1/assets/{asset_id}/candles` và `/api/v1/assets/{asset_id}/summary`, theo đúng khuôn của `/api/v1/assets` (dòng 609): `tags`, `operationId`, `summary`, `x-status: implemented`, `x-task: V3`, `security: cookieAuth`, tham số, và mã 200, 401, 404, 422 (ba mã lỗi chép cách khai của một đường dẫn có đủ chúng). Thêm vào `components.schemas` hai schema `CandleSeries` và `AssetSummary` có đúng các trường ở Step 5; trường cho phép null khai `type: [string, 'null']`, mọi trường nằm trong `required`.

`docs/hop-dong/mau/v3.json`:

```json
{
  "mo_ta": "Ví dụ JSON cho bản mở rộng v3.",
  "examples": [
    {
      "name": "getAssetCandles · thành công",
      "operationId": "getAssetCandles",
      "status": 200,
      "response": {
        "asset_id": "5", "symbol": "MSA", "currency": "VND", "interval": "day", "range": "1M",
        "price_source": "fixture", "is_simulated": true,
        "bars": [{ "date": "2026-10-13", "open": "9950", "high": "10120", "low": "9900", "close": "10000", "volume": 1500000 }]
      }
    },
    {
      "name": "getAssetSummary · thành công",
      "operationId": "getAssetSummary",
      "status": 200,
      "response": {
        "asset_id": "5", "symbol": "MSA", "name": "Mã mô phỏng A", "exchange": "XSTC", "currency": "VND",
        "last_date": "2026-10-13", "last_close": "10000", "change_percent": "0.50", "volume": 1500000,
        "avg_volume_30": 1400000,
        "performance": { "1W": "1.20", "1M": "-0.80", "3M": "4.10", "6M": null, "YTD": null, "1Y": null },
        "is_simulated": true
      }
    }
  ]
}
```

Giá trong ví dụ phải theo định dạng `price_text` thật; nếu lệnh kiểm báo lệch, sửa ví dụ theo phản hồi thật.

- [ ] **Step 8: Chạy**

```powershell
uv run --locked pytest -q tests/test_v3_bars.py tests/test_v3_market_api_pg.py
```

```powershell
uv run --locked --with pyyaml --with openapi-spec-validator --with jsonschema python ../docs/hop-dong/kiem_tra_mau.py
```

Expected: PASS; lệnh hợp đồng thoát 0.

- [ ] **Step 9: Commit** `feat(v3): API nến và tóm tắt mã`.

---

### Task 5: Trang Thị trường

**Diễn giải.** Ghép tất cả lên màn hình. Mở mục "Thị trường", trang tự chọn mã đầu tiên trong danh sách theo dõi. Nếu danh mục đang chọn từng mua bán mã đó, biểu đồ có mũi tên tại ngày giao dịch và đường ngang ở giá vốn.

**Files:**
- Create: `frontend/src/api/market.ts`, `src/v2/market/{market-model.ts,market-model.test.ts,PriceChart.tsx,SymbolPanel.tsx,MarketPage.tsx,market.css}`
- Modify: `package.json`, `src/v2/App.tsx`, `src/v2/App.test.tsx`, `src/v2/components/icons.tsx`, `src/v2/watchlist/WatchlistView.tsx`

**Interfaces:**
- Consumes: `getAssetCandles`, `getAssetSummary` (Task 4); `getAssets`, `getWatchlists`, `getAllTransactions`, `getHoldings` (đã có).
- Produces: `marketHash(assetId, portfolioId, tab?)`, `parseMarketHash(hash)`; `<MarketPage hash={string} portfolioId={string | null} />`.

- [ ] **Step 1: Cài thư viện** trong `frontend/`: `npm install lightweight-charts`

- [ ] **Step 2: Viết test** `market-model.test.ts`

```ts
import { describe, expect, it } from "vitest";
import { averageCost, marketHash, movingAverage, parseMarketHash, snapToBars, toChartSeries, tradeMarkers } from "./market-model";

const aapl = { id: "1", symbol: "AAPL", exchange: "XNAS" };
const v2Buy = { type: "buy", asset_id: "1", symbol: "AAPL", trade_date: "2026-10-13", quantity: "10", price: "100" };
const v1Sell = { type: "sell", symbol: "AAPL", trade_date: "2026-10-12", quantity: "2", price: "101" };
const otherAsset = { type: "buy", asset_id: "9", symbol: "AAPL", trade_date: "2026-10-13", quantity: "1", price: "1" };
const deposit = { type: "deposit", symbol: null, trade_date: "2026-10-13", quantity: null, price: null };

describe("market-model", () => {
  it("vẽ nến phẳng khi chỉ có giá đóng", () => {
    const series = toChartSeries([{ date: "2026-10-13", open: null, high: null, low: null, close: "100", volume: null }]);
    expect(series.candles[0]).toEqual({ time: "2026-10-13", open: 100, high: 100, low: 100, close: 100 });
    expect(series.volumes).toEqual([]);
  });
  it("MA chưa đủ phiên thì null", () => expect(movingAverage([1, 2, 3], 2)).toEqual([null, 1.5, 2.5]));
  it("đánh dấu cả giao dịch kiểu cũ và kiểu mới, đúng mã", () => {
    expect(tradeMarkers([v2Buy, v1Sell, otherAsset, deposit], aapl).map((m) => [m.time, m.side])).toEqual([
      ["2026-10-12", "sell"],
      ["2026-10-13", "buy"],
    ]);
  });
  it("dời dấu về nến kế tiếp, bỏ dấu ngoài khoảng xem", () => {
    const markers = tradeMarkers([v2Buy], aapl);
    expect(snapToBars(markers, ["2026-10-09", "2026-10-16"])[0].time).toBe("2026-10-16");
    expect(snapToBars(markers, ["2026-11-01"])).toEqual([]);
  });
  it("giá vốn lấy từ vị thế của đúng mã", () => {
    expect(averageCost([{ symbol: "AAPL", average_cost: "99.5" }], aapl)).toBe(99.5);
    expect(averageCost([], aapl)).toBeNull();
  });
  it("đọc và ghi địa chỉ trang", () => {
    expect(parseMarketHash("#/ma?a=3")).toEqual({ assetId: "3", tab: "tong-quan" });
    expect(parseMarketHash("#/ma")).toEqual({ assetId: null, tab: "tong-quan" });
    expect(marketHash("3", "abc")).toBe("#/ma?a=3&tab=tong-quan&p=abc");
  });
});
```

Chạy `npm test -- market-model` → FAIL.

- [ ] **Step 3: Viết `market-model.ts`**

```ts
export interface CandleBar {
  date: string;
  open: string | null;
  high: string | null;
  low: string | null;
  close: string;
  volume: number | null;
}

/** Dòng thiếu giá mở/cao/thấp vẽ thành nến phẳng tại giá đóng; thiếu khối lượng thì không vẽ cột. */
export function toChartSeries(bars: readonly CandleBar[]) {
  const candles = bars.map((bar) => {
    const close = Number(bar.close);
    const value = (text: string | null) => (text === null ? close : Number(text));
    return { time: bar.date, open: value(bar.open), high: value(bar.high), low: value(bar.low), close };
  });
  const volumes = bars.flatMap((bar, i) =>
    bar.volume === null ? [] : [{ time: bar.date, value: bar.volume, up: candles[i].close >= candles[i].open }],
  );
  return { candles, volumes };
}

export function movingAverage(values: readonly number[], n: number): (number | null)[] {
  let sum = 0;
  return values.map((value, i) => {
    sum += value;
    if (i >= n) sum -= values[i - n];
    return i >= n - 1 ? sum / n : null;
  });
}

export interface MarketAsset {
  id: string;
  symbol: string;
  exchange: string;
}

/** Danh mục kiểu cũ trả giao dịch chỉ có `symbol`; danh mục v2 có thêm `asset_id` và `exchange_mic`. */
export interface TradeRow {
  type: string;
  trade_date: string;
  quantity: string | null;
  price: string | null;
  symbol?: string | null;
  asset_id?: string | null;
  exchange_mic?: string | null;
}

export interface TradeMarker {
  time: string;
  side: "buy" | "sell";
  quantity: string;
  price: string;
}

export function isSameAsset(row: TradeRow, asset: MarketAsset): boolean {
  if (row.asset_id) return row.asset_id === asset.id;
  if (row.symbol !== asset.symbol) return false;
  return !row.exchange_mic || row.exchange_mic === asset.exchange;
}

export function tradeMarkers(rows: readonly TradeRow[], asset: MarketAsset): TradeMarker[] {
  return rows
    .flatMap((row): TradeMarker[] =>
      (row.type === "buy" || row.type === "sell") && row.quantity !== null && row.price !== null && isSameAsset(row, asset)
        ? [{ time: row.trade_date, side: row.type, quantity: row.quantity, price: row.price }]
        : [],
    )
    .sort((a, b) => a.time.localeCompare(b.time));
}

/** Dời dấu về nến đầu tiên có ngày >= ngày giao dịch (nghỉ lễ, nến tuần). Ngoài khoảng đang xem thì bỏ. */
export function snapToBars(markers: readonly TradeMarker[], barDates: readonly string[]): TradeMarker[] {
  return markers.flatMap((marker) => {
    if (barDates.length === 0 || marker.time < barDates[0]) return [];
    const time = barDates.find((day) => day >= marker.time);
    return time === undefined ? [] : [{ ...marker, time }];
  });
}

export function averageCost(
  positions: readonly { symbol: string; exchange?: string; average_cost: string }[],
  asset: MarketAsset,
): number | null {
  const found = positions.find((p) => p.symbol === asset.symbol && (!p.exchange || p.exchange === asset.exchange));
  return found ? Number(found.average_cost) : null;
}

export const MARKET_TABS = ["tong-quan", "tin-tuc", "ky-thuat", "mua-vu", "lich"] as const;
export type MarketTab = (typeof MARKET_TABS)[number];

export function parseMarketHash(hash: string): { assetId: string | null; tab: MarketTab } {
  const query = new URLSearchParams(hash.split("?")[1] ?? "");
  const tab = MARKET_TABS.find((item) => item === query.get("tab")) ?? "tong-quan";
  return { assetId: query.get("a"), tab };
}

export function marketHash(assetId: string, portfolioId: string | null, tab: MarketTab = "tong-quan"): string {
  const query = new URLSearchParams({ a: assetId, tab });
  if (portfolioId !== null) query.set("p", portfolioId);
  return `#/ma?${query.toString()}`;
}
```

- [ ] **Step 4: Viết `api/market.ts`**

```ts
import type { CandleBar } from "../v2/market/market-model";
import { apiRequest } from "./client";

export type CandleRange = "1M" | "3M" | "6M" | "1Y" | "ALL";
export type CandleInterval = "day" | "week" | "month";

export interface CandleSeries {
  asset_id: string;
  symbol: string;
  currency: "USD" | "VND";
  interval: CandleInterval;
  range: CandleRange;
  price_source: string | null;
  is_simulated: boolean;
  bars: CandleBar[];
}

export interface AssetSummary {
  asset_id: string;
  symbol: string;
  name: string;
  exchange: string;
  currency: "USD" | "VND";
  last_date: string | null;
  last_close: string | null;
  change_percent: string | null;
  volume: number | null;
  avg_volume_30: number | null;
  performance: Record<"1W" | "1M" | "3M" | "6M" | "YTD" | "1Y", string | null>;
  is_simulated: boolean;
}

export function getCandles(assetId: string, range: CandleRange, interval: CandleInterval, signal?: AbortSignal) {
  const query = new URLSearchParams({ range, interval });
  return apiRequest<CandleSeries>(`/assets/${encodeURIComponent(assetId)}/candles?${query}`, { signal });
}

export function getAssetSummary(assetId: string, signal?: AbortSignal) {
  return apiRequest<AssetSummary>(`/assets/${encodeURIComponent(assetId)}/summary`, { signal });
}
```

- [ ] **Step 5: Viết `PriceChart.tsx`** (API theo lightweight-charts v5; nếu bản cài khác, `npm run build` sẽ báo lỗi kiểu, sửa theo tài liệu của đúng bản đó)

```tsx
import { useEffect, useRef } from "react";
import { CandlestickSeries, createChart, createSeriesMarkers, HistogramSeries, LineSeries, LineStyle } from "lightweight-charts";
import { movingAverage, snapToBars, toChartSeries, type CandleBar, type TradeMarker } from "./market-model";

const UP = "#00a888";
const DOWN = "#ec4647";

export function PriceChart(props: {
  bars: CandleBar[];
  mode: "candle" | "line";
  showMa: boolean;
  markers: TradeMarker[];
  avgCost: number | null;
  onHover: (date: string | null) => void;
}) {
  const { bars, mode, showMa, markers, avgCost, onHover } = props;
  const host = useRef<HTMLDivElement>(null);

  useEffect(() => {
    const element = host.current;
    if (!element || bars.length === 0) return;
    const chart = createChart(element, {
      autoSize: true,
      layout: { background: { color: "transparent" }, textColor: getComputedStyle(element).color },
      grid: { vertLines: { visible: false }, horzLines: { color: "rgba(128,128,128,0.2)" } },
    });
    const { candles, volumes } = toChartSeries(bars);

    let main;
    if (mode === "candle") {
      const series = chart.addSeries(CandlestickSeries, {
        upColor: UP, downColor: DOWN, wickUpColor: UP, wickDownColor: DOWN, borderVisible: false,
      });
      series.setData(candles);
      main = series;
    } else {
      const series = chart.addSeries(LineSeries, { color: "#257de0", lineWidth: 2 });
      series.setData(candles.map((c) => ({ time: c.time, value: c.close })));
      main = series;
    }

    const volume = chart.addSeries(HistogramSeries, {
      priceScaleId: "volume", priceFormat: { type: "volume" }, lastValueVisible: false, priceLineVisible: false,
    });
    volume.setData(volumes.map((v) => ({ time: v.time, value: v.value, color: v.up ? "rgba(0,168,136,0.4)" : "rgba(236,70,71,0.4)" })));
    chart.priceScale("volume").applyOptions({ scaleMargins: { top: 0.8, bottom: 0 } });

    if (showMa) {
      const average = movingAverage(candles.map((c) => c.close), 20);
      chart.addSeries(LineSeries, { color: "#f47230", lineWidth: 1, priceLineVisible: false })
        .setData(candles.flatMap((c, i) => (average[i] === null ? [] : [{ time: c.time, value: average[i] as number }])));
    }

    createSeriesMarkers(
      main,
      snapToBars(markers, candles.map((c) => c.time)).map((m) => ({
        time: m.time,
        position: m.side === "buy" ? ("belowBar" as const) : ("aboveBar" as const),
        shape: m.side === "buy" ? ("arrowUp" as const) : ("arrowDown" as const),
        color: m.side === "buy" ? UP : DOWN,
        text: `${m.side === "buy" ? "Mua" : "Bán"} ${m.quantity}`,
      })),
    );
    if (avgCost !== null) {
      main.createPriceLine({ price: avgCost, color: "#257de0", lineWidth: 1, lineStyle: LineStyle.Dashed, title: "Giá vốn" });
    }

    chart.subscribeCrosshairMove((param) => onHover(typeof param.time === "string" ? param.time : null));
    chart.timeScale().fitContent();
    return () => chart.remove();
  }, [bars, mode, showMa, markers, avgCost, onHover]);

  return <div ref={host} className="mk-chart" role="img" aria-label={`Biểu đồ giá, ${bars.length} nến`} />;
}
```

`market.css`: `.mk-chart { height: 360px; }`, lưới hai cột `.mk-layout { display: grid; grid-template-columns: minmax(0, 1fr) 260px; gap: 16px; }`, dưới 900px thành một cột. Màu và khoảng cách dùng token trong `v2/tokens.css`.

- [ ] **Step 6: Viết `SymbolPanel.tsx` và `MarketPage.tsx`**

`SymbolPanel` nhận `{ summary: AssetSummary | null; watched: { asset_id: string; symbol: string }[]; currentId: string; onPick: (assetId: string) => void }`, hiện danh sách theo dõi (mã đang xem được tô) và thông tin mã: khối lượng, trung bình 30 phiên, ngày của giá đóng.

`MarketPage` hành xử:

| Tình huống | Làm gì |
|---|---|
| Địa chỉ chưa có `a` | Lấy mã đầu của danh sách theo dõi đầu tiên; không có thì mã đầu của `getAssets()`; ghi vào địa chỉ bằng `marketHash` |
| Đổi mã, khoảng thời gian | Hủy yêu cầu cũ bằng `AbortController`, tải lại |
| Khoảng "Tất cả" | Gọi `interval="week"`, các khoảng khác `"day"` |
| Đang tải | `<Skeleton />` |
| Lỗi | `<ErrorState title="Không tải được dữ liệu mã" body={…} onRetry={…} />` |
| `bars` rỗng | `<EmptyState title="Mã này chưa có giá" body="Nạp lịch sử giá rồi mở lại." />` |
| Có `portfolioId` | Tải giao dịch và nắm giữ; tạo `markers` và `avgCost` bằng `useMemo` (để biểu đồ không dựng lại mỗi lần rê chuột). Lỗi ở phần này chỉ ẩn dấu, không chặn biểu đồ |
| Rê chuột | Dòng "Mở · Cao · Thấp · Đóng · KL" theo nến đang trỏ; không trỏ thì nến cuối |
| `is_simulated` | Hiện "Dữ liệu mô phỏng" |
| Tab khác "Tổng quan" | `<EmptyState title="Sắp có" body="Phần này làm ở giai đoạn 2." />` |

Trong `App.tsx`:
1. Thêm `"V3"` vào kiểu `slice`.
2. Chèn `{ id: "ma", label: "Thị trường", icon: "market", slice: "V3" },` **ngay sau** mục `nhap-sao-ke`, để bốn mục trên thanh dưới điện thoại không đổi.
3. Trong `icons.tsx` thêm `market: "M4 19h16 M5 15l4-5 3 3 6-8",`.
4. Thêm `{!adminRoute && current?.id === "ma" ? <MarketPage key={userId} hash={hash} portfolioId={selectedId} /> : null}`.
5. Sửa `selectPortfolio` để giữ mã đang xem:

```ts
    const market = parseMarketHash(hash);
    window.location.hash =
      page === "ma" && market.assetId !== null
        ? marketHash(market.assetId, portfolioId, market.tab)
        : `#/${page}${portfolioQuery(portfolioId)}`;
```

Trong `WatchlistView.tsx`, bọc tên mã bằng `<a href={marketHash(item.asset_id, null)}>`.

- [ ] **Step 7: Cập nhật `App.test.tsx`** dòng 76–91: thêm `"Thị trường"` vào danh sách nhãn và `"V3"` vào danh sách `slice`, cùng ở vị trí thứ 5.

- [ ] **Step 8: Chạy** trong `frontend/`, lần lượt: `npm test`, `npm run build`, `npm run build:v2`, `npm run check:offline`, `npm run test:e2e:typecheck`. Expected: tất cả PASS.

- [ ] **Step 9: Xem thật**

```powershell
cd C:\iprm-w\v3\deploy; docker compose -p iprm-v3 -f compose.yaml -f compose.mail.yaml -f compose.v3.yaml up -d --build --wait
```

```powershell
docker compose -p iprm-v3 -f compose.yaml -f compose.mail.yaml -f compose.v3.yaml exec -T backend python -m app.cli seed-market-history
```

Expected: in `{"inserted": …, "filled": …}` với `inserted` lớn hơn 0.

- [ ] **Step 10: Commit** `feat(v3): trang Thị trường với biểu đồ nến`, rồi push.

---

## Nghiệm thu giai đoạn 1

Chủ dự án mở `https://localhost:9443` và đánh dấu:

- [ ] Menu có mục "Thị trường", bấm vào thấy biểu đồ nến.
- [ ] Đổi 1 tháng, 3 tháng, 6 tháng, 1 năm, Tất cả: biểu đồ đổi theo.
- [ ] Bật tắt dạng đường và MA20.
- [ ] Rê chuột thấy giá mở, cao, thấp, đóng, khối lượng.
- [ ] Dải hiệu suất có số.
- [ ] Chọn mã đã mua trong danh mục: thấy mũi tên và đường giá vốn.
- [ ] Bấm mã trong danh sách theo dõi thì chuyển mã.
- [ ] Đổi danh mục thì vẫn ở mã đang xem.
- [ ] Có nhãn "Dữ liệu mô phỏng".
- [ ] Mở trên khổ điện thoại không tràn ngang.
- [ ] `https://localhost:8443` (v2) vẫn như cũ.

Kỹ thuật: CI 6/6 trên `v3/thi-truong`; `git log main -1` vẫn là `d093ed1`.

## Rủi ro và cách xử lý

| Rủi ro | Dấu hiệu | Xử lý |
|---|---|---|
| Máy thiếu RAM khi chạy hai website | Container khởi động lại liên tục | Tắt v2 tạm bằng `docker compose -p iprm-nghiemthu stop` |
| `lightweight-charts` bản mới đổi API | `npm run build` lỗi kiểu ở `PriceChart.tsx` | Sửa theo tài liệu bản đã cài; chỉ một tệp bị ảnh hưởng |
| Bộ Playwright cũ vỡ vì menu thêm mục | Chỉ lộ ở Task 14 | Giai đoạn 1 chưa chạy Playwright; ghi nhận để kiểm ở giai đoạn 3 |
| Sinh dữ liệu làm đổi số trên trang Danh mục | Số khác với v2 ở cùng ngày chốt | Lệnh không sửa giá đóng có sẵn; nếu vẫn lệch, dừng và báo |
