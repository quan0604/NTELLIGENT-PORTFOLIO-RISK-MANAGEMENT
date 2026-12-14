# Task 30: Gann, Hình học, Chú thích Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Triển khai đầy đủ 7 công cụ vẽ còn lại (`gann-fan`, `gann-box`, `rectangle`, `ellipse`, `triangle`, `text`, `flag`) trên `ChartEngine` canvas, hỗ trợ nhập ghi chú chữ không lưu khi rỗng, đồng bộ hit-testing với renderer và kiểm đối chiếu parity `cong-cu-ve-shape` ở nền tối và sáng.

**Architecture:** Mở rộng `geometry.ts` (`gannBox`, `normalizeRect`), `renderers.ts` (vẽ 7 công cụ + xuất đoạn hit-test trong `getDrawingHitSegments`), `interaction.ts` (luồng tạo `text` qua callback để hủy khi rỗng, hit-test cho hộp/elip/tam giác/chữ/cờ), `ChartEngine.ts` / `ChartCanvas.tsx` / `WorkspacePage.tsx` (ô nhập ghi chú nổi trong `.chart-wrap`, giữ nguyên `DrawingsSyncManager`), và bổ sung parity `cong-cu-ve-shape` vào `v3-parity.e2e.ts`.

**Tech Stack:** TypeScript, HTML5 Canvas 2D, React 19, Vitest, Playwright.

**Spec:**
- `docs/superpowers/plans/2026-12-12-giai-doan-8-chi-tiet.md` (Task 30)
- `docs/superpowers/plans/2026-12-12-ban-bieu-do-realtime.md` (Task 30 cũ, dòng 439–447)
- `docs/superpowers/thiet-ke/iprm-v3-prototype.html` (dòng 670–678 `TOOLGROUPS`, dòng 761 `rect`)
- `docs/superpowers/thiet-ke/chuan/cong-cu-ve-shape.png`, `chuan/kiem-ke.json` (`cong-cu-ve-shape`)

## Global Constraints

- Dùng đúng `ToolId` đã khai báo trong `src/v3/chart/drawing/types.ts` và `backend/app/schemas/drawings.py`: `gann-fan`, `gann-box`, `rectangle`, `ellipse`, `triangle`, `text`, `flag`.
- `gannBox(a, b)` dùng 7 tỷ lệ `[0, 0.25, 0.382, 0.5, 0.618, 0.75, 1]` cho cả trục giá (`h`) và trục thời gian (`v`).
- `rectangle` và `ellipse` phải chuẩn hóa tọa độ kéo bất kể thứ tự góc (`a.x > b.x` hay `a.y > b.y`).
- Ghi chú chữ (`text`) có nội dung rỗng hoặc chỉ chứa khoảng trắng **không** được thêm vào danh sách nét vẽ và **không** kích hoạt PUT lưu.
- Không sửa backend, migration, v2, `prototype.css` hay `docs/superpowers/nghiem-thu/giai-doan-6.md`.
- Giữ nguyên toàn bộ hành vi `DrawingsSyncManager`, hit-testing, khóa/ẩn/xóa, `Esc`/`Delete` đã đạt ở Task 28–29.

## Review Focus

- `gann-fan` khi `b.t === a.t` (hai neo cùng thời điểm) không sinh `NaN`/`Infinity`; các tia vẽ và hit-test khớp nhau.
- `gann-box` khi kéo ngược từ phải sang trái hoặc dưới lên trên vẫn vẽ đủ lưới `7×7` nằm trọn trong hình chữ nhật chuẩn hóa.
- `triangle` mới có 2 điểm chỉ vẽ nét dẫn `A–B` và điểm neo, chưa tô nền tam giác; đủ 3 điểm mới tô và nối `C–A`.
- `text` khi bấm `Esc`, bấm ra ngoài hoặc gửi chuỗi rỗng (`""` / `"   "`) phải hủy sạch không lưu nét rác; `Delete`/`Backspace` khi đang gõ trong ô nhập ghi chú không xóa nét vẽ đang chọn.
- `flag` và `text` chọn được bằng click vào phần hình/hộp chữ hiển thị, kéo di chuyển được khi chưa khóa và giữ nguyên vị trí khi khóa.

---

### Task 30.1: Hình học `gannBox`, `normalizeRect` và Renderer + Hit-testing (RED → GREEN)

**Files:**
- Modify: `frontend/src/v3/chart/drawing/geometry.ts`
- Modify: `frontend/src/v3/chart/drawing/geometry.test.ts`
- Modify: `frontend/src/v3/chart/drawing/renderers.ts`
- Modify: `frontend/src/v3/chart/drawing/renderers.test.ts`
- Modify: `frontend/src/v3/chart/drawing/interaction.ts`
- Modify: `frontend/src/v3/chart/drawing/interaction.test.ts`

**Interfaces:**
- `geometry.ts`:
  - `export function gannBox(a: Point, b: Point): { h: { ratio: number; p: number }[]; v: { ratio: number; t: number }[] }`
  - `export function normalizeRect(a: { x: number; y: number }, b: { x: number; y: number }): { x: number; y: number; w: number; h: number }`
- `renderers.ts`:
  - `drawSingleShape` & `getDrawingHitSegments` hỗ trợ thêm `gann-fan`, `gann-box`, `rectangle`, `ellipse`, `triangle`, `text`, `flag`.
- `interaction.ts`:
  - `DrawingInteraction`: thêm cơ chế callback/commit cho công cụ `text` (`commitTextNote(pt, text)` / `onRequestTextNote`), bỏ qua khi `text.trim() === ""`.

- [ ] **Step 1: Viết test RED trong `geometry.test.ts`, `renderers.test.ts`, `interaction.test.ts`**
  - `geometry.test.ts`: kiểm `gannFanAngles` đủ 7 tỷ lệ (`1x1, 1x2, 2x1, 1x3, 3x1, 1x4, 4x1`); `gannBox` đủ 7 mức `h` và `v`; `normalizeRect` cho `w >= 0, h >= 0` bất kể thứ tự kéo.
  - `renderers.test.ts`: kiểm vẽ `gann-fan` (7 tia), `gann-box` (lưới 7×7), `rectangle` (kéo ngược vẫn chuẩn hóa), `ellipse`, `triangle` (2 điểm chưa khép, 3 điểm khép kín), `text` (hiển thị `drawing.text`), `flag`.
  - `interaction.test.ts`: kiểm hit-test các đoạn của 7 công cụ mới; kiểm `text` với nội dung rỗng/khoảng trắng không tạo nét vẽ và không gọi `onChange`.
  Run: `npm.cmd test -- --run src/v3/chart/drawing/geometry.test.ts src/v3/chart/drawing/renderers.test.ts src/v3/chart/drawing/interaction.test.ts`
  Expected: FAIL (`gannBox`/`normalizeRect` chưa tồn tại, các công cụ mới chưa render/hit-test).

- [ ] **Step 2: Triển khai `geometry.ts`, `renderers.ts`, `interaction.ts` → GREEN**
  Run: `npm.cmd test -- --run src/v3/chart/drawing/geometry.test.ts src/v3/chart/drawing/renderers.test.ts src/v3/chart/drawing/interaction.test.ts`
  Expected: PASS.

---

### Task 30.2: Ô nhập ghi chú chữ trên biểu đồ, E2E, Parity `cong-cu-ve-shape` & Commit

**Files:**
- Modify: `frontend/src/v3/chart/engine/ChartEngine.ts`
- Modify: `frontend/src/v3/chart/ChartCanvas.tsx`
- Modify: `frontend/src/v3/chart/WorkspacePage.tsx`
- Modify: `frontend/e2e/v3-cong-cu-ve.e2e.ts`
- Modify: `frontend/e2e/v3-parity.e2e.ts`

- [ ] **Step 1: Nối luồng nhập ghi chú chữ (`text`) vào `ChartEngine`, `ChartCanvas`, `WorkspacePage`**
  - Khi người dùng chọn `Ghi chú chữ` (`text`) và bấm trên `#cv`, mở ô nhập nổi gọn tại vị trí bấm (`Enter` lưu nếu `trim().length > 0`, `Esc` hoặc rỗng hủy không lưu).
  - Bảo đảm khi focus nằm trong ô nhập ghi chú, phím `Delete`/`Backspace`/`Alt+*` không kích hoạt xóa nét hay đổi công cụ.
- [ ] **Step 2: Thêm E2E trong `v3-cong-cu-ve.e2e.ts`**
  - Vẽ `Hình chữ nhật`, `Ghi chú chữ` (thử nhập rỗng → không lưu, nhập hợp lệ → lưu và reload còn), `Quạt Gann`.
- [ ] **Step 3: Thêm `cong-cu-ve-shape` vào `v3-parity.e2e.ts`**
  - Mở `.ws-tools [data-group='shape']`, kiểm `Hình chữ nhật`, `Hình elip`, `Tam giác`, `Ghi chú chữ`, `Cờ đánh dấu`, không có `"Giai đoạn 7"`, chụp nền tối/sáng đối chiếu `docs/superpowers/thiet-ke/chuan/cong-cu-ve-shape.png`.
- [ ] **Step 4: Chạy tuần tự trên `frontend/` và HTTPS loopback cô lập:**
  - `npm.cmd test -- --run`
  - `npm.cmd run build`, `npm.cmd run build:v2`, `npm.cmd run check:offline`, `npm.cmd run test:e2e:typecheck`
  - `v3-parity.e2e.ts -g "cong-cu-ve-shape|bieu-do"` + hồi quy `v3-cong-cu-ve.e2e.ts`, `v3-replay.e2e.ts`, `v3-canh-bao-bieu-do.e2e.ts`, `v3-chi-bao.e2e.ts`, `v3-script.e2e.ts`, `v3-kiem-thu-chien-luoc.e2e.ts`
  - Mở ảnh chụp `cong-cu-ve-shape` tối/sáng đối chiếu với `docs/superpowers/thiet-ke/chuan/cong-cu-ve-shape.png`.
- [ ] **Step 5: Stage và tạo commit cục bộ:** `feat(v3-ui): Gann, hình học, chú thích`
