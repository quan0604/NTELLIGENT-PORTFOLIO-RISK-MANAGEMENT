# Task 47: Backend Kỹ thuật, Mùa vụ, Tin & Thống kê cho Instruments Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Bổ sung 4 endpoint phân tích & tin cho `/instruments/{id}` (`technicals`, `seasonality`, `news`, `stats`), lệnh CLI `seed-instrument-news` idempotent theo `content_sha256`, cập nhật hợp đồng OpenAPI/mẫu và kiểm chứng trên PostgreSQL thử.

**Architecture:** Tạo `backend/app/services/instrument_analysis.py` tái sử dụng trực tiếp nguồn nến chuẩn của `app/services/instruments.py` (`_available_sources`, `_choose_source`, `read_feed_mode`), bộ gộp `app/analytics/intraday.py` (`resample_candles`) cho khung `4hour` từ nến `1h`, các hàm phân tích `app/analytics/{indicators,seasonality,performance,bars}.py` và bảng `news_items` (`NewsItem`). Mở rộng `app/schemas/instruments.py`, `app/api/v1/instruments.py`, `app/cli.py`, `docs/hop-dong/openapi.yaml` và `docs/hop-dong/mau/v3.json`.

**Tech Stack:** FastAPI, SQLAlchemy 2, PostgreSQL, Pydantic v2, Pytest.

**Spec:**
- Yêu cầu Task 47 (backend kỹ thuật, mùa vụ, tin, thống kê cho instruments)
- `backend/app/api/v1/instruments.py`, `backend/app/services/instruments.py`, `backend/app/analytics/indicators.py`, `backend/app/services/market.py`

## Global Constraints

- Mọi endpoint mới phải qua `CurrentAuth` (chưa đăng nhập trả `401`) và `service.get_instrument(db, instrument_id)` (mã không tồn tại/sai định dạng trả `404`), rồi mới kiểm tham số (`422`).
- `GET /instruments/{id}/technicals?interval=hour|4hour|day|week|month` (mặc định `day`): khung `hour` và `4hour` tính từ nến `1h` (`4hour` gộp 14.400 giây bằng `resample_candles`), khung `day`/`week`/`month` tính từ nến `1d`; dùng lại `TechnicalsOut` và `technical_summary` (14 chỉ báo; 50 nến thì `sma200` là `null`; 730 nến đủ cả 14 chỉ báo).
- `GET /instruments/{id}/seasonality?years=2|3|5` (mặc định `5`): `years=6` hoặc ngoài `{2, 3, 5}` trả `422`; dùng lại `SeasonalityOut` và `analytics.seasonality.seasonality`.
- `GET /instruments/{id}/news`: trả `AssetNewsOut` (schema tin hiện có `NewsOut`) lọc theo `NewsItem.symbols` khớp `instrument.symbol` và `published_at <= now`, mới nhất trước.
- `GET /instruments/{id}/stats`: trả `InstrumentStatsOut` gồm `day_low`, `day_high`, `low_52w`, `high_52w`, `volume`, `performance: {1w, 1m, 3m, 6m, ytd, 1y}`.
- `seed-instrument-news`: ít nhất 3 tin mô phỏng (`is_simulated=True`) cho mỗi nhóm mã (`forex`, `crypto`, `commodity`, `index`, `stock`, `etf`), idempotent theo `content_sha256` (`ON CONFLICT DO NOTHING`).
- Không sửa `docs/superpowers/nghiem-thu/*` hoặc động stack 8443/9443; chỉ chạy pytest trên PostgreSQL thử `127.0.0.1:5439`.

## Review Focus

- Thứ tự kiểm tra HTTP chuẩn dự án: `401` (chưa đăng nhập) → `404` (mã không tồn tại) → `422` (`interval` lạ hoặc `years=6`), tránh lộ sự tồn tại mã cho người chưa đăng nhập.
- `4hour` tính từ nến lưu `1h` (chứ không đọc `4h` trực tiếp vì bảng `instrument_candles` chỉ lưu `1m`, `1h`, `1d`).
- Mã chưa có nến (`source is None`) vẫn trả phản hồi hợp lệ với các trường số `null` / danh sách rỗng thay vì lỗi `500`.
- `seed-instrument-news` chạy 2 lần liên tiếp giữ nguyên số bản ghi `news_items` và không làm sai lệch tin của mã khác.
- Cập nhật `docs/hop-dong/openapi.yaml` và `docs/hop-dong/mau/v3.json` khớp 100% schema Pydantic trước khi chạy `kiem_tra_mau.py`.

---

### Task 47.1: Viết test RED trên PostgreSQL (`test_v3_instrument_analysis_pg.py`)

**Files:**
- Create: `backend/tests/test_v3_instrument_analysis_pg.py`

**Interfaces:**
- Kiểm các ca bắt buộc:
  1. `730` nến `1d` → `GET /instruments/{id}/technicals?interval=day` trả đủ 14 chỉ báo khác `null` (`sma200 != null`).
  2. `50` nến `1d` → `GET /instruments/{id}/technicals?interval=day` trả `sma200 == null`.
  3. `GET /instruments/{id}/technicals?interval=4hour` tính đúng từ các nến `1h` đã lưu (kiểm tra gộp `1h` → `4hour`).
  4. `GET /instruments/{id}/seasonality?years=6` → `422`; `years=2|3|5` → `200`.
  5. `GET /instruments/{id}/stats` → đủ `day_low`, `day_high`, `low_52w`, `high_52w`, `volume`, `performance` với 6 khóa `{1w, 1m, 3m, 6m, ytd, 1y}`.
  6. `seed_instrument_news` tạo ≥ 3 tin cho mỗi nhóm mã (`forex`, `crypto`, `commodity`, `index`, `stock`, `etf`); chạy 2 lần không nhân đôi bản ghi; `GET /instruments/{id}/news` trả đúng tin khớp `symbol`.
  7. Không đăng nhập → `401` trên cả 4 endpoint; mã không tồn tại → `404`.

- [ ] **Step 1: Tạo `backend/tests/test_v3_instrument_analysis_pg.py`**
- [ ] **Step 2: Chạy `backend\.venv\Scripts\pytest.exe tests/test_v3_instrument_analysis_pg.py -v` → FAIL** (chưa có endpoint và service).

---

### Task 47.2: Triển khai service, schema, router, CLI seed & hợp đồng

**Files:**
- Create: `backend/app/services/instrument_analysis.py`
- Modify: `backend/app/schemas/instruments.py`
- Modify: `backend/app/api/v1/instruments.py`
- Modify: `backend/app/cli.py`
- Modify: `docs/hop-dong/openapi.yaml`
- Modify: `docs/hop-dong/mau/v3.json`

**Interfaces:**
- `backend/app/schemas/instruments.py`:
  - `InstrumentStatsOut(BaseModel)`: `instrument_id: int`, `symbol: str`, `day_low: str | None`, `day_high: str | None`, `low_52w: str | None`, `high_52w: str | None`, `volume: str | None`, `performance: dict[str, str | None]`, `is_simulated: bool`.
- `backend/app/services/instrument_analysis.py`:
  - `technicals(db: Session, instrument: Instrument, *, interval: str) -> TechnicalsOut`
  - `seasonality_view(db: Session, instrument: Instrument, *, years: int) -> SeasonalityOut`
  - `news(db: Session, instrument: Instrument, *, now: datetime, limit: int = 20) -> AssetNewsOut`
  - `stats(db: Session, instrument: Instrument) -> InstrumentStatsOut`
  - `seed_instrument_news(db: Session, *, now: datetime) -> dict[str, int]`

- [ ] **Step 1: Thêm `InstrumentStatsOut` vào `backend/app/schemas/instruments.py`**
- [ ] **Step 2: Tạo `backend/app/services/instrument_analysis.py`**
- [ ] **Step 3: Khai báo 4 route mới trong `backend/app/api/v1/instruments.py` và lệnh `seed-instrument-news` trong `backend/app/cli.py`**
- [ ] **Step 4: Cập nhật `docs/hop-dong/openapi.yaml` và `docs/hop-dong/mau/v3.json`**
- [ ] **Step 5: Chạy `pytest tests/test_v3_instrument_analysis_pg.py tests/test_v3_instruments*.py -v` và `python docs/hop-dong/kiem_tra_mau.py` → PASS**
- [ ] **Step 6: Tạo commit cục bộ:** `feat(v3): phân tích và tin cho instruments`
