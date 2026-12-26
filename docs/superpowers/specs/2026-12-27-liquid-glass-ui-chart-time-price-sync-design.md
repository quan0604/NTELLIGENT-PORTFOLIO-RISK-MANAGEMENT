# Thiết kế: Giao diện Liquid Glass (v3), Nhãn thời gian Crosshair, Bố cục Hồ sơ & Đồng bộ giá

Ngày: 2026-12-27  
Phạm vi repo: `c:\iprm-w\v3\frontend`

---

## 1. Mục tiêu & Lý do (Intent & Why)

Người dùng muốn nâng cấp toàn diện cảm nhận thị giác và độ chính xác của ứng dụng IPRM v3 để tăng sức hút và tính chuyên nghiệp khi giao dịch hằng ngày:

1. **Giao diện "giọt nước" (Liquid Glass) + Animation mượt nhẹ**: Thay thế cảm giác bề mặt phẳng cũ bằng ngôn ngữ kính mờ hiện đại (tương tự phong cách Apple Liquid Glass & TradingView thế hệ mới) có độ trong nhẹ, viền phản quang tinh tế và chuyển động mượt, nhưng vẫn giữ độ tương phản cao và mượt 60fps cho vùng biểu đồ nến.
2. **Nhãn thời gian khi trỏ vào nến cụ thể**: Khi di chuột vào bất kỳ nến nào trên biểu đồ, hiển thị pill ngày/giờ rõ ràng trên trục thời gian phía dưới (giống TradingView) để đọc nhanh mốc thời gian từng cây nến mà không cần tự ước lượng từ lưới trục X.
3. **Chỉnh lại bố cục trang Hồ sơ & cài đặt (`ProfilePage`)**: Xử lý tình trạng các card xếp một cột hẹp `760px` lệch trái gây trống nửa phải màn hình trên desktop, chuyển sang bố cục 2 cột cân đối, hài hòa với phong cách Liquid Glass.
4. **Sửa lỗi lệch giá giữa Biểu đồ, Watchlist và Thông số mã**: Loại bỏ hiện tượng nến trên chart hiển thị một giá (`49.401,13` · `Trực tiếp`) trong khi Watchlist và Thông số mã hiển thị giá cũ (`49.407,38` · `Tạm trễ`).

---

## 2. Mục tiêu cụ thể, Ngoài phạm vi & Anti-goals

### Goals
- Áp dụng đồng nhất ngôn ngữ **Liquid Glass** cho toàn bộ ứng dụng v3 (cả nền Tối `dark` và nền Sáng `light`) thông qua một stylesheet lớp trên riêng (`src/v3/design/liquid-glass.css`) nạp sau `additions.css`, không sửa tay `prototype.css` (file sinh tự động).
- Nâng cấp micro-interactions và animation mượt nhẹ (segmented pill trượt đàn hồi, hover glow tinh tế, modal/drawer/popover mở đóng êm, flash số giá dịu) và tôn trọng đầy đủ `prefers-reduced-motion: reduce`.
- Hiển thị pill thời gian trên trục ngang (X-axis) khi rê chuột trên canvas biểu đồ (`draw.ts`), bám tâm nến gần nhất, tự định dạng theo khung thời gian (`1m`–`4h` vs `1D`) và tự kẹp biên trái/phải không bị cắt chữ.
- Tái cấu trúc bố cục `ProfilePage.tsx` thành layout 2 cột căn giữa (`max-width: 1120px`) trên desktop, tự gộp 1 cột trên màn hình nhỏ, đồng thời sửa lỗi tooltip của nút dưới cùng trên Rail bị cắt ở mép dưới màn hình (nếu có).
- Đồng bộ 1 nguồn giá mới nhất giữa Biểu đồ, Watchlist và Thông số mã (`App.tsx` + `WorkspacePage.tsx`).

### Non-goals
- Không thay đổi chart engine từ custom Canvas sang `lightweight-charts`.
- Không thêm công cụ thước kéo đo khoảng thời gian giữa 2 nến (Date/Price Range measurement tool) trong đợt này — chỉ làm nhãn thời gian theo crosshair khi trỏ vào từng nến.
- Không thay đổi API backend hoặc cấu trúc dữ liệu REST/SSE của server.
- Không sửa giao diện v2 (`src/v2/*`).

### Anti-goals (những điều làm hỏng trải nghiệm dù chạy đúng)
- **Không** đặt `backdrop-filter: blur(...)` đè lên chính phần tử `<canvas>` của biểu đồ nến hoặc tạo quá nhiều lớp blur lồng nhau gây tụt FPS khi pan/zoom chart.
- **Không** làm giảm độ tương phản của số liệu giá, chỉ báo, bảng lệnh hoặc chữ phụ (mọi chữ và số vẫn phải đọc rõ ngay ở chế độ Dark & Light).
- **Không** để trạng thái Replay bị giá live ghi đè (luồng đồng bộ giá live phải tuyệt đối bỏ qua chart khi đang ở chế độ Replay).

---

## 3. Ràng buộc kỹ thuật (Constraints)

- `src/v3/design/prototype.css` là file auto-generated (`/* AUTO-GENERATED ... Do not edit by hand. */`). Mọi tinh chỉnh giao diện phải đặt ở file mới `src/v3/design/liquid-glass.css` (import sau `additions.css` trong `src/v3/entry.tsx`) hoặc chỉnh trong `additions.css`.
- Không thêm thư viện runtime mới (chỉ dùng CSS hiện đại + React 19 + TypeScript + Canvas 2D sẵn có).
- Giữ tương thích với toàn bộ unit test Vitest (`npm test`) và build production (`npm run build`) hiện có.
- Không phá vỡ chế độ `data-density="compact" | "roomy"` và `data-theme="dark" | "light"`.

---

## 4. Các hướng tiếp cận đã cân nhắc (Approaches)

1. **Hướng 1 (Đã chọn): Lớp Liquid Glass tinh gọn trên toàn bộ v3 (`liquid-glass.css`) + Profile 2 cột cân đối**
   - Tạo lớp surface kính mờ có kiểm soát trên toàn bộ token & component v3 (Rail, Topbar, Card, Popover, Drawer, Command Palette, Segmented control, Chip, Button), kết hợp ambient glow rất nhẹ ở nền shell, giữ nguyên độ sắc nét và hiệu năng 60fps của canvas chart.
   - *Lý do chọn*: Đồng bộ ngôn ngữ thiết kế trên toàn bộ app (cả Dark và Light), không đụng `prototype.css`, nhẹ GPU, tăng sức hút thị giác mà không gây mỏi mắt khi theo dõi biểu đồ lâu.
2. **Hướng 2 (Loại): Heavy Glassmorphism toàn màn hình kể cả vùng chart & bảng số**
   - *Đánh đổi*: Đẹp khi nhìn lướt nhưng làm giảm độ tương phản số liệu trading và nặng GPU khi nhiều lớp `backdrop-filter` đè lên canvas vẽ 60fps.
3. **Hướng 3 (Loại): Chỉ làm mới Shell + Bàn biểu đồ + Profile**
   - *Đánh đổi*: Nhanh hơn nhưng tạo cảm giác chắp vá, lệch phong cách khi người dùng chuyển sang Tổng quan, Phân tích, Danh mục, Rủi ro hoặc Cảnh báo.

---

## 5. Thiết kế chi tiết các phần đã chốt

### 5.1. Nhãn thời gian Crosshair trên biểu đồ (`src/v3/chart/engine/draw.ts`)

Hiện tại mục `// 11. Chữ thập` trong `drawChart` chỉ vẽ đường chữ thập theo `mouse.x`/`mouse.y` và vẽ `drawTag` giá trên trục phải (`vis.pw`), chưa vẽ nhãn thời gian trên trục dưới (`pa` đến `h`, chiều cao `TIME_AXIS_H = 26`).

**Hành vi mới:**
- Tính chỉ số nến gần nhất dưới con trỏ: `const idx = Math.round(xToIndex(mouse.x, vis, barWidth))`.
- Nếu `bars[idx]` tồn tại:
  - Tính tọa độ tâm nến: `const snapX = Math.round(indexToX(idx, vis, barWidth)) + 0.5`.
  - Vẽ đường dọc chữ thập bám vào `snapX` (giới hạn trong `[0, vis.pw]`) thay vì lệch giữa 2 cây nến, giống hành vi TradingView.
  - Tính nhãn thời gian từ `bars[idx].t` theo khung thời gian (`intervalMs`):
    - **Khung ngày trở lên (`intervalMs >= 86_400_000`)**: hiển thị thứ, ngày, tháng, năm ngắn theo chuẩn Việt Nam gọn gàng (ví dụ `T2 28 Th9 '26` hoặc `T2, 28/09/2026` — dùng helper riêng có thể unit test).
    - **Khung trong ngày (`intervalMs < 86_400_000`, gồm `1m, 5m, 15m, 1h, 4h`)**: hiển thị cả ngày/tháng và giờ:phút (ví dụ `27/12/26 00:15` theo giờ địa phương hoặc đồng nhất múi giờ với trục X hiện tại; *builder kiểm tra nhất quán với trục X trong `draw.ts` dòng 142–145 đang dùng UTC cho trục X và lưu ý đồng nhất hiển thị*).
  - Vẽ **pill thời gian bo tròn** nằm chính giữa trục ngang (`y = pa + TIME_AXIS_H / 2`), nền tương phản cao (ví dụ `--s3` hoặc màu nhấn kính đậm trong Dark/Light mode với viền mảnh), chữ `600 11px var(--mono)` căn giữa.
  - **Kẹp biên ngang**: tính chiều rộng `tagW = textWidth + 16`, sau đó `tagX = Math.max(2, Math.min(snapX - tagW / 2, vis.pw - tagW - 2))` để pill không bao giờ bị tràn sang trục giá bên phải hay bị cắt ở mép trái.
- Nếu con trỏ nằm ở vùng trống bên phải nến cuối (`idx >= bars.length`), vẫn có thể ước lượng mốc thời gian ngoại suy `lastBar.t + (idx - (bars.length - 1)) * intervalMs` hoặc ẩn pill khi ngoài phạm vi nến; **ưu tiên ước lượng theo `intervalMs` khi kéo sang vùng trống bên phải** giống TradingView để user dễ căn mốc tương lai.

### 5.2. Đồng bộ giá giữa Biểu đồ, Watchlist và Thông số mã (`src/v3/App.tsx`, `src/v3/chart/WorkspacePage.tsx`)

**Nguyên nhân gốc đã xác định:**
1. Trong `App.tsx`, `watchIds` chỉ lấy `flaggedIds` khi user có gắn cờ ít nhất 1 mã → mã đang mở trên chart (`effectiveInstrument`) nếu không gắn cờ sẽ không nhận `onQuote`, dẫn đến Watchlist và Thông số mã giữ giá cũ từ `listInstruments()` và hiện badge `Tạm trễ`.
2. `onBar` cập nhật nến trên chart nhưng không cập nhật `instruments[].last`, `quoteCache` hay `viewedQuote`.

**Cơ chế đồng bộ mới:**
1. **Luôn đăng ký `effectiveInstrument.id` trong `watchIds` (`App.tsx`)**:
   - Ghép `effectiveInstrument?.id` vào đầu danh sách `watchIds` (khử trùng lặp, giữ giới hạn tối đa 50 mã) trước `flaggedIds` và danh sách mặc định.
2. **Đồng bộ từ `onBar` sang state giá chung (`App.tsx`)**:
   - Khi `onBar` nhận sự kiện nến mới có `bar.close` hợp lệ (và đúng nguồn live, không phải nguồn mô phỏng ghi đè lên mã live), cập nhật:
     - `instruments`: cập nhật `last: bar.close` cho mã trùng `bar.id`.
     - `quoteCache`: cập nhật hoặc tạo bản ghi `quotes[bar.id]` với `price: bar.close`, `source: bar.source`, `state: "live"`, giữ nguyên `day_change_pct` hiện có, và cập nhật `at[bar.id] = receivedAt`.
     - Nếu `bar.id === effectiveInstrument?.id`: cập nhật `viewedQuote` với `{ state: "live", source: bar.source, at: receivedAt }` để trạng thái kết nối không báo `Tạm trễ` khi nến đang chảy trực tiếp.
3. **Đồng bộ ngược từ `onQuote` sang nến cuối của Chart (`WorkspacePage.tsx`)**:
   - Khi `liveQuotes[activeInstrument.id]` cập nhật giá mới cùng nguồn (`quote.source === activeSelectionRef.current.source`), và chart **không** ở chế độ Replay (`!replayActive`) và đã có nến:
     - Cập nhật giá đóng (`c`), mở rộng `h`/`l` nếu cần trên nến cuối của chart engine để giá nến trên chart và giá Watchlist/Thông số mã khớp nhau từng tick mà không cần chờ gói `bar` tiếp theo.
4. **Đồng bộ ngay khi tải xong lịch sử nến (`getInstrumentCandles`)**:
   - Khi tải xong danh sách nến cho mã đang xem và chưa có quote live mới hơn, nếu nguồn nến khớp nguồn của mã thì có thể đồng bộ `last` của mã đang xem theo nến cuối cùng vừa tải (tránh lệch ngay lúc mới mở trang trước khi tick đầu tiên tới).

### 5.3. Hệ thống giao diện Liquid Glass & Animation (`src/v3/design/liquid-glass.css`)

Nạp `import "./design/liquid-glass.css";` ngay sau `import "./design/additions.css";` trong `src/v3/entry.tsx`.

**Ngôn ngữ thị giác "giọt nước" (cả `data-theme="dark"` và `data-theme="light"`):**
- **Nền môi trường (Ambient Backdrop)**:
  - Dark mode: nền sâu với 2–3 vệt radial-gradient rất dịu (ngọc lục bảo/xanh dương trầm ở góc) tạo chiều sâu phía sau các lớp kính mà không làm chói mắt.
  - Light mode: nền sáng mát (cool off-white / mist) với vệt sáng xanh ngọc/xanh da trời rất nhẹ.
- **Lớp kính bề mặt (Glass Surfaces)**:
  - Token mới: `--glass-bg`, `--glass-bg-strong`, `--glass-border`, `--glass-highlight` (viền sáng mảnh cạnh trên `inset 0 1px 0 ...`), `--glass-blur` (`14px`–`18px`), `--glass-shadow`.
  - Áp dụng cho: `.rail`, `.topbar`, `.card`, `.popover`, `.drawer`, `.modal`, `.palette`, `.toast`, `.ws-bar`, `.ws-side`, `.ws-dock`, `.flyout`, `.menu`.
  - **Không** áp `backdrop-filter` lên `.ws-canvas` / `<canvas>` để đảm bảo tốc độ vẽ 60fps.
- **Chi tiết "giọt nước" trên điều khiển tương tác**:
  - Bo góc mềm hơn cho card (`14px`), nút/input (`10px`), segmented control & chip (`999px` hoặc `10px`).
  - `.seg .pill`: hiệu ứng kính nổi nhẹ (specular top border + soft shadow) trượt bằng `cubic-bezier(.22, 1, .36, 1)` hoặc spring dịu, không bị giật.
  - `.btn.primary`: gradient ngọc nhẹ với ánh sáng đỉnh (top specular) và hiệu ứng glow mềm khi hover.
  - `.rail-btn[aria-current=page]`: nền kính phát sáng dịu thay cho ô màu phẳng.
  - `.input`: nền kính lõm nhẹ, focus ring phát sáng êm.
- **Animation mượt nhẹ**:
  - Hover card/row có chuyển màu & nâng nhẹ (`translateY(-1px)` cho KPI/interactive card), không lắc mạnh.
  - Drawer / Popover / Modal / Command Palette dùng transition opacity + scale/translate mượt.
  - Giữ toàn bộ `@media (prefers-reduced-motion: reduce)` tắt hoàn toàn animation và transition chuyển động.

### 5.4. Chỉnh lại bố cục trang Hồ sơ & cài đặt (`src/v3/pages/ProfilePage.tsx`)

Thay thế wrapper cột đơn `style={{ maxWidth: 760, display: "flex", flexDirection: "column", gap: 12 }}` bằng bố cục phản hồi (responsive) 2 cột cân đối:

- **Container chính**: `.profile-shell` căn giữa (`max-width: 1120px; width: 100%; margin: 0 auto; display: flex; flex-direction: column; gap: 16px;`).
- **Hàng trên cùng (Full-width Hero Card — Tài khoản)**:
  - Avatar kích thước 56–60px có viền sáng kiểu giọt nước, tên hiển thị, email, vai trò (nếu có) và nút/badge Liên kết Google nằm gọn bên phải.
- **Lưới 2 cột phía dưới (`.profile-grid`: `grid-template-columns: minmax(0, 1.15fr) minmax(0, 1fr); gap: 16px; align-items: start;`)**:
  - **Cột trái (Bảo mật & Phiên)**:
    1. Card **Mật khẩu** (form đổi mật khẩu kéo rộng gọn gàng trong card).
    2. Card **Phiên đăng nhập** (danh sách thiết bị, trạng thái phiên hiện tại, nút thu hồi / đăng xuất).
  - **Cột phải (Trải nghiệm & Tiện ích)**:
    1. Card **Thông báo** (các tùy chọn bật/tắt thông báo email, in-app, trợ lý AI + nút Lưu thay đổi).
    2. Card **Giao diện** (chọn Nền Tối/Sáng và Mật độ Gọn/Thoáng với pill trượt mượt).
    3. Card **Công cụ khác** (các nút điều hướng nhanh tới nhóm giấy, lệnh giấy, bộ lọc, nhập sao kê, so sánh chỉ số, quản trị).
- **Responsive**: Dưới `900px`, `.profile-grid` tự động chuyển về `1fr` (1 cột) để hiển thị đẹp trên tablet/mobile.
- **Sửa lỗi phụ nhìn thấy ở ảnh 2**: Kiểm tra vị trí tooltip `.rail-btn .tip` ở các nút gần đáy Rail (như nút Hồ sơ & cài đặt) để đảm bảo tooltip không bị cắt xuống ngoài viewport khi hover.

---

## 6. Phần để lại cho Builder tự quyết

- Giá trị chính xác từng màu RGBA, độ mờ `blur(px)`, độ sáng `saturate(%)` và bóng đổ của từng token trong `liquid-glass.css` (miễn đạt chuẩn tương phản dễ đọc ở cả Dark và Light mode).
- Hàm helper định dạng chuỗi thời gian crosshair (và chọn múi giờ nhất quán với nhãn trục X hiện có trong `draw.ts`).
- Cấu trúc chi tiết các test case unit test cho:
  - định dạng & kẹp biên pill thời gian crosshair trong `draw.ts` / `engine.test.ts`,
  - logic đồng bộ `watchIds` và đồng bộ `onBar` ↔ `quoteCache`/`instruments` trong `App.tsx` / `WorkspacePage.tsx`,
  - render & kiểm tra cấu trúc layout mới của `ProfilePage.tsx`.
- Tinh chỉnh nhỏ về CSS cho các trang phụ nếu có vùng nào bị xung đột z-index với `backdrop-filter`.
