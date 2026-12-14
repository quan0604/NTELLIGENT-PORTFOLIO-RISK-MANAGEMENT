# Task 48: Màn Phân tích mã Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Xây dựng màn hình **Phân tích mã** (`#/phan-tich`) theo đúng cấu trúc, lớp CSS, hoạt ảnh và câu chữ của prototype trên dữ liệu thật từ `/instruments/{id}/{stats,technicals,seasonality,news}` và `previewWhatIf`, kiểm bàn phím 4 tab và đối chiếu 4 ảnh chuẩn (`phan-tich`, `phan-tich-kt`, `phan-tich-mv`, `phan-tich-tt`) ở cả nền tối và sáng.

**Architecture:** Tạo client `src/api/instruments-analysis.ts` gọi 4 endpoint Task 47 (hỗ trợ `AbortSignal`), module thuần `src/v3/analysis/analysis-model.ts` (`rangePosition`, `gaugeAngle`, `gaugeVerdictScore`, chuẩn hóa dữ liệu 4 tab), các component `Gauge.tsx`, `RangeBar.tsx`, `OverviewTab.tsx`, `TechnicalTab.tsx`, `SeasonalTab.tsx`, `NewsTab.tsx` và trang chính `AnalysisPage.tsx`. Đầu trang (header + 2 `RangeBar` + thanh `.tabs` với `.tab-ind`) đứng yên khi chuyển tab; chỉ `.tabpanel` thay đổi. Nối `route.id === "phan-tich"` trong `src/v3/App.tsx`, giữ guard hủy request/session khi đổi mã hoặc tài khoản.

**Tech Stack:** TypeScript, React 19, SVG, CSS `prototype.css` + `additions.css`, Vitest, Playwright.

**Spec:**
- `docs/superpowers/plans/2026-12-12-giai-doan-8-chi-tiet.md` (Task 48)
- `docs/superpowers/thiet-ke/iprm-v3-prototype.html` (dòng 943–979: `ATABS`, `gauge`, `rangeBar`, `V['phan-tich']`, `tabInd`, `swapPanel`, `needles`)
- `docs/superpowers/thiet-ke/chuan/{phan-tich,phan-tich-kt,phan-tich-mv,phan-tich-tt}{.png,.sang.png}`, `chuan/kiem-ke.json`

## Global Constraints

- Giữ nguyên cấu trúc DOM, lớp CSS (`.card`, `.rbar`, `.tabs`, `.tab-ind`, `.tabpanel`, `.gauge`, `.needle`, `.pbar`, `.kv`, `.seg`, `.tbl`, `.heat`, `.news`, `.aisum`), `aria-*` và nhãn tiếng Việt theo prototype + `kiem-ke.json`.
- Đầu trang đứng yên, chỉ `.tabpanel` đổi; kim đồng hồ `.needle` quay trong `1.100 ms` (`transition: transform 1100ms var(--spring)` từ `-90deg` tới `gaugeAngle(score)`), đường mùa vụ dùng `class="draw"`, cột hiệu suất `.pbar` mọc lên; phím `ArrowLeft` / `ArrowRight` đổi tab và giữ focus trên nút tab mới.
- Bảng nối dữ liệu thật:
  - Biên độ hôm nay, 52 tuần, hiệu suất, thông tin mã: `GET /instruments/{id}/stats`
  - Ba đồng hồ & bảng 14 chỉ báo: `GET /instruments/{id}/technicals?interval=hour|4hour|day|week|month`
  - Đường & bảng nhiệt mùa vụ: `GET /instruments/{id}/seasonality?years=2|3|5`
  - Thẻ tin & tóm tắt AI: `GET /instruments/{id}/news`; **chưa có tóm tắt (`summary_text` / `excerpt` rỗng hoặc chưa hỗ trợ) thì ẩn khối `.aisum`**
  - Thử trước khi mua: gọi `previewWhatIf` khi mã có `asset_id != null`; khi `asset_id === null` thì **ẩn thẻ "Thử trước khi mua"**
- Hủy request bằng `AbortController` và kiểm thế hệ khi đổi mã (`s=...`), đổi khung/năm, đổi tài khoản hoặc unmount; không để phản hồi cũ ghi đè tab/mã mới.
- Không sửa backend, `prototype.css`, v2 hay `docs/superpowers/nghiem-thu/giai-doan-6.md`.

## Review Focus

- `rangePosition(low, high, price)` kẹp chặt trong `[0, 100]` kể cả khi `price < low`, `price > high`, `high <= low` hoặc đầu vào `null`/`NaN`.
- `gaugeAngle(score)` kẹp trong `[-90, 90]`, `gaugeAngle(-1) = -90`, `gaugeAngle(0) = 0`, `gaugeAngle(1) = 90`; SVG có `role="img"` và `aria-label="<nhãn>: <nhận định>"`.
- Khi đổi mã trên màn Phân tích mã (`XAUUSD` → `BTCUSDT` có `asset_id: null` hoặc ngược lại), các request cũ bị abort và thẻ "Thử trước khi mua" ẩn/hiện đúng theo `asset_id` của mã mới.
- Khi `/news` chưa có bản ghi hoặc chưa có tóm tắt AI, không render khối `.aisum` rỗng; khi người dùng ở `NewsTab` và chuyển khung/mã, không dùng nhầm tin của mã cũ.
- Khi bấm `Mở trên Bàn biểu đồ` điều hướng đúng tới `#/bieu-do?s=<symbol>` của mã đang xem; `Hỏi trợ lý` gọi handler trợ lý hiện hành.

---

### Task 48.1: Client API, Model thuần (`rangePosition`, `gaugeAngle`) & Test RED → GREEN

**Files:**
- Create: `frontend/src/api/instruments-analysis.ts`
- Create: `frontend/src/v3/analysis/analysis-model.ts`
- Test: `frontend/src/v3/analysis/analysis-model.test.ts`

**Interfaces:**
- `src/api/instruments-analysis.ts`:
  - `getInstrumentTechnicals(instrumentId, interval, signal?)`
  - `getInstrumentSeasonality(instrumentId, years, signal?)`
  - `getInstrumentNews(instrumentId, limit?, signal?)`
  - `getInstrumentStats(instrumentId, signal?)`
- `src/v3/analysis/analysis-model.ts`:
  - `export type AnalysisTabId = "tq" | "kt" | "mv" | "tt"`
  - `export const ANALYSIS_TABS: readonly { id: AnalysisTabId; label: string }[]`
  - `export function rangePosition(low: number | null, high: number | null, price: number | null): number`
  - `export function gaugeAngle(score: number): number`
  - `export function gaugeScoreFromCounts(up: number, neutral: number, down: number): number`
  - `export function nextTabByKey(current: AnalysisTabId, key: string): AnalysisTabId | null`

- [ ] **Step 1: Viết `analysis-model.test.ts` (RED)**
  - `rangePosition` kẹp `[0, 100]` với giá dưới đáy, vượt đỉnh, `low === high`, `null`/`NaN`.
  - `gaugeAngle(1) === 90`, `gaugeAngle(-1) === -90`, `gaugeAngle(0) === 0`, kẹp ngoài `[-1, 1]`.
  - `gaugeScoreFromCounts` tính đúng tỷ số `(up - down) / total`, trả `0` khi `total === 0`.
  - `nextTabByKey` chuyển đúng vòng `tq <-> kt <-> mv <-> tt` theo `ArrowRight` / `ArrowLeft`.
  Run: `npm.cmd test -- --run src/v3/analysis/analysis-model.test.ts` → FAIL.
- [ ] **Step 2: Tạo `instruments-analysis.ts` và `analysis-model.ts` → GREEN**
  Run lại lệnh trên → PASS.

---

### Task 48.2: Components (`Gauge`, `RangeBar`, 4 Tabs, `AnalysisPage`), nối `App.tsx`, E2E & Parity

**Files:**
- Create: `frontend/src/v3/analysis/Gauge.tsx`
- Create: `frontend/src/v3/analysis/RangeBar.tsx`
- Create: `frontend/src/v3/analysis/OverviewTab.tsx`
- Create: `frontend/src/v3/analysis/TechnicalTab.tsx`
- Create: `frontend/src/v3/analysis/SeasonalTab.tsx`
- Create: `frontend/src/v3/analysis/NewsTab.tsx`
- Create: `frontend/src/v3/analysis/AnalysisPage.tsx`
- Modify: `frontend/src/v3/App.tsx`
- Modify: `frontend/src/v3/design/additions.css` (nếu cần tinh chỉnh chi tiết nhỏ)
- Create: `frontend/e2e/v3-phan-tich.e2e.ts`
- Modify: `frontend/e2e/v3-parity.e2e.ts`

- [ ] **Step 1: Tạo `Gauge.tsx` (có `aria-label`, hiệu ứng `.needle` quay sau 2 `requestAnimationFrame`), `RangeBar.tsx`, `OverviewTab.tsx`, `TechnicalTab.tsx`, `SeasonalTab.tsx`, `NewsTab.tsx`, `AnalysisPage.tsx` và nối vào `App.tsx`**
- [ ] **Step 2: Viết test component kiểm SVG `Gauge` có `aria-label` và `AnalysisPage` ẩn thẻ What-If khi `asset_id === null` (trong `analysis-model.test.ts` hoặc `analysis-page.test.tsx`)**
- [ ] **Step 3: Tạo `frontend/e2e/v3-phan-tich.e2e.ts`**
  - Mở `#/phan-tich?s=XAUUSD`, đổi đủ 4 tab bằng phím `ArrowRight` / `ArrowLeft`, xác nhận `document.activeElement` luôn nằm trên tab đang chọn và chỉ `.tabpanel` đổi; thử `What-If` với mã có `asset_id`, kiểm ẩn thẻ khi chọn mã `asset_id: null`, kiểm hủy request cũ khi đổi mã.
- [ ] **Step 4: Cập nhật `v3-parity.e2e.ts` cho 4 màn `phan-tich`, `phan-tich-kt`, `phan-tich-mv`, `phan-tich-tt` (tối & sáng) và đối chiếu từng ảnh chuẩn**
- [ ] **Step 5: Chạy tuần tự `npm.cmd test -- --run`, `build`, `build:v2`, `check:offline`, `test:e2e:typecheck`, Playwright `v3-phan-tich`, `v3-parity` và hồi quy trên HTTPS loopback cô lập → PASS**
- [ ] **Step 6: Tạo commit cục bộ:** `feat(v3-ui): Phân tích mã`
