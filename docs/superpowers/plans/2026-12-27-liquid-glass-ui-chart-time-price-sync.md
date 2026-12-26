# Liquid Glass UI, Chart Crosshair Time Pill, Profile Layout & Price Sync Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Add a TradingView-style crosshair time pill on the chart X-axis, eliminate Chart/Watchlist/SymbolInfoPanel price divergence, introduce a Liquid Glass ("giọt nước") visual layer with smooth micro-animations across IPRM v3, and redesign the Profile page into a balanced 2-column desktop layout.

**Architecture:** Four cohesive frontend units in `c:\iprm-w\v3\frontend\src\v3`: (1) a pure crosshair target & time-formatting module wired into `draw.ts`; (2) a pure price-sync helper wired into `App.tsx` and `WorkspacePage.tsx`; (3) an additive stylesheet `src/v3/design/liquid-glass.css` imported after `additions.css` in `entry.tsx` (leaving auto-generated `prototype.css` untouched); and (4) a responsive 2-column grid layout in `ProfilePage.tsx`.

**Tech Stack:** React 19, TypeScript 5.9, Canvas 2D (`ChartEngine`), CSS custom properties + `backdrop-filter`, Vitest 4.1, Vite 8.

**Spec:** `docs/superpowers/specs/2026-12-27-liquid-glass-ui-chart-time-price-sync-design.md`

## Global Constraints

- Never edit `src/v3/design/prototype.css` by hand (`design.test.ts` asserts exact selector parity with the prototype HTML).
- Do not add new runtime npm dependencies.
- Preserve both `data-theme="dark"` and `data-theme="light"` and both `data-density="compact"` and `data-density="roomy"`.
- Never apply `backdrop-filter` to `.ws-canvas` or `<canvas>` elements (preserve 60fps chart rendering).
- Respect `@media (prefers-reduced-motion: reduce)` for all new animations and transitions.
- Never allow live quote/bar sync to overwrite chart bars while Replay mode is active.
- All frontend unit tests (`npm test`) and production build (`npm run build`) must pass in `c:\iprm-w\v3\frontend`.

## Review Focus

1. **Crosshair boundary clamping & future-space extrapolation:** Hovering at `x = 1`, `x = vis.pw - 1`, or to the right of the last bar (`idx >= bars.length`) must clamp the time pill within `[2, vis.pw - tagW - 2]` and extrapolate `lastBar.t + (idx - (bars.length - 1)) * intervalMs` without producing `NaN` or clipping past the price axis. (Pinned in Task 1)
2. **Replay isolation from live price sync:** When `replayActive` is `true`, `applyLiveQuoteToLastBar` must return the existing bars array unchanged so Replay state is never mutated by live quotes. (Pinned in Task 2)
3. **Source-mismatch & simulated-bar guard:** `syncBarIntoPriceState` must not overwrite a live instrument's price (`is_live: true`) with a `simulated` bar or mismatched source. (Pinned in Task 2)
4. **Flagged-watchlist starvation of active symbol:** When 1–50 other instruments are flagged, `buildWatchIds` must still place `activeInstrumentId` first, deduplicate IDs, and cap the list at 50 items. (Pinned in Task 2)
5. **Canvas GPU & reduced-motion safety in Liquid Glass CSS:** `liquid-glass.css` must define both dark and light tokens, include `@media (prefers-reduced-motion: reduce)`, and never target `.ws-canvas` or `canvas` with `backdrop-filter`. (Pinned in Task 3)

---

### Task 1: Crosshair Time Pill & Candle-Center Snapping

**Files:**
- Create: `frontend/src/v3/chart/engine/crosshair.ts`
- Modify: `frontend/src/v3/chart/engine/draw.ts:590-616`
- Test: `frontend/src/v3/chart/engine/crosshair.test.ts`
- Test: `frontend/src/v3/chart/engine/engine.test.ts`

**Interfaces:**
- Consumes: `indexToX`, `xToIndex`, `TIME_AXIS_H`, `Bar`, `VisibleRange` from `./scales`
- Produces:
  - `formatCrosshairTime(timestampMs: number, intervalMs: number): string`
  - `resolveCrosshairTarget(mouseX: number, bars: readonly Bar[], vis: VisibleRange, barWidth: number, intervalMs: number): { idx: number; snapX: number; timeMs: number; bar: Bar | null } | null`
  - `clampTimePillX(centerX: number, pillWidth: number, plotWidth: number): number`

- [ ] **Step 1: Write the failing unit tests for crosshair helpers**

Create `frontend/src/v3/chart/engine/crosshair.test.ts`:

```ts
import { describe, expect, it } from "vitest";
import { clampTimePillX, formatCrosshairTime, resolveCrosshairTarget } from "./crosshair";
import type { Bar, VisibleRange } from "./scales";

const bars: Bar[] = [
  { t: Date.UTC(2026, 8, 28, 0, 0), o: 100, h: 105, l: 99, c: 102, v: 10 },
  { t: Date.UTC(2026, 8, 29, 0, 0), o: 102, h: 106, l: 101, c: 104, v: 12 },
];

describe("crosshair helpers", () => {
  it("formats daily timestamps with weekday, day, month, and short year in UTC", () => {
    // 2026-09-28 is Monday
    expect(formatCrosshairTime(Date.UTC(2026, 8, 28, 0, 0), 86_400_000)).toBe("T2 28 Th9 '26");
  });

  it("formats intraday timestamps with date and HH:MM in UTC", () => {
    expect(formatCrosshairTime(Date.UTC(2026, 11, 27, 0, 15), 900_000)).toBe("27/12/26 00:15");
  });

  it("snaps to nearest candle and extrapolates timestamp when hovering right of last bar", () => {
    const vis: VisibleRange = { pw: 800, start: 0, end: 10 };
    const hit = resolveCrosshairTarget(720, bars, vis, 10, 86_400_000);
    expect(hit).not.toBeNull();
    expect(hit!.bar).toBeNull();
    expect(hit!.timeMs).toBe(Date.UTC(2026, 8, 29, 0, 0) + (hit!.idx - 1) * 86_400_000);
    expect(Number.isFinite(hit!.snapX)).toBe(true);
  });

  it("clamps time pill X within [2, plotWidth - pillWidth - 2]", () => {
    expect(clampTimePillX(10, 96, 800)).toBe(2);
    expect(clampTimePillX(790, 96, 800)).toBe(702);
    expect(clampTimePillX(400, 96, 800)).toBe(352);
  });
});
```

- [ ] **Step 2: Run test to verify it fails**

Run: `Set-Location 'c:\iprm-w\v3\frontend'; npx vitest run src/v3/chart/engine/crosshair.test.ts`
Expected: FAIL with module `./crosshair` not found.

- [ ] **Step 3: Implement `frontend/src/v3/chart/engine/crosshair.ts`**

Implement and export:
- `formatCrosshairTime(timestampMs: number, intervalMs: number): string` using UTC (consistent with X-axis tick labels in `draw.ts:141-144`):
  - Daily (`intervalMs >= 86_400_000`): Vietnamese weekday `["CN", "T2", "T3", "T4", "T5", "T6", "T7"][dt.getUTCDay()]`, day (`dt.getUTCDate()`), `Th${dt.getUTCMonth() + 1}`, `'${String(dt.getUTCFullYear()).slice(-2)}`.
  - Intraday (`intervalMs < 86_400_000`): `DD/MM/YY HH:MM` in UTC.
- `resolveCrosshairTarget(mouseX, bars, vis, barWidth, intervalMs)`:
  - Return `null` if `bars.length === 0` or `!Number.isFinite(mouseX)`.
  - Compute `idx = Math.round(xToIndex(mouseX, vis, barWidth))` and `snapX = Math.max(0, Math.min(vis.pw, Math.round(indexToX(idx, vis, barWidth)) + 0.5))`.
  - If `idx >= 0 && idx < bars.length`, return `{ idx, snapX, timeMs: bars[idx].t, bar: bars[idx] }`.
  - If `idx >= bars.length`, extrapolate `timeMs = bars[bars.length - 1].t + (idx - (bars.length - 1)) * intervalMs` and `bar: null`.
  - If `idx < 0`, extrapolate `timeMs = bars[0].t + idx * intervalMs` and `bar: null`.
- `clampTimePillX(centerX: number, pillWidth: number, plotWidth: number): number`: return `Math.max(2, Math.min(centerX - pillWidth / 2, Math.max(2, plotWidth - pillWidth - 2)))`.

- [ ] **Step 4: Wire crosshair time pill into `frontend/src/v3/chart/engine/draw.ts` and add canvas assertion in `engine.test.ts`**

In `frontend/src/v3/chart/engine/draw.ts`:
- Import `TIME_AXIS_H` from `./scales` and `clampTimePillX`, `formatCrosshairTime`, `resolveCrosshairTarget` from `./crosshair`.
- Add helper `drawTimePill(c, centerX, plotWidth, axisTop, axisHeight, text, bg, border, fg, mono)` that draws a rounded pill (`radius = 6`, `height = 20`, `paddingX = 8`) centered vertically in `[axisTop, axisTop + axisHeight]`, clamped horizontally with `clampTimePillX`, filled with `bg`, stroked with `border`, and labeled with `fg`.
- In section `// 11. Chữ thập`, resolve `target = resolveCrosshairTarget(mouse.x, bars, vis, barWidth, intervalMs)`. Draw the vertical dashed line at `target ? target.snapX : mouse.x + 0.5`, set `hoverBar = target?.bar ?? lb`, and when `target` is non-null call `drawTimePill(...)` with `formatCrosshairTime(target.timeMs, intervalMs)`.

Add a test in `frontend/src/v3/chart/engine/engine.test.ts` that calls `drawChart` with `mouse: { x: 400, y: 200 }` on a daily bar series and asserts `ctx.fillText` was called with the formatted crosshair date string (e.g. `"T2 28 Th9 '26"`).

- [ ] **Step 5: Run tests to verify they pass**

Run: `Set-Location 'c:\iprm-w\v3\frontend'; npx vitest run src/v3/chart/engine/crosshair.test.ts src/v3/chart/engine/engine.test.ts`
Expected: PASS

- [ ] **Step 6: Commit**

```powershell
git -C 'c:\iprm-w\v3' add frontend/src/v3/chart/engine/crosshair.ts frontend/src/v3/chart/engine/crosshair.test.ts frontend/src/v3/chart/engine/draw.ts frontend/src/v3/chart/engine/engine.test.ts
git -C 'c:\iprm-w\v3' commit -m "feat(chart): render TradingView-style crosshair time pill on X-axis"
```

---

### Task 2: Single-Source Live Price Sync (Chart ↔ Watchlist ↔ SymbolInfoPanel)

**Files:**
- Create: `frontend/src/v3/price-sync.ts`
- Modify: `frontend/src/v3/App.tsx:260-325` and `frontend/src/v3/App.tsx:650-675`
- Modify: `frontend/src/v3/chart/WorkspacePage.tsx:365-425`, `frontend/src/v3/chart/WorkspacePage.tsx:935-1035`
- Test: `frontend/src/v3/price-sync.test.ts`

**Interfaces:**
- Consumes: `InstrumentBar`, `InstrumentRow` from `../api/workspace`; `BarEvent`, `QuoteEvent` from `../v2/workspace/live-model`
- Produces:
  - `buildWatchIds(instruments: readonly InstrumentRow[], activeInstrumentId: number | null, limit?: number): string[]`
  - `syncBarIntoInstruments(instruments: readonly InstrumentRow[], bar: BarEvent): readonly InstrumentRow[]`
  - `buildQuoteFromBar(prev: QuoteEvent | undefined, bar: BarEvent, instrument: InstrumentRow | undefined): QuoteEvent | null`
  - `applyLiveQuoteToLastBar(bars: readonly InstrumentBar[], quote: QuoteEvent | null, seriesSource: string | null, replayActive: boolean): readonly InstrumentBar[]`

- [ ] **Step 1: Write the failing unit tests for price sync**

Create `frontend/src/v3/price-sync.test.ts`:

```ts
import { describe, expect, it } from "vitest";
import type { InstrumentBar, InstrumentRow } from "../api/workspace";
import type { BarEvent, QuoteEvent } from "../v2/workspace/live-model";
import {
  applyLiveQuoteToLastBar,
  buildQuoteFromBar,
  buildWatchIds,
  syncBarIntoInstruments,
} from "./price-sync";

const makeRow = (id: number, overrides: Partial<InstrumentRow> = {}): InstrumentRow => ({
  id,
  symbol: `SYM${id}`,
  name: `Symbol ${id}`,
  kind: "crypto",
  price_decimals: 2,
  source: "binance_spot",
  is_live: true,
  flagged: false,
  last: "49407.38",
  day_change_pct: "-0.29",
  spark: [],
  ...overrides,
} as InstrumentRow);

describe("v3 price sync helpers", () => {
  it("always includes activeInstrumentId first in watchIds even when other symbols are flagged", () => {
    const rows = [
      makeRow(1, { flagged: false }),
      ...Array.from({ length: 55 }, (_, i) => makeRow(i + 2, { flagged: true })),
    ];
    const ids = buildWatchIds(rows, 1, 50);
    expect(ids).toHaveLength(50);
    expect(ids[0]).toBe("1");
    expect(new Set(ids).size).toBe(50);
  });

  it("syncs live bar close into instruments and quoteCache while rejecting simulated bars for live instruments", () => {
    const rows = [makeRow(1, { is_live: true, source: "binance_spot", last: "49407.38" })];
    const liveBar: BarEvent = {
      id: 1, interval: "15m", open_time: 1000, open: "49363.49", high: "49427.59",
      low: "49363.48", close: "49401.13", volume: "12", source: "binance_spot",
    };
    const updated = syncBarIntoInstruments(rows, liveBar);
    expect(updated[0].last).toBe("49401.13");
    const quote = buildQuoteFromBar(undefined, liveBar, rows[0]);
    expect(quote?.price).toBe("49401.13");
    expect(quote?.state).toBe("live");

    const simBar: BarEvent = { ...liveBar, close: "10000.00", source: "simulated" };
    expect(syncBarIntoInstruments(rows, simBar)[0].last).toBe("49407.38");
    expect(buildQuoteFromBar(undefined, simBar, rows[0])).toBeNull();
  });

  it("updates last bar close/high/low from matching live quote and never mutates during Replay", () => {
    const bars: InstrumentBar[] = [
      { open_time: 1000, open: "49400", high: "49410", low: "49390", close: "49401.13", volume: "10", source: "binance_spot" },
    ];
    const quote: QuoteEvent = {
      id: 1, price: "49415.50", day_change_pct: "-0.10", state: "live", source: "binance_spot",
    };
    const synced = applyLiveQuoteToLastBar(bars, quote, "binance_spot", false);
    expect(synced[0].close).toBe("49415.50");
    expect(synced[0].high).toBe("49415.50");
    expect(synced[0].low).toBe("49390");

    // Replay isolation
    expect(applyLiveQuoteToLastBar(bars, quote, "binance_spot", true)).toBe(bars);
    // Source mismatch guard
    expect(applyLiveQuoteToLastBar(bars, { ...quote, source: "simulated" }, "binance_spot", false)).toBe(bars);
  });
});
```

- [ ] **Step 2: Run test to verify it fails**

Run: `Set-Location 'c:\iprm-w\v3\frontend'; npx vitest run src/v3/price-sync.test.ts`
Expected: FAIL with module `./price-sync` not found.

- [ ] **Step 3: Implement `frontend/src/v3/price-sync.ts`**

Implement the 4 exported functions:
- `buildWatchIds(instruments, activeInstrumentId, limit = 50)`: prepend `String(activeInstrumentId)` if non-null, then flagged IDs (if any) else all instrument IDs, deduplicated via `Set`, sliced to `limit`.
- `isAcceptableBarForInstrument(instrument, bar)`: returns `false` if `instrument?.is_live && bar.source === "simulated"`, or if `bar.close` is not finite.
- `syncBarIntoInstruments(instruments, bar)`: updates `last: bar.close` on matching `item.id === bar.id` when `isAcceptableBarForInstrument` passes and `item.last !== bar.close`; returns original array reference if nothing changed.
- `buildQuoteFromBar(prev, bar, instrument)`: returns `null` if `!isAcceptableBarForInstrument(instrument, bar)`; otherwise returns `{ id: bar.id, price: bar.close, day_change_pct: prev?.day_change_pct ?? instrument?.day_change_pct ?? null, state: bar.source === "simulated" ? "simulated" : "live", source: bar.source }`.
- `applyLiveQuoteToLastBar(bars, quote, seriesSource, replayActive)`: returns `bars` unchanged if `replayActive || !quote || bars.length === 0 || !seriesSource || quote.source !== seriesSource`; otherwise checks numeric `price`, expands `high`/`low` if needed, updates `close: quote.price` on the last bar only when changed.

- [ ] **Step 4: Wire price sync into `frontend/src/v3/App.tsx` and `frontend/src/v3/chart/WorkspacePage.tsx`**

In `frontend/src/v3/App.tsx`:
- Replace the inline `watchIds` `useMemo` (lines 263–267) with `buildWatchIds(instruments, effectiveInstrument?.id ?? null)`.
- In `onBar` (lines 299–301): after notifying `barListenersRef`, also sync `bar` into `instruments` (`syncBarIntoInstruments`), `quoteCache` (`buildQuoteFromBar`), and `viewedQuote` (when `bar.id === effectiveInstrument?.id` and the synthesized quote is non-null).
- Add a lightweight callback `onInitialBarPrice?: (instrumentId: number, close: string, source: string) => void` passed to `WorkspacePage` so when `getInstrumentCandles` resolves and no fresher `liveQuotes[instrumentId]` exists yet, `instruments[].last` aligns with the loaded chart's latest candle close (when sources match).

In `frontend/src/v3/chart/WorkspacePage.tsx`:
- When `liveQuotes[activeInstrument.id]` changes, if `!replayActive`, apply `applyLiveQuoteToLastBar` to `chartState.bars` (and push the updated last bar to `engineRef.current.applyBar` if changed).
- When `getInstrumentCandles` resolves with non-empty bars, invoke `onInitialBarPrice?.(key.id, last.close, resolvedSource)` if `!liveQuotes[key.id]`.

- [ ] **Step 5: Run tests to verify they pass**

Run: `Set-Location 'c:\iprm-w\v3\frontend'; npx vitest run src/v3/price-sync.test.ts src/v3/chart/WorkspacePage.test.tsx src/v3/chart/symbol-info-panel.test.tsx`
Expected: PASS

- [ ] **Step 6: Commit**

```powershell
git -C 'c:\iprm-w\v3' add frontend/src/v3/price-sync.ts frontend/src/v3/price-sync.test.ts frontend/src/v3/App.tsx frontend/src/v3/chart/WorkspacePage.tsx
git -C 'c:\iprm-w\v3' commit -m "fix(market): synchronize live prices across chart, watchlist, and symbol info"
```

---

### Task 3: Liquid Glass Design System & Smooth Micro-Animations

**Files:**
- Create: `frontend/src/v3/design/liquid-glass.css`
- Modify: `frontend/src/v3/entry.tsx:1-10`
- Test: `frontend/src/v3/design/liquid-glass.test.ts`

**Interfaces:**
- Consumes: CSS variables from `prototype.css` (`--bg`, `--s1`, `--s2`, `--s3`, `--line`, `--line2`, `--tx`, `--tx2`, `--mut`, `--acc`, `--acc-ink`, `--up`, `--dn`, `--warn`, `--ease`, `--spring`)
- Produces:
  - Liquid Glass tokens on `[data-theme="dark"]` and `[data-theme="light"]`: `--glass-bg`, `--glass-bg-strong`, `--glass-border`, `--glass-highlight`, `--glass-blur`, `--glass-shadow`, `--glass-pill-bg`
  - Responsive Profile layout classes consumed by Task 4: `.profile-shell`, `.profile-hero`, `.profile-grid`, `.profile-col`

- [ ] **Step 1: Write the failing CSS contract test**

Create `frontend/src/v3/design/liquid-glass.test.ts`:

```ts
import { existsSync, readFileSync } from "node:fs";
import { fileURLToPath } from "node:url";
import { describe, expect, it } from "vitest";

const glassCssPath = fileURLToPath(new URL("./liquid-glass.css", import.meta.url));
const entryPath = fileURLToPath(new URL("../entry.tsx", import.meta.url));

describe("v3 Liquid Glass stylesheet contract", () => {
  it("exists and is imported after additions.css in entry.tsx", () => {
    expect(existsSync(glassCssPath)).toBe(true);
    const entry = readFileSync(entryPath, "utf8");
    const addIdx = entry.indexOf('./design/additions.css');
    const glassIdx = entry.indexOf('./design/liquid-glass.css');
    expect(addIdx).toBeGreaterThan(-1);
    expect(glassIdx).toBeGreaterThan(addIdx);
  });

  it("defines dark and light glass tokens, profile grid classes, and reduced-motion rules without blurring canvas", () => {
    const css = readFileSync(glassCssPath, "utf8");
    expect(css).toContain("[data-theme=dark]");
    expect(css).toContain("[data-theme=light]");
    expect(css).toContain("--glass-bg:");
    expect(css).toContain("--glass-highlight:");
    expect(css).toContain("backdrop-filter:");
    expect(css).toContain(".profile-shell");
    expect(css).toContain(".profile-grid");
    expect(css).toContain("@media (prefers-reduced-motion: reduce)");
    expect(css).not.toMatch(/(\.ws-canvas|\bcanvas\b)[^{]*\{[^}]*backdrop-filter/i);
  });
});
```

- [ ] **Step 2: Run test to verify it fails**

Run: `Set-Location 'c:\iprm-w\v3\frontend'; npx vitest run src/v3/design/liquid-glass.test.ts`
Expected: FAIL because `liquid-glass.css` does not exist yet.

- [ ] **Step 3: Create `frontend/src/v3/design/liquid-glass.css` and import in `frontend/src/v3/entry.tsx`**

Create `frontend/src/v3/design/liquid-glass.css` implementing:
- `[data-theme=dark]` and `[data-theme=light]` glass tokens (`--glass-bg`, `--glass-bg-strong`, `--glass-border`, `--glass-highlight`, `--glass-blur: 16px`, `--glass-shadow`, `--glass-pill-bg`, `--glass-ambient`).
- Subtle ambient radial backdrop on `body` / `.app` (two soft corner glows; never bright enough to distract from chart candles).
- Frosted glass surfaces with top specular inner highlight (`box-shadow: var(--glass-highlight), var(--glass-shadow)`) on `.rail`, `.topbar`, `.card`, `.popover`, `.drawer`, `.modal`, `.palette`, `.toast`, `.ws-bar`, `.ws-side`, `.ws-dock`, `.flyout`, `.menu`.
- Refined rounded radii (`--r2: 14px` on `.card`, `10px` on `.btn`/`.input`, `999px` on `.chip`/`.live`), liquid glass `.seg .pill` with top specular edge and soft spring transition, glossy gradient `.btn.primary` with soft hover glow, glowing glass active state on `.rail-btn[aria-current=page]`.
- Bottom-rail tooltip guard: `.rail-btn.opt:last-of-type .tip { top: auto; bottom: 2px; transform: translate(-4px, 0); }` and hover `transform: translate(0, 0);` so the "Hồ sơ và cài đặt" tooltip is never clipped below the viewport.
- Profile layout classes: `.profile-shell` (`max-width: 1120px; width: 100%; margin: 0 auto; display: flex; flex-direction: column; gap: 16px;`), `.profile-hero`, `.profile-grid` (`display: grid; grid-template-columns: minmax(0, 1.15fr) minmax(0, 1fr); gap: 16px; align-items: start;`), `.profile-col` (`display: flex; flex-direction: column; gap: 16px; min-width: 0;`), and `@media (max-width: 900px) { .profile-grid { grid-template-columns: 1fr; } }`.
- `@media (prefers-reduced-motion: reduce)` block disabling animations and transitions.

Add `import "./design/liquid-glass.css";` immediately after `import "./design/additions.css";` in `frontend/src/v3/entry.tsx`.

- [ ] **Step 4: Run design tests to verify they pass**

Run: `Set-Location 'c:\iprm-w\v3\frontend'; npx vitest run src/v3/design/liquid-glass.test.ts src/v3/design/design.test.ts`
Expected: PASS (both new Liquid Glass contract and untouched `prototype.css` contract pass).

- [ ] **Step 5: Commit**

```powershell
git -C 'c:\iprm-w\v3' add frontend/src/v3/design/liquid-glass.css frontend/src/v3/design/liquid-glass.test.ts frontend/src/v3/entry.tsx
git -C 'c:\iprm-w\v3' commit -m "feat(ui): add Liquid Glass visual layer and smooth micro-animations"
```

---

### Task 4: Responsive 2-Column Profile & Settings Layout

**Files:**
- Modify: `frontend/src/v3/pages/ProfilePage.tsx:325-607`
- Test: `frontend/src/v3/pages/profile-page.test.tsx`

**Interfaces:**
- Consumes: `.profile-shell`, `.profile-hero`, `.profile-grid`, `.profile-col` from `frontend/src/v3/design/liquid-glass.css` (Task 3)
- Produces: Updated `ProfilePage` JSX structure preserving all existing props, handlers, labels, IDs (`#gLink`, `#curPw`, `#newPw`, `#confirmPw`, `#aiToggle`), and accessibility attributes.

- [ ] **Step 1: Write the failing render test for the new 2-column Profile layout**

Create `frontend/src/v3/pages/profile-page.test.tsx`:

```tsx
import { renderToStaticMarkup } from "react-dom/server";
import { describe, expect, it, vi } from "vitest";
import { ProfilePage } from "./ProfilePage";

describe("v3 ProfilePage 2-column layout", () => {
  it("renders centered hero account card and balanced 2-column grid with all settings sections", () => {
    const html = renderToStaticMarkup(
      <ProfilePage
        userId="u1"
        csrfToken="tok"
        role="user"
        theme="dark"
        density="compact"
        onThemeChange={vi.fn()}
        onDensityChange={vi.fn()}
        onSignOut={vi.fn()}
        onNavigate={vi.fn()}
        onToast={vi.fn()}
        initialAccount={{
          id: "u1",
          email: "quan@example.com",
          full_name: "Quan Tran",
          role: "user",
          has_password: true,
          google_linked: false,
          session_created_at: "2026-12-27T00:03:00Z",
        }}
        initialProfile={{
          notify_email: true,
          notify_in_app: true,
          assistant_enabled: false,
        }}
        initialGoogleEnabled={true}
        initialSessions={[
          {
            id: "s1",
            device: "Chrome trên Windows",
            is_current: true,
            created_at: "2026-12-27T00:03:00Z",
            last_seen_at: "2026-12-27T00:07:00Z",
          },
        ]}
      />,
    );

    expect(html).toContain('class="profile-shell"');
    expect(html).toContain('class="card profile-hero"');
    expect(html).toContain('class="profile-grid"');
    expect(html).toContain("Tài khoản");
    expect(html).toContain("Mật khẩu");
    expect(html).toContain("Phiên đăng nhập");
    expect(html).toContain("Thông báo");
    expect(html).toContain("Giao diện");
    expect(html).toContain("Công cụ khác");
    expect(html).not.toContain("max-width:760px");
  });
});
```

- [ ] **Step 2: Run test to verify it fails**

Run: `Set-Location 'c:\iprm-w\v3\frontend'; npx vitest run src/v3/pages/profile-page.test.tsx`
Expected: FAIL because `ProfilePage` still renders `max-width:760px` single column instead of `.profile-shell` and `.profile-grid`.

- [ ] **Step 3: Refactor `frontend/src/v3/pages/ProfilePage.tsx` layout**

Replace the outer `div` (`style={{ maxWidth: 760, display: "flex", flexDirection: "column", gap: 12 }}`) with:
- `<div ref={rootRef} className="profile-shell">`
  - `<section className="card profile-hero">` (Tài khoản — avatar 56px, tên, email, nút/badge Liên kết Google, thông báo trạng thái Google).
  - `<div className="profile-grid">`
    - `<div className="profile-col">` (Cột trái: Card **Mật khẩu** với form rộng `maxWidth: "100%"` + Card **Phiên đăng nhập**).
    - `<div className="profile-col">` (Cột phải: Card **Thông báo** + Card **Giao diện** + Card **Công cụ khác**).

Preserve all existing IDs, labels, ARIA attributes, state hooks, and callbacks.

- [ ] **Step 4: Run full frontend test suite and production build**

Run: `Set-Location 'c:\iprm-w\v3\frontend'; npm test; if ($LASTEXITCODE -eq 0) { npm run build }`
Expected: All Vitest tests PASS and `tsc --noEmit && vite build` succeeds with exit code 0.

- [ ] **Step 5: Commit**

```powershell
git -C 'c:\iprm-w\v3' add frontend/src/v3/pages/ProfilePage.tsx frontend/src/v3/pages/profile-page.test.tsx
git -C 'c:\iprm-w\v3' commit -m "feat(profile): redesign profile and settings into responsive 2-column layout"
```
