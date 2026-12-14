# Task 30 + Task 31: Gann, Hình học, Chú thích & Lớp Price Action Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Hoàn thiện 7 công cụ vẽ còn lại ở Task 30 (`gann-fan`, `gann-box`, `rectangle`, `ellipse`, `triangle`, `text`, `flag`) và lớp Price Action tự phát hiện ở Task 31 (FVG, Order Block, Thanh khoản) trên `ChartEngine` canvas với hai commit cục bộ riêng theo thứ tự `30 → 31`.

**Architecture:**
- **Task 30:** Mở rộng `geometry.ts` (`gannBox`, `normalizeRect`), `renderers.ts` (vẽ 7 công cụ + xuất đoạn hit-test trong `getDrawingHitSegments`), `interaction.ts` (luồng nhập `text` không lưu khi rỗng), `ChartEngine.ts` / `ChartCanvas.tsx` / `WorkspacePage.tsx` (ô nhập ghi chú nổi trong `.chart-wrap`), và bổ sung parity `cong-cu-ve-shape`.
- **Task 31:** Tạo `drawing/price-action.ts` (hàm thuần `findFairValueGaps`, `findOrderBlocks`, `findLiquidityLevels` tái sử dụng `atr` từ `indicators.ts`), `drawing/PriceActionMenu.tsx` (menu `.pop` mở từ nút `Lớp price action tự phát hiện` trên `Toolbar.tsx`), vẽ lớp mờ nhãn trung tính trong `engine/draw.ts` trên `this.data` hiện hành (không lộ nến tương lai khi Replay), và kiểm hiệu năng ≤ 1500 nến.

**Tech Stack:** TypeScript, HTML5 Canvas 2D, React 19, Vitest, Playwright.

**Spec:**
- `docs/superpowers/plans/2026-12-12-giai-doan-8-chi-tiet.md` (Task 30–31)
- `docs/superpowers/plans/2026-12-12-ban-bieu-do-realtime.md` (Task 30–31 cũ, dòng 439–462)
- `docs/superpowers/thiet-ke/iprm-v3-prototype.html` (dòng 670–678 `TOOLGROUPS`, dòng 761 `rect`)
- `docs/superpowers/thiet-ke/chuan/cong-cu-ve-shape.png`, `chuan/kiem-ke.json` (`cong-cu-ve-shape`)

## Global Constraints

- Dùng đúng `ToolId` trong `src/v3/chart/drawing/types.ts` và `backend/app/schemas/drawings.py`: `gann-fan`, `gann-box`, `rectangle`, `ellipse`, `triangle`, `text`, `flag`.
- `gannBox(a, b)` dùng 7 tỷ lệ `[0, 0.25, 0.382, 0.5, 0.618, 0.75, 1]` cho cả trục giá (`h`) và trục thời gian (`v`).
- `rectangle` và `ellipse` chuẩn hóa tọa độ kéo bất kể thứ tự góc; ghi chú chữ (`text`) rỗng hoặc chỉ có khoảng trắng **không** lưu.
- Nhãn Price Action phải **trung tính** (`"Vùng chênh lệch tăng"`, `"Vùng chênh lệch giảm"`, `"Khối lệnh"`, `"Thanh khoản"`), tuyệt đối **không** dùng từ khuyến nghị `"mua"`/`"bán"`.
- Không sửa backend, migration, v2, `prototype.css` hay `docs/superpowers/nghiem-thu/giai-doan-6.md`.
- Tạo 2 commit riêng theo thứ tự: Task 30 trước, Task 31 sau.

## Review Focus

- `gann-fan` khi `b.t === a.t` không sinh `NaN`/`Infinity`; các tia vẽ và hit-test đồng bộ.
- `gann-box` và `rectangle` khi kéo ngược (phải → trái, dưới → trên) vẫn vẽ đủ lưới/khung chuẩn hóa.
- `text` khi bấm `Esc`, bấm ra ngoài hoặc gửi chuỗi rỗng (`""` / `"   "`) phải hủy sạch; `Delete`/`Backspace` trong ô nhập không xóa nét vẽ đang chọn.
- `findOrderBlocks` dùng `atr(bars, atrPeriod)` từ `indicators.ts`; khi ATR phẳng / thiếu dữ liệu hoặc không có nến xung lực trả `[]`.
- `findLiquidityLevels` với `tolerance = 0` không gộp các đỉnh/đáy có giá khác nhau; bật/tắt 3 lớp trên 1500 nến không làm chậm thao tác zoom/pan và trong Replay chỉ dùng nến đã phát.

---

### Task 30.1: Hình học `gannBox`, `normalizeRect`, Renderer & Hit-testing (RED → GREEN)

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
  - `drawSingleShape` & `getDrawingHitSegments` hỗ trợ `gann-fan`, `gann-box`, `rectangle`, `ellipse`, `triangle`, `text`, `flag`.
- `interaction.ts`:
  - `DrawingInteraction`: thêm `setOnRequestTextNote` và `commitTextNote(pt: Point, text: string)` (bỏ qua nếu `text.trim().length === 0`).

- [ ] **Step 1: Viết test RED trong `geometry.test.ts`, `renderers.test.ts`, `interaction.test.ts`**
  - Kiểm `gannFanAngles` (7 tỷ lệ `1x1..4x1`), `gannBox` (7 mức `h`/`v`), `normalizeRect` (kéo ngược vẫn ra `w >= 0, h >= 0`).
  - Kiểm `renderDrawings` và `hitTestDrawings` cho 7 công cụ mới; kiểm `commitTextNote(pt, "   ")` trả `false` và không gọi `onChange`.
  Run: `npm.cmd test -- --run src/v3/chart/drawing/geometry.test.ts src/v3/chart/drawing/renderers.test.ts src/v3/chart/drawing/interaction.test.ts` → FAIL.
- [ ] **Step 2: Triển khai `geometry.ts`, `renderers.ts`, `interaction.ts` → GREEN**
  Run lại lệnh trên → PASS.

---

### Task 30.2: Ô nhập ghi chú chữ, E2E, Parity `cong-cu-ve-shape` & Commit Task 30

**Files:**
- Modify: `frontend/src/v3/chart/engine/ChartEngine.ts`
- Modify: `frontend/src/v3/chart/ChartCanvas.tsx`
- Modify: `frontend/src/v3/chart/WorkspacePage.tsx`
- Modify: `frontend/e2e/v3-cong-cu-ve.e2e.ts`
- Modify: `frontend/e2e/v3-parity.e2e.ts`

- [ ] **Step 1: Nối ô nhập ghi chú nổi cho `text` trong `ChartEngine`, `ChartCanvas`, `WorkspacePage`**
  - Bấm trên `#cv` khi chọn công cụ `text` mở ô nhập tại tọa độ bấm; `Enter` lưu khi `trim() !== ""`, `Esc` hoặc rỗng hủy không lưu.
- [ ] **Step 2: Thêm E2E Task 30 vào `v3-cong-cu-ve.e2e.ts` và `cong-cu-ve-shape` vào `v3-parity.e2e.ts`**
  - Kiểm `Hình chữ nhật`, `Ghi chú chữ` (rỗng không lưu, có chữ lưu + reload còn), `Quạt Gann`.
  - Mở `.ws-tools [data-group='shape']` kiểm nhãn và chụp nền tối/sáng đối chiếu `docs/superpowers/thiet-ke/chuan/cong-cu-ve-shape.png`.
- [ ] **Step 3: Chạy `npm.cmd test -- --run`, `build`, `build:v2`, `check:offline`, `test:e2e:typecheck`, Playwright `v3-cong-cu-ve` + `v3-parity` + hồi quy trên HTTPS loopback cô lập → PASS.**
- [ ] **Step 4: Commit cục bộ:** `feat(v3-ui): Gann, hình học, chú thích`

---

### Task 31.1: Thuật toán Price Action (`FVG`, `Order Block`, `Liquidity`) (RED → GREEN)

**Files:**
- Create: `frontend/src/v3/chart/drawing/price-action.ts`
- Test: `frontend/src/v3/chart/drawing/price-action.test.ts`

**Interfaces — Produces:**
- `export interface Gap { startIndex: number; endIndex: number | null; top: number; bottom: number; kind: "up" | "down"; filled: boolean }`
- `export interface OrderBlock { index: number; top: number; bottom: number; kind: "up" | "down" }`
- `export interface LiquidityLevel { price: number; touches: number; side: "high" | "low" }`
- `export interface PriceActionConfig { fvg: boolean; orderBlock: boolean; liquidity: boolean }`
- `export function findFairValueGaps(bars: readonly Bar[]): Gap[]`
  - Tăng: `bars[i].low > bars[i - 2].high` (`bottom = bars[i - 2].high`, `top = bars[i].low`).
  - Giảm: `bars[i].high < bars[i - 2].low` (`bottom = bars[i].high`, `top = bars[i - 2].low`).
  - `filled = true` (và `endIndex = j`) khi có nến `j > i` **đóng cửa** trong hoặc xuyên vùng (`bars[j].c >= bottom` với FVG giảm, `bars[j].c <= top` với FVG tăng — kiểm tra xuyên qua/nằm trong vùng).
- `export function findOrderBlocks(bars: readonly Bar[], atrPeriod = 14, impulse = 1.5): OrderBlock[]`
  - Dùng `atr(bars, atrPeriod)` từ `../indicators`; phát hiện nến ngược chiều cuối cùng trước nến xung lực có thân `|c - o| > impulse * atr[i]`; vùng `[l, h]` của nến đó.
- `export function findLiquidityLevels(bars: readonly Bar[], tolerance = 0.0005): LiquidityLevel[]`
  - Đỉnh/đáy xoay cửa sổ 2 trái 2 phải (`i` từ `2` tới `bars.length - 3`), gộp các điểm cùng phía có `|p1 - p2| / max(|p1|, |p2|, 1e-9) <= tolerance`, giữ nhóm có `touches >= 2`.

- [ ] **Step 1: Viết `price-action.test.ts` (RED)**
  - Chuỗi `[high 10], [x], [low 12]` → 1 FVG tăng `10–12`; nến sau đóng cửa ở `11` → `filled = true`.
  - Chuỗi không có khoảng trống → `[]`.
  - ATR phẳng và không có nến xung lực → `[]`; chuỗi có nến xung lực > `1.5 * ATR` sau nến ngược chiều → phát hiện đúng `OrderBlock`.
  - Hai đỉnh `100.00` và `100.03` với `tolerance = 0.0005` gộp thành 1 mức `touches = 2`; `tolerance = 0` không gộp.
  - Benchmark 1.500 nến chạy dưới 20 ms.
  Run: `npm.cmd test -- --run src/v3/chart/drawing/price-action.test.ts` → FAIL.
- [ ] **Step 2: Triển khai `price-action.ts` → GREEN**
  Run: `npm.cmd test -- --run src/v3/chart/drawing/price-action.test.ts` → PASS.

---

### Task 31.2: `PriceActionMenu.tsx`, vẽ lớp trên `ChartEngine`/`draw.ts`, E2E & Nghiệm thu Giai đoạn 8

**Files:**
- Create: `frontend/src/v3/chart/drawing/PriceActionMenu.tsx`
- Modify: `frontend/src/v3/chart/drawing/Toolbar.tsx`
- Modify: `frontend/src/v3/chart/engine/draw.ts`
- Modify: `frontend/src/v3/chart/engine/ChartEngine.ts`
- Modify: `frontend/src/v3/chart/ChartCanvas.tsx`
- Modify: `frontend/src/v3/chart/WorkspacePage.tsx`
- Modify: `frontend/e2e/v3-cong-cu-ve.e2e.ts`
- Create (cuối giai đoạn 8 theo quy trình): `docs/superpowers/nghiem-thu/giai-doan-8.md` (chỉ tạo khi chốt nghiệm thu/điều phối cho phép)

- [ ] **Step 1: Tạo `PriceActionMenu.tsx` và nối vào `Toolbar.tsx` / `WorkspacePage.tsx`**
  - Ba công tắc: `"Vùng chênh lệch giá (FVG)"`, `"Khối lệnh (Order Block)"`, `"Thanh khoản"`; đóng bằng `Esc` hoặc bấm ra ngoài; lưu trạng thái theo người dùng (hoặc phiên biểu đồ) và dọn sạch khi unmount.
- [ ] **Step 2: Vẽ lớp Price Action trong `draw.ts` từ `ChartEngine` (`this.data`)**
  - Vẽ vùng mờ (`globalAlpha = 0.10`) và nhãn trung tính (`"Vùng chênh lệch tăng"`, `"Vùng chênh lệch giảm"`, `"Khối lệnh"`, `"Thanh khoản"`), không dùng chữ `"mua"`/`"bán"`.
- [ ] **Step 3: Thêm E2E bật/tắt 3 lớp Price Action vào `v3-cong-cu-ve.e2e.ts` và chạy toàn bộ kiểm định**
  - Chạy `npm.cmd test -- --run`, `build`, `build:v2`, `check:offline`, `test:e2e:typecheck`, toàn bộ Playwright Task 41–46 + `v3-cong-cu-ve` + `v3-parity` trên HTTPS loopback cô lập.
- [ ] **Step 4: Commit cục bộ:** `feat(v3-ui): lớp price action`
  - **Lưu ý môi trường làm việc:** không tự `push` hoặc chạm stack 8443/9443 nếu chưa được điều phối/Chủ dự án yêu cầu rõ.
