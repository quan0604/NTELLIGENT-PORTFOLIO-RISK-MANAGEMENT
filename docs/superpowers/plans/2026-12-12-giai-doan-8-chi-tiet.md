# Giai đoạn 8 · Bàn biểu đồ — Plan chi tiết

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Bê nguyên Bàn biểu đồ của bản minh họa: bộ vẽ nến, cột phải, chỉ báo, script, kiểm thử, replay, công cụ vẽ; chạy trên dữ liệu trực tiếp thật.

**Architecture:** **Bê chính bộ vẽ canvas của bản minh họa** (`class Chart`) thành `ChartEngine` TypeScript, thay cho quyết định U4 (lightweight-charts) của plan tổng, để hình ảnh và thao tác giống hệt. Engine không phụ thuộc React; dữ liệu đi vào qua `setBars`, `applyBar`. Bản v2 vẫn dùng lightweight-charts, không đổi.

**Tech Stack:** React 19, TypeScript, Vite, Vitest (`renderToStaticMarkup`, không jsdom), Playwright · FastAPI, SQLAlchemy, Alembic, PostgreSQL 17, pytest.

**Spec:** [bản minh họa](../thiet-ke/iprm-v3-prototype.html), [brief](../thiet-ke/2026-12-12-giao-dien-v3-brief.md), [ảnh chuẩn và kiểm kê](../thiet-ke/chuan/kiem-ke.json). Plan tổng: [giao diện v3](2026-12-12-giao-dien-v3.md).

**Bắt đầu từ:** HEAD sau giai đoạn 7 đã nghiệm thu.

## Global Constraints

- Một nhánh duy nhất `v3/thi-truong`; không merge `main`, không đụng tag `v2.0`, không force push, không `git stash`; không đụng bản v2 (cổng 8443). Một agent triển khai tại một thời điểm.
- Số kiểu Việt Nam; tăng giảm luôn kèm ▲ ▼ hoặc +/−. Không khuyến nghị đầu tư. Trợ lý dùng `stub`. Không commit bí mật.
- Route mới khai trong `docs/hop-dong/openapi.yaml` và `mau/v3.json`; `kiem_tra_mau.py` đạt. Migration mới cập nhật ba test ghim head và `ALL_TABLES`, chỉ một head.
- Lệnh kiểm: `npm test`, `npm run build`, `npm run build:v2`, `npm run check:offline`, `npm run test:e2e:typecheck`; backend `uv run --locked pytest` với database thử cổng 5439.
- Cuối giai đoạn: dựng lại `iprm-v3`, bấm thử, ghi biên bản `nghiem-thu/`, push và chờ CI xanh.


## Luật bê nguyên giao diện (áp dụng cho mọi task)

1. **Bản minh họa là đặc tả.** `docs/superpowers/thiet-ke/iprm-v3-prototype.html` cùng ảnh chuẩn trong `thiet-ke/chuan/`. Khác plan tổng thì **bản này đúng**; khác bản minh họa thì bản minh họa đúng, trừ các dòng ở bảng "Khác biệt bắt buộc" của giai đoạn 7.
2. **CSS không viết lại.** Toàn bộ khối `<style>` được trích bằng script vào `frontend/src/v3/design/prototype.css` (Task 33). Sửa giao diện bằng cách giữ đúng tên lớp, không thêm CSS đè trừ tệp `additions.css` cho phần bản minh họa không có.
3. **DOM giữ nguyên cấu trúc và tên lớp.** Mỗi thành phần React sinh ra cùng thẻ, cùng `class`, cùng thuộc tính `aria-*` như hàm tương ứng trong bản minh họa. Không gộp, không đổi tên lớp.
4. **Câu chữ chép nguyên văn**, gồm thông báo nổi, trạng thái trống, lỗi, gợi ý và câu miễn trách.
5. **Chuyển động chép nguyên tham số:** lò xo, thanh trượt của nhóm nút và tab, hiện dần 40 ms, cuộn quán tính 0,14 mỗi khung, đà kéo biểu đồ hệ số 0,925, phóng quanh con trỏ 0,22, nến lớn dần 0,18.
6. **Chỉ dữ liệu là thay:** mọi mảng giả (`INS`, `HOLD`, `EVENTS`, `ALERTS`, `LOG`, `TX`, `genCandles`, `aiAnswer`) được thay bằng API thật theo bảng "Nối dữ liệu thật" của từng task.
7. Thanh "Xem trạng thái" và nhãn "Dữ liệu minh họa" (`.proto`) là công cụ duyệt, **không bê sang**. Trạng thái đang tải, trống, lỗi vẫn phải có, kích hoạt bằng trạng thái thật của API.

## Quyết định đổi so với plan tổng (Chủ dự án đã duyệt ngày 12/12/2026)

| Plan tổng | Bản này | Đánh đổi |
|---|---|---|
| U4: giữ lightweight-charts, khung phụ bằng pane | Bê bộ vẽ canvas của bản minh họa | Giống 100% và mọi tính năng đã chạy thử trong bản minh họa; đổi lại ta tự chịu trách nhiệm vẽ, trục thời gian và trợ năng |
| Task 28–30: công cụ vẽ bằng series primitive | Vẽ bằng hàm trên `ChartEngine` | `geometry.ts` và lưu nét vẽ (Task 27) giữ nguyên |

---

## Task 40: ChartEngine và Bàn biểu đồ chạy trực tiếp

**Nguồn bản minh họa** (`thiet-ke/iprm-v3-prototype.html`): dòng 572–609 (V.bieu-do); dòng 610–616 (khung thu gọn, watchlist, cảnh báo); dòng 679–785 (class Chart, tag, rr, dot, niceStep); dòng 1025–1086 (sự kiện bấm); dòng 1106–1111 (nháy giá, tick).

**Files:**
- Create: `src/v3/chart/engine/{ChartEngine.ts,draw.ts,scales.ts}`, `chart/{WorkspacePage,ChartCanvas,WatchlistPanel,AlertsPanel,CalendarPanel,SidePanel}.tsx`
- Test: `chart/engine/scales.test.ts`, `engine.test.ts`, `e2e/v3-ban-bieu-do.e2e.ts`

**Interfaces:**
- `type Bar = {t:number; o:number; h:number; l:number; c:number; v:number}` (mili giây UTC).
- `new ChartEngine(canvas, {symbol, sourceLabel, priceDigits, intervalMs, onHover, onContextMenu, onPickReplay})` với `setBars(bars)`, `applyBar(bar)` (đặt đích để nến lớn dần), `setAlerts(list)`, `setIndicators(list)`, `setScript(program|null)`, `setDrawings(list)`, `resetView()`, `destroy()`.
- `scales.ts` thuần: `visibleRange(n, width, barWidth, offset)`, `priceRange(bars, start, end)`, `yToPrice`, `priceToY`, `clampOffset(offset, n)`, `niceStep`.
- Giữ đúng hằng số: `bw` mặc định 9 (3–32), trục giá 74px, trục thời gian 26px, đà 0,925, phóng 0,22.
- Thêm so với bản minh họa (trợ năng): canvas có `tabIndex=0`, ← → di chuyển, + − phóng, `aria-label` mô tả giá cuối.

**Nối dữ liệu thật:**

| Phần trên giao diện | Lấy từ đâu |
|---|---|
| Nến theo khung giờ | `getInstrumentCandles` rồi `useLiveStream` (`applyBar`, `keyMatches`, `mergeHistory`) |
| Chú giải nguồn "Trực tiếp · Binance …" | `source` của nến |
| Watchlist, cờ, Tăng/Giảm, sparkline | `listInstruments`, `setFlag`; sparkline từ 24 nến `1h` gần nhất (thêm `spark: number[]` vào `GET /instruments`) |
| Lịch kinh tế | `getEconomicEvents` |
| Đồng hồ UTC | Giờ trình duyệt |
| Nút 1D…Tất cả | `RANGE_PRESETS` |
| Nút "Nến" | Đổi vòng nến → đường → vùng (bản minh họa chưa làm; engine thêm hai kiểu) |

- [ ] **Step 1:** Test `scales`: `yToPrice(priceToY(p)) ≈ p`; `clampOffset` trong `[-40, n-20]`; `niceStep(73) === 100`. Test engine với canvas giả: `applyBar` cùng `t` thay nến cuối, `t` mới thì thêm, `t` cũ thì bỏ. Chạy → FAIL.
- [ ] **Step 2:** Chép bộ vẽ sang TypeScript, giữ thứ tự lớp vẽ: lưới, trục, khối lượng, nến, chỉ báo, lệnh, khung phụ, cảnh báo, nét vẽ, giá cuối, replay, chữ thập → PASS.
- [ ] **Step 3:** Thêm `spark` vào API `instruments` kèm test PG.
- [ ] **Step 4:** e2e (`IPRM_FEED_MODE=simulated`): nến cập nhật trong 5 giây; đổi mã 5 lần nhanh, chú giải đúng mã cuối; thu gọn khung còn sau khi tải lại.
- [ ] **Step 5:** Chạy `npm run test:e2e -- v3-parity` cho các màn của task → PASS, rồi mở từng ảnh chuẩn bên dưới và đối chiếu ở nền tối và sáng.
- [ ] **Step 6:** Commit `feat(v3-ui): bộ vẽ biểu đồ và Bàn biểu đồ trực tiếp`.

**Đối chiếu giao diện.** So ảnh chụp với ảnh chuẩn, rồi tích từng nhãn cố định lấy tự động từ bản minh họa (nhãn phụ thuộc dữ liệu đã lọc ra):

- [ ] **bieu-do** [`bieu-do.png`](../thiet-ke/chuan/bieu-do.png) · [nền sáng](../thiet-ke/chuan/bieu-do.sang.png)
  - Tiêu đề: `Bàn biểu đồ` · `Watchlist` · `YÊU THÍCH` · `CRYPTO` · `HÀNG HÓA` · `FOREX` · `CHỈ SỐ` · `CỔ PHIẾU` · `ETF` · `Cảnh báo` · `NHẬT KÝ` · `Lịch kinh tế` · `Tìm mã, màn hình hoặc lệnh`
  - Nút và liên kết: `Tổng quan` · `Phân tích mã` · `Danh mục` · `Giao dịch` · `Rủi ro` · `Báo cáo` · `Đổi sang nền sáng` · `Hồ sơ và cài đặt` · `Tìm mã, màn hình, lệnh Ctrl K` · `Trợ lý AI Ctrl J` · `Con trỏ` · `Đường` · `Fibonacci và Gann` · `Hình học` · `Lớp price action tự phát hiện` · `Xóa nét vẽ đang chọn` · `Khóa nét vẽ` · `Ẩn tất cả nét vẽ` · `Kiểu biểu đồ: nến` · `Script` · `Replay` · `Phân tích chi tiết` · `Đặt cảnh báo Alt A` · `Trình soạn script` · `Kiểm thử chiến lược` · `Thu gọn hoặc mở bảng dưới` · `YTD` · `Tất cả` · `Tăng` · `Giảm` · `Thêm cảnh báo`
- [ ] **trang-thai-loading-bieu-do** [`trang-thai-loading-bieu-do.png`](../thiet-ke/chuan/trang-thai-loading-bieu-do.png)
- [ ] **trang-thai-empty-bieu-do** [`trang-thai-empty-bieu-do.png`](../thiet-ke/chuan/trang-thai-empty-bieu-do.png)
- [ ] **trang-thai-error-bieu-do** [`trang-thai-error-bieu-do.png`](../thiet-ke/chuan/trang-thai-error-bieu-do.png)
  - Tiêu đề: `Mất kết nối nguồn giá`
  - Nút và liên kết: `Thử lại ngay`

---

## Task 41: Cảnh báo giá trên biểu đồ và menu chuột phải

**Nguồn bản minh họa** (`thiet-ke/iprm-v3-prototype.html`): dòng 925–925 (openCtx); dòng 940–942 (addAlert, refreshSide).

**Files:**
- Create: `src/v3/chart/{ContextMenu.tsx,alert-model.ts}`; dùng lại `pages/AlertDrawer`
- Test: `alert-model.test.ts`

**Interfaces:**
- Menu: "Thêm cảnh báo tại <giá>" (Alt A), "Hỏi trợ lý về <mã>", "Vẽ đường ngang tại <giá>", "Đưa biểu đồ về mặc định".
- `directionLabel(dir)`, `emailStatusLabel(status)`; toast "Đã thêm cảnh báo <mã> tại <giá>".

**Nối dữ liệu thật:**

| Phần trên giao diện | Lấy từ đâu |
|---|---|
| Đặt, hủy cảnh báo | `createPriceAlert`, `cancelPriceAlert` |
| Khi giá chạm | Làm mới `/price-alerts` mỗi 10 giây và khi quote cắt qua mức; toast "<mã> chạm <giá>" |

- [ ] **Step 1:** Test: nhãn đủ nhánh; Alt+A lấy giá tại con trỏ, không có con trỏ thì cách giá cuối 0,3%. Chạy → FAIL.
- [ ] **Step 2:** Viết mã → PASS.
- [ ] **Step 3:** e2e: đặt cảnh báo sát giá, chờ kích hoạt, thấy nhật ký và thư Mailpit.
- [ ] **Step 4:** Chạy `npm run test:e2e -- v3-parity` cho các màn của task → PASS, rồi mở từng ảnh chuẩn bên dưới và đối chiếu ở nền tối và sáng.
- [ ] **Step 5:** Commit `feat(v3-ui): cảnh báo giá trên biểu đồ`.

**Đối chiếu giao diện.** So ảnh chụp với ảnh chuẩn, rồi tích từng nhãn cố định lấy tự động từ bản minh họa (nhãn phụ thuộc dữ liệu đã lọc ra):

- [ ] **menu-chuot-phai** [`menu-chuot-phai.png`](../thiet-ke/chuan/menu-chuot-phai.png) · [nền sáng](../thiet-ke/chuan/menu-chuot-phai.sang.png)
  - Tiêu đề: `Bàn biểu đồ` · `Watchlist` · `YÊU THÍCH` · `CRYPTO` · `HÀNG HÓA` · `FOREX` · `CHỈ SỐ` · `CỔ PHIẾU` · `ETF` · `Cảnh báo` · `NHẬT KÝ` · `Lịch kinh tế` · `Tìm mã, màn hình hoặc lệnh`
  - Nút và liên kết: `Tổng quan` · `Phân tích mã` · `Danh mục` · `Giao dịch` · `Rủi ro` · `Báo cáo` · `Đổi sang nền sáng` · `Hồ sơ và cài đặt` · `Tìm mã, màn hình, lệnh Ctrl K` · `Trợ lý AI Ctrl J` · `Con trỏ` · `Đường` · `Fibonacci và Gann` · `Hình học` · `Lớp price action tự phát hiện` · `Xóa nét vẽ đang chọn` · `Khóa nét vẽ` · `Ẩn tất cả nét vẽ` · `Kiểu biểu đồ: nến` · `Script` · `Replay` · `Phân tích chi tiết` · `Đặt cảnh báo Alt A` · `Trình soạn script` · `Kiểm thử chiến lược` · `Thu gọn hoặc mở bảng dưới` · `YTD` · `Tất cả` · `Tăng` · `Giảm` · `Thêm cảnh báo` · `Đưa biểu đồ về mặc định`

---

## Task 42: Mười chỉ báo và khung phụ

**Nguồn bản minh họa** (`thiet-ke/iprm-v3-prototype.html`): dòng 786–820 (INDCAT, smaA, emaA, rsiA, computeInds, chú giải, menu).

**Files:**
- Create: `src/v3/chart/{indicators.ts,IndicatorMenu.tsx,IndicatorLegend.tsx}`, `tests/fixtures/indicator-vectors.json`
- Test: `indicators.test.ts`

**Interfaces:**
- Chép nguyên `INDCAT` (tên, mô tả, nhóm, màu) và công thức; `computeInds(bars, active) -> {over, bands, subs}`.
- Tối đa 2 khung phụ; chỉ báo đang dùng lưu `localStorage`, mặc định SMA 20, SMA 50, RSI.

- [ ] **Step 1:** Test: `smaA`, `emaA`, `rsiA`, MACD khớp `backend/app/analytics/indicators.py` trên 300 nến (vector tạo bằng script ghi trong tệp), sai số 1e-6; nếu công thức bản minh họa lệch engine backend thì **theo backend** và ghi vào biên bản. Chạy → FAIL.
- [ ] **Step 2:** Viết mã → PASS.
- [ ] **Step 3:** Chạy `npm run test:e2e -- v3-parity` cho các màn của task → PASS, rồi mở từng ảnh chuẩn bên dưới và đối chiếu ở nền tối và sáng.
- [ ] **Step 4:** Commit `feat(v3-ui): chỉ báo và khung phụ`.

**Đối chiếu giao diện.** So ảnh chụp với ảnh chuẩn, rồi tích từng nhãn cố định lấy tự động từ bản minh họa (nhãn phụ thuộc dữ liệu đã lọc ra):

- [ ] **menu-chi-bao** [`menu-chi-bao.png`](../thiet-ke/chuan/menu-chi-bao.png) · [nền sáng](../thiet-ke/chuan/menu-chi-bao.sang.png)
  - Tiêu đề: `Bàn biểu đồ` · `Watchlist` · `YÊU THÍCH` · `CRYPTO` · `HÀNG HÓA` · `FOREX` · `CHỈ SỐ` · `CỔ PHIẾU` · `ETF` · `Cảnh báo` · `NHẬT KÝ` · `Lịch kinh tế` · `Tìm mã, màn hình hoặc lệnh`
  - Nút và liên kết: `Tổng quan` · `Phân tích mã` · `Danh mục` · `Giao dịch` · `Rủi ro` · `Báo cáo` · `Đổi sang nền sáng` · `Hồ sơ và cài đặt` · `Tìm mã, màn hình, lệnh Ctrl K` · `Trợ lý AI Ctrl J` · `Con trỏ` · `Đường` · `Fibonacci và Gann` · `Hình học` · `Lớp price action tự phát hiện` · `Xóa nét vẽ đang chọn` · `Khóa nét vẽ` · `Ẩn tất cả nét vẽ` · `Kiểu biểu đồ: nến` · `Script` · `Replay` · `Phân tích chi tiết` · `Đặt cảnh báo Alt A` · `Trình soạn script` · `Kiểm thử chiến lược` · `Thu gọn hoặc mở bảng dưới` · `YTD` · `Tất cả` · `Tăng` · `Giảm` · `Thêm cảnh báo` · `Xu hướng` · `Dao động` · `Biến động` · `Khối lượng` · `VWAP Giá trung bình theo khối lượng · trên biểu đồ Thêm` · `RSI của tôi Chỉ báo · khung riêng` · `Viết script`
  - Ô nhập: `Tìm chỉ báo`

---

## Task 43: Trình dịch và bộ chạy Script IPRM

**Nguồn bản minh họa** (`thiet-ke/iprm-v3-prototype.html`): dòng 821–881 (PCOL, SCRIPT_TPL, compileScript, runScript, hlCode).

**Files:**
- Create: `src/v3/chart/script/{compile.ts,run.ts,highlight.ts,templates.ts}`
- Test: `script/compile.test.ts`, `run.test.ts`

**Interfaces:**
- `compileScript(code): {ok:true, program} | {ok:false, error:{line,message}}`; câu lỗi chép nguyên; thêm giới hạn 300 dòng và 32 KB.
- `runScript(bars, program)`, `highlightScript(code)`, `SCRIPT_TEMPLATES` (ba mẫu nguyên văn).

- [ ] **Step 1:** Test: ba mẫu dịch được; từng câu lỗi trả đúng dòng; `ta.wma` ra "Bản này chưa hỗ trợ hàm \"ta.wma\". Hỗ trợ: ta.sma, ta.ema, ta.rsi, ta.crossover, ta.crossunder."; một cặp cắt lên–xuống dựng tay ra 1 lệnh; 1.500 nến dưới 50 ms; HTML tô màu không chứa thẻ thô. Chạy → FAIL.
- [ ] **Step 2:** Chuyển sang TypeScript → PASS.
- [ ] **Step 3:** Commit `feat(v3-ui): Script IPRM`.

---

## Task 44: Bảng script và lưu script

**Nguồn bản minh họa** (`thiet-ke/iprm-v3-prototype.html`): dòng 882–897 (edSync, dockBody, renderDock, dockOpen, runCurrentScript); dòng 1088–1090 (đồng bộ cuộn, chọn mẫu, gõ mã).

**Files:**
- Create: migration `…_user_scripts`, `backend/app/{services,api/v1,schemas}/user_scripts.py`, `src/api/scripts.ts`, `src/v3/chart/{Dock,ScriptEditor}.tsx`
- Test: `tests/test_v3_user_scripts_pg.py`, ca e2e

**Interfaces:**
- Bảng và route `/scripts` đúng plan tổng Task 44 (tối đa 20 script, code ≤ 32 KB, `base_updated_at`, server không chạy script).
- `ScriptEditor`: Tab chèn 4 dấu cách, Ctrl+Enter chạy, Esc rời ô; dòng lỗi tô đỏ; bảng phải liệt kê cú pháp hỗ trợ nguyên văn.

- [ ] **Step 1:** Test PG: CRUD; người khác 404; script thứ 21 → 409; 33 KB → 422; thiếu CSRF 403. Chạy → FAIL.
- [ ] **Step 2:** Viết backend → PASS.
- [ ] **Step 3:** Viết giao diện; "Lưu script" gọi API; script đã lưu hiện ở mục script của menu Chỉ báo.
- [ ] **Step 4:** e2e chỉ bàn phím: mở Script, sửa, Ctrl+Enter, thấy lỗi đúng dòng, Esc.
- [ ] **Step 5:** Chạy `npm run test:e2e -- v3-parity` cho các màn của task → PASS, rồi mở từng ảnh chuẩn bên dưới và đối chiếu ở nền tối và sáng.
- [ ] **Step 6:** Commit `feat(v3-ui): bảng script và lưu script`.

**Đối chiếu giao diện.** So ảnh chụp với ảnh chuẩn, rồi tích từng nhãn cố định lấy tự động từ bản minh họa (nhãn phụ thuộc dữ liệu đã lọc ra):

- [ ] **script-soan** [`script-soan.png`](../thiet-ke/chuan/script-soan.png)
  - Tiêu đề: `Bàn biểu đồ` · `Watchlist` · `YÊU THÍCH` · `CRYPTO` · `HÀNG HÓA` · `FOREX` · `CHỈ SỐ` · `CỔ PHIẾU` · `ETF` · `Cảnh báo` · `NHẬT KÝ` · `Lịch kinh tế` · `Tìm mã, màn hình hoặc lệnh`
  - Nút và liên kết: `Tổng quan` · `Phân tích mã` · `Danh mục` · `Giao dịch` · `Rủi ro` · `Báo cáo` · `Đổi sang nền sáng` · `Hồ sơ và cài đặt` · `Tìm mã, màn hình, lệnh Ctrl K` · `Trợ lý AI Ctrl J` · `Con trỏ` · `Đường` · `Fibonacci và Gann` · `Hình học` · `Lớp price action tự phát hiện` · `Xóa nét vẽ đang chọn` · `Khóa nét vẽ` · `Ẩn tất cả nét vẽ` · `Kiểu biểu đồ: nến` · `Script` · `Replay` · `Phân tích chi tiết` · `Đặt cảnh báo Alt A` · `Trình soạn script` · `Kiểm thử chiến lược` · `Thu gọn hoặc mở bảng dưới` · `Lưu script` · `Thêm vào biểu đồ` · `YTD` · `Tất cả` · `Tăng` · `Giảm` · `Thêm cảnh báo`
  - Ô nhập: `Mẫu script` · `Mã script`
- [ ] **script-loi** [`script-loi.png`](../thiet-ke/chuan/script-loi.png)

---

## Task 45: Kiểm thử chiến lược

**Nguồn bản minh họa** (`thiet-ke/iprm-v3-prototype.html`): dòng 883–893 (phần tester trong dockBody).

**Files:**
- Create: `src/v3/chart/StrategyTester.tsx`
- Test: `tester.test.tsx`

**Interfaces:**
- Năm thẻ, đường vốn, bảng lệnh mới nhất trước, câu giả định và miễn trách nguyên văn; dấu ▲ ▼ vẽ bởi engine.

- [ ] **Step 1:** Test: đủ 5 thẻ và câu miễn trách; `pf=null` hiện "—"; chưa có chiến lược thì trạng thái trống với "Mở mẫu Cắt MA 20/50". Chạy → FAIL.
- [ ] **Step 2:** Viết mã → PASS.
- [ ] **Step 3:** Chạy `npm run test:e2e -- v3-parity` cho các màn của task → PASS, rồi mở từng ảnh chuẩn bên dưới và đối chiếu ở nền tối và sáng.
- [ ] **Step 4:** Commit `feat(v3-ui): kiểm thử chiến lược`.

**Đối chiếu giao diện.** So ảnh chụp với ảnh chuẩn, rồi tích từng nhãn cố định lấy tự động từ bản minh họa (nhãn phụ thuộc dữ liệu đã lọc ra):

- [ ] **script-kiem-thu** [`script-kiem-thu.png`](../thiet-ke/chuan/script-kiem-thu.png)
  - Tiêu đề: `Bàn biểu đồ` · `Watchlist` · `YÊU THÍCH` · `CRYPTO` · `HÀNG HÓA` · `FOREX` · `CHỈ SỐ` · `CỔ PHIẾU` · `ETF` · `Cảnh báo` · `NHẬT KÝ` · `Lịch kinh tế` · `Tìm mã, màn hình hoặc lệnh`
  - Nút và liên kết: `Tổng quan` · `Phân tích mã` · `Danh mục` · `Giao dịch` · `Rủi ro` · `Báo cáo` · `Đổi sang nền sáng` · `Hồ sơ và cài đặt` · `Tìm mã, màn hình, lệnh Ctrl K` · `Trợ lý AI Ctrl J` · `Con trỏ` · `Đường` · `Fibonacci và Gann` · `Hình học` · `Lớp price action tự phát hiện` · `Xóa nét vẽ đang chọn` · `Khóa nét vẽ` · `Ẩn tất cả nét vẽ` · `Kiểu biểu đồ: nến` · `Script` · `Replay` · `Phân tích chi tiết` · `Đặt cảnh báo Alt A` · `Trình soạn script` · `Kiểm thử chiến lược` · `Thu gọn hoặc mở bảng dưới` · `YTD` · `Tất cả` · `Tăng` · `Giảm` · `Thêm cảnh báo`
  - Cột bảng: `#` · `Vào` · `Ra` · `Lãi/lỗ`

---

## Task 46: Replay nến

**Nguồn bản minh họa** (`thiet-ke/iprm-v3-prototype.html`): dòng 776–778 (stepReplay, backReplay, exitReplay); dòng 898–902 (rpUI, replayPlay).

**Files:**
- Create: `src/v3/chart/{ReplayBar.tsx,replay-model.ts}`
- Test: `replay-model.test.ts`, ca e2e

**Interfaces:**
- `ChartEngine.startPick()`, `startReplay(index)`, `step()`, `back()`, `exitReplay()`; `intervalMs(speed)=700/speed`, tốc độ 1·3·10; rời trang hoặc đổi mã thì xóa hẹn giờ; giá trực tiếp không vào biểu đồ khi đang replay.

- [ ] **Step 1:** Test: chỉ số bắt đầu kẹp `[60, n-2]`; `step` không vượt `n`; `back` về điểm đầu. Chạy → FAIL.
- [ ] **Step 2:** Viết mã → PASS.
- [ ] **Step 3:** e2e: chọn điểm, phát 2 giây ở 3×, số nến tăng; thoát thì nến cuối là giá trực tiếp.
- [ ] **Step 4:** Chạy `npm run test:e2e -- v3-parity` cho các màn của task → PASS, rồi mở từng ảnh chuẩn bên dưới và đối chiếu ở nền tối và sáng.
- [ ] **Step 5:** Commit `feat(v3-ui): replay nến`.

**Đối chiếu giao diện.** So ảnh chụp với ảnh chuẩn, rồi tích từng nhãn cố định lấy tự động từ bản minh họa (nhãn phụ thuộc dữ liệu đã lọc ra):

- [ ] **replay-chon** [`replay-chon.png`](../thiet-ke/chuan/replay-chon.png)
  - Tiêu đề: `Bàn biểu đồ` · `Watchlist` · `YÊU THÍCH` · `CRYPTO` · `HÀNG HÓA` · `FOREX` · `CHỈ SỐ` · `CỔ PHIẾU` · `ETF` · `Cảnh báo` · `NHẬT KÝ` · `Lịch kinh tế` · `Tìm mã, màn hình hoặc lệnh`
  - Nút và liên kết: `Tổng quan` · `Phân tích mã` · `Danh mục` · `Giao dịch` · `Rủi ro` · `Báo cáo` · `Đổi sang nền sáng` · `Hồ sơ và cài đặt` · `Tìm mã, màn hình, lệnh Ctrl K` · `Trợ lý AI Ctrl J` · `Con trỏ` · `Đường` · `Fibonacci và Gann` · `Hình học` · `Lớp price action tự phát hiện` · `Xóa nét vẽ đang chọn` · `Khóa nét vẽ` · `Ẩn tất cả nét vẽ` · `Kiểu biểu đồ: nến` · `Script` · `Replay` · `Phân tích chi tiết` · `Đặt cảnh báo Alt A` · `Trình soạn script` · `Kiểm thử chiến lược` · `Thu gọn hoặc mở bảng dưới` · `YTD` · `Tất cả` · `Tăng` · `Giảm` · `Thêm cảnh báo`
- [ ] **replay-chay** [`replay-chay.png`](../thiet-ke/chuan/replay-chay.png)
  - Nút và liên kết: `Về điểm bắt đầu` · `Phát` · `Bước tới một nến` · `Thoát replay`

---

## Task 27: Lưu nét vẽ và hình học

**Files:**
Như Task 27 của [plan Bàn biểu đồ realtime](2026-12-12-ban-bieu-do-realtime.md), đổi đường dẫn frontend thành `src/v3/chart/drawing/`.

**Interfaces:**
Giữ nguyên toàn bộ: bảng `chart_drawings`, `GET/PUT /instruments/{id}/drawings`, `types.ts`, `geometry.ts` và các test số. `Point.t` là mili giây khớp `Bar.t` của engine.

- [ ] **Step 1:** Làm Step 1–4 của Task 27 cũ.
- [ ] **Step 2:** Commit `feat(v3): lưu nét vẽ và hình học công cụ vẽ`.

---

## Task 28: Bộ máy vẽ, thanh công cụ, nhóm Đường, Kênh, Pitchfork

**Nguồn bản minh họa** (`thiet-ke/iprm-v3-prototype.html`): dòng 670–678 (TOOLGROUPS); dòng 679–785 (click, pend, vẽ nét trong draw); dòng 927–931 (menu công cụ openFly).

**Files:**
- Create: `src/v3/chart/drawing/{tools.ts,renderers.ts,interaction.ts,Toolbar.tsx,ToolFlyout.tsx}`
- Test: `drawing/interaction.test.ts`, `renderers.test.ts`

**Interfaces:**
- `TOOLGROUPS` chép nguyên ba nhóm nút của bản minh họa: Đường (kèm Kênh, Pitchfork), Fibonacci và Gann, Hình học (kèm Chú thích); **mọi công cụ đều chạy thật**, bỏ nhãn "Giai đoạn 7".
- Công cụ task này: `trend`, `horizontal`, `ray`, `extended`, `vertical`, `parallel`, `regression`, `pitchfork`, `schiff`.
- Cột công cụ: con trỏ, ba nhóm, lớp price action, xóa, khóa, ẩn; chọn, kéo điểm neo, Delete, Esc; lưu tự động sau 800 ms, 409 thì tải lại và báo.

- [ ] **Step 1:** Test: hai lần bấm tạo nét xu hướng; Esc hủy; một lần bấm tạo đường ngang; điểm sau nến cuối ngoại suy đúng bội số khung; nét khóa không kéo được. Chạy → FAIL.
- [ ] **Step 2:** Viết mã → PASS.
- [ ] **Step 3:** e2e: vẽ, tải lại còn; đổi mã không thấy nét mã cũ.
- [ ] **Step 4:** Chạy `npm run test:e2e -- v3-parity` cho các màn của task → PASS, rồi mở từng ảnh chuẩn bên dưới và đối chiếu ở nền tối và sáng.
- [ ] **Step 5:** Commit `feat(v3-ui): công cụ Đường, Kênh, Pitchfork`.

**Đối chiếu giao diện.** So ảnh chụp với ảnh chuẩn, rồi tích từng nhãn cố định lấy tự động từ bản minh họa (nhãn phụ thuộc dữ liệu đã lọc ra):

- [ ] **cong-cu-ve-lines** [`cong-cu-ve-lines.png`](../thiet-ke/chuan/cong-cu-ve-lines.png)
  - Tiêu đề: `Bàn biểu đồ` · `Watchlist` · `YÊU THÍCH` · `CRYPTO` · `HÀNG HÓA` · `FOREX` · `CHỈ SỐ` · `CỔ PHIẾU` · `ETF` · `Cảnh báo` · `NHẬT KÝ` · `Lịch kinh tế` · `Tìm mã, màn hình hoặc lệnh`
  - Nút và liên kết: `Tổng quan` · `Phân tích mã` · `Danh mục` · `Giao dịch` · `Rủi ro` · `Báo cáo` · `Đổi sang nền sáng` · `Hồ sơ và cài đặt` · `Tìm mã, màn hình, lệnh Ctrl K` · `Trợ lý AI Ctrl J` · `Con trỏ` · `Đường` · `Fibonacci và Gann` · `Hình học` · `Lớp price action tự phát hiện` · `Xóa nét vẽ đang chọn` · `Khóa nét vẽ` · `Ẩn tất cả nét vẽ` · `Kiểu biểu đồ: nến` · `Script` · `Replay` · `Phân tích chi tiết` · `Đặt cảnh báo Alt A` · `Trình soạn script` · `Kiểm thử chiến lược` · `Thu gọn hoặc mở bảng dưới` · `YTD` · `Tất cả` · `Tăng` · `Giảm` · `Thêm cảnh báo` · `Đường xu hướng Alt T` · `Đường ngang Alt H` · `Tia` · `Đường dọc Alt V`
  - Ô nhập: `Tìm công cụ`

---

## Task 29: Fibonacci

**Files:**
Modify `drawing/{tools,renderers}.ts`.

**Interfaces:**
`fib` (mức `0 0.236 0.382 0.5 0.618 0.786 1`, vùng mờ và nhãn như bản minh họa), `fibext` (ba điểm, thêm 1.272, 1.618), `fibfan`.

- [ ] **Step 1:** Test giá từng mức khớp `fibLevels`; `fibext` hai điểm chưa vẽ. Chạy → FAIL.
- [ ] **Step 2:** Viết mã → PASS.
- [ ] **Step 3:** Chạy `npm run test:e2e -- v3-parity` cho các màn của task → PASS, rồi mở từng ảnh chuẩn bên dưới và đối chiếu ở nền tối và sáng.
- [ ] **Step 4:** Commit `feat(v3-ui): công cụ Fibonacci`.

**Đối chiếu giao diện.** So ảnh chụp với ảnh chuẩn, rồi tích từng nhãn cố định lấy tự động từ bản minh họa (nhãn phụ thuộc dữ liệu đã lọc ra):

- [ ] **cong-cu-ve-fib** [`cong-cu-ve-fib.png`](../thiet-ke/chuan/cong-cu-ve-fib.png)
  - Tiêu đề: `Bàn biểu đồ` · `Watchlist` · `YÊU THÍCH` · `CRYPTO` · `HÀNG HÓA` · `FOREX` · `CHỈ SỐ` · `CỔ PHIẾU` · `ETF` · `Cảnh báo` · `NHẬT KÝ` · `Lịch kinh tế` · `Tìm mã, màn hình hoặc lệnh`
  - Nút và liên kết: `Tổng quan` · `Phân tích mã` · `Danh mục` · `Giao dịch` · `Rủi ro` · `Báo cáo` · `Đổi sang nền sáng` · `Hồ sơ và cài đặt` · `Tìm mã, màn hình, lệnh Ctrl K` · `Trợ lý AI Ctrl J` · `Con trỏ` · `Đường` · `Fibonacci và Gann` · `Hình học` · `Lớp price action tự phát hiện` · `Xóa nét vẽ đang chọn` · `Khóa nét vẽ` · `Ẩn tất cả nét vẽ` · `Kiểu biểu đồ: nến` · `Script` · `Replay` · `Phân tích chi tiết` · `Đặt cảnh báo Alt A` · `Trình soạn script` · `Kiểm thử chiến lược` · `Thu gọn hoặc mở bảng dưới` · `YTD` · `Tất cả` · `Tăng` · `Giảm` · `Thêm cảnh báo` · `Fibonacci thoái lui`
  - Ô nhập: `Tìm công cụ`

---

## Task 30: Gann, Hình học, Chú thích

**Files:**
Modify `drawing/{tools,renderers,geometry}.ts`.

**Interfaces:**
`gannfan`, `gannbox`, `rect`, `ellipse`, `triangle`, `text`, `flagmark`.

- [ ] **Step 1:** Test tỷ lệ quạt Gann và hộp Gann như Task 30 cũ; hình chữ nhật chuẩn hóa thứ tự kéo; ghi chú rỗng không lưu. Chạy → FAIL.
- [ ] **Step 2:** Viết mã → PASS.
- [ ] **Step 3:** Chạy `npm run test:e2e -- v3-parity` cho các màn của task → PASS, rồi mở từng ảnh chuẩn bên dưới và đối chiếu ở nền tối và sáng.
- [ ] **Step 4:** Commit `feat(v3-ui): Gann, hình học, chú thích`.

**Đối chiếu giao diện.** So ảnh chụp với ảnh chuẩn, rồi tích từng nhãn cố định lấy tự động từ bản minh họa (nhãn phụ thuộc dữ liệu đã lọc ra):

- [ ] **cong-cu-ve-shape** [`cong-cu-ve-shape.png`](../thiet-ke/chuan/cong-cu-ve-shape.png)
  - Tiêu đề: `Bàn biểu đồ` · `Watchlist` · `YÊU THÍCH` · `CRYPTO` · `HÀNG HÓA` · `FOREX` · `CHỈ SỐ` · `CỔ PHIẾU` · `ETF` · `Cảnh báo` · `NHẬT KÝ` · `Lịch kinh tế` · `Tìm mã, màn hình hoặc lệnh`
  - Nút và liên kết: `Tổng quan` · `Phân tích mã` · `Danh mục` · `Giao dịch` · `Rủi ro` · `Báo cáo` · `Đổi sang nền sáng` · `Hồ sơ và cài đặt` · `Tìm mã, màn hình, lệnh Ctrl K` · `Trợ lý AI Ctrl J` · `Con trỏ` · `Đường` · `Fibonacci và Gann` · `Hình học` · `Lớp price action tự phát hiện` · `Xóa nét vẽ đang chọn` · `Khóa nét vẽ` · `Ẩn tất cả nét vẽ` · `Kiểu biểu đồ: nến` · `Script` · `Replay` · `Phân tích chi tiết` · `Đặt cảnh báo Alt A` · `Trình soạn script` · `Kiểm thử chiến lược` · `Thu gọn hoặc mở bảng dưới` · `YTD` · `Tất cả` · `Tăng` · `Giảm` · `Thêm cảnh báo` · `Hình chữ nhật`
  - Ô nhập: `Tìm công cụ`

---

## Task 31: Lớp price action

**Files:**
Create `drawing/price-action.ts`, `PriceActionMenu.tsx`.

**Interfaces:**
Đúng interface và test Task 31 cũ (FVG, Order Block, Liquidity); mở bằng nút price action trên cột công cụ; nhãn trung tính.

- [ ] **Step 1:** Làm Step 1–3 của Task 31 cũ trên engine mới. **Cuối giai đoạn 8:** ghi `nghiem-thu/giai-doan-8.md`, push, CI xanh.
- [ ] **Step 2:** Commit `feat(v3-ui): lớp price action`.

---
