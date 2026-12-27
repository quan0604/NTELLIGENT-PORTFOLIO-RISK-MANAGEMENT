# AI Price Alert Fix & Instant Email + Web Notification Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Fix AI price alert confirmation when users enter Vietnamese-formatted prices (e.g. `49.200` → `49200`) or symbol aliases (`BTC`, `BTC/USDT`), wake the SMTP email sender immediately when an alert triggers instead of waiting 5 seconds, and push instant `event: alert` SSE notifications to the browser.

**Architecture:** Three focused units across `c:\iprm-w\v3`: (1) a pure frontend normalization & symbol-alias module (`price-alert-normalize.ts`) wired into `skills.ts`, `AssistantDrawer.tsx`, `App.tsx`, and `AlertsPage.tsx`; (2) an `asyncio.Event` wake-up hook in `backend/app/feed/runner.py` so `run_mailer` dispatches SMTP immediately when `evaluate_price` fires; and (3) `event: alert` emission in `backend/app/services/stream.py` consumed by `live-model.ts` / `useLiveStream.ts` / `App.tsx`.

**Tech Stack:** FastAPI, SQLAlchemy, asyncio, pytest (backend); React 19, TypeScript 5.9, EventSource SSE, Vitest (frontend).

**Spec:** `docs/superpowers/specs/2026-12-27-ai-price-alert-fix-and-instant-email-design.md`

## Global Constraints

- Do not run any Alembic DB migration or alter `ck_price_alerts_source` (`binance_spot`, `binance_futures`, `simulated` remain the supported alert sources).
- Do not add new runtime dependencies (Python or npm).
- Keep `POST /api/v1/price-alerts` request contract unchanged (`instrument_id`, `target_price`).
- Never scale small-priced instruments (e.g. `XRPUSDT` ~ `0.80`, `EURUSD` ~ `1.08`) by 1000× — scale-mismatch correction only applies when `referencePrice >= 100`, `val < referencePrice * 0.05`, and `val * 1000` falls in `[0.5 * referencePrice, 2.0 * referencePrice]`.
- Only emit SSE `event: alert` on the 4 existing SSE routes (`bieu-do`, `phan-tich`, `tong-quan`, `canh-bao`), only for alerts triggered at or after stream open (`triggered_at >= started_at`), deduplicated per stream.
- Respect `User.notify_in_app`: when `false`, suppress the web toast while still refreshing chart lines and `AlertsPage`.
- Both backend (`pytest`) and frontend (`npm test` + `npm run build`) must pass.

## Review Focus

1. **Small-price false positive guard:** `resolveAiAlertTargetPrice("0.80", 0.8035)` and `resolveAiAlertTargetPrice(1.08, 1.085)` must NEVER be multiplied by 1000; only `referencePrice >= 100` with `raw * 1000` near `referencePrice` triggers 1000× scale adjustment. (Pinned in Task 1)
2. **Vietnamese vs international decimal formats:** `"49.200"` (ref 49400) → `"49200"`, `"49.200,50"` → `"49200.5"`, `"49,200.50"` → `"49200.5"`, `"$49,200"` → `"49200"`, `49.2` (ref 49400) → `"49200"` (`adjustedFromScale: true`). (Pinned in Task 1)
3. **Thread-safe mailer wake-up without breaking retry loop:** `on_alert_tick` runs synchronously inside worker threads/loop; waking `run_mailer` must safely handle both running-loop and cross-thread calls, and `run_mailer` must clear the event before the next cycle without busy-looping when no alerts are pending. (Pinned in Task 2)
4. **No replay of historical triggered alerts on SSE open/reconnect:** Opening `/api/v1/stream` must NOT emit `event: alert` for alerts triggered before `started_at`, and must emit each newly triggered alert at most once per stream. (Pinned in Task 3)
5. **`notify_in_app === false` toast suppression:** When `event: alert` carries `notify_in_app: false`, frontend must NOT call `addToast`, while still refreshing chart alerts and `AlertsPage`. (Pinned in Task 3)

---

### Task 1: AI Price Alert Normalization, Symbol Aliasing & UI Refresh

**Files:**
- Create: `frontend/src/v3/assistant/price-alert-normalize.ts`
- Modify: `frontend/src/v3/assistant/skills.ts:1-145`
- Modify: `frontend/src/v3/assistant/AssistantDrawer.tsx:390-475`
- Modify: `frontend/src/v3/App.tsx:490-570` and `frontend/src/v3/App.tsx:690-715`
- Modify: `frontend/src/v3/pages/AlertsPage.tsx` (accept optional `externalRefreshTick?: number`)
- Test: `frontend/src/v3/assistant/price-alert-normalize.test.ts`
- Test: `frontend/src/v3/assistant/skills.test.ts`

**Interfaces:**
- Consumes: `normalizeTargetPrice`, `InstrumentRow` from `../../api/workspace`
- Produces:
  - `resolveInstrumentBySymbol(instruments: readonly InstrumentRow[], rawSymbol: string): InstrumentRow | undefined`
  - `resolveAiAlertTargetPrice(raw: string | number, referencePrice?: number | null): { normalized: string; adjustedFromScale: boolean } | null`

- [ ] **Step 1: Write the failing tests in `frontend/src/v3/assistant/price-alert-normalize.test.ts`**

```ts
import { describe, expect, it } from "vitest";
import type { InstrumentRow } from "../../api/workspace";
import { resolveAiAlertTargetPrice, resolveInstrumentBySymbol } from "./price-alert-normalize";

const instruments = [
  { id: 1, symbol: "BTCUSDT", name: "Bitcoin / Tether", last: "49401.13", price_decimals: 2 },
  { id: 2, symbol: "XRPUSDT", name: "XRP / Tether", last: "0.8035", price_decimals: 4 },
  { id: 3, symbol: "XAUUSD", name: "Gold", last: "3644.47", price_decimals: 2 },
] as InstrumentRow[];

describe("AI price alert normalization", () => {
  it("resolves exact symbols, slash/dash variants, and base aliases", () => {
    expect(resolveInstrumentBySymbol(instruments, "BTCUSDT")?.id).toBe(1);
    expect(resolveInstrumentBySymbol(instruments, "btc/usdt")?.id).toBe(1);
    expect(resolveInstrumentBySymbol(instruments, "BTC")?.id).toBe(1);
    expect(resolveInstrumentBySymbol(instruments, "XAU")?.id).toBe(3);
  });

  it("parses Vietnamese thousands, mixed formats, currency prefixes, and 1000x LLM scale mistakes", () => {
    expect(resolveAiAlertTargetPrice("49.200", 49401.13)).toEqual({ normalized: "49200", adjustedFromScale: false });
    expect(resolveAiAlertTargetPrice("49.200,50", 49401.13)).toEqual({ normalized: "49200.5", adjustedFromScale: false });
    expect(resolveAiAlertTargetPrice("$49,200.25", 49401.13)).toEqual({ normalized: "49200.25", adjustedFromScale: false });
    expect(resolveAiAlertTargetPrice(49.2, 49401.13)).toEqual({ normalized: "49200", adjustedFromScale: true });
  });

  it("never scales small-priced instruments like XRPUSDT or EURUSD by 1000x", () => {
    expect(resolveAiAlertTargetPrice("0.80", 0.8035)).toEqual({ normalized: "0.8", adjustedFromScale: false });
    expect(resolveAiAlertTargetPrice(1.08, 1.085)).toEqual({ normalized: "1.08", adjustedFromScale: false });
    expect(resolveAiAlertTargetPrice("0", 49400)).toBeNull();
  });
});
```

- [ ] **Step 2: Run test to verify it fails**

Run: `Set-Location 'c:\iprm-w\v3\frontend'; node ./node_modules/vitest/vitest.mjs run src/v3/assistant/price-alert-normalize.test.ts`
Expected: FAIL with module `./price-alert-normalize` not found.

- [ ] **Step 3: Implement `frontend/src/v3/assistant/price-alert-normalize.ts`**

Implement `resolveInstrumentBySymbol` and `resolveAiAlertTargetPrice` per Spec §5.1 (cleaning currency symbols/spaces, resolving `.` vs `,` using pattern + `referencePrice`, applying the guarded 1000× scale fix only when `referencePrice >= 100 && val < referencePrice * 0.05 && val * 1000 >= referencePrice * 0.5 && val * 1000 <= referencePrice * 2.0`, and validating via `normalizeTargetPrice`).

- [ ] **Step 4: Wire into `skills.ts`, `AssistantDrawer.tsx`, `App.tsx`, and `AlertsPage.tsx`**

- `skills.ts`:
  - Add optional `getReferencePrice?: (instrument: InstrumentRow) => number | null`, `onAlertCreated?: () => void`, `notifyEmailEnabled?: boolean | null` to `SkillRuntimeContext`.
  - In `price_alert` execution: use `resolveAiAlertTargetPrice(action.params.target_price, refPrice)` (with `refPrice = ctx.getReferencePrice?.(inst) ?? (inst.last ? Number(inst.last) : null)`).
  - After `createPriceAlert` succeeds: if `ctx.routeId === "bieu-do"` and `ctx.currentSymbol?.toLocaleUpperCase("en-US") !== inst.symbol.toLocaleUpperCase("en-US")`, navigate to `bieu-do` with `{ s: inst.symbol }`; call `ctx.dispatchChart({ kind: "refresh_alerts" })` and `ctx.onAlertCreated?.()`. If `ctx.notifyEmailEnabled === false`, append `" (Đang tắt gửi email trong Hồ sơ)"` to the confirmation/toast message.
  - Update `formatActionParamsPreview(action, resolveReferencePrice?)` so the confirmation card displays the normalized target price (and a short note if auto-adjusted from 1000× scale).
- `App.tsx`:
  - Replace exact `findInstrument` with `resolveInstrumentBySymbol(instruments, sym)`.
  - Pass `getReferencePrice`, `onAlertCreated: () => setAlertsRefreshTick((t) => t + 1)`, and `notifyEmailEnabled` (fetched from `/profile` when signed in).
  - Pass `externalRefreshTick={alertsRefreshTick}` to `<AlertsPage />` and trigger reload in `AlertsPage.tsx` when `externalRefreshTick` changes.
- `AssistantDrawer.tsx`: pass `resolveReferencePrice` prop to `formatActionParamsPreview`.

- [ ] **Step 5: Run frontend assistant tests to verify they pass**

Run: `Set-Location 'c:\iprm-w\v3\frontend'; node ./node_modules/vitest/vitest.mjs run src/v3/assistant/price-alert-normalize.test.ts src/v3/assistant/skills.test.ts src/v3/assistant/AssistantDrawer.test.tsx src/v3/pages/risk-alerts.test.tsx`
Expected: PASS

- [ ] **Step 6: Commit**

```powershell
git -C 'c:\iprm-w\v3' add frontend/src/v3/assistant/price-alert-normalize.ts frontend/src/v3/assistant/price-alert-normalize.test.ts frontend/src/v3/assistant/skills.ts frontend/src/v3/assistant/skills.test.ts frontend/src/v3/assistant/AssistantDrawer.tsx frontend/src/v3/App.tsx frontend/src/v3/pages/AlertsPage.tsx
git -C 'c:\iprm-w\v3' commit -m "fix(assistant): normalize Vietnamese/scaled AI alert prices and refresh alerts on confirm"
```

---

### Task 2: Immediate Event-Driven Email Wake-Up in Feed Runner

**Files:**
- Modify: `backend/app/feed/runner.py:195-215`, `backend/app/feed/runner.py:260-285`, `backend/app/feed/runner.py:485-495`
- Test: `backend/tests/test_alert_mail_wakeup.py`

**Interfaces:**
- Consumes: `evaluate_price` from `app.services.price_alerts`; `send_pending` from `app.services.price_alert_mail`
- Produces:
  - `FeedRunner._notify_mailer(self) -> None` (wakes `run_mailer` immediately when `on_alert_tick` triggers ≥ 1 alert)

- [ ] **Step 1: Write the failing backend test in `backend/tests/test_alert_mail_wakeup.py`**

Test that when `run_mailer` is sleeping with a long `mail_seconds=60.0` interval and `_notify_mailer()` is called (simulating `on_alert_tick` firing an alert), `_send_mail_once` runs immediately (within `< 0.5s`) rather than waiting 60 seconds, and stops cleanly when `stop.set()` is called.

- [ ] **Step 2: Run pytest to verify it fails**

Run: `Set-Location 'c:\iprm-w\v3\backend'; pytest tests/test_alert_mail_wakeup.py -v`
Expected: FAIL (`_notify_mailer` not defined / times out waiting on 60s sleep).

- [ ] **Step 3: Implement immediate wake-up in `backend/app/feed/runner.py`**

- Initialize `self._mail_wake: asyncio.Event | None = None` and `self._mail_loop: asyncio.AbstractEventLoop | None = None` in `FeedRunner.__init__`.
- Add `_notify_mailer(self) -> None`: if `self._mail_wake is not None` and `self._mail_loop is not None` and `not self._mail_loop.is_closed()`, call `self._mail_loop.call_soon_threadsafe(self._mail_wake.set)`.
- In `on_alert_tick`: capture `fired = evaluate_price(...)`, commit, and if `fired`: call `self._notify_mailer()`.
- In `run_mailer(self, stop: asyncio.Event)`: bind `self._mail_loop = asyncio.get_running_loop()` and `self._mail_wake = asyncio.Event()`. Each iteration: clear `self._mail_wake`, run `await asyncio.to_thread(self._send_mail_once)`, then wait on `FIRST_COMPLETED` of `self._mail_wake.wait()`, `self._mail_sleep(self._mail_seconds)`, and `stop.wait()` (cancelling pending tasks cleanly).

- [ ] **Step 4: Run backend alert & feed tests to verify they pass**

Run: `Set-Location 'c:\iprm-w\v3\backend'; pytest tests/test_alert_mail_wakeup.py tests/test_price_alerts.py tests/test_price_alert_mail.py -v`
Expected: PASS

- [ ] **Step 5: Commit**

```powershell
git -C 'c:\iprm-w\v3' add backend/app/feed/runner.py backend/tests/test_alert_mail_wakeup.py
git -C 'c:\iprm-w\v3' commit -m "feat(alerts): wake SMTP mailer immediately when price alert triggers"
```

---

### Task 3: Instant SSE `event: alert` Push (Backend Stream + Frontend Toast & Refresh)

**Files:**
- Modify: `backend/app/services/stream.py:25-115`, `backend/app/services/stream.py:300-388`
- Modify: `frontend/src/v2/workspace/live-model.ts` (add `TriggeredAlertEvent` type, `onAlert?` handler, and `"alert"` EventSource listener)
- Modify: `frontend/src/v2/workspace/useLiveStream.ts` (add `onAlert?: (alert: TriggeredAlertEvent) => void` to `LiveStreamHandlers`)
- Modify: `frontend/src/v3/App.tsx` (wire `onAlert` to toast when `notify_in_app !== false`, refresh chart alerts & `alertsRefreshTick`)
- Test: `backend/tests/test_stream_alerts.py`
- Test: `frontend/src/v2/workspace/useLiveStream.test.ts`

**Interfaces:**
- Consumes: `PriceAlert`, `Instrument`, `User` models in `backend/app/db/models.py`; `LiveStreamLifecycle` in `frontend/src/v2/workspace/live-model.ts`
- Produces:
  - Backend SSE event `event: alert` with JSON payload `{ id, instrument_id, symbol, target_price, triggered_price, triggered_at, source, email_status, notify_in_app }`
  - Frontend `TriggeredAlertEvent` type and `LiveStreamHandlers.onAlert?: (alert: TriggeredAlertEvent) => void`

- [ ] **Step 1: Write failing backend & frontend tests**

- Backend (`backend/tests/test_stream_alerts.py`): test `snapshot(..., user_id=user.id)` emits `frame.alerts` ONLY for alerts triggered at or after `started_at` (ignoring older triggered alerts), deduplicates already-seen alert IDs in `since`, and includes `notify_in_app` and `email_status`.
- Frontend (`frontend/src/v2/workspace/useLiveStream.test.ts`): add test verifying `LiveStreamLifecycle` dispatches parsed `"alert"` SSE events to `handlers.onAlert`.

- [ ] **Step 2: Run tests to verify they fail**

Run:
- `Set-Location 'c:\iprm-w\v3\backend'; pytest tests/test_stream_alerts.py -v`
- `Set-Location 'c:\iprm-w\v3\frontend'; node ./node_modules/vitest/vitest.mjs run src/v2/workspace/useLiveStream.test.ts`
Expected: FAIL

- [ ] **Step 3: Implement backend SSE `event: alert` in `backend/app/services/stream.py`**

- Add `alerts: list[dict[str, Any]] = field(default_factory=list)` to `StreamFrame`.
- Add `_alerts(db, *, user_id, since, now)` querying `PriceAlert`, `Instrument.symbol`, `User.notify_in_app` for `user_id`, `status == "triggered"`, `triggered_at >= started_at` (recording `since["alerts_started_at"] = now` on first call and tracking `since["seen_alert_ids"]`), returning new items capped at 20.
- Pass `user_id=auth.user.id` from `_poll` into `snapshot(..., user_id=...)` and emit `format_event("alert", alert)` in `_frame_chunks`.

- [ ] **Step 4: Wire frontend `onAlert` in `live-model.ts`, `useLiveStream.ts`, and `App.tsx`**

- Add `TriggeredAlertEvent` to `live-model.ts` and register `es.addEventListener("alert", ...)` inside `LiveStreamLifecycle`.
- Add optional `onAlert?: (alert: TriggeredAlertEvent) => void` to `LiveStreamHandlers` in `useLiveStream.ts`.
- In `App.tsx`, define `onAlert` callback:
  - Always dispatch `{ kind: "refresh_alerts" }` and increment `alertsRefreshTick`.
  - If `alert.notify_in_app !== false`, show toast: title `${alert.symbol} đã chạm ${formattedTarget}`, body with triggered price + email delivery status (`pending` → `"Đang gửi email thông báo..."`, `sent` → `"Đã gửi email thông báo."`, `skipped` → `"Bật gửi email trong Hồ sơ nếu muốn nhận thư."`).

- [ ] **Step 5: Run full backend pytest + frontend Vitest + production build**

Run:
- `Set-Location 'c:\iprm-w\v3\backend'; pytest tests/test_stream_alerts.py tests/test_alert_mail_wakeup.py tests/test_price_alerts.py tests/test_price_alert_mail.py -v`
- `Set-Location 'c:\iprm-w\v3\frontend'; npm test; if ($LASTEXITCODE -eq 0) { npm run build }`
Expected: All tests PASS and production build succeeds with exit code 0.

- [ ] **Step 6: Commit**

```powershell
git -C 'c:\iprm-w\v3' add backend/app/services/stream.py backend/tests/test_stream_alerts.py frontend/src/v2/workspace/live-model.ts frontend/src/v2/workspace/useLiveStream.ts frontend/src/v2/workspace/useLiveStream.test.ts frontend/src/v3/App.tsx
git -C 'c:\iprm-w\v3' commit -m "feat(alerts): push instant triggered alert notifications via SSE"
```
