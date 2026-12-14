# Task 28: Bộ máy vẽ, thanh công cụ, nhóm Đường, Kênh, Pitchfork Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Xây dựng bộ máy vẽ tương tác trên `ChartEngine` canvas, thanh công cụ bên trái (`Toolbar.tsx`) và menu thả (`ToolFlyout.tsx`) với toàn bộ nhóm **Đường** (kèm **Kênh**, **Pitchfork**), bỏ nhãn "Giai đoạn 7", cùng cơ chế lưu tự động sau 800 ms vào `GET/PUT /instruments/{id}/drawings`.

**Architecture:** Tách rõ 3 lớp thuần dễ kiểm thử: `tools.ts` (danh mục `TOOLGROUPS` 3 nhóm khớp prototype, dùng `ToolId` chuẩn backend trong `types.ts`), `interaction.ts` (quy đổi tọa độ `(x, y) <-> Point { t, p }` có ngoại suy bội số `intervalMs` ngoài biên nến, máy trạng thái vẽ 1–3 điểm, chọn nét, kéo điểm neo khi chưa khóa, `Esc`/`Delete`), và `renderers.ts` (vẽ 9 công cụ Đường/Kênh/Pitchfork lên `CanvasRenderingContext2D` dùng `geometry.ts`). `ChartEngine`, `ChartCanvas`, `WorkspacePage` nối dữ liệu vẽ theo `(userId, instrumentId)` với debounce 800 ms, xử lý `409 drawings_conflict` và dọn timer/request khi đổi mã/tài khoản/rời trang.

**Tech Stack:** TypeScript, HTML5 Canvas 2D, React 19, Vitest, Playwright.

**Spec:**
- `docs/superpowers/plans/2026-12-12-giai-doan-8-chi-tiet.md` (Task 28)
- `docs/superpowers/thiet-ke/iprm-v3-prototype.html` (dòng 670–678 `TOOLGROUPS`, 679–785 vẽ/tương tác, 927–931 `openFly`)
- `docs/superpowers/thiet-ke/chuan/cong-cu-ve-lines.png`, `chuan/kiem-ke.json` (`cong-cu-ve-lines`)

## Global Constraints

- Giữ nguyên DOM, lớp CSS (`.ws-tools`, `.tool`, `.corner`, `.rail-sep`, `#flyout.open`, `.search`, `.list.scroll`, `.gh`, `.item`, `.foot`), `aria-label` và câu chữ tiếng Việt theo prototype; **bỏ toàn bộ nhãn `"Giai đoạn 7"`**.
- Dùng đúng `ToolId` trong `src/v3/chart/drawing/types.ts` (khớp `backend/app/schemas/drawings.py`): `trend`, `horizontal`, `ray`, `extended`, `vertical`, `parallel-channel`, `regression-channel`, `pitchfork`, `schiff-pitchfork` (Task 28; các công cụ Fibonacci/Gann/Hình học ở Task 29–30 vẫn có mặt trong `TOOLGROUPS` và mở rộng renderer ở task sau).
- `Point.t` là số nguyên mili giây UTC khớp `Bar.t` (`open_time * 1000`); vị trí phía sau nến cuối ngoại suy `lastBar.t + Math.round(idx - (bars.length - 1)) * intervalMs`.
- Lưu tự động sau `800 ms` từ lần sửa cuối qua `putInstrumentDrawings`; nếu `409 drawings_conflict` thì tải lại `getInstrumentDrawings` và thông báo rõ bằng toast.
- Không sửa backend, v2, `prototype.css` hay `docs/superpowers/nghiem-thu/giai-doan-6.md`.

## Review Focus

- Nét vẽ bị khóa (`locked: true`) không thể kéo điểm neo hoặc di chuyển; phím `Delete`/`Backspace` bỏ đúng nét đang chọn (và không xóa nét khi đang gõ trong `#codeIn` hoặc input khác).
- Nhấn `Esc` khi đang vẽ dở hủy `pending` drawing ngay; nhấn `Esc` khi đang ở công cụ khác đưa về con trỏ (`null`).
- Đổi mã (`BTCUSDT` <-> `XAUUSD`) hoặc đổi tài khoản hủy debounce 800 ms cũ, abort request cũ và nạp bản vẽ của đúng `(userId, instrumentId)` mới — nét của mã/tài khoản cũ không rò sang mã/tài khoản mới.
- Đường dọc (`vertical`), kênh (`parallel-channel`, `regression-channel`) và pitchfork (`pitchfork`, `schiff-pitchfork`) vẫn giữ nguyên vị trí thời gian/giá khi zoom, kéo (pan) và đổi khung giờ (`5m` <-> `1h`).
- Mục `"Vẽ đường ngang tại <giá>"` trong menu chuột phải tạo thật một nét `horizontal` và kích hoạt lưu tự động 800 ms.

---

### Task 28.1: Danh mục công cụ, quy đổi tọa độ, tương tác và renderer (RED → GREEN)

**Files:**
- Create: `frontend/src/v3/chart/drawing/tools.ts`
- Create: `frontend/src/v3/chart/drawing/interaction.ts`
- Create: `frontend/src/v3/chart/drawing/renderers.ts`
- Test: `frontend/src/v3/chart/drawing/interaction.test.ts`
- Test: `frontend/src/v3/chart/drawing/renderers.test.ts`

**Interfaces:**
- `tools.ts`:
  - `export interface ToolItem { id: ToolId; label: string; shortcut?: string; points: 1 | 2 | 3; }`
  - `export interface ToolGroup { id: "lines" | "fib" | "shape"; label: string; icon: "line" | "fib" | "shape"; tools: ToolItem[]; sub: { label: string; tools: ToolItem[] }[]; }`
  - `export const TOOLGROUPS: readonly ToolGroup[]` (3 nhóm: `lines` ["Đường" + Kênh + Pitchfork], `fib` ["Fibonacci và Gann" + Gann], `shape` ["Hình học" + Chú thích])
  - `export function findTool(id: ToolId | null): ToolItem | null`
  - `export function groupOfTool(id: ToolId | null): ToolGroup["id"] | null`
- `interaction.ts`:
  - `export function xToTimeMs(x: number, bars: readonly Bar[], vis: VisibleRange, barWidth: number, intervalMs: number): number`
  - `export function timeMsToX(t: number, bars: readonly Bar[], vis: VisibleRange, barWidth: number, intervalMs: number): number`
  - `export function hitTestDrawings(drawings: readonly Drawing[], selectedId: string | null, x: number, y: number, toCanvas: (pt: Point) => { x: number; y: number }, bounds: { pw: number; ph: number }): { drawingId: string; anchorIndex: number | null } | null`
  - `export class DrawingInteraction` (`setTool`, `getTool`, `setDrawings`, `getDrawings`, `getPending`, `getSelectedId`, `select`, `handlePointerDown`, `handlePointerMove`, `handlePointerUp`, `handleEscape`, `deleteSelected`, `toggleLockSelected`, `toggleHiddenAll`)
- `renderers.ts`:
  - `export function renderDrawings(ctx: CanvasRenderingContext2D, opts: { drawings: readonly Drawing[]; pending: { tool: ToolId; points: Point[] } | null; previewPoint: Point | null; selectedId: string | null; toCanvas: (pt: Point) => { x: number; y: number }; pw: number; ph: number; priceDigits: number; colors: { acc: string; accInk: string; warn: string; mono: string } }): void`

- [ ] **Step 1: Viết `interaction.test.ts` và `renderers.test.ts` (RED)**

Kiểm các ca bắt buộc:
- Hai lần bấm với `trend` tạo một nét 2 điểm; bấm `Esc` giữa chừng hủy nét đang vẽ.
- Một lần bấm với `horizontal` tạo ngay nét 1 điểm; `vertical` tạo ngay nét 1 điểm.
- Điểm bấm phía sau nến cuối cho `Point.t` lớn hơn `lastBar.t` đúng bội số `intervalMs`, và `timeMsToX` quy đổi ngược về đúng tọa độ `x`.
- `parallel-channel`, `pitchfork`, `schiff-pitchfork` cần 3 điểm; `regression-channel` cần 2 điểm.
- Nét `locked: true` không thay đổi tọa độ khi kéo điểm neo; `deleteSelected()` xóa đúng nét đang chọn.
- `renderDrawings` vẽ đủ 9 công cụ Task 28 (`trend`, `horizontal`, `ray`, `extended`, `vertical`, `parallel-channel`, `regression-channel`, `pitchfork`, `schiff-pitchfork`), bỏ qua nét `hidden: true`.

Run: `npm.cmd test -- --run src/v3/chart/drawing/interaction.test.ts src/v3/chart/drawing/renderers.test.ts`
Expected: FAIL (`Cannot find module`).

- [ ] **Step 2: Triển khai `tools.ts`, `interaction.ts`, `renderers.ts` và chạy GREEN**

Run: `npm.cmd test -- --run src/v3/chart/drawing/interaction.test.ts src/v3/chart/drawing/renderers.test.ts`
Expected: PASS.

---

### Task 28.2: Thanh công cụ `Toolbar.tsx`, menu `ToolFlyout.tsx`, nối `ChartEngine` / `ChartCanvas` / `WorkspacePage` & Tự động lưu

**Files:**
- Create: `frontend/src/v3/chart/drawing/Toolbar.tsx`
- Create: `frontend/src/v3/chart/drawing/ToolFlyout.tsx`
- Modify: `frontend/src/v3/chart/engine/ChartEngine.ts`
- Modify: `frontend/src/v3/chart/engine/draw.ts`
- Modify: `frontend/src/v3/chart/ChartCanvas.tsx`
- Modify: `frontend/src/v3/chart/WorkspacePage.tsx`
- Modify: `frontend/src/v3/chart/WorkspacePage.test.tsx` (hoặc thêm test lưu tự động 800 ms + `409`)

**Interfaces:**
- `Toolbar.tsx`: cột `.ws-tools` gồm nút `Con trỏ`, 3 nút nhóm (`Đường`, `Fibonacci và Gann`, `Hình học`), `Lớp price action tự phát hiện` (vẫn báo chưa khả dụng cho tới task sau), `Xóa nét vẽ đang chọn`, `Khóa nét vẽ`, `Ẩn tất cả nét vẽ`.
- `ToolFlyout.tsx`: `#flyout.open` đặt cạnh nút nhóm (`r.right + 8, r.top - 6`), ô tìm `"Tìm công cụ…"` (`aria-label="Tìm công cụ"`), danh sách `role="menu"` có `.gh` + `.item` kèm phím tắt (`Alt T`, `Alt H`, `Alt V`), chân `.foot` hiển thị tổng số công cụ.
- `ChartEngine.ts`: nối `DrawingInteraction`, `renderDrawings` trong `draw.ts` (bước 8), chuột trái khi có tool hoặc hit nét vẽ sẽ tương tác vẽ/kéo thay vì pan biểu đồ; phím `Delete`/`Backspace` xóa nét đang chọn, `Esc` hủy nét đang vẽ hoặc thoát công cụ; phím tắt `Alt+T` (`trend`), `Alt+H` (`horizontal`), `Alt+V` (`vertical`).
- `WorkspacePage.tsx`: nạp `getInstrumentDrawings` theo `(userId, activeInstrument.id)`, debounce lưu `800 ms` qua `putInstrumentDrawings`, xử lý `409 drawings_conflict` bằng tải lại & toast cảnh báo, và nối mục menu chuột phải `"Vẽ đường ngang tại <giá>"`.

- [ ] **Step 1: Tạo `Toolbar.tsx`, `ToolFlyout.tsx` và nối `ChartEngine` + `draw.ts` + `ChartCanvas` + `WorkspacePage`**
- [ ] **Step 2: Viết test lưu tự động 800 ms, `409` reload, và cách ly đổi mã/tài khoản trong `WorkspacePage.test.tsx`**
- [ ] **Step 3: Chạy `npm.cmd test -- --run` và xác nhận toàn bộ unit test PASS**

---

### Task 28.3: E2E persistence + Parity `cong-cu-ve-lines` (Tối/Sáng) & Commit

**Files:**
- Create: `frontend/e2e/v3-cong-cu-ve.e2e.ts`
- Modify: `frontend/e2e/v3-parity.e2e.ts` (thêm `cong-cu-ve-lines` chụp tối/sáng và kiểm nhãn từ `kiem-ke.json`)

- [ ] **Step 1: Viết `frontend/e2e/v3-cong-cu-ve.e2e.ts` (vẽ `trend` & `horizontal`, đợi debounce 800ms -> `PUT /drawings`, reload còn nét vẽ; đổi sang `BTCUSDT` không thấy nét của `XAUUSD`; kiểm khóa nét & `Delete`; kiểm `409 drawings_conflict` tải lại bản mới)**
- [ ] **Step 2: Thêm `cong-cu-ve-lines` vào `frontend/e2e/v3-parity.e2e.ts` và chạy tuần tự:**
  - `npm.cmd test -- --run`
  - `npm.cmd run build` (`VITE_UI=v3`), `npm.cmd run build:v2`, `npm.cmd run check:offline`, `npm.cmd run test:e2e:typecheck`
  - Playwright trên HTTPS loopback cô lập `https://127.0.0.1:19441`: `v3-cong-cu-ve.e2e.ts`, `v3-parity.e2e.ts -g "cong-cu-ve-lines|bieu-do"`, hồi quy `v3-replay.e2e.ts`, `v3-canh-bao-bieu-do.e2e.ts`, `v3-chi-bao.e2e.ts`, `v3-script.e2e.ts`, `v3-kiem-thu-chien-luoc.e2e.ts`
- [ ] **Step 3: Mở ảnh chụp `cong-cu-ve-lines` nền tối/sáng đối chiếu với `docs/superpowers/thiet-ke/chuan/cong-cu-ve-lines.png` và ghi sai lệch (nếu có)**
- [ ] **Step 4: Stage và tạo commit cục bộ:** `feat(v3-ui): công cụ Đường, Kênh, Pitchfork`
