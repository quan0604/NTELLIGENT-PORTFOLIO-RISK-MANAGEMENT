# Màn hình Thị trường (v3) · Plan triển khai

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Thêm màn hình cho từng mã (biểu đồ nến, kỹ thuật, mùa vụ, lịch kinh tế, tin) và nối nó với danh mục (giao dịch trên biểu đồ, thử trước khi mua, cảnh báo theo chỉ báo), mà không đụng tới v2.0.

**Architecture:** Backend FastAPI thêm cột giá mở, cao, thấp, khối lượng và các engine tính toán thuần (`app/analytics/`), trả qua API mới. Frontend React thêm một trang trong giao diện v2, vẽ biểu đồ bằng `lightweight-charts`. Dữ liệu mô phỏng sinh cố định, nạp bằng lệnh CLI riêng.

**Tech Stack:** FastAPI, SQLAlchemy, Alembic, PostgreSQL 17, uv, pytest · React 19, TypeScript, Vite, Vitest, Playwright, lightweight-charts · Docker Compose, GitHub Actions.

**Spec:** `docs/superpowers/specs/2026-12-11-man-hinh-thi-truong-design.md`

## Global Constraints

- Mọi commit nằm trên **một nhánh duy nhất** `v3/thi-truong`, tạo từ tag `v2.0`. Không tạo nhánh khác, không merge vào `main`, không di chuyển tag `v2.0`.
- v3 chạy bằng compose project `iprm-v3`, cổng `9443`/`9080`, hộp thư thử `9025`, subnet `10.97.0.0/24`, ảnh `iprm-v3-*:local`. Không chạy lệnh ghi nào vào project `iprm-nghiemthu`.
- Không làm đổi kết quả v2: demo-flow v1 67/67, E1–E9 và toàn bộ test có sẵn vẫn đạt. Cột `price_history.close` giữ nguyên ý nghĩa.
- Không khuyến nghị: kết luận kỹ thuật chỉ dùng "Tăng mạnh", "Nghiêng tăng", "Trung tính", "Nghiêng giảm", "Giảm mạnh". Không dùng "Mua" hay "Bán" làm kết luận.
- Thiếu dữ liệu thì trả `null` và giao diện ghi "Chưa đủ dữ liệu". Không bịa số.
- Dữ liệu mô phỏng gắn `is_simulated = true` và giao diện hiện nhãn "Dữ liệu mô phỏng".
- Giá và tiền tính bằng `Decimal`; API trả chuỗi thập phân như quy ước hiện có.
- Mỗi route mới khai trong `docs/hop-dong/openapi.yaml` với `x-status: implemented`, có ví dụ trong `docs/hop-dong/mau/v3.json`.
- Phụ thuộc frontend mới duy nhất: `lightweight-charts`. Giữ ghi công TradingView theo giấy phép (không tắt `attributionLogo`). Không tải tài nguyên mạng lúc chạy.
- Repo công khai: không commit khóa, mật khẩu, `.env`. Trợ lý AI giữ `stub`.

## Review Focus

1. Mã chỉ có vài phiên giá → kỹ thuật và mùa vụ ghi "Chưa đủ dữ liệu", không lỗi 500. (Task 6, Task 8)
2. Dòng giá cũ của v2 chỉ có giá đóng → biểu đồ vẫn vẽ được, khối lượng để trống. (Task 4, Task 5)
3. Giá đóng bị đồng bộ sửa sau khi đã có giá cao, thấp → nến vẫn hợp lệ (cao ≥ đóng ≥ thấp). (Task 4)
4. Chạy lệnh nạp lịch sử hai lần → không nhân đôi, không đổi giá đóng có sẵn. (Task 3)
5. Thử mua quá số tiền, hoặc bán quá số đang giữ → báo lỗi rõ, sổ giao dịch không đổi. (Task 11)

---

## Ba giai đoạn

| Giai đoạn | Task | Xong thì bạn thấy | Ước lượng thô |
|---|---|---|---|
| 1 · Xem được | 1–5 | Website v3 riêng; trang mã có biểu đồ nến và dấu mua bán của bạn | 1 ngày |
| 2 · Phân tích được | 6–10 | Tab Kỹ thuật, Mùa vụ, Lịch kinh tế, Tin tức | 1 ngày |
| 3 · Khác biệt và chốt | 11–14 | Thử trước khi mua, cảnh báo theo chỉ báo, kịch bản demo | Nửa đến 1 ngày |

Ước lượng chưa được đo. Cuối mỗi giai đoạn: CI xanh, website v3 mở được, Chủ dự án xem rồi mới làm tiếp. Dừng ở cuối giai đoạn nào cũng có sản phẩm để trình bày.

**Nếu sát hạn báo cáo, cắt theo thứ tự:** (1) Task 13, cảnh báo theo chỉ báo; (2) Task 11 và 12, thử trước khi mua. Không cắt giai đoạn 1 và 2. Task 14 luôn làm, rút gọn theo phần đã có.

## Công nghệ

| Phần | Công nghệ | Tình trạng |
|---|---|---|
| Giao diện | React 19, TypeScript, Vite | Đã có |
| Biểu đồ | `lightweight-charts` (mã nguồn mở, Apache-2.0) | **Mới, phụ thuộc duy nhất thêm vào** |
| Máy chủ | Python 3.12, FastAPI, SQLAlchemy, Alembic | Đã có |
| Cơ sở dữ liệu | PostgreSQL 17 | Đã có; thêm 4 cột giá, 1 bảng sự kiện, 4 loại cảnh báo |
| Triển khai | Docker Compose, Nginx HTTPS, worker, Mailpit | Đã có |
| Kiểm thử | pytest, Vitest, Playwright, GitHub Actions | Đã có |

Không cần API bên ngoài, khóa hay phí. Dữ liệu thật (ví dụ Twelve Data, đã có sẵn bộ nối cho giá đóng) để sau.

## API

Tiền tố `/api/v1`.

| API | Dùng cho | Ai được gọi | Giai đoạn |
|---|---|---|---|
| `GET /assets/{id}/candles` | Biểu đồ nến | Đã đăng nhập | 1 |
| `GET /assets/{id}/summary` | Thông tin mã, hiệu suất | Đã đăng nhập | 1 |
| `GET /assets/{id}/technicals` | Tab Kỹ thuật | Đã đăng nhập | 2 |
| `GET /assets/{id}/seasonality` | Tab Mùa vụ | Đã đăng nhập | 2 |
| `GET /assets/{id}/news` | Tab Tin tức | Đã đăng nhập | 2 |
| `GET /economic-events` | Lịch kinh tế | Đã đăng nhập | 2 |
| `POST /portfolios/{id}/what-if` | Thử trước khi mua | Chủ danh mục, kèm CSRF | 3 |
| `/alert-rules` (đã có, thêm 4 loại) | Cảnh báo theo chỉ báo | Chủ cảnh báo, kèm CSRF khi ghi | 3 |

Dùng lại nguyên: danh sách mã, giao dịch, nắm giữ, danh sách theo dõi.

## Phân quyền

Giữ hai vai trò đang có (`user`, `admin`), không thêm vai trò mới.

| Việc | Chưa đăng nhập | Người dùng | Quản trị viên |
|---|---|---|---|
| Xem biểu đồ, kỹ thuật, mùa vụ, tin, lịch | Không (401) | Được | Được |
| Thấy giao dịch trên biểu đồ | Không | Danh mục của mình | Danh mục của mình |
| Thử trước khi mua | Không | Danh mục của mình (của người khác: 404) | Danh mục của mình |
| Tạo, sửa, xóa cảnh báo theo chỉ báo | Không | Cảnh báo của mình | Cảnh báo của mình |
| Chạy đánh giá cảnh báo ngay | Không | Không (403) | Được |
| Nạp giá lịch sử, lịch kinh tế | Không | Không | Bằng lệnh trên máy chủ |

Quản trị viên cũng không xem được danh mục của người khác.

Có thể thiết kế thêm nhưng **chưa nằm trong plan**: màn hình cho quản trị viên nhập, sửa sự kiện kinh tế; tải tệp CSV giá lên qua web. Mỗi việc là thêm khoảng một task.

## Một nhánh duy nhất hoạt động thế nào

```
main ──●  tag v2.0  (đóng băng, là bản dự phòng)
        \
         ●──●──●──●──●──►  v3/thi-truong  (mọi việc nằm ở đây)
```

- Task làm **lần lượt**, mỗi task vài commit, push lên cùng nhánh. Không có hai người sửa cùng lúc.
- CI chạy trên mỗi lần push vào nhánh này (Task 1 bật). Mỗi task kiểm bằng test của nó; CI đầy đủ phải xanh ở cuối mỗi giai đoạn, không chờ sau từng task.
- Muốn quay về v2: tắt v3, bật v2. Không phải hoàn tác gì.

## Tệp sẽ tạo và sửa

| Nơi | Tệp | Việc |
|---|---|---|
| `backend/app/analytics/` | `bars.py`, `indicators.py`, `seasonality.py`, `what_if.py` (mới) | Tính toán thuần, không đụng database |
| `backend/app/market_data/` | `synthetic.py` (mới), `csv_importer.py` | Sinh dữ liệu mô phỏng; nhập OHLCV |
| `backend/app/services/` | `market.py`, `economic_calendar.py`, `what_if.py` (mới) | Đọc database, ráp kết quả |
| `backend/app/api/v1/` | `market.py`, `economic.py`, `what_if.py` (mới), `router.py` | Route |
| `backend/app/schemas/` | `market.py`, `economic.py`, `what_if.py` (mới) | Kiểu phản hồi |
| `backend/migrations/versions/` | `0011_ohlcv.py`, `0012_economic_events.py`, `0013_alert_indicator_kinds.py` | Đổi database |
| `frontend/src/api/` | `market.ts` (mới) | Gọi API |
| `frontend/src/v2/market/` | `MarketPage.tsx`, `PriceChart.tsx`, `SymbolPanel.tsx`, `TechnicalsTab.tsx`, `SeasonalsTab.tsx`, `CalendarTab.tsx`, `NewsList.tsx`, `WhatIfCard.tsx`, `market-model.ts`, `market.css` (mới) | Giao diện |
| `frontend/src/v2/` | `App.tsx`, `pages/AlertsPage.tsx` | Thêm mục "Thị trường", loại cảnh báo mới |
| `deploy/` | `compose.v3.yaml` (mới) | Tên ảnh riêng cho v3 |

## Lệnh kiểm dùng chung

Một lần, để chạy test backend (PostgreSQL thử, tách khỏi mọi database khác):

```powershell
docker run -d --name iprm-v3-pgtest -e POSTGRES_USER=iprm -e POSTGRES_PASSWORD=iprm -e POSTGRES_DB=iprm_test -p 127.0.0.1:5439:5432 postgres:17
```

Mỗi cửa sổ lệnh, trong `C:\iprm-w\v3\backend`:

```powershell
$env:PYTHONUTF8="1"; $env:SECRET_KEY="test-only-secret-key-0123456789abcdef"; $env:DATABASE_URL="postgresql+psycopg://iprm:iprm@127.0.0.1:5439/iprm_test"; $env:DATABASE_URL_TEST=$env:DATABASE_URL; uv sync --locked --group dev
```

- Backend: `uv run --locked pytest -q tests/<tệp>`
- Hợp đồng: `uv run --locked --with pyyaml --with openapi-spec-validator --with jsonschema python ../docs/hop-dong/kiem_tra_mau.py` → thoát 0
- Frontend (trong `frontend/`): `npm test`, `npm run build`, `npm run check:offline`

---

# Giai đoạn 1 · Xem được

**Bản chi tiết:** [2026-12-11-giai-doan-1-chi-tiet.md](2026-12-11-giai-doan-1-chi-tiet.md). Chỗ nào khác với phần tóm tắt dưới đây thì bản chi tiết đúng.

### Task 1: Nhánh v3 và môi trường tách biệt

**Diễn giải.** Tạo chỗ làm riêng: một nhánh mới, một thư mục mới, một website v3 chạy song song với v2 nhưng không dùng chung gì. Trước khi bắt đầu, sao lưu database của v2 cho chắc.

**Files:**
- Create: `deploy/compose.v3.yaml`, `docs/superpowers/specs/…-design.md`, `docs/superpowers/plans/…md`
- Modify: `.github/workflows/ci.yml` (khối `on:`)

**Interfaces:**
- Produces: thư mục `C:\iprm-w\v3`; lệnh dựng `docker compose -p iprm-v3 -f compose.yaml -f compose.mail.yaml -f compose.v3.yaml`.

- [ ] **Step 1: Sao lưu database v2** (stack `iprm-nghiemthu` đang chạy)

```powershell
New-Item -ItemType Directory -Force C:\iprm-w\sao-luu-v2; docker exec iprm-nghiemthu-postgres-1 pg_dump -U iprm -d iprm -Fc -f /tmp/v2.dump; docker cp iprm-nghiemthu-postgres-1:/tmp/v2.dump C:\iprm-w\sao-luu-v2\iprm-v2.dump
```

Expected: tệp `iprm-v2.dump` có dung lượng lớn hơn 0.

- [ ] **Step 2: Tạo nhánh và thư mục làm việc**

```powershell
git fetch origin --tags; git worktree add -b v3/thi-truong C:\iprm-w\v3 v2.0
```

Expected: `git -C C:\iprm-w\v3 log -1 --format=%h` in `d093ed1`.

- [ ] **Step 3: Chép spec và plan vào nhánh**, đúng đường dẫn `docs/superpowers/…`.
- [ ] **Step 4: Viết `deploy/compose.v3.yaml`** đặt `image:` cho `backend`, `migrate`, `maintenance`, `worker` thành `iprm-v3-backend:local`; `frontend` thành `iprm-v3-frontend:local`; `edge` thành `iprm-v3-edge:local`.
- [ ] **Step 5: Tạo `deploy/.env`** bằng `.\gen-secrets.ps1`, thêm bốn dòng: `EDGE_HTTP_PORT=9080`, `EDGE_HTTPS_PORT=9443`, `IPRM_API_SUBNET=10.97.0.0/24`, `MAILPIT_UI_PORT=9025`. Tệp này không commit.
- [ ] **Step 6: Cho CI chạy trên nhánh.** Trong `ci.yml`, đổi `branches: [main]` thành `branches: [main, v3/thi-truong]`.
- [ ] **Step 7: Dựng thử và kiểm hai website cùng sống**

```powershell
cd C:\iprm-w\v3\deploy; docker compose -p iprm-v3 -f compose.yaml -f compose.mail.yaml -f compose.v3.yaml up -d --build --wait
```

Expected: `https://localhost:9443/api/v1/health` và `https://localhost:8443/api/v1/health` đều trả `{"status":"ok"}`. Máy thiếu RAM thì tắt tạm v2 bằng `docker compose -p iprm-nghiemthu stop` (dữ liệu còn nguyên).

  Rồi nạp dữ liệu mẫu cho v3, chạy trong Git Bash tại `deploy/` (lệnh hỏi mật khẩu quản trị): `IPRM_COMPOSE_EXTRA=compose.v3.yaml sh demo-seed.sh -p iprm-v3 admin@example.com`

- [ ] **Step 8: Commit và push** `git push -u origin v3/thi-truong`. Expected: CI 6/6 xanh.

---

### Task 2: Database và trình nhập nhận giá mở, cao, thấp, khối lượng

**Diễn giải.** Một cây nến cần bốn giá, hiện database chỉ có một. Thêm ba cột giá và một cột khối lượng, cho phép để trống để dữ liệu cũ vẫn hợp lệ.

**Files:**
- Create: `backend/migrations/versions/0011_ohlcv.py` (`down_revision = "0010_price_rules"`)
- Modify: `backend/app/db/models.py` (`PriceHistory`), `backend/app/market_data/csv_importer.py`, `types.py`, `sql_repository.py`
- Test: `backend/tests/test_v3_ohlcv_pg.py`

**Interfaces:**
- Produces: `PriceHistory.open|high|low: Decimal | None` (Numeric(24,8)), `PriceHistory.volume: int | None` (BigInteger).
- Ràng buộc DB: giá khác null thì > 0; `high >= low`; `volume >= 0`. Không ràng buộc với `close`, vì đồng bộ giá có thể sửa `close` sau.
- CSV nhận hai header: `symbol,session_date,close,source` (cũ) hoặc `symbol,session_date,close,source,open,high,low,volume`.

- [ ] **Step 1: Test hỏng trước**: `test_old_four_column_csv_still_imports_with_null_ohlc` (nhập tệp cũ → `open is None`, `volume is None`, `close == Decimal("100.00")`); `test_eight_column_csv_stores_ohlcv` (dòng `AAPL,2026-10-13,100.00,fixture,99,101,98,1500000` → đúng bốn giá trị); `test_high_below_low_is_rejected` (`high=97,low=98` → dòng vào danh sách lỗi, không ghi).
- [ ] **Step 2:** `uv run --locked pytest -q tests/test_v3_ohlcv_pg.py` → FAIL.
- [ ] **Step 3:** Viết migration (có `downgrade` bỏ bốn cột), sửa model và trình nhập.
- [ ] **Step 4:** Chạy lại tệp test, rồi `tests/test_market_data_importer.py` → PASS.
- [ ] **Step 5:** Commit `feat(v3): price_history nhận OHLCV`.

### Task 3: Sinh ba đến năm năm giá mô phỏng

**Diễn giải.** Biểu đồ, chỉ báo và mùa vụ đều cần lịch sử dài, còn dữ liệu mẫu chỉ có vài tuần. Viết lệnh sinh giá giả nhưng **cố định** (chạy lại ra y hệt), chỉ lấp chỗ trống. Lệnh này tách riêng khỏi `demo-seed`, nên bộ kiểm v2 không bị ảnh hưởng.

**Files:**
- Create: `backend/app/market_data/synthetic.py`
- Modify: `backend/app/cli.py` (lệnh `seed-market-history`)
- Test: `backend/tests/test_v3_synthetic.py`, `backend/tests/test_v3_seed_history_pg.py`

**Interfaces:**
- Consumes: bốn cột của Task 2.
- Produces: `generate_ohlcv(symbol: str, day: date, close: Decimal) -> tuple[Decimal, Decimal, Decimal, int]` (open, high, low, volume); `walk_closes(symbol: str, days: Sequence[date], anchor: Decimal, *, backward: bool) -> list[Decimal]`; `seed_market_history(db: Session, *, start: date, end: date) -> SeedResult(inserted: int, filled: int)`.
- CLI: `python -m app.cli seed-market-history --from 2022-01-03 --to 2026-12-11`.

Quy tắc: ngày là thứ Hai đến thứ Sáu; ngày chưa có giá thì chèn (`source="fixture"`, `is_simulated=True`); dòng mô phỏng đã có thì chỉ điền cột còn trống; **không bao giờ sửa `close`** và không đụng dòng `is_simulated=False`.

- [ ] **Step 1: Test hỏng trước**

```python
def test_same_input_gives_same_bar():
    assert generate_ohlcv("AAPL", date(2026, 1, 5), Decimal("100")) == generate_ohlcv("AAPL", date(2026, 1, 5), Decimal("100"))

def test_bar_is_consistent():
    o, h, l, v = generate_ohlcv("FPT", date(2026, 1, 5), Decimal("100"))
    assert l <= min(o, Decimal("100")) and h >= max(o, Decimal("100")) and v > 0
```

và trong tệp `_pg`: `test_seed_twice_inserts_nothing_new` (lượt hai `inserted == 0` và `filled == 0`); `test_seed_never_changes_existing_close` (dòng AAPL 2026-10-13 vẫn `100.00`); `test_seed_skips_real_rows` (dòng `is_simulated=False` giữ `open is None`).

- [ ] **Step 2:** Chạy hai tệp → FAIL.
- [ ] **Step 3:** Viết `synthetic.py` dùng `random.Random(f"{symbol}:{day.isoformat()}")` và lệnh CLI.
- [ ] **Step 4:** Chạy lại → PASS.
- [ ] **Step 5:** Commit `feat(v3): lệnh sinh lịch sử giá mô phỏng`.

### Task 4: API nến và tóm tắt mã

**Diễn giải.** Mở hai đường cho giao diện lấy số: một đường trả chuỗi nến (theo ngày, tuần, tháng), một đường trả thẻ thông tin của mã (giá mới nhất, khối lượng, hiệu suất các kỳ).

**Files:**
- Create: `backend/app/analytics/bars.py`, `services/market.py`, `schemas/market.py`, `api/v1/market.py`
- Modify: `api/v1/router.py`, `docs/hop-dong/openapi.yaml`, `docs/hop-dong/mau/v3.json`
- Test: `backend/tests/test_v3_bars.py`, `backend/tests/test_v3_market_api_pg.py`

**Interfaces:**
- Produces:

```python
@dataclass(frozen=True, slots=True)
class Bar:
    day: date
    open: Decimal | None
    high: Decimal | None
    low: Decimal | None
    close: Decimal
    volume: int | None

def normalize(bar: Bar) -> Bar                      # có open/high/low thì nới high, low cho bao trùm open và close
def resample(bars: Sequence[Bar], interval: str) -> list[Bar]   # "day" | "week" (tuần ISO) | "month"
def performance(bars: Sequence[Bar]) -> dict[str, Decimal | None]  # khóa 1W,1M,3M,6M,YTD,1Y; đơn vị %
def load_bars(db: Session, asset_id: int) -> list[Bar]           # trong services/market.py, tăng dần, đã normalize
```

- `GET /api/v1/assets/{asset_id}/candles?range=1M|3M|6M|1Y|ALL&interval=day|week|month` → `{asset_id, symbol, currency, interval, range, price_source, is_simulated, bars:[{date, open, high, low, close, volume}]}`
- `GET /api/v1/assets/{asset_id}/summary` → `{asset_id, symbol, name, exchange, currency, last_date, last_close, change_percent, volume, avg_volume_30, performance:{...}, is_simulated}`
- Chưa đăng nhập 401; mã không có 404; tham số lạ 422.

- [ ] **Step 1: Test hỏng trước**

```python
def test_week_resample_takes_first_open_max_high_min_low_last_close():
    bars = [Bar(date(2026,1,5), D("10"), D("12"), D("9"), D("11"), 100),
            Bar(date(2026,1,6), D("11"), D("15"), D("10"), D("14"), 200)]
    [week] = resample(bars, "week")
    assert (week.open, week.high, week.low, week.close, week.volume) == (D("10"), D("15"), D("9"), D("14"), 300)

def test_normalize_widens_high_when_close_was_corrected():
    assert normalize(Bar(date(2026,1,5), D("10"), D("12"), D("9"), D("13"), 1)).high == D("13")

def test_close_only_rows_stay_null():
    assert resample([Bar(date(2026,1,5), None, None, None, D("11"), None)], "day")[0].open is None

def test_performance_without_a_year_of_data_is_null():
    assert performance([Bar(date(2026,1,5), None, None, None, D("11"), None)])["1Y"] is None
```

và API: `test_candles_requires_login` (401), `test_candles_unknown_asset_404`, `test_candles_returns_ascending_dates`.

- [ ] **Step 2:** Chạy → FAIL.
- [ ] **Step 3:** Viết engine, service, route; khai hợp đồng.
- [ ] **Step 4:** Chạy test và lệnh hợp đồng → PASS, thoát 0.
- [ ] **Step 5:** Commit `feat(v3): API nến và tóm tắt mã`.

### Task 5: Trang mã trên giao diện, có giao dịch của bạn

**Diễn giải.** Phần nhìn thấy đầu tiên: mục "Thị trường" trên menu, biểu đồ nến, bảng thông tin bên phải, danh sách theo dõi. Nếu bạn từng mua bán mã đó trong danh mục đang chọn, biểu đồ có dấu tại đúng ngày và một đường ngang ở giá vốn trung bình. Phần này dùng API giao dịch và nắm giữ **đã có**, không cần backend mới.

**Files:**
- Create: `frontend/src/api/market.ts`, `src/v2/market/{MarketPage,PriceChart,SymbolPanel}.tsx`, `market-model.ts`, `market.css`
- Modify: `src/v2/App.tsx` (mục `{ id: "ma", label: "Thị trường" }`), `package.json` (`lightweight-charts`), liên kết từ `watchlist/WatchlistView.tsx` và `screener/ScreenerView.tsx`
- Test: `src/v2/market/market-model.test.ts`

**Interfaces:**
- Consumes: hai API của Task 4; `getAllTransactions`, `getHoldings`, `getWatchlists`, `getAssets` trong `api/resources.ts`.
- Produces: `<PriceChart bars mode={"candle" | "line"} showMa={boolean} markers avgCost={number | null} />`; `SymbolPanel` gồm danh sách theo dõi, khối lượng so với trung bình 30 phiên và dải hiệu suất 1W đến 1Y.
- Produces: `getCandles(assetId: string, range: string, interval: string, signal?: AbortSignal)`, `getAssetSummary(assetId: string, signal?: AbortSignal)`; `toChartSeries(bars)`, `movingAverage(closes: number[], n: number): (number | null)[]`, `tradeMarkers(transactions, assetId: string)`, `parseMarketHash(hash: string): { assetId: string | null; tab: "tong-quan" | "tin-tuc" | "ky-thuat" | "mua-vu" | "lich" }`.
- Đường dẫn trang: `#/ma?a=<asset_id>&tab=<tab>`.

- [ ] **Step 1: Test hỏng trước**

```ts
it("vẽ nến phẳng khi chỉ có giá đóng", () => {
  const s = toChartSeries([{ date: "2026-10-13", open: null, high: null, low: null, close: "100", volume: null }]);
  expect(s.candles[0]).toEqual({ time: "2026-10-13", open: 100, high: 100, low: 100, close: 100 });
  expect(s.volumes).toEqual([]);
});
it("MA chưa đủ phiên thì null", () => expect(movingAverage([1, 2, 3], 2)).toEqual([null, 1.5, 2.5]));
it("chỉ đánh dấu mua bán của đúng mã", () => {
  const rows = [{ type: "buy", asset_id: "1", trade_date: "2026-10-13", quantity: "10", price: "100" },
                { type: "deposit", asset_id: null, trade_date: "2026-10-13", quantity: null, price: null }];
  expect(tradeMarkers(rows, "1")).toEqual([{ time: "2026-10-13", side: "buy", quantity: "10", price: "100" }]);
});
it("hash thiếu tab thì về tổng quan", () => expect(parseMarketHash("#/ma?a=3")).toEqual({ assetId: "3", tab: "tong-quan" }));
```

- [ ] **Step 2:** `npm test -- market-model` → FAIL.
- [ ] **Step 3:** `npm install lightweight-charts`, viết model rồi component. Trạng thái tải, rỗng, lỗi dùng `components/States.tsx`.
- [ ] **Step 4:** `npm test`, `npm run build`, `npm run check:offline` → PASS.
- [ ] **Step 5:** Dựng lại v3 rồi nạp lịch sử: `docker compose -p iprm-v3 -f compose.yaml -f compose.v3.yaml exec -T backend python -m app.cli seed-market-history --from 2022-01-03 --to 2026-12-11`. Mở `#/ma`: thấy nến, đổi được khoảng thời gian, nến sang đường, bật tắt MA20, dải hiệu suất có số, danh mục demo có dấu mua và đường giá vốn.
- [ ] **Step 6:** Commit `feat(v3): trang Thị trường với biểu đồ nến`.

---

# Giai đoạn 2 · Phân tích được

**Bản chi tiết:** [2026-12-11-giai-doan-2-chi-tiet.md](2026-12-11-giai-doan-2-chi-tiet.md). Chỗ nào khác với phần tóm tắt dưới đây thì bản chi tiết đúng.

### Task 6: Bộ tính chỉ báo kỹ thuật

**Diễn giải.** Phần toán: từ chuỗi giá tính ra 14 chỉ báo, mỗi chỉ báo "bỏ phiếu" tăng, giảm hoặc trung tính, rồi gộp thành nhãn. Quy tắc bỏ phiếu và ngưỡng nhãn ở mục 7 của spec.

**Files:**
- Create: `backend/app/analytics/indicators.py`
- Test: `backend/tests/test_v3_indicators.py`

**Interfaces:**
- Consumes: `Bar` (Task 4).
- Produces: `sma(values, n) -> Decimal | None`, `ema(values, n) -> Decimal | None` (khởi đầu bằng SMA n phiên đầu), `rsi(values, n=14) -> Decimal | None` (làm mượt Wilder), `macd(values) -> tuple[Decimal, Decimal] | None`, `momentum(values, n=10) -> Decimal | None`, `stochastic_k(bars, n=14) -> Decimal | None`, `label_for(up: int, neutral: int, down: int) -> str | None`, `technical_summary(bars) -> TechnicalSummary(indicators, oscillators, moving_averages, overall, up_volume_share)`; `Gauge(up, neutral, down, label)`.

- [ ] **Step 1: Test hỏng trước**

```python
UP = [D(i) for i in range(1, 31)]

def test_sma():            assert sma([D(1),D(2),D(3),D(4),D(5)], 5) == D(3)
def test_sma_too_short():  assert sma([D(1),D(2)], 5) is None
def test_rsi_extremes():
    assert rsi(UP) == D(100)
    assert rsi(list(reversed(UP))) == D(0)
def test_momentum():       assert momentum([D(i) for i in range(1, 12)], 10) == D(10)
def test_labels():
    assert label_for(4, 9, 13) == "Nghiêng giảm"
    assert label_for(14, 0, 0) == "Tăng mạnh"
    assert label_for(0, 14, 0) == "Trung tính"
    assert label_for(1, 0, 1) is None          # dưới 3 chỉ báo
def test_short_history_has_no_label_and_does_not_crash():
    result = technical_summary([Bar(date(2026,1,d), None, None, None, D(d), None) for d in range(1, 3)])
    assert result.overall.label is None and result.up_volume_share is None
```

- [ ] **Step 2:** Chạy → FAIL.
- [ ] **Step 3:** Viết engine. Nến thiếu giá cao, thấp thì Stochastic dùng giá đóng thay. `up_volume_share` = tổng khối lượng các nến đóng > mở chia tổng khối lượng, 20 nến cuối.
- [ ] **Step 4:** Chạy → PASS.
- [ ] **Step 5:** Commit `feat(v3): engine chỉ báo kỹ thuật`.

### Task 7: API và tab Kỹ thuật

**Diễn giải.** Đưa kết quả Task 6 lên màn hình: ba đồng hồ, bảng chỉ báo kèm một câu "nghĩa là gì", thanh tỷ lệ khối lượng, nút đổi ngày, tuần, tháng. Dưới cùng ghi rõ đây không phải khuyến nghị.

**Files:**
- Modify: `api/v1/market.py`, `services/market.py`, `schemas/market.py`, `openapi.yaml`, `mau/v3.json`, `frontend/src/api/market.ts`
- Create: `frontend/src/v2/market/TechnicalsTab.tsx`
- Test: `backend/tests/test_v3_market_api_pg.py`, `market-model.test.ts`

**Interfaces:**
- `GET /api/v1/assets/{asset_id}/technicals?interval=day|week|month` → `{asset_id, interval, as_of, indicators:[{key, label, group:"oscillator"|"moving_average", value, vote:"up"|"down"|"neutral"|null}], oscillators:Gauge, moving_averages:Gauge, overall:Gauge, up_volume_share, is_simulated}`
- Produces: `needleAngle(gauge): number | null` trong `market-model.ts` = `90 + 90 × (up − down) / (up + neutral + down)`; `label === null` thì trả `null`.

- [ ] **Step 1:** Test: API 200 có đủ 14 chỉ báo; thân phản hồi không chứa chuỗi `"Mua"` hay `"Bán"`; `needleAngle({up:0,neutral:14,down:0,label:"Trung tính"}) === 90`; `needleAngle({up:0,neutral:0,down:0,label:null}) === null`.
- [ ] **Step 2:** Chạy → FAIL. **Step 3:** Viết route và tab.
- [ ] **Step 4:** Test, hợp đồng, `npm run build` → PASS.
- [ ] **Step 5:** Commit `feat(v3): tab Kỹ thuật`.

### Task 8: Mùa vụ

**Diễn giải.** Chồng ba năm lên một trục tháng 1 đến 12 để xem quy luật lặp lại, kèm bảng ô màu từng tháng.

**Files:**
- Create: `backend/app/analytics/seasonality.py`, `frontend/src/v2/market/SeasonalsTab.tsx`
- Modify: các tệp API và hợp đồng như Task 7
- Test: `backend/tests/test_v3_seasonality.py`

**Interfaces:**
- Produces: `seasonality(bars: Sequence[Bar], years: int = 3) -> Seasonality(years: list[YearSeries(year, points: list[tuple[date, Decimal]], monthly: list[Decimal | None])], positive: list[tuple[int, int]])` (`monthly` đúng 12 phần tử, `positive[i]` = (số năm tăng, số năm có số)).
- `GET /api/v1/assets/{asset_id}/seasonality?years=1..5`

- [ ] **Step 1: Test hỏng trước**

```python
def bar(d, c): return Bar(d, None, None, None, D(c), None)

def test_january_change_is_against_previous_year_close():
    s = seasonality([bar(date(2023,12,29), "100"), bar(date(2024,1,31), "110")], years=1)
    assert s.years[0].monthly[0] == D("10")
    assert s.years[0].monthly[1] is None
    assert s.positive[0] == (1, 1)

def test_no_data_gives_empty_result():
    assert seasonality([], years=3).years == []
```

- [ ] **Step 2:** Chạy → FAIL. **Step 3:** Viết engine, route, tab (SVG như hình minh họa; mỗi năm một màu và một kiểu nét; bấm để ẩn hiện).
- [ ] **Step 4:** Test, hợp đồng, build → PASS.
- [ ] **Step 5:** Commit `feat(v3): tab Mùa vụ`.

---

### Task 9: Backend lịch kinh tế

**Diễn giải.** Bảng sự kiện mới. Số "thực tế" lưu sẵn nhưng máy chủ **giấu cho tới giờ công bố**, nên giao diện tự "cập nhật" đúng như thật. Dữ liệu mẫu đặt giờ tính từ lúc nạp, để lúc demo luôn có sự kiện sắp công bố trong vài phút.

**Files:**
- Create: `migrations/versions/0012_economic_events.py`, `services/economic_calendar.py`, `schemas/economic.py`, `api/v1/economic.py`, `market_data/data/economic_events_demo.json`
- Modify: `db/models.py`, `cli.py` (`seed-economic-events`), `router.py`, hợp đồng
- Test: `backend/tests/test_v3_economic_pg.py`

**Interfaces:**
- Bảng `economic_events(id, code, country CHAR(2), title, importance SMALLINT 1..3, release_at TIMESTAMPTZ, unit, previous, forecast, actual NUMERIC(24,8), is_simulated)`, duy nhất `(code, release_at)`.
- Fixture mỗi dòng có `offset_minutes` (âm là đã công bố); gồm ít nhất một sự kiện `offset_minutes = 3`.
- CLI `python -m app.cli seed-economic-events` (chạy lại thì thay bộ mô phỏng cũ).
- `GET /api/v1/economic-events?days_back=7&days_ahead=14&min_importance=1` → `{items:[{id, release_at, country, importance, title, unit, previous, forecast, actual, released, surprise:"above"|"below"|"inline"|null, is_simulated}]}`

- [ ] **Step 1:** Test dùng fixture `clock`: một sự kiện `release_at = now + 1 giờ`, `forecast=3.0`, `actual=3.3` → `actual is None, released is False, surprise is None`; chỉnh đồng hồ qua giờ đó → `actual == "3.3"`, `surprise == "above"`. Thêm: `min_importance=3` loại sự kiện mức 1; nạp hai lần không nhân đôi.
- [ ] **Step 2:** Chạy → FAIL. **Step 3:** Viết migration, service, route, lệnh nạp.
- [ ] **Step 4:** Test và hợp đồng → PASS.
- [ ] **Step 5:** Commit `feat(v3): lịch kinh tế`.

### Task 10: Tab Lịch kinh tế và tab Tin tức

**Diễn giải.** Hai tab còn lại. Lịch tự tải lại mỗi 60 giây và tô dòng vừa công bố. Tin lấy từ bảng tin đã có, lọc theo mã.

**Files:**
- Create: `frontend/src/v2/market/{CalendarTab,NewsList}.tsx`
- Modify: `api/v1/market.py`, `services/market.py`, hợp đồng, `src/api/market.ts`
- Test: `test_v3_market_api_pg.py`, `market-model.test.ts`

**Interfaces:**
- `GET /api/v1/assets/{asset_id}/news?limit=20` → `{items:[{id, title, source, published_at, excerpt, is_simulated}]}`, mới nhất trước.
- Produces: `surpriseText(event): string` trả `"▲ cao hơn dự báo"`, `"▼ thấp hơn dự báo"`, `"● đúng dự báo"`, hoặc `""`.

- [ ] **Step 1:** Test: tin của mã khác không xuất hiện; mã không có tin trả `items: []`; ba giá trị của `surpriseText` và trường hợp chưa công bố trả `""`.
- [ ] **Step 2:** Chạy → FAIL. **Step 3:** Viết route và hai component; danh sách rỗng có câu giải thích.
- [ ] **Step 4:** Test, hợp đồng, build → PASS.
- [ ] **Step 5:** Commit `feat(v3): tab Lịch kinh tế và Tin tức`.

---

# Giai đoạn 3 · Khác biệt và chốt

**Bản chi tiết:** [2026-12-11-giai-doan-3-chi-tiet.md](2026-12-11-giai-doan-3-chi-tiet.md). Chỗ nào khác với phần tóm tắt dưới đây thì bản chi tiết đúng.

### Task 11: Backend "Thử trước khi mua"

**Diễn giải.** Nhận một lệnh giả định, tính danh mục sau lệnh đó **trong bộ nhớ**, trả về bảng so sánh trước và sau. Không ghi bất cứ gì. Dùng lại đúng bộ tính phí, định giá của sổ thật.

**Files:**
- Create: `backend/app/analytics/what_if.py`, `services/what_if.py`, `schemas/what_if.py`, `api/v1/what_if.py`
- Modify: `router.py`, hợp đồng
- Test: `backend/tests/test_v3_what_if.py`, `backend/tests/test_v3_what_if_pg.py`

**Interfaces:**
- Consumes: `analytics_v2._load_ledger`, `_Ledger.book_on`, `load_bars` (Task 4).
- Produces: `weighted_volatility(returns: Mapping[str, Sequence[Decimal]], weights: Mapping[str, Decimal]) -> Decimal | None` (% theo năm; `None` khi dưới 20 lợi suất).
- `POST /api/v1/portfolios/{portfolio_id}/what-if`, bảo vệ CSRF như các POST khác. Thân `{asset_id, side:"buy"|"sell", quantity, price|null}` → `{as_of, currency, price_used, estimated_fee, before:S, after:S}`, `S = {nav, cash, asset_weight, sector_weight, volatility|null}`.
- Lỗi 422: `insufficient_cash`, `insufficient_quantity`, `price_unavailable`. Danh mục của người khác: 404.

- [ ] **Step 1: Test hỏng trước**

```python
def test_two_identical_assets_have_same_volatility_as_one():
    r = [D("0.01"), D("-0.01")] * 10
    one = weighted_volatility({"a": r}, {"a": D(1)})
    two = weighted_volatility({"a": r, "b": r}, {"a": D("0.5"), "b": D("0.5")})
    assert one == two and one > 0

def test_too_few_returns():
    assert weighted_volatility({"a": [D("0.01")] * 19}, {"a": D(1)}) is None
```

và `_pg`: mua hợp lệ → `after.cash < before.cash`, `after.asset_weight > before.asset_weight`, **số dòng `transactions` không đổi**; mua vượt tiền → 422 `insufficient_cash`; bán quá → 422 `insufficient_quantity`; người khác → 404.

- [ ] **Step 2:** Chạy → FAIL. **Step 3:** Viết engine, service, route.
- [ ] **Step 4:** Test và hợp đồng → PASS.
- [ ] **Step 5:** Commit `feat(v3): API thử trước khi mua`.

### Task 12: Thẻ "Thử trước khi mua" trên trang mã

**Diễn giải.** Một thẻ nhỏ ở cột phải: chọn mua hay bán, nhập số lượng, bấm "Xem thử", thấy bảng Hiện tại → Sau lệnh. Ghi rõ "Không ghi vào sổ".

**Files:**
- Create: `frontend/src/v2/market/WhatIfCard.tsx`
- Modify: `MarketPage.tsx`, `src/api/market.ts`
- Test: `market-model.test.ts`

**Interfaces:**
- Produces: `previewWhatIf(portfolioId, body, csrfToken)`, `whatIfRows(result): { label: string; before: string; after: string }[]` theo thứ tự "Tỷ trọng mã", "Tỷ trọng ngành", "Tiền mặt", "Độ biến động".

- [ ] **Step 1:** Test: `whatIfRows` trả đúng bốn dòng đúng thứ tự; `volatility: null` hiện `"Chưa đủ dữ liệu"`.
- [ ] **Step 2:** Chạy → FAIL. **Step 3:** Viết thẻ; lỗi 422 hiện ngay dưới ô số lượng bằng `fieldErrorsFrom`.
- [ ] **Step 4:** Test, build → PASS. **Step 5:** Commit `feat(v3): thẻ thử trước khi mua`.

### Task 13: Cảnh báo theo chỉ báo

**Diễn giải.** Thêm bốn loại vào hệ thống cảnh báo đã có: giá lên trên hoặc xuống dưới đường trung bình, RSI vượt hoặc thủng một mức. Chuông và email dùng lại nguyên.

**Files:**
- Create: `migrations/versions/0013_alert_indicator_kinds.py`
- Modify: `db/models.py` (`ck_alert_rules_kind`), `analytics/alert_eval.py`, `services/alerts.py`, `services/alert_evaluation.py`, hợp đồng, `frontend/src/v2/pages/AlertsPage.tsx`
- Test: `backend/tests/test_v3_alerts_pg.py`, `AlertsPage.test.tsx`

**Interfaces:**
- Loại mới: `price_above_sma`, `price_below_sma` (`window_days` ∈ {20, 50, 200}, `threshold = "0"`), `rsi_above`, `rsi_below` (`threshold` từ 0 đến 100). Cả bốn cần `asset_id`.
- Giá trị quan sát: loại SMA là `(close / sma − 1) × 100`; loại RSI là RSI 14. Thiếu dữ liệu thì bỏ qua quy tắc.

- [ ] **Step 1: Test hỏng trước**

```python
def test_indicator_conditions():
    assert is_active("price_below_sma", D("0"), "-0.50") is True
    assert is_active("price_above_sma", D("0"), "-0.50") is False
    assert is_active("rsi_above", D("70"), "70") is False
    assert is_active("rsi_above", D("70"), "70.01") is True
    assert is_active("rsi_below", D("30"), "29.99") is True
```

và `_pg`: tạo quy tắc thiếu `asset_id` → 422; `window_days=33` → 422; chạy đánh giá hai lần cùng phiên chỉ tạo một thông báo; test cảnh báo cũ `tests/test_alert_fx7_pg.py` vẫn đạt.

- [ ] **Step 2:** Chạy → FAIL. **Step 3:** Viết migration và logic; thêm bốn lựa chọn tiếng Việt vào form.
- [ ] **Step 4:** Test backend, frontend, hợp đồng → PASS.
- [ ] **Step 5:** Commit `feat(v3): cảnh báo theo chỉ báo`.

---

### Task 14: Kiểm toàn bộ và chuẩn bị demo

**Diễn giải.** Chạy trình duyệt tự động qua mọi chức năng mới, chạy lại toàn bộ kiểm cũ để chắc v2 không đổi, và viết kịch bản demo ngắn.

**Files:**
- Create: `frontend/e2e/v2-thi-truong.e2e.ts`, `frontend/e2e/provision-market.py`, `docs/v3/kich-ban-demo.md`
- Modify: `.github/workflows/ci.yml` (job Playwright), `README.md` (mục "Bản mở rộng v3")

**Interfaces:**
- `provision-market.py` gọi `seed_market_history` và nạp lịch kinh tế trong container backend.

- [ ] **Step 1:** Viết sáu ca e2e: mở `#/ma` thấy biểu đồ và nhãn "Dữ liệu mô phỏng"; đổi tab Kỹ thuật thấy ba đồng hồ; tab Mùa vụ thấy ba năm; tab Lịch thấy sự kiện "Sắp công bố"; "Xem thử" hiện bảng và số giao dịch không đổi; tạo được cảnh báo RSI.
- [ ] **Step 2:** Thêm job Playwright vào `ci.yml`: dựng stack `VITE_UI_V2` mặc định, seed demo, chạy `provision-market.py`, chạy từng tệp `v2-*.e2e.ts`, khởi động lại `edge` giữa các tệp.
- [ ] **Step 3:** Push. Expected: CI cũ 6/6 và Playwright đạt.
- [ ] **Step 4:** Viết kịch bản demo 8 phút: danh sách theo dõi → biểu đồ và giao dịch của mình → Kỹ thuật → Mùa vụ → Lịch kinh tế (chờ sự kiện 3 phút tự công bố) → thử trước khi mua → đặt cảnh báo.
- [ ] **Step 5:** Commit `docs(v3): kịch bản demo và e2e`. Gắn tag `v3.0-rc1` **chỉ khi Chủ dự án yêu cầu**.

---

## Xong v3 nghĩa là

- Bảy chức năng ở mục 2 của spec dùng được trên `https://localhost:9443`.
- CI trên nhánh `v3/thi-truong` xanh, gồm toàn bộ kiểm của v2.
- `main` và tag `v2.0` vẫn ở `d093ed1`.

## Quay về v2 bất cứ lúc nào

```powershell
docker compose -p iprm-v3 stop; docker compose -p iprm-nghiemthu start
```

Mở `https://localhost:8443`. Database v2 không bị v3 chạm vào; bản sao lưu nằm ở `C:\iprm-w\sao-luu-v2\`.
