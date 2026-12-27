# Thiết kế: Sửa đặt cảnh báo giá từ AI & Thông báo Email + Web tức thì khi giá chạm ngưỡng

Ngày: 2026-12-27  
Phạm vi repo: `c:\iprm-w\v3` (`frontend` + `backend`)

---

## 1. Mục tiêu & Lý do (Intent & Why)

Khi người dùng chat với Trợ lý AI yêu cầu đặt cảnh báo giá (ví dụ: *"hãy đặt cảnh báo giá tại 49.200"* trên BTCUSDT), bấm **Xác nhận** quay một lúc rồi hoàn tất nhưng **không có đường cảnh báo nào xuất hiện trên biểu đồ**. Đồng thời, khi giá thị trường chạm mức cảnh báo, người dùng cần nhận được thông báo **ngay lập tức** (gửi email tức thì và bật thông báo ngay trên web) thay vì phải chờ chu kỳ ngủ 5 giây hay tải lại trang.

### Nguyên nhân gốc đã xác minh trong mã nguồn
1. **Nhầm dấu chấm hàng nghìn tiếng Việt (`49.200` → `49.2`)**: `normalizeTargetPrice` (`frontend/src/api/workspace.ts`) chỉ chấp nhận `.` là dấu thập phân; cả trường hợp AI trả chuỗi `"49.200"` lẫn AI tự parse thành số JSON `49.2` đều dẫn tới tạo cảnh báo ở mức `49.2` trên mã có giá ~`49.400`. Trên biểu đồ, `49.2` nằm ngoài khung nhìn Y nên `draw.ts` (`if (y < 0 || y > mh) continue`) không vẽ ra màn hình.
2. **Khớp tên mã quá cứng & chưa đồng bộ hiển thị**: `findInstrument` chỉ khớp chính xác `BTCUSDT` (nếu AI trả `BTC` hoặc `BTC/USDT` sẽ báo không tìm thấy); khi đang xem mã khác hoặc đang ở trang `Cảnh báo`, tạo xong không tự chuyển/làm mới đúng màn hình.
3. **Độ trễ 5 giây khi gửi email**: `run_mailer` trong `backend/app/feed/runner.py` ngủ cứng `5.0s` mỗi vòng thay vì thức dậy ngay khi `evaluate_price` kích hoạt cảnh báo.
4. **Chưa đẩy sự kiện kích hoạt tức thì xuống trình duyệt**: Luồng SSE `/api/v1/stream` hiện chỉ phát `status`, `quote`, `bar` mà chưa phát `alert` khi cảnh báo của người dùng vừa chuyển sang `triggered`.

---

## 2. Goals, Non-goals & Anti-goals

### Goals
- Chuẩn hóa thông minh giá đích (`parseAiTargetPrice`) cho cả số kiểu Việt (`49.200`, `49.200,50`) và quốc tế (`49,200.50`, `$49,200`), đồng thời phát hiện & sửa lỗi lệch bậc 1000× (như `49.2` trên mã đang giao dịch ~`49.400`) trước khi hiển thị thẻ Xác nhận và trước khi gửi API.
- Hỗ trợ khớp alias tên mã (`BTC`, `BTC/USDT`, `BTC-USDT` → `BTCUSDT`; `XAU`, `XAU/USD` → `XAUUSD`).
- Sau khi xác nhận tạo cảnh báo thành công: làm mới ngay vạch cảnh báo trên `WorkspacePage`, làm mới `AlertsPage` (nếu đang mở), và chuyển sang đúng mã nếu đang ở Bàn biểu đồ nhưng xem mã khác.
- Đánh thức `run_mailer` **ngay lập tức** qua `asyncio.Event` ngay khi `evaluate_price` kích hoạt ≥ 1 cảnh báo, không phải chờ hết `5.0s` ngủ định kỳ.
- Phát sự kiện SSE `event: alert` từ `/api/v1/stream` (trên 4 trang đang mở luồng SSE: `bieu-do`, `phan-tich`, `tong-quan`, `canh-bao`) cho đúng `user_id` của phiên ngay khi có cảnh báo vừa kích hoạt sau thời điểm mở luồng; frontend nhận `onAlert` để bật toast ngay lập tức (tôn trọng cờ `notify_in_app` của người dùng), làm mới vạch cảnh báo trên biểu đồ và trang Cảnh báo.
- Nhắc nhẹ người dùng lúc tạo cảnh báo nếu họ đang tắt tùy chọn `notify_email` trong Hồ sơ (tránh trường hợp email bị `skipped` âm thầm).

### Non-goals
- Không thay đổi nhà cung cấp SMTP (giữ nguyên `mailer.py` + `IPRM_SMTP_URL` sẵn có).
- Không bổ sung kênh SMS/Telegram trong đợt này (chỉ tập trung Email tức thì + Thông báo tức thì trên web).
- Không chạy Alembic DB migration để mở rộng `ck_price_alerts_source` cho nguồn `twelvedata` trong đợt này (cảnh báo giá tiếp tục áp dụng cho 3 nguồn đã có trong schema: `binance_spot`, `binance_futures`, `simulated`; hỗ trợ `twelvedata` tách riêng khi cần migration DB).
- Không mở thêm kết nối SSE mới cho các trang không thuộc luồng thị trường (`danh-muc`, `giao-dich`, `rui-ro`, `bao-cao`, `ho-so`).
- Không thay đổi giao thức bảo mật CSRF hay quyền sở hữu cảnh báo (email vẫn luôn lấy từ `users.email` phía server).

### Anti-goals
- **Không** tự nhân 1000× cho các mã có giá thực sự nhỏ (ví dụ `XRPUSDT` ~ `0.80`, `EURUSD` ~ `1.08`) hoặc khi người dùng thực sự muốn đặt mức giá khác xa nhưng không phải lệch ~1000×. Quy tắc chỉnh lệch bậc chỉ kích hoạt khi giá thô nhỏ hơn `0.05 × referencePrice` VÀ `raw × 1000` nằm trong khoảng hợp lý `[0.5 × referencePrice, 2.0 × referencePrice]` (kèm `referencePrice >= 100`).
- **Không** gửi trùng lặp toast/SSE `event: alert` cho các cảnh báo cũ đã kích hoạt từ trước lúc mở luồng SSE (chỉ phát cảnh báo kích hoạt sau mốc `stream_started_at` và theo dõi `seen_alert_ids` trong phiên luồng).
- **Không** để lỗi SMTP làm gián đoạn luồng nhận giá hoặc làm kẹt vòng `run_mailer`.

---

## 3. Ràng buộc kỹ thuật (Constraints)

- Frontend chạy trên React 19 + TypeScript + Vitest (`c:\iprm-w\v3\frontend`).
- Backend chạy trên FastAPI + SQLAlchemy + pytest (`c:\iprm-w\v3\backend`).
- Giữ nguyên contract API hiện có của `POST /api/v1/price-alerts` (vẫn chỉ nhận `instrument_id` và `target_price: Decimal`), không phá vỡ bất kỳ test hiện có nào ở cả backend lẫn frontend.

---

## 4. Các hướng tiếp cận đã cân nhắc (Approaches)

1. **Hướng 1 (Đã chọn): Sửa triệt để luồng đặt cảnh báo AI + Đánh thức Email tức thì + Đẩy SSE `event: alert` tức thì trên web**
   - Giải quyết dứt điểm cả 2 gốc rễ: chuẩn hóa giá Việt/lệch bậc 1000× + alias mã + làm mới UI, đồng thời rút độ trễ email xuống tức thì bằng `asyncio.Event` + phủ cả Twelve Data + đẩy sự kiện `event: alert` qua SSE hiện có.
2. **Hướng 2 (Loại): Chỉ sửa parse giá & đánh thức `run_mailer` (không có SSE `event: alert`)**
   - Nhanh hơn nhưng người dùng đang mở web vẫn không thấy thông báo bật lên ngay lập tức khi giá chạm mà phải chờ poll/reload.

---

## 5. Thiết kế chi tiết

### 5.1. Chuẩn hóa giá & alias mã cho cảnh báo AI (`frontend/src/v3/assistant/price-alert-normalize.ts`)

Tạo module thuần dễ test với 2 hàm chính:
1. **`resolveInstrumentBySymbol(instruments: readonly InstrumentRow[], rawSymbol: string): InstrumentRow | undefined`**:
   - Chuẩn hóa `cleaned = rawSymbol.trim().toLocaleUpperCase("en-US")`.
   - Bước 1: Khớp chính xác `symbol === cleaned`.
   - Bước 2: Khớp sau khi bỏ dấu `/`, `-`, khoảng trắng (`BTC/USDT` / `BTC-USDT` → `BTCUSDT`).
   - Bước 3: Khớp theo tiền tố tài sản cơ sở phổ biến (`cleaned + "USDT"` hoặc `cleaned + "USD"`, ví dụ `BTC` → `BTCUSDT`, `XAU` → `XAUUSD`).
2. **`resolveAiAlertTargetPrice(raw: string | number, referencePrice?: number | null): { normalized: string; adjustedFromScale: boolean } | null`**:
   - Làm sạch chuỗi: bỏ khoảng trắng, ký hiệu tiền tệ (`$`, `₫`, `USD`, `USDT`).
   - Xử lý định dạng số Việt & quốc tế:
     - Có cả `.` và `,`: dấu xuất hiện sau là dấu thập phân (`49.200,5` → `49200.5`; `49,200.5` → `49200.5`).
     - Chỉ có `.` và khớp dạng phân tách hàng nghìn `^\d{1,3}(?:\.\d{3})+$` (ví dụ `49.200`, `1.250.000`): nếu `referencePrice` ≥ 100 và giá bỏ dấu chấm gần `referencePrice` hơn giá giữ dấu chấm (hoặc có từ 2 dấu chấm trở lên như `1.250.000`), coi `.` là dấu hàng nghìn (`49200`).
     - Chỉ có `,`: nếu khớp dạng hàng nghìn `^\d{1,3}(?:,\d{3})+$` và `referencePrice` ≥ 100 thì bỏ `,` (`49,200` → `49200`); ngược lại coi `,` là dấu thập phân (`1,085` → `1.085`).
   - Chống lỗi LLM tự đổi `"49.200"` thành số JSON `49.2`:
     - Nếu `referencePrice != null && referencePrice >= 100` và giá trị số `val < referencePrice * 0.05` và `val * 1000 >= referencePrice * 0.5 && val * 1000 <= referencePrice * 2.0`: nhân `1000`, chuẩn hóa lại qua `normalizeTargetPrice` và đặt `adjustedFromScale = true`.
   - Cuối cùng chuẩn hóa bằng `normalizeTargetPrice(...)` để đảm bảo khớp `Decimal(24, 8)` và > 0.

**Tích hợp UI & thực thi:**
- `AssistantDrawer.tsx` / `formatActionParamsPreview`: nhận thêm hàm tra cứu giá tham chiếu (hoặc `resolvedPrice`) để hiển thị đúng giá đã chuẩn hóa ngay trên thẻ Xác nhận (ví dụ `Giá đích: 49.200`, kèm ghi chú nếu vừa tự hiệu chỉnh từ `49.2`).
- `skills.ts` (`executeSkillAction` nhánh `price_alert`):
  - Dùng `resolveInstrumentBySymbol` và `resolveAiAlertTargetPrice(action.params.target_price, refPrice)`.
  - Gọi `createPriceAlert(inst.id, normalized, ctx.csrfToken)`.
  - Nếu đang ở `bieu-do` nhưng xem mã khác `inst.symbol`, gọi `ctx.navigate("bieu-do", { s: inst.symbol })`.
  - Gọi `ctx.dispatchChart({ kind: "refresh_alerts" })` và `ctx.onAlertCreated?.()` (làm mới `AlertsPage` nếu đang mở).
  - Nếu `ctx.notifyEmailEnabled === false`, kèm ghi chú nhẹ trong message/toast nhắc bật gửi email trong Hồ sơ.

### 5.2. Đánh thức Email tức thì (`backend/app/feed/runner.py`)

- Thêm `self._mail_wake = asyncio.Event()` và lưu `self._loop: asyncio.AbstractEventLoop | None = None` khi `run_mailer` bắt đầu chạy.
- Trong `on_alert_tick`: lưu kết quả `fired = evaluate_price(...)`; sau `db.commit()`, nếu `fired` khác rỗng, đánh thức ngay `self._notify_mailer()` (dùng `self._loop.call_soon_threadsafe(self._mail_wake.set)` khi gọi từ thread khác hoặc `self._mail_wake.set()` trên cùng event loop).
- Trong `run_mailer`: thay `await self._mail_sleep(self._mail_seconds)` bằng chờ `FIRST_COMPLETED` giữa `self._mail_wake.wait()`, `self._mail_sleep(self._mail_seconds)` và `stop.wait()`, rồi `self._mail_wake.clear()` trước vòng kế tiếp. Nhờ vậy:
  - Khi có cảnh báo vừa kích hoạt → `send_pending()` chạy **ngay lập tức** (độ trễ mili-giây).
  - Khi không có kích hoạt mới hoặc có email lỗi tạm cần retry → vẫn giữ chu kỳ `self._mail_seconds` (5s) an toàn như cũ.

### 5.3. Đẩy thông báo kích hoạt tức thì qua SSE (`backend/app/services/stream.py`, `frontend/src/v2/workspace/useLiveStream.ts`, `frontend/src/v3/App.tsx`)

1. **Backend (`backend/app/services/stream.py`)**:
   - `StreamFrame` thêm trường `alerts: list[dict[str, Any]] = field(default_factory=list)`.
   - `sse_frames` ghi nhận mốc `started_at = now()` lúc mở luồng và tập `seen_alert_ids: set[int] = set()` trong `since`.
   - Trong mỗi vòng `snapshot(..., user_id=session.user.id)`: truy vấn `PriceAlert` + `Instrument.symbol` + `User.notify_in_app` có `user_id == user_id`, `status == "triggered"`, `triggered_at >= started_at` (giới hạn 20 bản ghi mới nhất). Những `alert.id` chưa có trong `seen_alert_ids` được đưa vào `frame.alerts` dưới dạng:
     `{"id": row.id, "instrument_id": row.instrument_id, "symbol": symbol, "target_price": _plain(row.target_price), "triggered_price": _plain(row.triggered_price), "triggered_at": _epoch(row.triggered_at), "source": row.source, "email_status": row.email_status, "notify_in_app": bool(notify_in_app)}`
   - Phát khung SSE: `event: alert\ndata: {...}\n\n`.
2. **Frontend (`useLiveStream.ts` + `App.tsx`)**:
   - `useLiveStream` lắng nghe thêm `es.addEventListener("alert", ...)` và gọi callback tùy chọn `onAlert?: (alert: TriggeredAlertEvent) => void` trên 4 trang đang mở SSE (`bieu-do`, `phan-tich`, `tong-quan`, `canh-bao`).
   - `App.tsx` nối `onAlert`:
     - Nếu `alert.notify_in_app !== false`, bật ngay toast nổi bật: tiêu đề `"${alert.symbol} đã chạm ${formattedTarget}"`, nội dung gồm giá kích hoạt + trạng thái gửi email (ví dụ `"Đang gửi email thông báo..."` nếu `email_status === "pending"` hoặc `"Đã gửi email thông báo"` nếu `"sent"`).
     - Luôn gọi `dispatchChartCommand({ kind: "refresh_alerts" })` và tăng `alertsRefreshTick` để gỡ vạch cảnh báo trên biểu đồ và cập nhật nhật ký ngay lập tức (kể cả khi user tắt toast).

---

## 6. Phần để lại cho Builder tự quyết

- Chi tiết bố cục test unit/integration phía backend (`pytest`) và frontend (`vitest`) miễn phủ đủ các ca biên: số Việt `49.200`, lệch bậc 1000× `49.2` vs mã giá nhỏ `0.80`, alias `BTC`/`BTC/USDT`, đánh thức `run_mailer` tức thì không cần chờ 5s, Twelve Data `EURUSD` trigger, và SSE `event: alert` không phát lại cảnh báo cũ trước lúc mở luồng.
- Thông điệp tiếng Việt ngắn gọn nhất quán với ngôn ngữ hiện tại của IPRM v3.
