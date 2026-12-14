# Task 29: Công cụ Fibonacci Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Hoàn thiện renderer cho ba công cụ Fibonacci (`fib-retracement`, `fib-extension`, `fib-fan`) dùng `fibLevels` và `fibExtension` trong `geometry.ts`, kiểm chứng bằng unit test và đối chiếu parity `cong-cu-ve-fib` nền tối/sáng.

**Architecture:** `tools.ts` đã khai báo đủ `fib-retracement` (2 điểm), `fib-extension` (3 điểm) và `fib-fan` (2 điểm) khớp `ToolId` backend; `geometry.ts` đã có `fibLevels` và `fibExtension`. Task 29 bổ sung hằng mức chuẩn và nhánh vẽ vào `renderers.ts`, đảm bảo `fib-extension` không vẽ các mức khi mới có 2 điểm, và bổ sung kiểm parity `cong-cu-ve-fib`.

**Tech Stack:** TypeScript, HTML5 Canvas 2D, Vitest, Playwright.

**Spec:**
- `docs/superpowers/plans/2026-12-12-giai-doan-8-chi-tiet.md` (Task 29)
- `docs/superpowers/thiet-ke/iprm-v3-prototype.html` (dòng 762 `fib`, dòng 673 `TOOLGROUPS`)
- `docs/superpowers/thiet-ke/chuan/cong-cu-ve-fib.png`, `chuan/kiem-ke.json` (`cong-cu-ve-fib`)

## Global Constraints

- Mức thoái lui mặc định: `[0, 0.236, 0.382, 0.5, 0.618, 0.786, 1]` (7 đường, vùng tô mờ xen kẽ `globalAlpha = 0.08`, nhãn `<level> (<giá>)`, đường nối nét đứt A–B).
- Mức mở rộng (`fib-extension`): 3 điểm `(A, B, C)`, thêm `1.272` và `1.618` -> `[0, 0.236, 0.382, 0.5, 0.618, 0.786, 1, 1.272, 1.618]`; khi mới có 2 điểm chưa vẽ các mức mở rộng.
- Quạt Fibonacci (`fib-fan`): 2 điểm `(A, B)`, vẽ các tia xuất phát từ `A` đi qua `(B.t, p)` với các mức `fibLevels(A, B, [0.382, 0.5, 0.618])`.
- Không sửa backend, v2, `prototype.css` hay `docs/superpowers/nghiem-thu/giai-doan-6.md`.

## Review Focus

- `fib-retracement` khi `A.p > B.p` hoặc `A.p < B.p` đều khớp chính xác `fibLevels(A, B, levels)`.
- `fib-extension` với 2 điểm (đang chờ điểm thứ 3) chỉ vẽ đường dẫn A–B và điểm neo, không phát sinh `stroke`/nhãn mức mở rộng.
- Nhãn giá trên các mức Fibonacci dùng đúng `nf(p, priceDigits)` theo số chữ số thập phân của mã.
- `cong-cu-ve-fib` ở nền tối và sáng hiển thị đúng vị trí `#flyout.open`, không còn chip `"Giai đoạn 7"`.

---

### Task 29.1: Renderer Fibonacci (RED → GREEN)

**Files:**
- Modify: `frontend/src/v3/chart/drawing/renderers.ts`
- Modify: `frontend/src/v3/chart/drawing/renderers.test.ts`

- [ ] **Step 1: Viết test RED trong `renderers.test.ts`**
  - `fib-retracement`: kiểm 7 nhãn mức khớp `fibLevels(a, b, [0, 0.236, 0.382, 0.5, 0.618, 0.786, 1])` và vẽ đủ 7 đường ngang + vùng mờ `fillRect`.
  - `fib-extension`: kiểm khi mới có 2 điểm (`pending` 2 điểm) không gọi `fillText` nhãn mức; khi đủ 3 điểm có đầy đủ 9 mức gồm `1.272` và `1.618` khớp `fibExtension`.
  - `fib-fan`: kiểm vẽ tia từ `a` qua 3 mức `[0.382, 0.5, 0.618]`.
  Run: `npm.cmd test -- --run src/v3/chart/drawing/renderers.test.ts` → FAIL.

- [ ] **Step 2: Triển khai `fib-retracement`, `fib-extension`, `fib-fan` trong `renderers.ts` → GREEN**
  Run: `npm.cmd test -- --run src/v3/chart/drawing/renderers.test.ts` → PASS.

### Task 29.2: Parity `cong-cu-ve-fib` (Tối/Sáng), Kiểm tổng & Commit

**Files:**
- Modify: `frontend/e2e/v3-parity.e2e.ts`

- [ ] **Step 1: Thêm `cong-cu-ve-fib` vào `v3-parity.e2e.ts`** (mở `.ws-tools [data-group='fib']`, kiểm `Fibonacci thoái lui`, `Fibonacci mở rộng`, `Quạt Fibonacci`, `Quạt Gann`, `Hộp Gann`, không có `"Giai đoạn 7"`, chụp ảnh tối/sáng).
- [ ] **Step 2: Chạy tuần tự trên `frontend/` và origin HTTPS cô lập `https://127.0.0.1:19441`:**
  - `npm.cmd test -- --run`
  - `npm.cmd run build` (`VITE_UI=v3`), `npm.cmd run build:v2`, `npm.cmd run check:offline`, `npm.cmd run test:e2e:typecheck`
  - `v3-parity.e2e.ts -g "cong-cu-ve-fib|bieu-do"` + hồi quy `v3-cong-cu-ve.e2e.ts`, `v3-replay.e2e.ts`, `v3-canh-bao-bieu-do.e2e.ts`, `v3-chi-bao.e2e.ts`, `v3-script.e2e.ts`, `v3-kiem-thu-chien-luoc.e2e.ts`
- [ ] **Step 3: Mở ảnh chụp `cong-cu-ve-fib` tối/sáng đối chiếu `docs/superpowers/thiet-ke/chuan/cong-cu-ve-fib.png`**
- [ ] **Step 4: Stage và tạo commit cục bộ:** `feat(v3-ui): công cụ Fibonacci`
