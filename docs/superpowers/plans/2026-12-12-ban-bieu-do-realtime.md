# Bàn biểu đồ realtime (giai đoạn 4–7) Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Dựng màn hình "Bàn biểu đồ": nến cập nhật trực tiếp (vàng và crypto thật, mã khác mô phỏng chạy), watchlist, tìm kiếm có cờ yêu thích, cảnh báo giá gửi email và ghi nhật ký, đăng nhập Google, công cụ vẽ trên biểu đồ.

**Architecture:** Bảng `instruments` tách khỏi `assets`; nến lưu ở bảng `candles` (`1m`, `1h`, `1d`), khung khác gộp khi đọc. Một tiến trình `feed` giữ WebSocket tới Binance (hoặc bộ giả lập), ghi `candles` và `live_quotes`, kiểm cảnh báo giá theo từng lần giá đổi. Backend phát cho trình duyệt qua SSE bằng cách đọc DB mỗi giây. Công cụ vẽ là series primitive của lightweight-charts, hình học nằm trong hàm thuần.

**Tech Stack:** FastAPI, SQLAlchemy, Alembic, PostgreSQL 17, pytest, thêm `websockets` (backend) · React 19, TypeScript, Vitest, Playwright, lightweight-charts 5.4 (đã có) · Nginx, Docker Compose, GitHub Actions.

**Spec:** `docs/superpowers/specs/2026-12-12-ban-bieu-do-realtime-design.md`. Bối cảnh giai đoạn 1–3: `docs/superpowers/plans/2026-12-11-man-hinh-thi-truong.md`. Chỗ nào khác nhau thì **bản này đúng** cho giai đoạn 4–7.

**Bắt đầu từ:** nhánh `v3/thi-truong`, commit `2a4f6a3` (giai đoạn 3 đã nghiệm thu, CI 8/8, Alembic head `0013_alert_indicator_kinds`).

## Global Constraints

- **Một nhánh duy nhất `v3/thi-truong`.** Không tạo nhánh hay worktree mới, không merge `main`, không đụng tag `v2.0`, không force push, không `git stash`. Không đụng bản v2 (`iprm-nghiemthu`, cổng 8443).
- v3 chạy ở project `iprm-v3`, cổng 9443. Thêm dịch vụ `feed` vào `deploy/compose.yaml` (dùng chung với v2 qua tên ảnh riêng `iprm-v3-backend:local` ở `deploy/compose.v3.yaml`).
- **Không khuyến nghị đầu tư.** Nhãn tín hiệu giữ trung tính ("Tăng mạnh/Nghiêng tăng/Trung tính/Nghiêng giảm/Giảm mạnh"). Phát hiện price action chỉ mô tả hình thái, không có chữ "nên mua/bán".
- **Nguồn nến và seed (Chủ dự án đã duyệt):** lưu nguồn thực tế trên từng nến. Seed chỉ chèn vào ô thời gian còn thiếu và giữ nguyên mọi nến đã có. Nhãn "Mô phỏng" dùng cho dữ liệu seed của cả BTC và vàng. Nhãn "Trực tiếp · Binance" chỉ dùng khi đang nhận dữ liệu Binance tương ứng. Vàng ghi rõ nguồn "Hợp đồng Binance XAUUSDT".
- **Bí mật:** khóa OAuth Google, mật khẩu ứng dụng Gmail chỉ đọc từ biến môi trường phía server (`.env` cục bộ, đã nằm ngoài Git). Không commit, không in ra log, không đưa vào ảnh chụp hay biên bản. Repo công khai.
- Mọi route mới khai trong `docs/hop-dong/openapi.yaml` (`x-status: implemented`, `x-task: V3`) và có ví dụ trong `docs/hop-dong/mau/v3.json`; `kiem_tra_mau.py` phải đạt.
- Mọi thời điểm của nến là **epoch giây UTC**; giao diện hiển thị UTC (như bố cục tham chiếu). Giá lưu `Numeric(24,8)`, truyền qua API dưới dạng chuỗi thập phân.
- Địa chỉ Binance nằm trong cấu hình (`IPRM_FEED_SPOT_WS`, `IPRM_FEED_FUTURES_WS`), không viết cứng trong mã. Địa chỉ đã kiểm ngày 12/12/2026: `wss://stream.binance.com:9443/stream?streams=…` và `wss://fstream.binance.com/market/stream?streams=…` (đường `/ws/` và `/stream` cũ của futures không còn tin).
- Mỗi task kết thúc bằng một commit; CI của nhánh phải xanh sau mỗi giai đoạn.
- Việc nạp migration mới phải cập nhật cả ba test ghim Alembic head và danh sách `ALL_TABLES` trong `tests/test_migrations_cli_pg.py` (đã gặp ở giai đoạn 1–3).

## Review Focus

Năm điều dễ hỏng nhất mà task nào cũng có thể bỏ sót, kèm task giữ test:

1. **Tick của mã hay khung giờ cũ rơi vào biểu đồ mới.** Người dùng đổi mã hoặc khung giờ trong lúc luồng cũ còn gửi tin: nến sai mã không được vẽ. → Task 22 (`applyTick` bỏ qua khóa không khớp; luồng đóng khi đổi).
2. **Cảnh báo giá bắn hai lần, hoặc không bắn khi giá nhảy qua mức, hoặc bắn ngay khi khởi động lại.** → Task 23 (cắt qua mức tính theo giá trước và giá nay; cập nhật nguyên tử `status='active'→'triggered'`; giá trước rỗng thì không bắn).
3. **Email lỗi làm mất thông báo, hoặc gửi lặp, hoặc gửi tới địa chỉ do client đưa lên.** → Task 24 (thông báo trong app luôn ghi trước; `email_status` ghi kết quả; người nhận lấy từ `users.email`).
4. **Đăng nhập Google nhận nhầm danh tính:** sai `state`, sai `nonce`, sai `aud`, `email_verified` sai, tài khoản bị khóa, email trùng tài khoản admin. → Task 26 (mọi trường hợp từ chối, không tạo phiên, không liên kết).
5. **Mất mạng hoặc Binance ngừng gửi tin làm treo biểu đồ hay sập backend.** → Task 20 và 21 (feed tự nối lại có lùi nhịp; sau 15 giây im lặng trạng thái là "Mất kết nối"; chế độ `simulated` chạy không cần mạng).

Thêm: nét vẽ lưu theo từng người dùng và từng mã, thân PUT lớn hơn 48 KB bị từ chối rõ ràng chứ không để Nginx chặn 64 KB mơ hồ (Task 27).

---

## Kết quả cuối từng giai đoạn

```
Giai đoạn 4  Bàn biểu đồ (dữ liệu có sẵn, chưa chạy trực tiếp)
┌────┬──────────────────────────────────────┬───────────────────┐
│ 🔍 XAUUSD [5m▾] [Nến▾]                    Trực tiếp ●         │
├────┼──────────────────────────────────────┼───────────────────┤
│ ↖  │  nến + khối lượng                    │ ★ Yêu thích       │
│ ╱  │                                      │ Crypto  BTCUSDT.. │
│ …  │                                      │ Forex   EURUSD..  │
│    │                                      ├───────────────────┤
│    │                                      │ 🔔 Cảnh báo       │
│    │                                      ├───────────────────┤
│    │                                      │ 📅 Lịch kinh tế   │
└────┴──────────────────────────────────────┴───────────────────┘
Giai đoạn 5  nến BTC và vàng nhảy từng giây, giá trong watchlist đổi màu khi đổi
Giai đoạn 6  Chuột phải trục giá → "Thêm cảnh báo tại 3.750"; giá chạm → thư tới Gmail
             → dòng trong nhật ký thông báo; nút "Đăng nhập với Google"
Giai đoạn 7  Vẽ trend line, kênh, fib, pitchfork, Gann, hình học; lưu nét vẽ
```

## Các giai đoạn

| Giai đoạn | Task | Bạn thấy gì khi xong | Cắt nếu thiếu giờ |
|---|---|---|---|
| **4 · Bố cục và danh mục mã** | 15–19 | Trang "Bàn biểu đồ" giống bố cục mẫu, chọn khung giờ, watchlist theo nhóm, tìm kiếm, cờ yêu thích, lịch kinh tế ở cột phải | Không cắt |
| **5 · Dữ liệu trực tiếp** | 20–22 | Nến BTC và vàng chạy trực tiếp; mã còn lại chạy giả; huy hiệu trạng thái | Không cắt |
| **6 · Cảnh báo giá, email, Google** | 23–26 | Giá chạm mức → thư và nhật ký; đăng nhập bằng Google | Task 26 sau cùng, bỏ trước nếu Chủ dự án chưa có khóa Google |
| **7 · Công cụ vẽ** | 27–31 | Khoảng 20 công cụ ở 7 nhóm, lưu nét vẽ | Cắt theo thứ tự: 31 → 30 (bỏ Gann) → 29 (bỏ Schiff, kênh hồi quy) → 28 chỉ còn đường, kênh song song, fib hồi |
| **Chốt** | 32 | Kiểm tổng, e2e, CI, kịch bản demo | Không cắt |

Task 32 chạy cuối cùng; nếu một nhóm công cụ bị cắt thì bỏ ca e2e tương ứng.

## Công nghệ và API

| Thành phần | Chọn | Ghi chú |
|---|---|---|
| Nguồn nến thật | Binance spot (BTCUSDT, ETHUSDT, SOLUSDT, XRPUSDT) và futures (XAUUSDT) | Công khai, không khóa. Giới hạn: Binance có thể chặn theo vùng |
| Nguồn mô phỏng | `app/market_data/intraday_synthetic.py` | Bước ngẫu nhiên có hạt giống cố định theo mã |
| Backend ↔ Binance | `websockets` | Một kết nối ghép nhiều kênh `…@kline_1m` |
| Backend → trình duyệt | SSE `GET /api/v1/stream` | Nginx tắt đệm, `proxy_read_timeout 1h`; máy chủ đóng sau 10 phút để trình duyệt tự nối lại |
| Biểu đồ | lightweight-charts 5.4 | Công cụ vẽ bằng series primitive |
| Email | `smtplib`, mở rộng `services/mailer.py` | Mặc định Mailpit; Gmail: `smtp://smtp.gmail.com:587` + STARTTLS + mật khẩu ứng dụng |
| Đăng nhập Google | OAuth 2.0 mã ủy quyền + PKCE, gọi bằng `urllib` | Không thêm thư viện JWT: id_token nhận trực tiếp từ điểm cuối token qua TLS, kiểm `iss`, `aud`, `exp`, `nonce`, `email_verified` |

### Route mới

| Route | Quyền | Việc |
|---|---|---|
| `GET /api/v1/instruments?kind=&q=` | Đã đăng nhập | Danh mục, giá cuối, % trong ngày, cờ |
| `GET /api/v1/instruments/{id}/candles?interval=&limit=` | Đã đăng nhập | Nến theo khung `1m,5m,15m,1h,4h,1d` |
| `PUT, DELETE /api/v1/instruments/{id}/flag` | Đã đăng nhập, CSRF | Đặt, bỏ cờ yêu thích |
| `GET /api/v1/stream?bar={id}:{interval}&watch={id,id,…}` | Đã đăng nhập | SSE: sự kiện `quote`, `bar`, `status` |
| `GET, POST /api/v1/price-alerts`, `PATCH, DELETE /api/v1/price-alerts/{id}`, `GET /api/v1/price-alerts/log` | Đã đăng nhập, ghi cần CSRF; chỉ thấy cảnh báo của mình | Cảnh báo giá và nhật ký |
| `GET, PUT /api/v1/instruments/{id}/drawings` | Đã đăng nhập, ghi cần CSRF | Nét vẽ của người dùng cho mã |
| `GET /api/v1/auth/providers` | Công khai | `{"google": true/false}` |
| `GET /api/v1/auth/google/start`, `GET /api/v1/auth/google/callback` | Công khai | Luồng OAuth; thành công đặt cookie phiên rồi chuyển về `#/bieu-do` |

### Vai trò và quyền

| Vai trò | Quyền trên bàn biểu đồ |
|---|---|
| Khách (chưa đăng nhập) | Chỉ thấy trang đăng nhập và nút Google nếu đã cấu hình. Mọi route trên trả 401 trừ `auth/*` |
| Người dùng | Xem mọi mã; cờ, cảnh báo giá, nét vẽ **của riêng mình** (người khác không thấy, trả 404) |
| Quản trị | Như người dùng. Không có đặc quyền thêm trên bàn biểu đồ. Tài khoản tạo từ Google luôn là người dùng; không thể đăng nhập Google vào tài khoản quản trị |

### Biến môi trường mới

| Biến | Mặc định | Ý nghĩa |
|---|---|---|
| `IPRM_FEED_MODE` | `live` | `live` hoặc `simulated` (mọi mã chạy giả, không cần mạng) |
| `IPRM_FEED_SPOT_WS`, `IPRM_FEED_FUTURES_WS` | Hai địa chỉ ở trên | Đổi khi Binance đổi đường |
| `IPRM_FEED_STALE_SECONDS` | `15` | Im lặng quá số giây này thì trạng thái "Mất kết nối" |
| `IPRM_SMTP_USER`, `IPRM_SMTP_PASSWORD`, `IPRM_SMTP_STARTTLS` | rỗng, rỗng, `false` | SMTP xác thực (Gmail) |
| `IPRM_GOOGLE_CLIENT_ID`, `IPRM_GOOGLE_CLIENT_SECRET` | rỗng | Rỗng thì ẩn nút Google |
| `IPRM_PUBLIC_BASE_URL` | `https://localhost:9443` | Dựng địa chỉ gọi lại `…/api/v1/auth/google/callback` |

## Cấu trúc tệp

**Backend (tạo mới):** `app/market_data/instruments.py` (danh mục và seed), `app/market_data/intraday_synthetic.py`, `app/analytics/intraday.py` (gộp nến), `app/analytics/price_cross.py`, `app/services/instruments.py`, `app/services/stream.py`, `app/services/price_alerts.py`, `app/services/price_alert_mail.py`, `app/services/google_oauth.py`, `app/services/drawings.py`, `app/feed/{__init__,__main__,binance,simulator,store,runner}.py`, `app/api/v1/{instruments,stream,price_alerts,drawings}.py`, `app/schemas/{instruments,price_alerts,drawings}.py`, migration `0014`–`0018`.

**Backend (sửa):** `app/db/models.py`, `app/api/v1/router.py`, `app/api/v1/auth.py`, `app/services/auth.py`, `app/services/mailer.py`, `app/core/config.py`, `app/cli.py` (lệnh `seed-instruments`), `pyproject.toml` và `uv.lock` (thêm `websockets`).

**Frontend (tạo mới), trong `frontend/src/v2/workspace/`:** `WorkspacePage.tsx`, `LiveChart.tsx`, `SymbolSearch.tsx`, `WatchlistPanel.tsx`, `AlertsPanel.tsx`, `CalendarPanel.tsx`, `StatusBadge.tsx`, `useLiveStream.ts`, `live-model.ts`, `workspace-model.ts`, `workspace.css`, thư mục `drawing/` (`types.ts`, `geometry.ts`, `tools.ts`, `engine.ts`, `primitives.ts`, `price-action.ts`, `Toolbar.tsx`); `frontend/src/api/workspace.ts`; `frontend/e2e/v2-ban-bieu-do.e2e.ts`.

**Frontend (sửa):** `src/v2/App.tsx` (mục điều hướng, trang), `src/v2/App.test.tsx` (danh sách điều hướng bị khóa), `src/v2/pages/LoginPage.tsx` (nút Google).

**Hạ tầng (sửa):** `deploy/compose.yaml` (dịch vụ `feed`), `deploy/nginx/default.conf.template` (khối `/api/v1/stream`), `.github/workflows/ci.yml`, `docs/v3/kich-ban-demo.md`, tạo `docs/v3/google-dang-nhap.md`.

## Lệnh kiểm

Như giai đoạn 1 và 3 (database thử cổng 5439 và các biến môi trường; `PYTHONUTF8=1`; `--basetemp` riêng khi chạy pytest trên Windows). Frontend: `npm test`, `npm run build`, `npm run build:v2`, `npm run check:offline`, `npm run test:e2e:typecheck`. Hợp đồng, trong `backend/`:

```powershell
uv run --locked --with pyyaml --with openapi-spec-validator --with jsonschema python ../docs/hop-dong/kiem_tra_mau.py
```

---

# GIAI ĐOẠN 4 · Bố cục và danh mục mã

### Task 15: Danh mục mã, cờ yêu thích, nến mô phỏng đã lưu

**Files:**
- Create: `backend/migrations/versions/0014_instruments.py` (cha `0013_alert_indicator_kinds`), `backend/app/market_data/instruments.py`, `backend/app/market_data/intraday_synthetic.py`, `backend/app/schemas/instruments.py`
- Modify: `backend/app/db/models.py`, `backend/app/cli.py`, `backend/tests/test_migrations_cli_pg.py`, `backend/tests/test_migration_0006_1_pg.py`, `backend/tests/test_migration_0008_pg.py`
- Create tests: `backend/tests/test_v3_instruments_pg.py`, `backend/tests/test_v3_intraday_synthetic.py`.

**Interfaces — Produces:**
- Bảng `instruments(id bigint pk, symbol text unique, name text, kind text, quote_currency text, source text, source_symbol text null, price_decimals smallint, asset_id bigint null → assets.id, is_active bool, sort_order int)`. `kind ∈ {forex, crypto, commodity, index, stock, etf}`; `source ∈ {binance_spot, binance_futures, simulated}`; `symbol = upper(symbol)`.
- Bảng `instrument_flags(user_id → users ON DELETE CASCADE, instrument_id → instruments, created_at, PK(user_id, instrument_id))`.
- Bảng `candles(instrument_id, interval text, open_time timestamptz, source text NOT NULL, open, high, low, close numeric(24,8), volume numeric(28,8), is_final bool)`. Khóa chính `(instrument_id, interval, open_time, source)` cho phép giữ độc lập bản ghi mô phỏng và bản ghi thật cùng ô giờ. `interval ∈ {'1m','1h','1d'}`, `source ∈ {simulated, binance_spot, binance_futures}`. Kiểm `0 < low <= min(open, close) <= max(open, close) <= high` và `volume >= 0`. `instruments.source` là nguồn dự kiến của mã, `candles.source` là nguồn thực tế.
- `INSTRUMENT_CATALOG: tuple[InstrumentSpec, ...]` — 16 mã. Thật: `BTCUSDT`, `ETHUSDT`, `SOLUSDT`, `XRPUSDT` (binance_spot), `XAUUSD` (binance_futures, `source_symbol="XAUUSDT"`, loại commodity). Mô phỏng: `EURUSD`, `USDJPY`, `GBPUSD`, `AUDUSD` (forex); `SPX`, `NDX` (index); `AAPL`, `NVDA`, `TSLA`, `MSFT` (stock); `SPY` (etf). Mã `AAPL` nối `asset_id` khi `assets` đã có `AAPL`.
- `seed_instruments(db: Session, *, now: datetime) -> SeedStats(instruments: int, candles: int)` — seed nến đã đóng cho cả 16 mã, luôn với `source="simulated"` và `is_final=True`. Với từng khung, lấy `end` là đầu ô hiện tại theo UTC, rồi xét `[end - count × step, end)`. Số ô là 2.880 cho `1m`, 2.160 cho `1h` và 730 cho `1d`. Nếu đã có bản ghi thuộc bất kỳ nguồn nào tại `(instrument_id, interval, open_time)`, bỏ qua cả ô. Chèn chỉ ô trống, dùng xử lý xung đột không cập nhật để hai lượt seed cùng lúc không nhân đôi. Không cập nhật hoặc xóa nến. `SeedStats` đếm số mã và nến được chèn thực tế trong lượt đó.
- `walk_candles(symbol: str, anchor: Decimal, end: datetime, count: int, step_seconds: int) -> list[Candle]` và `next_price(symbol: str, last: Decimal, ts: datetime) -> Decimal`. Dùng hạt giống ổn định giữa các tiến trình. `Candle` giữ `open_time` theo epoch giây UTC và OHLCV theo `Decimal`. `walk_candles` trả thứ tự tăng dần và `end` là cận trên loại trừ.
- Lệnh `python -m app.cli seed-instruments`.

- [ ] **Step 1:** Viết test thuần cho tính xác định, biên UTC, OHLCV hợp lệ và thứ tự nến. Test PG cho 16 mã và ánh xạ AAPL, mọi nến seed của BTC/vàng mang nguồn `simulated`, hai nguồn có thể lưu cùng một ô giờ, cờ của hai người dùng độc lập và downgrade/upgrade `0014` trên schema thử. Chụp toàn bộ trường của các nến có sẵn (gồm nến thật ở một ô và nến mô phỏng tùy chỉnh ở ô khác), chạy seed ở cùng `now` và ở `now + 1 ngày`. Lượt cùng mốc không chèn thêm, lượt khác mốc chèn đúng các ô giờ trống trong cửa sổ mới. Đối chiếu giá, nguồn, khối lượng và trạng thái đóng của mọi nến cũ giữ nguyên, kể cả nến đã ra ngoài cửa sổ. Với một ô đã có nến thật, seed không chèn thêm nến mô phỏng.
- [ ] **Step 2:** `uv run --locked pytest -q tests/test_v3_intraday_synthetic.py tests/test_v3_instruments_pg.py` → FAIL.
- [ ] **Step 3:** Viết migration, mô hình, `instruments.py`, `intraday_synthetic.py`, lệnh CLI. Giá neo gợi ý: BTCUSDT 47000, XAUUSD 3730, EURUSD 1.08, SPX 5800; phần còn lại tự chọn hợp lý.
- [ ] **Step 4:** Cập nhật ba test ghim Alembic head thành `0014_instruments` và thêm 3 bảng vào `ALL_TABLES`.
- [ ] **Step 5:** Chạy lại Step 2 và `tests/test_migrations_cli_pg.py tests/test_migration_0008_pg.py tests/test_migration_0006_1_pg.py` → PASS.
- [ ] **Step 6:** Commit `feat(v3): danh mục mã và nến lưu sẵn cho bàn biểu đồ`.

### Task 16: API danh mục và nến theo khung giờ

**Files:**
- Create: `app/analytics/intraday.py`, `app/services/instruments.py`, `app/api/v1/instruments.py`
- Modify: `app/api/v1/router.py`, `docs/hop-dong/openapi.yaml`, `docs/hop-dong/mau/v3.json`
- Test: `tests/test_v3_intraday.py` (thuần), `tests/test_v3_instruments_api_pg.py`

**Interfaces — Produces:**
- `INTERVAL_SECONDS: dict[str, int]` = `{"1m":60,"5m":300,"15m":900,"1h":3600,"4h":14400,"1d":86400}`.
- Dùng lại `Candle` từ Task 15. Đọc theo một nguồn thực tế cho cả chuỗi, mang nguồn đó trong phản hồi và chỉ gộp nến con cùng nguồn. Giai đoạn 4 trả `simulated` cho cả BTC và vàng. Sau khi có feed, khi đọc chuỗi thật thì để trống chỗ chưa có nến thật.
- `source_interval(interval: str) -> str` — `1m,5m,15m → "1m"`; `1h,4h → "1h"`; `1d → "1d"`.
- `resample_candles(candles: Sequence[Candle], interval_seconds: int) -> list[Candle]` — nhóm theo `open_time // interval_seconds`; `open` của nến đầu, `close` của nến cuối, `high` max, `low` min, `volume` tổng.
- `merge_tick(bar: Candle | None, bucket_start: int, price: Decimal, volume: Decimal = Decimal(0)) -> Candle` — `bar` rỗng hoặc khác `bucket_start` thì tạo nến mới `open=high=low=close=price`; ngược lại cập nhật `high,low,close`.
- `list_instruments(db, *, user_id, kind: str | None, q: str | None) -> list[dict]` — gồm `id, symbol, name, kind, source, is_live, last, day_change_pct, flagged`; `q` khớp không phân biệt hoa thường theo `symbol` hoặc `name`.
- `candles(db, instrument, *, interval: str, limit: int) -> CandleSeriesOut`, `limit` 1–1500, mặc định 500.
- `GET /instruments`, `GET /instruments/{id}/candles`, `PUT/DELETE /instruments/{id}/flag` (đặt cờ hai lần vẫn một dòng; xóa cờ chưa đặt vẫn 204).

- [ ] **Step 1:** Test thuần: `resample_candles` 5 nến `1m` thành một nến `5m` đúng O/H/L/C/V; nến ở hai ô khác nhau không gộp; `merge_tick` đúng ba nhánh; `source_interval("4h") == "1h"`.
- [ ] **Step 2:** Test API (PG): không đăng nhập 401; `interval=7m` 422; `limit=0` 422; mã không tồn tại 404; `q=btc` trả `BTCUSDT`; `kind=forex` chỉ trả forex; PUT cờ không CSRF 403; cờ của A không hiện cho B; khung `5m` có số nến ≈ số nến `1m` chia 5.
- [ ] **Step 3:** Chạy → FAIL. Cài đặt `intraday.py`, dịch vụ, route; khai `openapi.yaml` và ví dụ `v3.json`.
- [ ] **Step 4:** Chạy test hai file, `kiem_tra_mau.py` → PASS.
- [ ] **Step 5:** Commit `feat(v3): API danh mục mã và nến theo khung giờ`.

### Task 17: Trang Bàn biểu đồ — khung bố cục và biểu đồ nến

**Files:**
- Create: `frontend/src/api/workspace.ts`, `src/v2/workspace/{WorkspacePage.tsx,LiveChart.tsx,workspace-model.ts,workspace.css}`
- Modify: `src/v2/App.tsx`, `src/v2/App.test.tsx`
- Test: `src/v2/workspace/workspace-model.test.ts`, cập nhật `App.test.tsx`

**Interfaces — Produces:**
- `api/workspace.ts`: `listInstruments(params: {kind?: string; q?: string}, signal?): Promise<InstrumentRow[]>`, `getInstrumentCandles(id: string, interval: WsInterval, limit: number, signal?): Promise<CandleSeries>`, `setFlag(id: string, on: boolean, csrf: string): Promise<void>`. `type WsInterval = "1m"|"5m"|"15m"|"1h"|"4h"|"1d"`.
- `workspace-model.ts`: `INTERVAL_OPTIONS`, `RANGE_PRESETS` (`1D 7D 1M 3M 6M YTD 1Y 5Y ALL` ánh xạ sang khung giờ và số nến), `parseWorkspaceHash(hash): {symbol: string | null; interval: WsInterval}`, `workspaceHash(symbol, interval): string` (`#/bieu-do?s=XAUUSD&i=5m`), `priceDigitsOf(instrument): number`.
- Mục điều hướng mới `bieu-do` "Bàn biểu đồ", mở được bằng hash, thêm vào `IMPLEMENTED_PAGE_IDS`.
- `LiveChart` nhận `{bars, interval, priceDigits}`; vẽ nến và khối lượng; tự co giãn; chưa có cập nhật trực tiếp (Task 22 thêm).

- [ ] **Step 1:** Test mô hình: `parseWorkspaceHash("#/bieu-do?s=BTCUSDT&i=1h")` đúng; hash thiếu hoặc `i=7m` rơi về `5m`; `workspaceHash` khứ hồi; `RANGE_PRESETS["1D"]` dùng khung 5 phút.
- [ ] **Step 2:** Sửa `App.test.tsx` thêm mục mới vào danh sách điều hướng; `npm test` → FAIL.
- [ ] **Step 3:** Viết trang với lưới 3 cột (cột trái 56px, giữa co giãn, phải 360px), thanh trên có ô mã, chọn khung giờ, nút loại biểu đồ; cột phải là ba khung trống có tiêu đề (Task 18–19 điền nội dung). Tối thiểu 1280px rộng; dưới 900px thì cột phải xuống dưới biểu đồ.
- [ ] **Step 4:** Năm lệnh frontend → PASS. Dựng lại v3, mở `#/bieu-do?s=XAUUSD&i=5m`: thấy nến và khối lượng.
- [ ] **Step 5:** Commit `feat(v3): trang Bàn biểu đồ, biểu đồ nến nhiều khung giờ`.

### Task 18: Watchlist, hộp tìm kiếm và cờ yêu thích

**Files:**
- Create: `src/v2/workspace/{WatchlistPanel.tsx,SymbolSearch.tsx}`
- Modify: `WorkspacePage.tsx`, `workspace-model.ts`, `workspace.css`
- Test: `workspace-model.test.ts` (mở rộng)

**Interfaces — Produces:**
- `groupInstruments(rows: InstrumentRow[]): {key: string; label: string; rows: InstrumentRow[]}[]` — nhóm "Yêu thích" đầu tiên (chỉ khi có mã gắn cờ), tiếp đến Crypto, Hàng hóa, Forex, Chỉ số, Cổ phiếu, ETF; mỗi dòng giữ thứ tự `sort_order`.
- `filterByTab(rows, tab: "all"|"gainers"|"losers")` — tăng: `day_change_pct > 0`, sắp giảm dần; giảm: `< 0`, sắp tăng dần.
- `searchRows(rows, query: string, kind: string | "all"): InstrumentRow[]`.
- `WatchlistPanel({rows, activeId, onPick, onToggleFlag})` và `SymbolSearch({open, rows, onPick, onToggleFlag, onClose})` (bảng, tab loại, phím ↑ ↓ Enter Esc, cờ đỏ trên từng dòng).

- [ ] **Step 1:** Test mô hình: mã gắn cờ xuất hiện ở "Yêu thích" **và** nhóm gốc; tab Tăng chỉ có mã tăng, sắp giảm dần; `searchRows(rows, "bít")` không khớp, `"btc"` khớp `BTCUSDT`; tìm theo tên "nvidia" khớp `NVDA`.
- [ ] **Step 2:** `npm test` → FAIL. Viết hàm và hai thành phần. Bấm cờ gọi `setFlag` (có CSRF), cập nhật tại chỗ, lỗi mạng thì hoàn lại trạng thái cũ và hiện thông báo.
- [ ] **Step 3:** Ô mã trên thanh trên mở hộp tìm kiếm (Ctrl+K cũng mở). Chọn mã thì đổi hash và biểu đồ.
- [ ] **Step 4:** Năm lệnh frontend → PASS; thử tay: gắn cờ BTCUSDT thấy nó ở đầu watchlist, tải lại trang vẫn còn.
- [ ] **Step 5:** Commit `feat(v3): watchlist, tìm kiếm mã và cờ yêu thích`.

### Task 19: Lịch kinh tế và khung cảnh báo ở cột phải; liên kết với trang Thị trường

**Files:**
- Create: `src/v2/workspace/{CalendarPanel.tsx,AlertsPanel.tsx}`
- Modify: `WorkspacePage.tsx`, `workspace.css`, `src/v2/market/MarketPage.tsx` (nút "Mở trên Bàn biểu đồ")

**Interfaces — Consumes:** `getEconomicEvents(minImportance, signal)` từ `api/market.ts`; mô hình lịch trong `CalendarTab.tsx` (tách hàm dựng dòng thành hàm dùng chung nếu cần, không đổi hành vi của `CalendarTab`).
**Produces:** `CalendarPanel` (gọn: giờ, cờ, tên, thực tế/dự báo/kỳ trước, tự làm mới 60 giây như `CalendarTab`); `AlertsPanel` mới chỉ có tiêu đề và dòng "Chưa có cảnh báo" (Task 25 điền nội dung).

- [ ] **Step 1:** Test: dòng lịch có `actual` hiện số thực tế; sự kiện chưa công bố hiện "—" (không lộ `actual`).
- [ ] **Step 2:** Viết hai khung, xếp cột phải theo thứ tự Watchlist → Cảnh báo → Lịch kinh tế, mỗi khung cuộn riêng.
- [ ] **Step 3:** Trang Thị trường: nếu mã có `instrument` tương ứng thì hiện nút liên kết sang `#/bieu-do?s=<mã>`; trang bàn biểu đồ có nút "Phân tích chi tiết" trở lại khi mã có `asset_id`.
- [ ] **Step 4:** Năm lệnh frontend, test cũ của trang Thị trường → PASS. Thử tay: lịch trong cột phải tự hiện số thực tế khi đến giờ công bố.
- [ ] **Step 5:** Commit `feat(v3): cột phải gồm watchlist, cảnh báo và lịch kinh tế`. Đây là **cuối giai đoạn 4**: dựng lại v3, bấm thử, ghi `docs/superpowers/nghiem-thu/giai-doan-4.md`, chờ CI xanh.

---

# GIAI ĐOẠN 5 · Dữ liệu trực tiếp

### Task 20: Tiến trình `feed` — Binance và bộ giả lập

**Files:**
- Create: migration `0015_live_quotes`, `app/feed/{__init__,__main__,binance,simulator,store,runner}.py`, `tests/fixtures/binance_kline_spot.json`, `tests/fixtures/binance_kline_gold.json`
- Modify: `app/db/models.py`, `app/core/config.py`, `pyproject.toml`, `uv.lock`
- Test: `tests/test_v3_feed_binance.py`, `tests/test_v3_feed_simulator.py`, `tests/test_v3_feed_store_pg.py`, `tests/test_v3_feed_runner.py`

**Interfaces — Produces:**
- Bảng `live_quotes(instrument_id pk, price numeric(24,8), ts timestamptz, state text)` và `feed_status(id smallint pk check id=1, mode text, state text, updated_at timestamptz, detail jsonb)`; `state ∈ {live, stale, down, simulated}`.
- `binance.py`: `KlineEvent(source_symbol: str, interval: str, open_time: int, open, high, low, close, volume: Decimal, is_final: bool, event_time: int)`; `parse_kline_message(raw: str) -> KlineEvent | None` — nhận cả dạng thường (`{"e":"kline","k":{…}}`) và dạng ghép (`{"stream":…,"data":{…}}`), thông điệp khác trả `None`; `stream_url(base: str, source_symbols: Sequence[str]) -> str`.
- `simulator.py`: `SimulatedFeed(instruments, rng_seed)` với `tick(now: datetime) -> list[PriceTick]`.
- `store.py`: `upsert_candle(db, instrument_id, interval, event: KlineEvent | Candle, *, source: str, final: bool)` ghi theo khóa gồm `source`, `write_quote(db, instrument_id, price, ts, state)`, `set_feed_status(db, mode, state, detail)`, `latest_price(db, instrument_id) -> Decimal | None`.
- `runner.py`: `FeedRunner(settings, session_factory, clock)` với `run_live()` (WebSocket, tự nối lại lùi nhịp 1, 2, 4, 8… tối đa 30 giây), `run_simulated()`, hook `on_price(instrument_id, prev: Decimal | None, price: Decimal, ts)` (Task 23 gắn vào).
- `python -m app.feed` chạy theo `IPRM_FEED_MODE`; ở chế độ `live`, **mã mô phỏng** vẫn chạy bằng bộ giả lập song song.
- Khi khởi động chế độ `live`: nạp lịch sử thật bằng REST (`klines` 1m ×1000, 1h ×720, 1d ×730) vào nguồn Binance tương ứng, giữ riêng dữ liệu giả. Lỗi REST thì giữ dữ liệu đã lưu và ghi `state='down'`. Dữ liệu mô phỏng chỉ xuất hiện với nhãn mô phỏng.

- [ ] **Step 1:** Lưu hai tệp mẫu từ thông điệp thật đã nhận (một dạng ghép của spot, một dạng ghép của vàng; bỏ mọi thứ không cần). Test `parse_kline_message`: đúng giá trị `close`, `is_final`, `interval="1m"`; JSON hỏng hoặc không phải kline trả `None`, không ném; `stream_url` ghép `btcusdt@kline_1m/ethusdt@kline_1m` chữ thường.
- [ ] **Step 2:** Test mô phỏng: `tick` cùng hạt giống cùng chuỗi giá; mọi giá > 0; một nến `1m` dựng từ các tick có `low <= open,close <= high`.
- [ ] **Step 3:** Test PG: `upsert_candle` hai lần cùng `open_time` cập nhật chứ không nhân đôi; nến đã `is_final` không bị ghi đè bởi tin trễ có `is_final=false`. Ghi nến thật vào ô có nến mô phỏng giữ nguyên bản ghi mô phỏng; đọc lịch sử theo nguồn không trả trùng thời điểm.
- [ ] **Step 4:** Test runner (tiêm `connect` giả): ngắt kết nối thì chờ rồi nối lại; không có tin 15 giây thì `feed_status.state='stale'`; tin trở lại thì `live`; chế độ `simulated` không mở kết nối nào.
- [ ] **Step 5:** `uv run --locked pytest -q` bốn tệp → FAIL. Thêm `websockets` bằng `uv add websockets` (cập nhật `uv.lock`), viết mã. Cập nhật ba test ghim head thành `0015_live_quotes` và `ALL_TABLES`.
- [ ] **Step 6:** Chạy bốn tệp cộng test migration → PASS.
- [ ] **Step 7:** Commit `feat(v3): tiến trình feed nhận nến Binance và bộ giả lập`.

### Task 21: Luồng SSE, Nginx và dịch vụ `feed`

**Files:**
- Create: `app/services/stream.py`, `app/api/v1/stream.py`
- Modify: `app/api/v1/router.py`, `deploy/compose.yaml`, `deploy/nginx/default.conf.template`, `docs/hop-dong/openapi.yaml`, `mau/v3.json`
- Test: `tests/test_v3_stream_pg.py`, `deploy/qa/` kiểm Nginx

**Interfaces — Produces:**
- `snapshot(db, *, watch_ids: Sequence[int], bar: tuple[int, str] | None, since: dict) -> StreamFrame` — `quotes` chỉ gồm mã có `live_quotes.ts` mới hơn `since`; `bar` là nến hiện tại của khung đang xem, tính từ nến `1m` bằng `resample_candles` (gồm nến chưa đóng); `status` từ `feed_status`.
- `GET /api/v1/stream?bar=<id>:<interval>&watch=<id,id,…>` (≤ 50 mã); phát `event: status` ngay khi mở, sau đó `event: quote` và `event: bar` mỗi khi có thay đổi (kiểm mỗi 1 giây), `: ping` mỗi 15 giây; đóng sau 600 giây; mỗi vòng dùng phiên DB ngắn riêng, **không giữ kết nối DB giữa các vòng**.
- Dịch vụ `feed` trong compose: `command: ["python","-m","app.feed"]`, `restart: unless-stopped`, giới hạn 256M, biến `IPRM_FEED_MODE` truyền từ môi trường.
- Nginx: khối `location = /api/v1/stream` với `proxy_buffering off; proxy_cache off; proxy_read_timeout 1h; proxy_http_version 1.1; add_header X-Accel-Buffering no;` đặt **trước** khối `/api/`.

- [ ] **Step 1:** Test PG: không đăng nhập 401; `bar=abc` 422; `watch` quá 50 mã 422; mở luồng nhận ngay một sự kiện `status`; ghi một `live_quotes` mới thì sự kiện `quote` đến trong ≤ 2 giây; `bar` đổi `c` theo giá mới; luồng tự đóng sau thời gian tiêm.
- [ ] **Step 2:** Chạy → FAIL. Viết mã. Phát SSE bằng generator đồng bộ trong thread pool để không chặn vòng lặp sự kiện.
- [ ] **Step 3:** Sửa Nginx và compose; `docker compose config` hợp lệ.
- [ ] **Step 4:** Dựng lại v3, kiểm qua cổng 9443: `curl -sk -N --max-time 5` luồng có cookie phiên nhận được sự kiện **liên tục** (không đợi hết 5 giây mới ra đồng loạt, nghĩa là không bị đệm).
- [ ] **Step 5:** Test và `kiem_tra_mau.py` → PASS. Commit `feat(v3): luồng SSE và dịch vụ feed`.

### Task 22: Biểu đồ và watchlist chạy trực tiếp

**Files:**
- Create: `src/v2/workspace/{useLiveStream.ts,live-model.ts,StatusBadge.tsx}`
- Modify: `LiveChart.tsx`, `WatchlistPanel.tsx`, `WorkspacePage.tsx`, `workspace.css`
- Test: `live-model.test.ts`

**Interfaces — Produces:**
- `live-model.ts`: `type StreamKey = {id: string; interval: WsInterval}`; `applyBar(bars: CandleBar[], incoming: {open_time: number; …}): CandleBar[]` — cùng `open_time` với nến cuối thì thay, mới hơn thì thêm, **cũ hơn nến cuối thì bỏ**; `applyQuote(rows, quote): InstrumentRow[]` (trả thêm `flash: "up"|"down"|null`); `staleState(lastEventAt: number, now: number, staleMs: number): "live"|"stale"`.
- `useLiveStream(key: StreamKey | null, watchIds: string[]): {status: LiveStatus; onBar; onQuote}` — dùng `EventSource`; đổi `key` thì **đóng luồng cũ trước khi mở luồng mới**; lỗi thì để trình duyệt tự nối lại, trạng thái hiện "Đang nối lại…".
- `StatusBadge`: "Trực tiếp ●" (xanh), "Trễ" (vàng), "Mất kết nối" (đỏ), "Mô phỏng" (xám) khi `feed_status.mode='simulated'` hoặc mã thuộc nguồn mô phỏng.
- `LiveChart` cập nhật nến cuối bằng `series.update()` thay vì dựng lại cả biểu đồ.

- [ ] **Step 1:** Test thuần: `applyBar` đúng ba nhánh và bỏ nến cũ; `applyQuote` đặt `flash` đúng chiều, giá bằng nhau thì `null`; `staleState` đúng ngưỡng.
- [ ] **Step 2:** `npm test -- live-model` → FAIL. Viết mã; `LiveChart` giữ vị trí cuộn và thu phóng của người dùng khi nến cập nhật (chỉ cuộn theo nến mới nếu người dùng đang ở mép phải).
- [ ] **Step 3:** Thử tay: nến BTC nhảy mỗi giây; đổi sang khung `1h` thì nến cuối khung giờ cập nhật tiếp; đổi sang `EURUSD` thì huy hiệu "Mô phỏng"; tắt dịch vụ `feed` 20 giây thì thấy "Mất kết nối", bật lại thì quay về "Trực tiếp".
- [ ] **Step 4:** Năm lệnh frontend → PASS. Commit `feat(v3): nến và watchlist cập nhật trực tiếp`. **Cuối giai đoạn 5**: bấm thử, ghi `nghiem-thu/giai-doan-5.md`, CI xanh.

---

# GIAI ĐOẠN 6 · Cảnh báo giá, email, Google

### Task 23: Cảnh báo giá — dữ liệu, đánh giá và API

**Files:**
- Create: migration `0016_price_alerts`, `app/analytics/price_cross.py`, `app/services/price_alerts.py`, `app/schemas/price_alerts.py`, `app/api/v1/price_alerts.py`
- Modify: `app/db/models.py`, `app/feed/runner.py` (gắn hook), `app/api/v1/router.py`, hợp đồng
- Test: `tests/test_v3_price_cross.py`, `tests/test_v3_price_alerts_pg.py`

**Interfaces — Produces:**
- Bảng `price_alerts(id bigint pk, user_id → users, instrument_id → instruments, target_price numeric(24,8) > 0, direction text ∈ {cross_up, cross_down}, status text ∈ {active, triggered, cancelled}, note text null, created_at, triggered_at null, triggered_price null, email_status text null ∈ {pending, sent, failed, skipped}, email_attempts int default 0)`; chỉ mục `(instrument_id) WHERE status='active'`. Tối đa 50 cảnh báo `active` mỗi người.
- `direction_for(last: Decimal, target: Decimal) -> str` (`cross_up` nếu `target > last`; bằng nhau → lỗi 422 `target_equals_price`).
- `crossed(prev: Decimal | None, price: Decimal, target: Decimal, direction: str) -> bool` — `prev=None` luôn `False`; `cross_up`: `prev < target <= price`; `cross_down`: `prev > target >= price`. **Giá nhảy qua mức vẫn tính là chạm.**
- `evaluate_price(db, *, instrument_id: int, prev: Decimal | None, price: Decimal, now: datetime) -> list[int]` — với mỗi cảnh báo `active` thỏa `crossed`, chạy `UPDATE … SET status='triggered', triggered_at, triggered_price, email_status='pending' WHERE id=:id AND status='active' RETURNING id` (chỉ ai thắng cập nhật mới ghi thông báo); ghi một dòng `notifications` (`kind='alert'`, tiêu đề "XAUUSD chạm 3.750", `link='#/bieu-do?s=XAUUSD'`) trong cùng giao dịch; trả danh sách id đã kích hoạt.
- API: `POST /price-alerts {instrument_id, target_price}` (hướng tự suy từ giá cuối), `GET /price-alerts?status=`, `PATCH /price-alerts/{id}` (chỉ `target_price`, tính lại hướng), `DELETE` (đặt `cancelled`), `GET /price-alerts/log` (cảnh báo đã kích hoạt, mới nhất trước, kèm `email_status`).

- [ ] **Step 1:** Test thuần `crossed`: bảng đủ các trường hợp — cắt lên thường, cắt xuống thường, nhảy qua mức (gap), chạm đúng mức, `prev=None`, giá đi xa mà không cắt, hướng ngược.
- [ ] **Step 2:** Test PG: hai lần `evaluate_price` cùng giá chỉ ghi **một** thông báo; hai luồng song song (hai phiên) chỉ một thắng; cảnh báo của người khác không lộ (404 khi sửa/xóa); `target_price=0` 422; vượt 50 cảnh báo 409; hủy rồi không kích hoạt; hạ cấp `0016` rồi nâng lại không lỗi.
- [ ] **Step 3:** Chạy → FAIL. Viết mã. Hook ở runner gọi `evaluate_price` cho mỗi lần giá đổi, `prev` lấy từ `live_quotes` **trước** khi ghi giá mới; mỗi vòng dùng phiên DB ngắn.
- [ ] **Step 4:** Cập nhật ba test ghim head thành `0016_price_alerts` và `ALL_TABLES`. Chạy các test liên quan và `kiem_tra_mau.py` → PASS.
- [ ] **Step 5:** Commit `feat(v3): cảnh báo giá theo cắt qua mức`.

### Task 24: Gửi email cảnh báo (SMTP xác thực)

**Files:**
- Create: `app/services/price_alert_mail.py`
- Modify: `app/services/mailer.py`, `app/core/config.py`, `app/feed/runner.py` (vòng gửi thư), `deploy/compose.mail.yaml` nếu cần
- Test: `tests/test_v3_mailer_auth.py`, `tests/test_v3_price_alert_mail_pg.py`

**Interfaces — Produces:**
- `send_mail(..., username: str | None = None, password: str | None = None, starttls: bool = False, ...)` — thêm tham số có mặc định, **không đổi hành vi cũ** (URL chứa tên người dùng hoặc mật khẩu vẫn bị từ chối). Khi `starttls`, gọi `starttls()` rồi `login()`; lỗi đăng nhập SMTP (535) là lỗi vĩnh viễn `smtp_auth_failed`.
- `Settings`: `smtp_user: str`, `smtp_password: SecretStr`, `smtp_starttls: bool` (bí danh `IPRM_SMTP_USER`, `IPRM_SMTP_PASSWORD`, `IPRM_SMTP_STARTTLS`).
- `send_pending(db, *, now: datetime, settings, send=send_mail) -> int` — lấy tối đa 20 cảnh báo `email_status='pending'` (khóa dòng `FOR UPDATE SKIP LOCKED`), người nhận là `users.email` của **chủ cảnh báo**, tiêu đề và nội dung tiếng Việt trung tính ("XAUUSD đã chạm 3.750 lúc 14:03 UTC. Giá hiện tại 3.751,2. Dữ liệu: Binance XAUUSDT."), đặt `sent` hoặc, sau 3 lần thất bại (`email_attempts`), `failed`. Chưa cấu hình `smtp_url` thì đặt `skipped`. Lỗi gửi **không** làm mất thông báo trong ứng dụng (đã ghi ở Task 23).

- [ ] **Step 1:** Test mailer (tiêm `smtp_factory` giả): có `starttls` thì gọi `starttls` trước `login`; sai mật khẩu → `MailError("smtp_auth_failed")` không thử lại; không `starttls` và không mật khẩu hoạt động như cũ; nội dung lỗi và log **không chứa mật khẩu**. Chạy lại toàn bộ test mailer cũ → vẫn PASS.
- [ ] **Step 2:** Test PG: thư gửi tới `users.email` dù thân yêu cầu có địa chỉ khác; gửi hỏng hai lần rồi đạt → `sent`; hỏng ba lần → `failed` và thông báo trong app vẫn còn; hai tiến trình chạy cùng lúc không gửi trùng một thư; `smtp_url` rỗng → `skipped`.
- [ ] **Step 3:** Chạy → FAIL. Viết mã. Vòng gửi chạy trong runner mỗi 5 giây, gọi `send_pending` bằng `asyncio.to_thread`.
- [ ] **Step 4:** Chạy test, `tests/test_v3_alerts_pg.py` và test mailer cũ → PASS.
- [ ] **Step 5:** Thử tay với Mailpit: đặt cảnh báo cách giá hiện tại một chút ở chế độ `simulated`, thấy thư trong Mailpit. Commit `feat(v3): gửi email cảnh báo giá, SMTP xác thực`.

### Task 25: Giao diện cảnh báo giá và nhật ký thông báo

**Files:**
- Create: `src/api/workspace.ts` (thêm hàm), `src/v2/workspace/alert-model.ts`
- Modify: `AlertsPanel.tsx`, `LiveChart.tsx`, `WorkspacePage.tsx`, `workspace.css`
- Test: `alert-model.test.ts`

**Interfaces — Produces:**
- `api/workspace.ts`: `listPriceAlerts(status?, signal?)`, `createPriceAlert(instrumentId, targetPrice, csrf)`, `updatePriceAlert(id, targetPrice, csrf)`, `cancelPriceAlert(id, csrf)`, `getAlertLog(signal?)`.
- `alert-model.ts`: `priceAtY(series, y): number` (đổi toạ độ chuột sang giá), `formatAlertLine(alert): string`, `emailStatusLabel(status): string` ("Đã gửi email", "Đang gửi", "Gửi email lỗi", "Chưa cấu hình email").
- `LiveChart`: chuột phải **trên trục giá** (x lớn hơn `chart.priceScale('right').width()` tính từ mép phải) mở menu "Thêm cảnh báo tại <giá>"; **Alt+A** thêm cảnh báo tại giá con trỏ; cảnh báo đang chạy hiện thành đường giá nét đứt có nhãn; nhấn vào nhãn mở hộp sửa mức giá hoặc hủy.
- `AlertsPanel`: tab "Đang chạy | Đã kích hoạt | Nhật ký", dòng nhật ký có giờ, mã, mức giá và nhãn email; khi có cảnh báo mới được kích hoạt (luồng `quote` cắt qua mức hoặc làm mới 10 giây) hiện toast và dòng mới.

- [ ] **Step 1:** Test thuần: `emailStatusLabel` đủ bốn nhánh; `formatAlertLine` có mã, hướng, mức; `priceAtY` đúng với hàm chuyển mẫu.
- [ ] **Step 2:** `npm test -- alert-model` → FAIL; viết mã.
- [ ] **Step 3:** Thử tay (chế độ `simulated`): chuột phải trục giá thêm cảnh báo cách giá hiện tại 0,05%; chờ giá chạm; thấy đường biến mất khỏi tab "Đang chạy", dòng mới ở "Nhật ký", chuông có thông báo, Mailpit có thư.
- [ ] **Step 4:** Năm lệnh frontend → PASS. Commit `feat(v3): cảnh báo giá trên biểu đồ và nhật ký thông báo`.

### Task 26: Đăng nhập bằng Google

**Files:**
- Create: migration `0017_google_login`, `app/services/google_oauth.py`, `docs/v3/google-dang-nhap.md`
- Modify: `app/db/models.py` (`User.google_sub`), `app/core/config.py`, `app/api/v1/auth.py`, `app/services/auth.py`, `app/schemas/auth.py`, `src/v2/pages/LoginPage.tsx`, hợp đồng
- Test: `tests/test_v3_google_oauth.py`, `tests/test_v3_google_login_pg.py`, `src/v2/pages/LoginPage.test.tsx`

**Interfaces — Produces:**
- Cột `users.google_sub text null`, chỉ mục duy nhất một phần `WHERE google_sub IS NOT NULL`. Người dùng chỉ đăng nhập Google nhận `password_hash` là chuỗi không thể khớp (`"!google"`); `verify_password` với giá trị này luôn `False` và **không ném lỗi**.
- `google_oauth.py`: `new_flow() -> FlowState(state, nonce, verifier)`; `code_challenge(verifier) -> str` (S256, base64url không đệm); `authorize_url(settings, flow) -> str`; `exchange_code(settings, code, verifier, http_post=_post_form) -> dict`; `GoogleIdentity(sub: str, email: str, name: str)`; `validate_claims(claims: dict, *, settings, nonce: str, now: datetime) -> GoogleIdentity` — kiểm `iss ∈ {https://accounts.google.com, accounts.google.com}`, `aud == client_id`, `exp > now`, `nonce` khớp, `email_verified is True`; sai bất kỳ điều nào ném `ApiError` `google_login_failed` (thông báo chung, không lộ lý do).
- `auth_service.login_with_google(db, identity, *, now, ip_address, user_agent, request_id) -> LoginOutcome`: có `google_sub` thì dùng; chưa có mà email trùng tài khoản hiện có (không phân biệt hoa thường) thì **liên kết** (ghi `audit` `google_linked`), trừ khi tài khoản đó là `role='admin'` thì từ chối; chưa có tài khoản thì tạo mới với `role='user'`, `display_name` từ Google (cắt 100 ký tự). `is_active=false` → từ chối. Không đụng bộ đếm khóa mật khẩu.
- Route: `GET /auth/providers → {"google": bool}`; `GET /auth/google/start` đặt cookie ngắn hạn ký (`state`, `nonce`, `verifier`, hết hạn 10 phút, `HttpOnly`, `Secure`, `SameSite=Lax`) rồi chuyển hướng 302 tới Google; `GET /auth/google/callback?code=&state=` kiểm cookie, `state`, trao đổi mã, kiểm claims, tạo phiên (như `login_user`), xóa cookie ngắn hạn, chuyển 302 về `/v2/#/bieu-do`. Chưa cấu hình → `start` trả 404.
- `LoginPage`: hiện nút "Đăng nhập với Google" khi `providers.google` đúng; mật khẩu vẫn là cách mặc định.

- [ ] **Step 1:** Test thuần: `code_challenge` khớp vector mẫu RFC 7636 (verifier `dBjftJeZ4CVP-mB92K27uhbUJU1p1r_wW1gFWFOEjXk` → challenge `E9Melhoa2OwvFrEMTJguCHaoeK1t8URWbuGJSstw-cM`); `validate_claims` bảng từ chối: sai `iss`, sai `aud`, hết hạn, sai `nonce`, `email_verified` sai hoặc thiếu, thiếu `sub`.
- [ ] **Step 2:** Test PG (tiêm `http_post` giả trả id_token mẫu): tạo tài khoản mới; đăng nhập lại cùng `sub` không tạo bản sao; email trùng tài khoản mật khẩu thì liên kết và ghi audit; email trùng **tài khoản `role='admin'`** thì **từ chối** (quản trị viên chỉ đăng nhập bằng mật khẩu), và mọi tài khoản mới tạo từ Google là `user`; tài khoản bị khóa từ chối; `state` sai hoặc thiếu cookie từ chối và **không** tạo phiên; bước `start` khi chưa cấu hình trả 404; `login` bằng mật khẩu cho tài khoản chỉ có Google trả 401 `invalid_credentials` như người dùng sai mật khẩu.
- [ ] **Step 3:** Chạy → FAIL. Viết mã. `http_post` dùng `urllib.request` tới `https://oauth2.googleapis.com/token`, hết hạn 10 giây, không in `client_secret` hay `code` vào log.
- [ ] **Step 4:** Viết `docs/v3/google-dang-nhap.md` cho Chủ dự án: tạo dự án Google Cloud → Màn hình đồng ý OAuth (chế độ Thử nghiệm, thêm email thử) → Thông tin xác thực → "ID khách OAuth" loại Ứng dụng web → URI chuyển hướng `https://localhost:9443/api/v1/auth/google/callback` (nếu Google từ chối HTTPS localhost thì dùng `http://localhost:<cổng>` và đặt `IPRM_PUBLIC_BASE_URL` tương ứng) → đặt hai biến vào `.env` cục bộ. Ghi rõ **không dán khóa vào chat, Git hay ảnh chụp**.
- [ ] **Step 5:** Test và test đăng nhập cũ (`tests/test_auth*.py`, `LoginPage.test.tsx`), `kiem_tra_mau.py`, năm lệnh frontend → PASS. Cập nhật ba test ghim head thành `0017_google_login`.
- [ ] **Step 6:** Commit `feat(v3): đăng nhập bằng Google`. **Cuối giai đoạn 6**: bấm thử bằng Mailpit (và Gmail/Google thật nếu Chủ dự án đã đặt khóa), ghi `nghiem-thu/giai-doan-6.md` ghi rõ phần nào chạy bằng dữ liệu thật phần nào bằng giả lập; CI xanh.

---

# GIAI ĐOẠN 7 · Công cụ vẽ

### Task 27: Lưu nét vẽ và hình học nền

**Files:**
- Create: migration `0018_chart_drawings`, `app/services/drawings.py`, `app/schemas/drawings.py`, `app/api/v1/drawings.py`, `src/v2/workspace/drawing/{types.ts,geometry.ts}`
- Modify: `app/db/models.py`, `router.py`, hợp đồng
- Test: `tests/test_v3_drawings_pg.py`, `drawing/geometry.test.ts`

**Interfaces — Produces:**
- Bảng `chart_drawings(user_id → users, instrument_id → instruments, document jsonb, version int, updated_at, PK(user_id, instrument_id))`.
- `GET /instruments/{id}/drawings → {version, drawings: []}` (chưa có thì `version 0`, rỗng); `PUT` nhận `{base_version, drawings}`: `base_version` lệch → 409 `drawings_conflict`; tối đa 200 nét; thân tối đa 48 KB (vượt trả 413 `drawings_too_large`, mã của ứng dụng chứ không phải của Nginx); mỗi nét phải có `id`, `tool` thuộc danh sách công cụ, `points` 1–5 điểm `{t: int, p: finite number}`.
- `types.ts`: `ToolId` (danh sách ở Task 28–30), `Point = {t: number; p: number}`, `Drawing = {id: string; tool: ToolId; points: Point[]; style: {color: string; width: number; dash: boolean}; locked: boolean; hidden: boolean; text?: string}`.
- `geometry.ts` (hàm thuần, kiểm bằng số): `extendLine(a: Point, b: Point, range: {t0: number; t1: number}): [Point, Point]`, `parallelOffset(a, b, c): [Point, Point]`, `fibLevels(a: Point, b: Point, levels: readonly number[]): {level: number; p: number}[]`, `fibExtension(a, b, c, levels)`, `pitchfork(a, b, c, variant: "andrews"|"schiff"): {median: [Point, Point]; upper: [Point, Point]; lower: [Point, Point]}`, `gannFanAngles(a: Point, b: Point): {ratio: string; to: Point}[]`, `regressionChannel(points: Point[], k: number): {mid: [Point,Point]; upper: [Point,Point]; lower: [Point,Point]}`.

- [ ] **Step 1:** Test hình học bằng số cụ thể: `fibLevels` từ 100 đến 200 với `[0, 0.382, 0.5, 0.618, 1]` → `[200, 161.8, 150, 138.2, 100]` (sai số 1e-9); `parallelOffset` cho đường song song cùng độ dốc đi qua điểm thứ ba; `pitchfork` Andrews có đường giữa đi qua điểm đầu và trung điểm đoạn B–C; `extendLine` cắt đúng hai mép thời gian; `regressionChannel` trên các điểm thẳng hàng có kênh rộng 0.
- [ ] **Step 2:** Test PG: lưu rồi đọc lại giống nhau; người B không thấy nét của A (đọc trả rỗng, không lộ); `base_version` cũ → 409; 201 nét → 422; thân 49 KB → 413 `drawings_too_large`; `tool` lạ → 422; điểm `NaN` → 422.
- [ ] **Step 3:** Chạy → FAIL. Viết mã. Cập nhật ba test ghim head thành `0018_chart_drawings` và `ALL_TABLES`.
- [ ] **Step 4:** Chạy → PASS. Commit `feat(v3): lưu nét vẽ và hình học công cụ vẽ`.

### Task 28: Bộ máy vẽ, thanh công cụ và nhóm Đường, Kênh

**Files:**
- Create: `drawing/{engine.ts,primitives.ts,tools.ts,Toolbar.tsx}`
- Modify: `LiveChart.tsx`, `WorkspacePage.tsx`, `workspace.css`
- Test: `drawing/engine.test.ts`

**Interfaces — Produces:**
- `tools.ts`: `TOOL_GROUPS: {id: string; label: string; tools: {id: ToolId; label: string; points: number; shortcut?: string}[]}[]` với nhóm Đường (`trend`, `horizontal`, `ray`, `extended`, `vertical`) và Kênh (`parallel-channel`, `regression-channel`).
- `engine.ts`: `createEngine({chart, series, intervalSeconds, onChange})` trả `{setTool(id: ToolId | null); setDrawings(list); getDrawings(); select(id); deleteSelected(); toggleLock(id); setHidden(all: boolean)}`; chuyển toạ độ chuột sang `Point` bằng `coordinateToTime` và, với vị trí **phía sau nến cuối**, bằng `coordinateToLogical` cộng ngoại suy `lastTime + (logical - lastLogical) × intervalSeconds`; kéo điểm neo để sửa; Esc hủy nét đang vẽ; Delete xóa nét đang chọn; nét bị khóa không kéo được.
- `primitives.ts`: `DrawingPrimitive implements ISeriesPrimitive` vẽ canvas theo `Drawing`, một primitive mỗi nét.
- Lưu tự động: sau 800 ms từ lần sửa cuối gọi `PUT drawings`; lỗi 409 thì tải lại phiên bản mới nhất và báo người dùng.
- `Toolbar`: mỗi nhóm là một nút mở menu thả có ô "Tìm công cụ"; nút con trỏ, tẩy (xóa nét đang chọn), khóa, ẩn tất cả. Menu có tên công cụ tiếng Việt, ví dụ "Đường xu hướng".

- [ ] **Step 1:** Test engine (jsdom, biểu đồ giả): chọn công cụ `trend`, hai lần nhấn tạo một nét có hai điểm; Esc giữa chừng hủy; nhấn ở vùng sau nến cuối cho `t` lớn hơn nến cuối đúng bội số `intervalSeconds`; nét bị khóa không đổi khi kéo; `deleteSelected` bỏ đúng nét.
- [ ] **Step 2:** `npm test -- engine` → FAIL; viết mã.
- [ ] **Step 3:** Thử tay: vẽ đường xu hướng, kênh song song, đường ngang; tải lại trang vẫn còn; đổi sang mã khác thì nét của mã cũ không hiện; đổi khung giờ nét vẫn nằm đúng giá và thời gian.
- [ ] **Step 4:** Năm lệnh frontend → PASS. Commit `feat(v3): bộ máy vẽ, nhóm Đường và Kênh`.

### Task 29: Nhóm Pitchfork và Fibonacci

**Files:** Modify `tools.ts`, `primitives.ts`; Test `drawing/primitives.test.ts` (kiểm danh sách hình do primitive tạo, không kiểm điểm ảnh).

**Interfaces:** Consumes `pitchfork`, `fibLevels`, `fibExtension` (Task 27). Thêm `ToolId`: `pitchfork`, `schiff-pitchfork`, `fib-retracement`, `fib-extension`, `fib-fan`. Mức Fibonacci mặc định `[0, 0.236, 0.382, 0.5, 0.618, 0.786, 1]`, mở rộng thêm `[1.272, 1.618]`; nhãn hiển thị mức và giá.

- [ ] **Step 1:** Test: primitive `fib-retracement` sinh đúng 7 đường với giá khớp `fibLevels`; `pitchfork` sinh ba đường song song; `fib-extension` cần ba điểm và không vẽ khi mới có hai.
- [ ] **Step 2:** Chạy → FAIL; viết mã; chạy lại → PASS.
- [ ] **Step 3:** Thử tay mỗi công cụ một lần. Commit `feat(v3): công cụ Pitchfork và Fibonacci`.

### Task 30: Nhóm Gann và Hình học

**Files:** Modify `tools.ts`, `primitives.ts`, `geometry.ts`; Test `geometry.test.ts`, `primitives.test.ts`.

**Interfaces:** Thêm `ToolId`: `gann-fan`, `gann-box`, `rectangle`, `ellipse`, `triangle`; `text` (ghi chú) và `flag` (cờ đánh dấu) cũng vào nhóm này. `gannBox(a: Point, b: Point): {h: {ratio: number; p: number}[]; v: {ratio: number; t: number}[]}` với tỷ lệ `[0, 0.25, 0.382, 0.5, 0.618, 0.75, 1]`.

- [ ] **Step 1:** Test `gannFanAngles` cho ra các tỷ lệ `1x1, 1x2, 2x1, 1x3, 3x1, 1x4, 4x1` với điểm đích có độ dốc đúng; `gannBox` đúng giá trị; hình chữ nhật chuẩn hóa hai điểm bất kể thứ tự kéo.
- [ ] **Step 2:** Chạy → FAIL; viết mã; chạy lại → PASS.
- [ ] **Step 3:** Thử tay. Commit `feat(v3): công cụ Gann và hình học`.

### Task 31: Lớp price action tự phát hiện

**Files:** Create `drawing/price-action.ts`, `drawing/PriceActionToggle.tsx`; Test `drawing/price-action.test.ts`.

**Interfaces — Produces:** thuần, nhận `Candle[]` đã hiển thị:
- `findFairValueGaps(bars: Bar[]): Gap[]` — `Gap = {startIndex, endIndex: number | null, top, bottom: number, kind: "up"|"down", filled: boolean}`; khoảng trống tăng khi `bars[i].low > bars[i-2].high` (vùng từ `high[i-2]` đến `low[i]`); giảm khi `bars[i].high < bars[i-2].low`; `filled` khi một nến sau đó **đóng cửa** trong hoặc xuyên vùng.
- `findOrderBlocks(bars: Bar[], atrPeriod = 14, impulse = 1.5): Block[]` — nến ngược chiều cuối cùng trước một nến có thân lớn hơn `impulse × ATR`; vùng là `[low, high]` của nến đó.
- `findLiquidityLevels(bars: Bar[], tolerance = 0.0005): Level[]` — đỉnh hoặc đáy xoay (cửa sổ 2 trái 2 phải) có ít nhất hai điểm trong dung sai tương đối; `Level = {price, touches, side: "high"|"low"}`.
- Giao diện: ba công tắc "Vùng chênh lệch giá (FVG)", "Khối lệnh (Order Block)", "Thanh khoản"; vùng vẽ mờ, nhãn trung tính ("Vùng chênh lệch tăng"), **không** có chữ "mua/bán".

- [ ] **Step 1:** Test bằng nến dựng tay: chuỗi ba nến `[high 10], [x], [low 12]` có đúng một FVG tăng vùng `10–12`; nến sau đóng cửa ở 11 thì `filled=true`; chuỗi không có khoảng trống trả rỗng; ATR phẳng và không nến xung lực thì không có order block; hai đỉnh 100,00 và 100,03 trong dung sai gộp thành một mức `touches=2`; dung sai 0 không gộp.
- [ ] **Step 2:** Chạy → FAIL; viết mã; chạy lại → PASS.
- [ ] **Step 3:** Thử tay trên BTCUSDT khung 5 phút: ba lớp bật tắt được, không làm chậm cuộn và thu phóng (nến ≤ 1500). Commit `feat(v3): lớp price action tự phát hiện`. **Cuối giai đoạn 7**: bấm thử cả hai nhóm công cụ còn lại, ghi `nghiem-thu/giai-doan-7.md`, CI xanh.

---

# CHỐT

### Task 32: Kiểm tổng, e2e, CI, kịch bản demo

**Files:**
- Create: `frontend/e2e/v2-ban-bieu-do.e2e.ts`
- Modify: `.github/workflows/ci.yml`, `docs/v3/kich-ban-demo.md`, `README.md` (mục v3), `deploy/demo-seed.*` nếu cần gọi `seed-instruments`

- [ ] **Step 1:** e2e (chạy sau các tệp `v2-*` cũ, **chế độ `simulated`** để không phụ thuộc mạng): đăng nhập; mở `#/bieu-do?s=BTCUSDT&i=1m` thấy nến và huy hiệu "Mô phỏng"; đổi sang `1h`; gắn cờ `EURUSD` thấy ở "Yêu thích" và còn sau khi tải lại; mở tìm kiếm bằng Ctrl+K, lọc "nvda", chọn; đặt cảnh báo giá, chờ kích hoạt, thấy dòng ở "Nhật ký" và thư ở Mailpit (API của Mailpit); vẽ một đường xu hướng, tải lại thấy còn; cột phải đúng thứ tự Watchlist → Cảnh báo → Lịch.
- [ ] **Step 2:** CI: job Playwright v2 đặt `IPRM_FEED_MODE=simulated` và dựng thêm dịch vụ `feed`; một job nhẹ `feed-parse` chạy test phân tích tin Binance bằng tệp mẫu. Job chạy trực tiếp tới Binance **không** đưa vào CI.
- [ ] **Step 3:** Mở rộng kịch bản demo (cũ 8 phút → 10 phút): thêm đoạn bàn biểu đồ trực tiếp, cảnh báo giá, vẽ fib, và đoạn **dự phòng khi mất mạng** (chuyển `IPRM_FEED_MODE=simulated`, lệnh cụ thể).
- [ ] **Step 4:** Chạy đủ: pytest toàn bộ, hợp đồng, FX-1…7, năm lệnh frontend, e2e trên v3. Dựng lại v3, đối chiếu v2 vẫn healthy (cổng 8443, migration `0010`).
- [ ] **Step 5:** Commit `docs(v3): kịch bản demo và e2e bàn biểu đồ`; ghi `nghiem-thu/giai-doan-7.md` phần tổng kết, đợi Chủ dự án duyệt. **Không merge `main`, không tag.**

---

## Danh sách nghiệm thu cuối (14 mục)

1. `#/bieu-do` mở được; nến và khối lượng hiện cho BTCUSDT, XAUUSD, EURUSD, AAPL.
2. Chọn đủ sáu khung giờ; đổi khung không mất vị trí mã.
3. Watchlist chia nhóm, tab Tăng/Giảm đúng; gắn cờ lên đầu và còn sau khi tải lại.
4. Tìm kiếm bằng Ctrl+K lọc đúng theo mã và tên; chọn là chuyển biểu đồ.
5. Cột phải theo thứ tự Watchlist, Cảnh báo, Lịch kinh tế; lịch tự hiện số thực tế khi đến giờ.
6. Chế độ `live`: nến BTCUSDT và XAUUSD nhảy trong 10 giây; giá khớp nguồn Binance sai lệch dưới 0,1%.
7. Tắt `feed` 20 giây thấy "Mất kết nối", bật lại tự quay về "Trực tiếp".
8. Chế độ `simulated` chạy đủ mọi mã khi không có mạng.
9. Đặt cảnh báo giá bằng chuột phải trục giá và Alt+A; giá chạm thì có đúng **một** thông báo và **một** thư.
10. Email lỗi không làm mất thông báo trong ứng dụng; nhật ký hiện trạng thái email.
11. Đăng nhập Google: tạo mới, liên kết tài khoản cũ, từ chối `email_verified` sai (kiểm bằng bộ giả; bản thật nếu có khóa).
12. Vẽ được ít nhất một công cụ ở mỗi nhóm đã làm; lưu, tải lại, đổi khung giờ vẫn đúng; nét của người khác không lộ.
13. Ba lớp price action bật tắt được và không có lời khuyên mua bán.
14. CI toàn bộ xanh trên đúng commit nghiệm thu; v2 (cổng 8443) không đổi; `main` vẫn ở `d093ed1`.

## Rủi ro đã nhận

| Rủi ro | Mức | Xử lý trong plan |
|---|---|---|
| Binance đổi đường dẫn hoặc chặn vùng | Trung bình | Địa chỉ trong cấu hình, chế độ `simulated`, test phân tích bằng mẫu thật |
| Mạng phòng báo cáo hạn chế | Trung bình | Kịch bản demo có bước chuyển sang `simulated` |
| Google từ chối URI gọi lại HTTPS localhost | Thấp–trung bình | `IPRM_PUBLIC_BASE_URL`, hướng dẫn dùng `http://localhost` |
| Công cụ vẽ vượt thời gian | Cao | Thứ tự cắt ở bảng giai đoạn; mỗi nhóm công cụ độc lập |
| SSE bị Nginx hoặc thiết bị mạng đệm | Trung bình | Task 21 có kiểm trực tiếp qua cổng 9443 bằng `curl -N` |
| RAM thấp khi chạy thêm `feed` | Thấp | Giới hạn 256M, một kết nối; CI dựng stack thay máy cục bộ |

## Tự rà plan

- **Phủ yêu cầu:** bố cục (17–19), công cụ vẽ bảy nhóm (27–31), watchlist forex/chỉ số/cổ phiếu (15, 18), cảnh báo giá, thư trước rồi nhật ký riêng dưới watchlist (23–25), lịch kinh tế ngay dưới cảnh báo (19), tìm kiếm và cờ đỏ (18), đăng nhập Google và thư về Gmail (24, 26), nến realtime vàng và BTC (20–22). Không có yêu cầu nào thiếu task.
- **Nhất quán tên:** `InstrumentRow`, `WsInterval`, `Candle`, `merge_tick`, `evaluate_price`, `send_pending`, `login_with_google`, `ToolId`, `Drawing` được định nghĩa ở task đầu và dùng nguyên tên ở task sau.
- **Điều chỉnh so với đề xuất lúc trò chuyện:** truyền trình duyệt dùng SSE thay cho WebSocket (S4); kéo đường cảnh báo để đổi mức giá được thay bằng bấm nhãn rồi sửa (Task 25), vì kéo thả trên biểu đồ chưa có bộ máy chọn đối tượng trước Task 28.
