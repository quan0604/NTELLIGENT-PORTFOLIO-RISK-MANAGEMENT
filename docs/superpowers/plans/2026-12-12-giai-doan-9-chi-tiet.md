# Giai đoạn 9 · Phân tích mã, Trợ lý AI, chốt — Plan chi tiết

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Bê nguyên màn Phân tích mã và khung Trợ lý AI, hoàn thiện đáp ứng và nghiệm thu toàn bộ độ giống bản minh họa.

**Architecture:** Phân tích mã tính từ nến ngày của `instruments`; trợ lý là API trò chuyện dùng lại facts pack và chốt chặn, hiệu ứng chạy chữ ở trình duyệt.

**Tech Stack:** React 19, TypeScript, Vite, Vitest (`renderToStaticMarkup`, không jsdom), Playwright · FastAPI, SQLAlchemy, Alembic, PostgreSQL 17, pytest.

**Spec:** [bản minh họa](../thiet-ke/iprm-v3-prototype.html), [brief](../thiet-ke/2026-12-12-giao-dien-v3-brief.md), [ảnh chuẩn và kiểm kê](../thiet-ke/chuan/kiem-ke.json). Plan tổng: [giao diện v3](2026-12-12-giao-dien-v3.md).

**Bắt đầu từ:** HEAD sau giai đoạn 8 đã nghiệm thu.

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

---

## Task 47: Backend: kỹ thuật, mùa vụ, tin cho instruments

**Files:**
- Create: `app/services/instrument_analysis.py`, lệnh seed tin mô phỏng theo mã
- Modify: `api/v1/instruments.py`, `schemas/instruments.py`, hợp đồng
- Test: `tests/test_v3_instrument_analysis_pg.py`

**Interfaces:**
- `GET /instruments/{id}/technicals?interval=hour|4hour|day|week|month` (schema `TechnicalsOut`; bản minh họa có 5 khung), `GET /instruments/{id}/seasonality?years=2|3|5`, `GET /instruments/{id}/news` (schema tin hiện có, từ `news_items.symbols`), `GET /instruments/{id}/stats` → `{day_low, day_high, low_52w, high_52w, volume, performance: {1w,1m,3m,6m,ytd,1y}}`.
- `seed-instrument-news`: ít nhất 3 tin mô phỏng mỗi nhóm mã, idempotent theo `content_sha256`.

- [ ] **Step 1:** Test PG: 730 nến đủ 14 chỉ báo; 50 nến thì SMA 200 `null`; khung giờ tính từ nến `1h`; `years=6` 422; seed hai lần không nhân đôi; không đăng nhập 401. Chạy → FAIL.
- [ ] **Step 2:** Viết mã → PASS; `kiem_tra_mau.py`.
- [ ] **Step 3:** Commit `feat(v3): phân tích và tin cho instruments`.

---

## Task 48: Màn Phân tích mã

**Nguồn bản minh họa** (`thiet-ke/iprm-v3-prototype.html`): dòng 943–979 (ATABS, gauge, rangeBar, V.phan-tich, tabInd, swapPanel, needles).

**Files:**
- Create: `src/v3/analysis/{AnalysisPage,Gauge,RangeBar,OverviewTab,TechnicalTab,SeasonalTab,NewsTab}.tsx`, `analysis-model.ts`, `src/api/instruments-analysis.ts`
- Test: `analysis-model.test.ts`

**Interfaces:**
- Đầu trang đứng yên, chỉ `.tabpanel` đổi; kim đồng hồ quay 1.100 ms; đường mùa vụ tự vẽ; cột hiệu suất mọc lên; phím ← → đổi tab.
- `rangePosition(low, high, price)`, `gaugeAngle(score)`.

**Nối dữ liệu thật:**

| Phần trên giao diện | Lấy từ đâu |
|---|---|
| Biên độ hôm nay, 52 tuần, hiệu suất, thông tin mã | `/stats` |
| Ba đồng hồ và bảng chỉ báo | `/technicals` |
| Đường và bảng nhiệt mùa vụ | `/seasonality` |
| Thẻ tin và tóm tắt AI | `/news`; chưa có tóm tắt thì ẩn khối tóm tắt |
| Thử trước khi mua | `previewWhatIf` khi mã có `asset_id`; không có thì ẩn thẻ |

- [ ] **Step 1:** Test: `rangePosition` kẹp 0–100; `gaugeAngle(1)=90`; kim có `aria-label`. Chạy → FAIL.
- [ ] **Step 2:** Viết mã → PASS.
- [ ] **Step 3:** e2e: đổi 4 tab bằng phím, focus giữ trên tab.
- [ ] **Step 4:** Chạy `npm run test:e2e -- v3-parity` cho các màn của task → PASS, rồi mở từng ảnh chuẩn bên dưới và đối chiếu ở nền tối và sáng.
- [ ] **Step 5:** Commit `feat(v3-ui): Phân tích mã`.

**Đối chiếu giao diện.** So ảnh chụp với ảnh chuẩn, rồi tích từng nhãn cố định lấy tự động từ bản minh họa (nhãn phụ thuộc dữ liệu đã lọc ra):

- [ ] **phan-tich** [`phan-tich.png`](../thiet-ke/chuan/phan-tich.png) · [nền sáng](../thiet-ke/chuan/phan-tich.sang.png)
  - Tiêu đề: `Phân tích mã` · `Hiệu suất` · `Thông tin mã` · `Thử trước khi mua` · `Tìm mã, màn hình hoặc lệnh`
  - Nút và liên kết: `Tổng quan` · `Bàn biểu đồ` · `Danh mục` · `Giao dịch` · `Rủi ro` · `Cảnh báo` · `Báo cáo` · `Đổi sang nền sáng` · `Hồ sơ và cài đặt` · `Tìm mã, màn hình, lệnh Ctrl K` · `Trợ lý AI Ctrl J` · `Kỹ thuật` · `Mùa vụ` · `Tin tức` · `Mở trên Bàn biểu đồ` · `Hỏi trợ lý` · `Xem thử`
  - Ô nhập: `Lệnh` · `Số lượng`
- [ ] **phan-tich-kt** [`phan-tich-kt.png`](../thiet-ke/chuan/phan-tich-kt.png) · [nền sáng](../thiet-ke/chuan/phan-tich-kt.sang.png)
  - Nút và liên kết: `Ngày` · `Tuần` · `Tháng`
  - Cột bảng: `Chỉ báo` · `Giá trị` · `Trạng thái`
- [ ] **phan-tich-mv** [`phan-tich-mv.png`](../thiet-ke/chuan/phan-tich-mv.png) · [nền sáng](../thiet-ke/chuan/phan-tich-mv.sang.png)
  - Cột bảng: `Năm`
- [ ] **phan-tich-tt** [`phan-tich-tt.png`](../thiet-ke/chuan/phan-tich-tt.png) · [nền sáng](../thiet-ke/chuan/phan-tich-tt.sang.png)
  - Tiêu đề: `Dòng tiền vào hàng hóa tăng tuần thứ ba liên tiếp`

---

## Task 49: API trò chuyện của trợ lý

**Nguồn bản minh họa** (`thiet-ke/iprm-v3-prototype.html`): dòng 998–1007 (aiAnswer: cách trả lời theo chủ đề, dùng làm mẫu cho stub).

**Files:**
- Create: `app/services/assistant_chat.py`; Modify `api/v1/assistant.py`, `schemas/assistant.py`, `services/assistant.py`, hợp đồng
- Test: `tests/test_v3_assistant_chat_pg.py`

**Interfaces:**
- Đúng Task 49 của plan tổng (route `chat`, từ chối khuyến nghị không trừ lượt, 429, 503 không trừ lượt, `ChatOut`).
- Thêm `ChatOut.table: {columns, rows} | null` (bảng danh mục trong câu trả lời) và `actions: [{type: "open_alert_form", symbol, price}]`; chủ đề stub giống `aiAnswer`: tóm tắt, rủi ro, kỹ thuật, lịch, giải thích thuật ngữ, đặt cảnh báo, không rõ, từ chối.

- [ ] **Step 1:** Viết test của plan tổng Task 49 cộng: câu tóm tắt có `table`; câu "đặt cảnh báo" có `actions` và không tạo bản ghi cảnh báo nào. Chạy → FAIL.
- [ ] **Step 2:** Viết mã; chạy cùng test FX-8 và trợ lý cũ → PASS.
- [ ] **Step 3:** Commit `feat(v3): API trò chuyện của trợ lý`.

---

## Task 50: Khung Trợ lý AI

**Nguồn bản minh họa** (`thiet-ke/iprm-v3-prototype.html`): dòng 980–1015 (AI, md, renderAI, msgHtml, aiAsk, streamAI, aiInputSize).

**Files:**
- Create: `src/v3/assistant/{AssistantPanel.tsx,chat-model.ts}`; `src/api/assistant.ts` thêm `sendAssistantChat`
- Test: `chat-model.test.ts`, `e2e/v3-tro-ly.e2e.ts`

**Interfaces:**
- `renderMarkdownLite(text)` (đậm, gạch đầu dòng, thoát HTML trước), `revealSteps(text, chunk)`, `chatReducer`.
- Đủ: ngữ cảnh bật tắt, lời chào, 4 gợi ý, ba chấm, chạy chữ và Dừng, bảng, nguồn, Sao chép (thật, vào clipboard), câu hỏi tiếp, lỗi và Thử lại, chưa bật, hết lượt, cuộc mới.

**Nối dữ liệu thật:**

| Phần trên giao diện | Lấy từ đâu |
|---|---|
| Bật trợ lý, còn x/20 lượt | `/profile`, `/assistant/usage` |
| Câu trả lời | `POST …/assistant/chat` |

- [ ] **Step 1:** Test: nội dung có `<script>` hiện thành chữ; `revealSteps("abcdef",2)` ra ba bước; lỗi giữ câu hỏi. Chạy → FAIL.
- [ ] **Step 2:** Viết mã → PASS.
- [ ] **Step 3:** e2e: Ctrl+J, hỏi tóm tắt thấy nguồn; hỏi "Có nên mua thêm XAUUSD không?" bị từ chối; Esc trả focus.
- [ ] **Step 4:** Chạy `npm run test:e2e -- v3-parity` cho các màn của task → PASS, rồi mở từng ảnh chuẩn bên dưới và đối chiếu ở nền tối và sáng.
- [ ] **Step 5:** Commit `feat(v3-ui): Trợ lý AI`.

**Đối chiếu giao diện.** So ảnh chụp với ảnh chuẩn, rồi tích từng nhãn cố định lấy tự động từ bản minh họa (nhãn phụ thuộc dữ liệu đã lọc ra):

- [ ] **tro-ly-trong** [`tro-ly-trong.png`](../thiet-ke/chuan/tro-ly-trong.png)
  - Tiêu đề: `Bàn biểu đồ` · `Watchlist` · `YÊU THÍCH` · `CRYPTO` · `HÀNG HÓA` · `FOREX` · `CHỈ SỐ` · `CỔ PHIẾU` · `ETF` · `Cảnh báo` · `NHẬT KÝ` · `Lịch kinh tế` · `Tìm mã, màn hình hoặc lệnh` · `Trợ lý AI`
  - Nút và liên kết: `Tổng quan` · `Phân tích mã` · `Danh mục` · `Giao dịch` · `Rủi ro` · `Báo cáo` · `Đổi sang nền sáng` · `Hồ sơ và cài đặt` · `Tìm mã, màn hình, lệnh Ctrl K` · `Trợ lý AI Ctrl J` · `Con trỏ` · `Đường` · `Fibonacci và Gann` · `Hình học` · `Lớp price action tự phát hiện` · `Xóa nét vẽ đang chọn` · `Khóa nét vẽ` · `Ẩn tất cả nét vẽ` · `Kiểu biểu đồ: nến` · `Script` · `Replay` · `Phân tích chi tiết` · `Đặt cảnh báo Alt A` · `Trình soạn script` · `Kiểm thử chiến lược` · `Thu gọn hoặc mở bảng dưới` · `YTD` · `Tất cả` · `Tăng` · `Giảm` · `Thêm cảnh báo` · `Đóng trợ lý` · `Tóm tắt danh mục của tôi hôm nay` · `Vì sao danh mục bị cảnh báo tập trung?` · `Lịch kinh tế hôm nay có gì đáng chú ý?` · `Gửi câu hỏi`
  - Ô nhập: `Câu hỏi cho trợ lý`
- [ ] **tro-ly-tra-loi** [`tro-ly-tra-loi.png`](../thiet-ke/chuan/tro-ly-tra-loi.png)
  - Nút và liên kết: `Cuộc trò chuyện mới` · `Sao chép`
  - Cột bảng: `Mã` · `Tỷ trọng` · `Lãi/lỗ`
- [ ] **tro-ly-chua-bat** [`tro-ly-chua-bat.png`](../thiet-ke/chuan/tro-ly-chua-bat.png)
  - Tiêu đề: `Bật trợ lý AI`
  - Nút và liên kết: `Bật trợ lý` · `Tắt lại trong Hồ sơ bất cứ lúc nào`
- [ ] **tro-ly-loi** [`tro-ly-loi.png`](../thiet-ke/chuan/tro-ly-loi.png)
  - Nút và liên kết: `Thử lại`

---

## Task 51: Đáp ứng, nền sáng, giảm chuyển động

**Nguồn bản minh họa** (`thiet-ke/iprm-v3-prototype.html`): dòng 334–337 (các điểm gãy và giảm chuyển động).

**Files:**
- Test: `e2e/v3-dap-ung.e2e.ts`; chỉ sửa `additions.css` nếu cần

**Interfaces:**
- Ở 1440, 1180, 900, 640, 375px bố cục đúng các luật `@media` đã trích; không cuộn ngang.

- [ ] **Step 1:** e2e: 10 màn × 3 bề rộng không cuộn ngang; 375px thanh điều hướng ở đáy, Bàn biểu đồ còn biểu đồ và nút cảnh báo; nền sáng chữ đạt 4,5:1; giảm chuyển động thì không còn animation đang chạy trên `.page`. Chạy → FAIL nếu có lỗi.
- [ ] **Step 2:** Sửa → PASS.
- [ ] **Step 3:** Commit `fix(v3-ui): đáp ứng và nền sáng`.

---

## Task 52: Chốt: phủ 100% giao diện, CI, demo

**Files:**
- Create: `e2e/v3-chot.e2e.ts`, `docs/superpowers/nghiem-thu/giai-doan-9.md`
- Modify: `.github/workflows/ci.yml`, `docs/v3/kich-ban-demo.md`, `README.md`

**Interfaces:**
- `v3-parity` không còn màn nào bị bỏ qua (41 màn trong `kiem-ke.json`, trừ 9 ca trạng thái được dựng bằng giả lập API).

- [ ] **Step 1:** Bật chế độ nghiêm của `v3-parity`: thiếu setup cho bất kỳ màn nào là FAIL. Chạy, bổ sung tới khi PASS.
- [ ] **Step 2:** Chụp 41 màn của app thật vào thư mục ngoài Git, ghép cạnh ảnh chuẩn, Chủ dự án duyệt bằng mắt; mỗi chỗ lệch ghi một dòng và sửa.
- [ ] **Step 3:** e2e luồng đầy đủ như plan tổng Task 52; job CI thêm suite `v3`; axe chỉ thêm khi Chủ dự án duyệt.
- [ ] **Step 4:** Kịch bản demo, README; kiểm v2 cổng 8443 healthy, migration `0010`; `main` vẫn `d093ed1`. Không merge, không tag.
- [ ] **Step 5:** Commit `docs(v3-ui): nghiệm thu toàn bộ giao diện`.

---
