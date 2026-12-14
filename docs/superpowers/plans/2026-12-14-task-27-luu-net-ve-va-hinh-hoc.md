# Task 27: Lưu nét vẽ và hình học Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Hoàn thiện và xác minh lớp lưu trữ nét vẽ (`chart_drawings`, `GET/PUT /instruments/{id}/drawings`) cùng mô-đun hình học thuần `src/v3/chart/drawing/{types.ts,geometry.ts}` và client API frontend `src/api/drawings.ts` dùng đơn vị thời gian mili giây (`Point.t === Bar.t`) cho Bàn biểu đồ v3.

**Architecture:** Backend PostgreSQL + FastAPI (`0018_chart_drawings`, `schemas/drawings.py`, `services/drawings.py`, `api/v1/drawings.py`) và bộ hình học thuần (`src/v3/chart/drawing/{types.ts,geometry.ts}`) đã được dựng sẵn ở giai đoạn trước. Phần còn thiếu để chốt Task 27 trước khi sang Task 28–31 là: (1) xác minh hợp đồng `Point.t` mili giây khớp `Bar.t` của `ChartEngine` và bổ sung test PG/hình học còn thiếu (`fibExtension`, `gannFanAngles`, `Point.t` epoch ms); (2) tạo client `frontend/src/api/drawings.ts` kèm unit test cho `getInstrumentDrawings` / `putInstrumentDrawings` (CSRF, `409 drawings_conflict`, `413 drawings_too_large`, `base_version`); và (3) chạy kiểm chứng đầy đủ PG + frontend rồi commit `feat(v3): lưu nét vẽ và hình học công cụ vẽ`.

**Tech Stack:** FastAPI, SQLAlchemy, PostgreSQL, Pydantic v2, TypeScript, Vitest, Pytest.

**Spec:**
- `docs/superpowers/plans/2026-12-12-giai-doan-8-chi-tiet.md` (Task 27)
- `docs/superpowers/plans/2026-12-12-ban-bieu-do-realtime.md` (Task 27: Lưu nét vẽ và hình học nền)
- `docs/hop-dong/openapi.yaml` (`/api/v1/instruments/{instrument_id}/drawings`)

## Global Constraints

- Đường dẫn frontend v3: `frontend/src/v3/chart/drawing/{types.ts,geometry.ts,geometry.test.ts}` (không sửa hay dùng `src/v2/workspace/drawing/`).
- `Point.t` là số nguyên mili giây UTC khớp trực tiếp với `Bar.t` (`open_time * 1000`) của `ChartEngine`.
- Hợp đồng API giữ nguyên:
  - Bảng `chart_drawings(user_id -> users, instrument_id -> instruments, document jsonb, version int, updated_at, PK(user_id, instrument_id))`.
  - `GET /api/v1/instruments/{id}/drawings` -> `{ version, drawings }` (chưa có trả `version: 0, drawings: []`).
  - `PUT /api/v1/instruments/{id}/drawings` nhận `{ base_version, drawings }` kèm `X-CSRF-Token`: lệch `base_version` trả `409 drawings_conflict`; quá `200` nét trả `422`; thân yêu cầu quá `48 KiB` (`49.152` byte) trả `413 drawings_too_large`; `tool` lạ hoặc `p` là `NaN`/`Infinity` trả `422`.
- Không sửa migration lịch sử `0018_chart_drawings.py` trừ khi có lỗi hợp đồng; giữ nguyên `?? docs/superpowers/nghiem-thu/giai-doan-6.md`; không chạm stack `8443`/`9443`.

## Review Focus

- `Point.t` kiểu `StrictInt` với giá trị epoch mili giây (`~1.76e12`, vượt `int32`) không bị tràn khi lưu/đọc JSONB và round-trip giữ nguyên giá trị chính xác.
- Payload `PUT` có nhiều ký tự tiếng Việt trong `Drawing.text` tính giới hạn `48 KiB` theo **số byte UTF-8** thực tế (`_read_limited`), không chỉ `len(str)`.
- Giá trị `NaN`/`Infinity` hoặc `t` thập phân bị từ chối rõ ràng (`422`), đồng thời hàm thuần `geometry.ts` không phát sinh `NaN`/`Infinity` khi hai điểm trùng thời gian (`b.t === a.t`).
- Cách ly tuyệt đối theo `(user_id, instrument_id)`: người dùng B đọc nét vẽ của mã mà chỉ A từng vẽ phải nhận `version: 0, drawings: []`.
- Client `putInstrumentDrawings` luôn gửi `X-CSRF-Token` và giữ nguyên mã lỗi `ApiError` (`409 drawings_conflict`, `413 drawings_too_large`) để Task 28 xử lý tải lại phiên bản mới nhất.

---

### Task 27: Xác minh nền backend/hình học và hoàn thiện client API nét vẽ

**Files (đã có sẵn — xác minh & bổ sung test khi cần):**
- Existing: `backend/migrations/versions/0018_chart_drawings.py`
- Existing: `backend/app/schemas/drawings.py`
- Existing: `backend/app/services/drawings.py`
- Existing: `backend/app/api/v1/drawings.py`
- Existing: `backend/tests/test_v3_drawings_pg.py`
- Existing: `frontend/src/v3/chart/drawing/types.ts`
- Existing: `frontend/src/v3/chart/drawing/geometry.ts`
- Modify: `frontend/src/v3/chart/drawing/geometry.test.ts`

**Files (tạo mới cho frontend API):**
- Create: `frontend/src/api/drawings.ts`
- Test: `frontend/src/api/drawings.test.ts`

**Interfaces:**
- Consumes (`backend/app/schemas/drawings.py`, `src/api/client.ts`):
  - `GET /api/v1/instruments/{instrument_id}/drawings` -> `DrawingsDocument { version: number; drawings: Drawing[] }`
  - `PUT /api/v1/instruments/{instrument_id}/drawings` (`base_version`, `drawings`, header `X-CSRF-Token`) -> `DrawingsDocument`
- Produces:
  - `frontend/src/v3/chart/drawing/types.ts`: `TOOL_IDS`, `ToolId`, `Point = { t: number; p: number }`, `Drawing`
  - `frontend/src/v3/chart/drawing/geometry.ts`: `extendLine`, `parallelOffset`, `fibLevels`, `fibExtension`, `pitchfork`, `gannFanAngles`, `regressionChannel`
  - `frontend/src/api/drawings.ts`:
    - `export interface DrawingsDocument { version: number; drawings: Drawing[]; }`
    - `export function getInstrumentDrawings(instrumentId: number | string, signal?: AbortSignal): Promise<DrawingsDocument>`
    - `export function putInstrumentDrawings(instrumentId: number | string, payload: { base_version: number; drawings: Drawing[] }, csrfToken: string, signal?: AbortSignal): Promise<DrawingsDocument>`

- [ ] **Step 1: Bổ sung test hình học còn thiếu & kiểm `Point.t` mili giây (RED nếu thiếu ca)**

Cập nhật `frontend/src/v3/chart/drawing/geometry.test.ts` để phủ đủ toàn bộ hàm xuất khẩu trong `geometry.ts` (hiện mới kiểm 5/7 hàm, chưa kiểm `fibExtension`, `gannFanAngles`, và `Point.t` dạng epoch mili giây `1_765_500_000_000`):

```ts
import { extendLine, fibExtension, fibLevels, gannFanAngles, parallelOffset, pitchfork, regressionChannel } from './geometry';

it('computes fibExtension from C using A->B impulse and gannFanAngles ratios', () => {
  expect(fibExtension({ t: 1_765_500_000_000, p: 100 }, { t: 1_765_500_300_000, p: 150 }, { t: 1_765_500_600_000, p: 120 }, [0, 1, 1.618]).map(x => x.p))
    .toEqual([120, 170, 200.9]);
  const angles = gannFanAngles({ t: 1_765_500_000_000, p: 100 }, { t: 1_765_500_300_000, p: 130 });
  expect(angles).toHaveLength(7);
  expect(angles.find(a => a.ratio === '2x1')?.to.p).toBeCloseTo(160, 9);
});
```

Run: `npm.cmd test -- --run src/v3/chart/drawing/geometry.test.ts` (tại `frontend/`).

- [ ] **Step 2: Viết failing test cho `frontend/src/api/drawings.ts` (RED)**

Tạo `frontend/src/api/drawings.test.ts` kiểm:
1. `getInstrumentDrawings(5)` gọi `GET /api/v1/instruments/5/drawings`.
2. `putInstrumentDrawings(5, { base_version: 0, drawings }, "csrf-1")` gọi `PUT /api/v1/instruments/5/drawings` kèm header `X-CSRF-Token: csrf-1` và body giữ nguyên `Point.t` mili giây.
3. Lan truyền `ApiError` (`409 drawings_conflict`, `413 drawings_too_large`) không nuốt lỗi.

Run: `npm.cmd test -- --run src/api/drawings.test.ts`
Expected: FAIL (`Cannot find module './drawings'`).

- [ ] **Step 3: Tạo `frontend/src/api/drawings.ts` và chạy GREEN**

Tạo `frontend/src/api/drawings.ts` dùng `apiGet` / `apiPut` từ `./client` và `Drawing` từ `../v3/chart/drawing/types`:

```ts
import type { Drawing } from "../v3/chart/drawing/types";
import { apiGet, apiPut } from "./client";

export interface DrawingsDocument {
  version: number;
  drawings: Drawing[];
}

export function getInstrumentDrawings(
  instrumentId: number | string,
  signal?: AbortSignal,
): Promise<DrawingsDocument> {
  return apiGet<DrawingsDocument>(`/instruments/${instrumentId}/drawings`, signal);
}

export function putInstrumentDrawings(
  instrumentId: number | string,
  payload: { base_version: number; drawings: Drawing[] },
  csrfToken: string,
  signal?: AbortSignal,
): Promise<DrawingsDocument> {
  return apiPut<DrawingsDocument>(`/instruments/${instrumentId}/drawings`, payload, {
    csrfToken,
    signal,
  });
}
```

Run: `npm.cmd test -- --run src/api/drawings.test.ts src/v3/chart/drawing/geometry.test.ts`
Expected: PASS.

- [ ] **Step 4: Xác minh backend PostgreSQL (`test_v3_drawings_pg.py`) & hợp đồng OpenAPI**

Chạy pytest trên PostgreSQL thử `5439` (kiểm lưu/đọc `Point.t` mili giây `1_765_500_000_000`, cô lập A/B, `base_version` lệch -> `409`, 201 nét -> `422`, thân > 48 KiB -> `413 drawings_too_large`, `tool` lạ / `NaN` -> `422`, và 3 test ghim head Alembic):
- `pytest tests/test_v3_drawings_pg.py -v`
- `python scripts/kiem_tra_mau.py` (nếu có chỉnh sửa mẫu/OpenAPI)

- [ ] **Step 5: Kiểm toàn bộ frontend & Commit**

Chạy tuần tự tại `frontend/`:
- `npm.cmd test -- --run`
- `npm.cmd run build`
- `npm.cmd run build:v2`
- `npm.cmd run check:offline`

Stage các tệp liên quan Task 27 và tạo commit cục bộ:
`feat(v3): lưu nét vẽ và hình học công cụ vẽ`
