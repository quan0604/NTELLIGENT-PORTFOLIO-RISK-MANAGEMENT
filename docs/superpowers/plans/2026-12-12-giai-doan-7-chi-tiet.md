# Giai đoạn 7 · Nền giao diện mới — Plan chi tiết

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Bê nguyên khung, hệ thiết kế, chuyển động và mọi màn ngoài Bàn biểu đồ của bản minh họa sang React, chạy dữ liệu thật.

**Architecture:** App mới ở `frontend/src/v3/`, chọn bằng `VITE_UI` (mặc định `v3`, `v2` dự phòng). CSS trích thẳng từ bản minh họa; thành phần React sinh cùng DOM. Hai task backend bổ sung số liệu bản minh họa có mà API chưa có.

**Tech Stack:** React 19, TypeScript, Vite, Vitest (`renderToStaticMarkup`, không jsdom), Playwright · FastAPI, SQLAlchemy, Alembic, PostgreSQL 17, pytest.

**Spec:** [bản minh họa](../thiet-ke/iprm-v3-prototype.html), [brief](../thiet-ke/2026-12-12-giao-dien-v3-brief.md), [ảnh chuẩn và kiểm kê](../thiet-ke/chuan/kiem-ke.json). Plan tổng: [giao diện v3](2026-12-12-giao-dien-v3.md).

**Bắt đầu từ:** HEAD của `v3/thi-truong` sau Task 26 (hoặc sau Task 24 nếu bỏ Google). Task 26 chưa làm thì nút Google ẩn.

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

## Khác biệt bắt buộc so với bản minh họa

| # | Bản minh họa | Khi làm thật | Lý do |
|---|---|---|---|
| K1 | Số liệu viết sẵn, giá tự sinh | API thật và feed thật/mô phỏng | Ứng dụng thật |
| K2 | Nút "Quên mật khẩu" không làm gì | Giữ liên kết; bấm hiện thông báo "Liên hệ quản trị viên để đặt lại mật khẩu." | Backend chưa có đặt lại mật khẩu |
| K3 | 6 màn v2 không xuất hiện | Vẫn giữ: mở qua Ctrl+K (tab Màn hình) và thẻ "Công cụ khác" ở cuối trang Hồ sơ | Không bỏ chức năng đã nghiệm thu |
| K4 | "Mật độ Gọn/Thoáng" không đổi gì | `Gọn` là mặc định (đúng bản minh họa); `Thoáng` thêm `data-density="roomy"`, tăng đệm ô bảng và thẻ 4px | Nút phải có tác dụng |
| K5 | Thanh "Xem trạng thái" | Không bê | Công cụ duyệt |
| K6 | Vạch mức VaR "Trung bình" viết sẵn | Thấp dưới 1% NAV, Trung bình 1–2,5%, Cao trên 2,5% | Cần quy tắc; đề xuất, Chủ dự án đổi được |

Chủ dự án đã duyệt ngày 12/12/2026.

## Bản đồ phủ: mọi phần của bản minh họa thuộc task nào

| Phần | Ảnh chuẩn | Task |
|---|---|---|
| Hệ màu, kiểu chữ, icon, chuyển động | (mọi ảnh) | 33 |
| Thanh trái, thanh trên, huy hiệu trạng thái, chuông, avatar, bảng lệnh Ctrl+K, thông báo nổi, ngăn kéo, menu nổi | `bang-lenh` | 34 |
| Đăng nhập (nến động, dòng giá chạy) · Hồ sơ | `dang-nhap`, `ho-so` | 35A, 35 |
| Tổng quan | `tong-quan`, `trang-thai-*-tong-quan` | 36A, 36 |
| Danh mục, Giao dịch, ngăn kéo Thêm giao dịch và Thử trước khi mua | `danh-muc`, `giao-dich`, `ngan-keo-addtx`, `ngan-keo-whatif` | 37 |
| Rủi ro, Cảnh báo, Báo cáo, ngăn kéo tạo cảnh báo và báo cáo | `rui-ro`, `canh-bao`, `bao-cao`, `ngan-keo-newalert`, `ngan-keo-report` | 38 |
| Màn kế thừa | (không có) | 39 |
| Bàn biểu đồ, cột phải, menu chuột phải | `bieu-do`, `menu-chuot-phai`, `trang-thai-*-bieu-do` | 40, 41 |
| Chỉ báo, khung phụ | `menu-chi-bao` | 42 |
| Script, kiểm thử chiến lược | `script-soan`, `script-loi`, `script-kiem-thu` | 43, 44, 45 |
| Replay | `replay-chon`, `replay-chay` | 46 |
| Công cụ vẽ | `cong-cu-ve-lines`, `cong-cu-ve-fib`, `cong-cu-ve-shape` | 27–31 |
| Phân tích mã | `phan-tich`, `phan-tich-kt`, `phan-tich-mv`, `phan-tich-tt` | 47, 48 |
| Trợ lý AI | `tro-ly-*` | 49, 50 |
| Đáp ứng 1180/900/640px, nền sáng, giảm chuyển động | `*.sang` | 51, 52 |

---

## Task 33: Trích CSS, icon và chuyển động từ bản minh họa

**Nguồn bản minh họa** (`thiet-ke/iprm-v3-prototype.html`): dòng 9–338 (toàn bộ CSS); dòng 371–420 (icon và logo Google); dòng 422–424 (định dạng số); dòng 469–487 (vt, pills, stagger, cuộn quán tính).

**Files:**
- Create: `frontend/scripts/extract-prototype-css.mjs`, `src/v3/entry.tsx`, `src/v3/design/{prototype.css (sinh ra),additions.css,icons.ts,format.ts,motion.ts,useSmoothWheel.ts}`, `frontend/e2e/v3-parity.e2e.ts`
- Modify: `src/main.tsx`, `frontend/.env.v2` (`VITE_UI=v2`), `frontend/Dockerfile` (`ARG VITE_UI=v3`), `package.json` (`@fontsource-variable/jetbrains-mono`, script `extract:css`)
- Test: `src/v3/design/design.test.ts`

**Interfaces:**
- Script đọc `<style>` của bản minh họa, bỏ các luật có `.proto`, đổi họ chữ sang `'Inter Variable'` và `'JetBrains Mono Variable'`, ghi `prototype.css` kèm dòng "tệp sinh tự động".
- `icons.ts`: `ICONS` chép nguyên đối tượng `I`; `<Icon name size? strokeWidth?/>` render đúng SVG như `ic()`; `<GoogleMark/>` như `G`.
- `format.ts`: `nf(v, d=2)`, `pct(v)`, `arrow(v)` đúng như bản minh họa (dùng lại `v2/format/vi-number` bên trong nếu cho cùng kết quả).
- `motion.ts`: `REDUCE()`, `withTransition(run)`, `syncPills(root)`, `syncTabs(root)`, `staggerIn(root)`; `useSmoothWheel()` gắn một lần ở gốc, bỏ qua vùng `.chart-wrap`.
- `v3-parity.e2e.ts`: đọc `docs/superpowers/thiet-ke/chuan/kiem-ke.json`; bảng `VIEW_SETUP: Record<string, (page) => Promise<void>>` mở đúng màn trên app; với mỗi màn đã có setup, mọi **tên lớp** và mọi **nhãn cố định** (không chứa số, mã hay tên riêng) trong kiểm kê phải có trên trang; màn chưa có setup bị bỏ qua có ghi chú. Mỗi task sau thêm setup cho màn của mình. Task 52 đòi không còn màn nào bị bỏ qua.

- [ ] **Step 1:** Viết `design.test.ts`: mọi bộ chọn trong `<style>` của bản minh họa (trừ `.proto`) đều có trong `prototype.css`; `ICONS` có đủ mọi khóa của `I`; `pct(-0.5) === "−0,50%"`, `nf(3733.18) === "3.733,18"`. Chạy → FAIL.
- [ ] **Step 2:** Viết script, chạy `npm run extract:css`, viết các tệp còn lại → `npm test -- design` PASS.
- [ ] **Step 3:** Viết khung `v3-parity.e2e.ts` (chưa có setup nào) và `main.tsx` chọn `mountV3`; năm lệnh frontend PASS.
- [ ] **Step 4:** Commit `feat(v3-ui): trích hệ thiết kế và chuyển động từ bản minh họa`.

---

## Task 34: Khung app và bảng lệnh Ctrl+K

**Nguồn bản minh họa** (`thiet-ke/iprm-v3-prototype.html`): dòng 458–468 (trạng thái, NAV, TITLE); dòng 488–521 (shell, statusBadge, stateBlock, skel, page); dòng 910–924 (bảng lệnh); dòng 926–926 (place); dòng 939–939 (toast); dòng 1016–1105 (render và sự kiện).

**Files:**
- Create: `src/v3/App.tsx`, `src/v3/router.ts`, `src/v3/shell/{Rail,Topbar,StatusBadge,CommandPalette,Toasts,Drawer,Popover,States}.tsx`, `shell/palette-model.ts`
- Test: `router.test.ts`, `palette-model.test.ts`, `shell.test.tsx`, `e2e/v3-khung.e2e.ts`

**Interfaces:**
- `RouteId`, `parseRoute`, `routeHash`, `navigate` như plan tổng Task 34.
- Rail đúng 7 mục của `NAV` gốc cộng Phân tích mã (8 mục), nút nền, nút Hồ sơ. Chuông chuyển tới `#/canh-bao` như bản minh họa (không có popover). Chấm đỏ khi có thông báo chưa đọc.
- `paletteItems({instruments, query, tab})` gồm mã, màn (kể cả 6 màn kế thừa), "Hỏi trợ lý AI", "Mở trình soạn script".
- `States`: `Loading` (hàm `skel`), `Empty({title, body, action, icon})`, `ErrorBlock({title, requestId, onRetry})` đúng câu "Dữ liệu đã có vẫn được giữ. Kiểm tra kết nối rồi thử lại."
- `StatusBadge`: Trực tiếp · Mô phỏng · Mất kết nối theo `status` của luồng SSE.

**Nối dữ liệu thật:**

| Phần trên giao diện | Lấy từ đâu |
|---|---|
| Huy hiệu trạng thái | `useLiveStream` và `source` của mã |
| Danh sách mã trong bảng lệnh, cờ | `listInstruments`, `setFlag` |
| Chấm đỏ trên chuông | API thông báo hiện có |
| Chữ tắt trên avatar | `/auth/me` → `display_name` |
| Dòng phụ cạnh tiêu đề | Tên mã đang xem hoặc tên danh mục đang chọn |

- [ ] **Step 1:** Test: `parseRoute("#/abc")` → `tong-quan`; lọc "btc" ra `BTCUSDT`; tab Màn hình không có mã; Rail có `aria-current="page"`. Chạy → FAIL.
- [ ] **Step 2:** Viết mã; phím Ctrl+K, ↑ ↓ Enter Esc, Alt+F, Ctrl+J (Task 50 nối) đúng bản minh họa → PASS.
- [ ] **Step 3:** e2e `v3-khung`: đi qua 8 mục; bấm 5 mục trong 1 giây, màn cuối đúng, không lỗi console; chỉ bàn phím mở bảng lệnh, gắn cờ, đóng, focus trở lại.
- [ ] **Step 4:** Thêm `VIEW_SETUP["bang-lenh"]` vào `v3-parity`.
- [ ] **Step 5:** Chạy `npm run test:e2e -- v3-parity` cho các màn của task → PASS, rồi mở từng ảnh chuẩn bên dưới và đối chiếu ở nền tối và sáng.
- [ ] **Step 6:** Commit `feat(v3-ui): khung app và bảng lệnh`.

**Đối chiếu giao diện.** So ảnh chụp với ảnh chuẩn, rồi tích từng nhãn cố định lấy tự động từ bản minh họa (nhãn phụ thuộc dữ liệu đã lọc ra):

- [ ] **bang-lenh** [`bang-lenh.png`](../thiet-ke/chuan/bang-lenh.png) · [nền sáng](../thiet-ke/chuan/bang-lenh.sang.png)
  - Tiêu đề: `Tổng quan` · `Giá trị tài sản` · `Phân bổ` · `Biến động mạnh trong watchlist` · `Lịch kinh tế hôm nay` · `Cảnh báo gần đây` · `Tìm mã, màn hình hoặc lệnh`
  - Nút và liên kết: `Bàn biểu đồ` · `Phân tích mã` · `Danh mục` · `Giao dịch` · `Rủi ro` · `Cảnh báo` · `Báo cáo` · `Đổi sang nền sáng` · `Hồ sơ và cài đặt` · `Tìm mã, màn hình, lệnh Ctrl K` · `Trợ lý AI Ctrl J` · `YTD` · `Xem tất cả` · `Tất cả` · `Crypto` · `Hàng hóa` · `Forex` · `Chỉ số` · `Cổ phiếu` · `ETF` · `Màn hình`

---

## Task 35A: Backend: tùy chọn thông báo, giờ đăng nhập, cờ đã liên kết Google

**Files:**
- Create: migration (số kế tiếp sau head hiện tại, tên `…_user_prefs`)
- Modify: `app/db/models.py`, `services/auth.py`, `api/v1/auth.py`, API hồ sơ, `services/price_alert_mail.py`, `services/price_alerts.py`, hợp đồng
- Test: `tests/test_v3_user_prefs_pg.py`

**Interfaces:**
- `users.notify_email boolean not null default true`, `users.notify_in_app boolean not null default true`.
- `GET/PATCH /profile` thêm `notify_email`, `notify_in_app`.
- `/auth/me` thêm `session_created_at` và `google_linked` (`false` khi chưa có cột `google_sub`).
- `notify_email=false` → cảnh báo mới đặt `email_status='skipped'`; `notify_in_app=false` → không ghi `notifications`.

- [ ] **Step 1:** Test PG: tắt email thì cảnh báo kích hoạt không có thư và trạng thái `skipped`; tắt trong app thì không có thông báo nhưng nhật ký cảnh báo vẫn có; giá trị mặc định là bật; người khác không sửa được. Chạy → FAIL.
- [ ] **Step 2:** Viết migration và mã; cập nhật test ghim head; `kiem_tra_mau.py` → PASS.
- [ ] **Step 3:** Commit `feat(v3): tùy chọn thông báo và thông tin phiên`.

---

## Task 35: Đăng nhập và Hồ sơ

**Nguồn bản minh họa** (`thiet-ke/iprm-v3-prototype.html`): dòng 530–547 (V.login); dòng 658–669 (V.ho-so); dòng 903–909 (nến động ở trang đăng nhập); dòng 1087–1087 (gửi form).

**Files:**
- Create: `src/v3/pages/{LoginPage,ProfilePage}.tsx`, `pages/authChart.ts`
- Test: `pages/login.test.tsx`

**Interfaces:**
- `drawAuthChart(canvas)` chép nguyên, trả hàm dừng; không chạy khi giảm chuyển động.
- Đăng nhập: nút Google chỉ hiện khi `providers.google`; "Đăng ký" mở form đăng ký trong cùng khung; "Quên mật khẩu" theo K2.
- Hồ sơ: đủ bốn thẻ Tài khoản, Thông báo, Giao diện, Phiên đăng nhập, cộng thẻ "Công cụ khác" (K3).

**Nối dữ liệu thật:**

| Phần trên giao diện | Lấy từ đâu |
|---|---|
| Dòng giá chạy ở trang đăng nhập | Không có phiên nên không gọi API: dùng tên mã cố định, không hiện giá; khi có phiên thì dùng `listInstruments` |
| Tài khoản, nhãn "Đã liên kết Google" | `/auth/me` |
| Ba ô chọn thông báo và trợ lý | `GET/PATCH /profile` |
| "Đăng nhập lúc …" | `session_created_at` |
| Nền, mật độ | `localStorage` |

- [ ] **Step 1:** Test: không có Google thì không có nút; form rỗng hiện "Nhập email và mật khẩu để đăng nhập." và focus ô thiếu. Chạy → FAIL.
- [ ] **Step 2:** Viết mã → PASS.
- [ ] **Step 3:** e2e: sai mật khẩu thấy câu lỗi của API; tắt trợ lý, tải lại vẫn tắt. Thêm setup `dang-nhap`, `ho-so` vào parity.
- [ ] **Step 4:** Chạy `npm run test:e2e -- v3-parity` cho các màn của task → PASS, rồi mở từng ảnh chuẩn bên dưới và đối chiếu ở nền tối và sáng.
- [ ] **Step 5:** Commit `feat(v3-ui): đăng nhập và hồ sơ`.

**Đối chiếu giao diện.** So ảnh chụp với ảnh chuẩn, rồi tích từng nhãn cố định lấy tự động từ bản minh họa (nhãn phụ thuộc dữ liệu đã lọc ra):

- [ ] **dang-nhap** [`dang-nhap.png`](../thiet-ke/chuan/dang-nhap.png) · [nền sáng](../thiet-ke/chuan/dang-nhap.sang.png)
  - Tiêu đề: `Theo dõi giá, danh mục và rủi ro trên một màn hình` · `Đăng nhập` · `Tìm mã, màn hình hoặc lệnh`
  - Nút và liên kết: `Tiếp tục với Google` · `Quên mật khẩu` · `Đăng ký`
  - Ô nhập: `Email` · `Mật khẩu`
- [ ] **ho-so** [`ho-so.png`](../thiet-ke/chuan/ho-so.png) · [nền sáng](../thiet-ke/chuan/ho-so.sang.png)
  - Tiêu đề: `Hồ sơ và cài đặt` · `Tài khoản` · `Thông báo` · `Giao diện` · `Phiên đăng nhập`
  - Nút và liên kết: `Tổng quan` · `Bàn biểu đồ` · `Phân tích mã` · `Danh mục` · `Giao dịch` · `Rủi ro` · `Cảnh báo` · `Báo cáo` · `Đổi sang nền sáng` · `Tìm mã, màn hình, lệnh Ctrl K` · `Trợ lý AI Ctrl J` · `Lưu thay đổi` · `Tối` · `Sáng` · `Gọn` · `Thoáng` · `Đăng xuất`
  - Ô nhập: `Gửi email khi cảnh báo giá kích hoạt` · `Hiện thông báo trong ứng dụng`

---

## Task 36A: Backend: VaR, beta và chuỗi giá trị cho Tổng quan, Rủi ro

**Files:**
- Modify: `app/analytics/risk.py`, `services/risk.py`, `schemas/risk.py`, hợp đồng
- Test: `tests/test_v3_var_beta.py`, `tests/test_v3_var_beta_pg.py`

**Interfaces:**
- `historical_var(returns: Sequence[Decimal], confidence: Decimal = Decimal("0.95")) -> Decimal | None`: phân vị 5% của lợi suất ngày, trả số dương (mức lỗ); dưới 60 quan sát → `None`.
- `beta(portfolio: Sequence[Decimal], benchmark: Sequence[Decimal]) -> Decimal | None`: hiệp phương sai chia phương sai mẫu; phương sai 0 hoặc dưới 60 cặp → `None`.
- `RiskMetricsOut` thêm `var_95_1d` (tỷ lệ), `beta_benchmark` (tỷ số); `RiskAnalyticsOut` thêm `benchmark_code` và `drawdown_series: [{date, value}]` (≤ 260 điểm).
- Đơn vị tiền VaR = `var_95_1d × NAV` do giao diện nhân.

- [ ] **Step 1:** Test thuần: dãy 100 lợi suất dựng tay cho VaR đúng phân vị; beta của chuỗi bằng 2 lần chuẩn là 2; 59 quan sát → `None`. Test PG: danh mục người khác 404. Chạy → FAIL.
- [ ] **Step 2:** Viết mã, giữ nguyên các trường cũ và test cũ → PASS; `kiem_tra_mau.py`.
- [ ] **Step 3:** Commit `feat(v3): VaR, beta và chuỗi sụt giảm`.

---

## Task 36: Tổng quan

**Nguồn bản minh họa** (`thiet-ke/iprm-v3-prototype.html`): dòng 522–527 (spark, area, donut); dòng 548–567 (V.tong-quan); dòng 568–571 (evRow, mailLbl, logRow).

**Files:**
- Create: `src/v3/pages/{OverviewPage.tsx,overview-model.ts}`, `src/v3/components/{Spark,AreaChart,Donut,EventRow,AlertLogRow}.tsx`
- Test: `overview-model.test.ts`

**Interfaces:**
- `Spark({values, width=56, height=22, color})`, `AreaChart({values, width, height, color, label})`, `Donut({slices, size=160})` sinh đúng SVG của `spark`, `area`, `donut`.
- `topMovers(rows, n)`, `sectorSlices(holdings, cash)`, `varLevel(ratio): "Thấp"|"Trung bình"|"Cao"` (K6).

**Nối dữ liệu thật:**

| Phần trên giao diện | Lấy từ đâu |
|---|---|
| Tổng tài sản, % hôm nay | Định giá và hiệu suất danh mục |
| Lãi/lỗ chưa chốt, giá vốn | `getHoldings` |
| Lợi suất từ đầu năm, VN-Index | `/performance`, `/portfolios/{id}/benchmark` |
| VaR 95% và mức | `var_95_1d` × NAV (36A) |
| Giá trị tài sản theo thời gian, nút 1T…1N | Chuỗi của `/performance` |
| Phân bổ | `/allocation` |
| Biến động mạnh | `listInstruments` + luồng SSE |
| Lịch hôm nay | `getEconomicEvents` |
| Cảnh báo gần đây | `GET /price-alerts/log` |

- [ ] **Step 1:** Test: `topMovers` gồm cả mã giảm; `sectorSlices` có dòng "Tiền mặt", tổng 100; `varLevel(0.0186) === "Trung bình"`. Chạy → FAIL.
- [ ] **Step 2:** Viết mã; ba trạng thái dùng đúng câu của bản minh họa ("Chưa có danh mục nào", "Tạo danh mục", "Không tải được tổng quan") → PASS.
- [ ] **Step 3:** Chạy `npm run test:e2e -- v3-parity` cho các màn của task → PASS, rồi mở từng ảnh chuẩn bên dưới và đối chiếu ở nền tối và sáng.
- [ ] **Step 4:** Commit `feat(v3-ui): Tổng quan`.

**Đối chiếu giao diện.** So ảnh chụp với ảnh chuẩn, rồi tích từng nhãn cố định lấy tự động từ bản minh họa (nhãn phụ thuộc dữ liệu đã lọc ra):

- [ ] **tong-quan** [`tong-quan.png`](../thiet-ke/chuan/tong-quan.png) · [nền sáng](../thiet-ke/chuan/tong-quan.sang.png)
  - Tiêu đề: `Tổng quan` · `Giá trị tài sản` · `Phân bổ` · `Biến động mạnh trong watchlist` · `Lịch kinh tế hôm nay` · `Cảnh báo gần đây` · `Tìm mã, màn hình hoặc lệnh`
  - Nút và liên kết: `Bàn biểu đồ` · `Phân tích mã` · `Danh mục` · `Giao dịch` · `Rủi ro` · `Cảnh báo` · `Báo cáo` · `Đổi sang nền sáng` · `Hồ sơ và cài đặt` · `Tìm mã, màn hình, lệnh Ctrl K` · `Trợ lý AI Ctrl J` · `YTD` · `Xem tất cả`
- [ ] **trang-thai-loading-tong-quan** [`trang-thai-loading-tong-quan.png`](../thiet-ke/chuan/trang-thai-loading-tong-quan.png)
- [ ] **trang-thai-empty-tong-quan** [`trang-thai-empty-tong-quan.png`](../thiet-ke/chuan/trang-thai-empty-tong-quan.png)
  - Tiêu đề: `Chưa có danh mục nào`
  - Nút và liên kết: `Tạo danh mục`
- [ ] **trang-thai-error-tong-quan** [`trang-thai-error-tong-quan.png`](../thiet-ke/chuan/trang-thai-error-tong-quan.png)
  - Tiêu đề: `Không tải được tổng quan`
  - Nút và liên kết: `Thử lại`

---

## Task 37: Danh mục, Giao dịch và hai ngăn kéo

**Nguồn bản minh họa** (`thiet-ke/iprm-v3-prototype.html`): dòng 617–626 (V.danh-muc); dòng 627–632 (V.giao-dich); dòng 932–938 (ngăn kéo addtx, whatif).

**Files:**
- Create: `src/v3/pages/{PortfolioPage,TransactionsPage,TransactionDrawer,WhatIfDrawer}.tsx`, `pages/portfolio-model.ts`
- Test: `portfolio-model.test.ts`

**Interfaces:**
- `sortPositions(rows, key: "s"|"q"|"cost"|"px"|"val"|"pnl"|"w", dir: 1|-1)`; `concentration(rows, limit): Position | null`; `orderPreview(qty, price, feeRate, cash, side) -> {gross, fee, cashAfter}`.

**Nối dữ liệu thật:**

| Phần trên giao diện | Lấy từ đâu |
|---|---|
| Chọn danh mục | Danh sách danh mục của người dùng (bản minh họa hiện hai) |
| Bảng vị thế | `getHoldings` |
| Cảnh báo tập trung, ngưỡng | `concentration` của `/risk` và `GET /profile/risk` |
| Sổ giao dịch, lọc loại và mã | `getAllTransactions` |
| Thêm giao dịch, phí ước tính | `createTransaction`, `/fee-schedules` |
| Thử trước khi mua | `previewWhatIf`, `whatIfRows` |
| Nhập sao kê | Mở màn kế thừa |
| Sửa giao dịch | Đường sửa/hủy hiện có của v2; nếu API không có thì nút ẩn và ghi vào biên bản |

- [ ] **Step 1:** Test: bấm cùng cột lần hai đảo chiều; `concentration` trả `null` khi không mã nào vượt; `orderPreview` mua 500 × 131.200 phí 0,15% ra phí 98.400. Chạy → FAIL.
- [ ] **Step 2:** Viết mã; lỗi 409 hiện trong ngăn kéo, giữ dữ liệu đã nhập → PASS.
- [ ] **Step 3:** e2e: mua vượt tiền thấy "Không đủ tiền mặt cho lệnh này."
- [ ] **Step 4:** Chạy `npm run test:e2e -- v3-parity` cho các màn của task → PASS, rồi mở từng ảnh chuẩn bên dưới và đối chiếu ở nền tối và sáng.
- [ ] **Step 5:** Commit `feat(v3-ui): Danh mục và Giao dịch`.

**Đối chiếu giao diện.** So ảnh chụp với ảnh chuẩn, rồi tích từng nhãn cố định lấy tự động từ bản minh họa (nhãn phụ thuộc dữ liệu đã lọc ra):

- [ ] **danh-muc** [`danh-muc.png`](../thiet-ke/chuan/danh-muc.png) · [nền sáng](../thiet-ke/chuan/danh-muc.sang.png)
  - Tiêu đề: `Danh mục` · `Tìm mã, màn hình hoặc lệnh`
  - Nút và liên kết: `Tổng quan` · `Bàn biểu đồ` · `Phân tích mã` · `Giao dịch` · `Rủi ro` · `Cảnh báo` · `Báo cáo` · `Đổi sang nền sáng` · `Hồ sơ và cài đặt` · `Tìm mã, màn hình, lệnh Ctrl K` · `Trợ lý AI Ctrl J` · `Danh mục USD` · `Thử trước khi mua` · `Thêm giao dịch` · `Xem phân tích rủi ro` · `Mã` · `Số lượng` · `Giá vốn` · `Giá hiện tại` · `Giá trị ↓` · `Lãi/lỗ` · `Tỷ trọng`
- [ ] **giao-dich** [`giao-dich.png`](../thiet-ke/chuan/giao-dich.png) · [nền sáng](../thiet-ke/chuan/giao-dich.sang.png)
  - Nút và liên kết: `Tất cả` · `Mua` · `Bán` · `Tiền` · `Cổ tức` · `Nhập sao kê`
  - Ô nhập: `Lọc theo mã`
  - Cột bảng: `Ngày` · `Loại` · `Giá / Số tiền` · `Phí và thuế`
- [ ] **ngan-keo-addtx** [`ngan-keo-addtx.png`](../thiet-ke/chuan/ngan-keo-addtx.png) · [nền sáng](../thiet-ke/chuan/ngan-keo-addtx.sang.png)
  - Nút và liên kết: `Đóng` · `Hủy` · `Lưu giao dịch`
  - Ô nhập: `Giá (VND)` · `Ngày giao dịch`
- [ ] **ngan-keo-whatif** [`ngan-keo-whatif.png`](../thiet-ke/chuan/ngan-keo-whatif.png) · [nền sáng](../thiet-ke/chuan/ngan-keo-whatif.sang.png)
  - Nút và liên kết: `Xem thử lại`
  - Ô nhập: `Lệnh`
  - Cột bảng: `Chỉ số` · `Hiện tại` · `Sau lệnh`
- [ ] **trang-thai-loading-danh-muc** [`trang-thai-loading-danh-muc.png`](../thiet-ke/chuan/trang-thai-loading-danh-muc.png)
- [ ] **trang-thai-empty-danh-muc** [`trang-thai-empty-danh-muc.png`](../thiet-ke/chuan/trang-thai-empty-danh-muc.png)
  - Tiêu đề: `Danh mục chưa có vị thế`
- [ ] **trang-thai-error-danh-muc** [`trang-thai-error-danh-muc.png`](../thiet-ke/chuan/trang-thai-error-danh-muc.png)
  - Tiêu đề: `Không tải được danh mục`
  - Nút và liên kết: `Thử lại`

---

## Task 38: Rủi ro, Cảnh báo, Báo cáo và hai ngăn kéo

**Nguồn bản minh họa** (`thiet-ke/iprm-v3-prototype.html`): dòng 633–643 (V.rui-ro); dòng 644–651 (V.canh-bao); dòng 652–657 (V.bao-cao); dòng 932–938 (ngăn kéo newalert, report); dòng 940–942 (thêm cảnh báo).

**Files:**
- Create: `src/v3/pages/{RiskPage,AlertsPage,AlertDrawer,ReportsPage,ReportDrawer}.tsx`
- Test: `pages/risk-alerts.test.tsx`

**Interfaces:**
- `AlertDrawer({symbol?, price?, onCreated})` dùng lại ở Bàn biểu đồ (Task 41).
- Tab "Theo chỉ báo" dùng `alert-form.ts` (quy tắc giai đoạn 3).

**Nối dữ liệu thật:**

| Phần trên giao diện | Lấy từ đâu |
|---|---|
| Độ biến động, sụt giảm, Sharpe, Beta | `/risk` (36A) |
| Đường sụt giảm | `drawdown_series` |
| Hồ sơ rủi ro và giới hạn | `/profile/risk` |
| Ma trận tương quan | `correlation.matrix`; ô không đủ dữ liệu hiện "—" kèm `title` lý do |
| Cảnh báo giá đang chạy, còn cách | `/price-alerts` + giá SSE |
| Nhật ký và banner email lỗi | `/price-alerts/log`, `email_status="failed"` |
| Báo cáo, Tải về, Dựng lại | `/reports`, `/reports/{id}/file`, tạo lại cùng tham số |

- [ ] **Step 1:** Test: nhãn email đủ bốn trạng thái; ma trận có `caption`; banner chỉ hiện khi có thư lỗi. Chạy → FAIL.
- [ ] **Step 2:** Viết mã → PASS.
- [ ] **Step 3:** Chạy `npm run test:e2e -- v3-parity` cho các màn của task → PASS, rồi mở từng ảnh chuẩn bên dưới và đối chiếu ở nền tối và sáng.
- [ ] **Step 4:** Commit `feat(v3-ui): Rủi ro, Cảnh báo, Báo cáo`.

**Đối chiếu giao diện.** So ảnh chụp với ảnh chuẩn, rồi tích từng nhãn cố định lấy tự động từ bản minh họa (nhãn phụ thuộc dữ liệu đã lọc ra):

- [ ] **rui-ro** [`rui-ro.png`](../thiet-ke/chuan/rui-ro.png) · [nền sáng](../thiet-ke/chuan/rui-ro.sang.png)
  - Tiêu đề: `Rủi ro` · `Mức sụt giảm từ đỉnh` · `Hồ sơ rủi ro` · `Tương quan giữa các mã` · `Tìm mã, màn hình hoặc lệnh`
  - Nút và liên kết: `Tổng quan` · `Bàn biểu đồ` · `Phân tích mã` · `Danh mục` · `Giao dịch` · `Cảnh báo` · `Báo cáo` · `Đổi sang nền sáng` · `Hồ sơ và cài đặt` · `Tìm mã, màn hình, lệnh Ctrl K` · `Trợ lý AI Ctrl J`
- [ ] **canh-bao** [`canh-bao.png`](../thiet-ke/chuan/canh-bao.png) · [nền sáng](../thiet-ke/chuan/canh-bao.sang.png)
  - Tiêu đề: `Cảnh báo giá đang chạy` · `Nhật ký thông báo`
  - Nút và liên kết: `Theo chỉ báo` · `Tạo cảnh báo` · `Kiểm tra cài đặt email` · `Hủy`
  - Cột bảng: `Mã` · `Điều kiện` · `Giá hiện tại` · `Còn cách` · `Gửi tới`
- [ ] **bao-cao** [`bao-cao.png`](../thiet-ke/chuan/bao-cao.png) · [nền sáng](../thiet-ke/chuan/bao-cao.sang.png)
  - Nút và liên kết: `Tạo báo cáo` · `Tải về` · `Dựng lại`
  - Cột bảng: `Kỳ` · `Định dạng` · `Trạng thái`
- [ ] **ngan-keo-newalert** [`ngan-keo-newalert.png`](../thiet-ke/chuan/ngan-keo-newalert.png) · [nền sáng](../thiet-ke/chuan/ngan-keo-newalert.sang.png)
  - Tiêu đề: `Tạo cảnh báo giá`
  - Nút và liên kết: `Đóng`
  - Ô nhập: `Mức giá` · `Thông báo trong ứng dụng`
- [ ] **ngan-keo-report** [`ngan-keo-report.png`](../thiet-ke/chuan/ngan-keo-report.png) · [nền sáng](../thiet-ke/chuan/ngan-keo-report.sang.png)
  - Nút và liên kết: `PDF` · `XLSX`
  - Ô nhập: `Loại báo cáo` · `Từ ngày` · `Đến ngày`

---

## Task 39: Màn kế thừa trong khung mới

**Files:**
- Create: `src/v3/pages/LegacyPage.tsx`, `src/v3/legacy.css`
- Test: `e2e/v3-ke-thua.e2e.ts`

**Interfaces:**
- `LegacyPage({id})` render `PaperGroupsPage`, `PaperOrdersPage`, `ScreenerPage`, `ImportPage`, `BenchmarkPage`, `AdminPage` trong `.page.scroll`, với `.v3-legacy` ánh xạ biến màu v2 sang token mới và dùng lại `.btn`, `.card`, `.tbl`, `.input`.
- Quản trị chỉ có khi `role === "admin"`.

- [ ] **Step 1:** e2e: mở 6 màn từ Ctrl+K và thẻ "Công cụ khác"; không lỗi console; người thường không thấy Quản trị; nền sáng chữ đọc được. Chạy → FAIL.
- [ ] **Step 2:** Viết mã → PASS. **Cuối giai đoạn 7:** ghi `nghiem-thu/giai-doan-7.md`, push, CI xanh (job v2 dựng `VITE_UI=v2`).
- [ ] **Step 3:** Commit `feat(v3-ui): màn kế thừa trong khung mới`.

---
