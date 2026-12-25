import { renderToStaticMarkup } from "react-dom/server";
import { afterEach, describe, expect, it, vi } from "vitest";
import { ApiError } from "../../api/client";
import type { UserScript } from "../../api/scripts";
import type { InstrumentBar } from "../../api/workspace";
import { planRender } from "../../v2/workspace/live-model";
import { AlertsPanel } from "./AlertsPanel";
import { SidePanel } from "./SidePanel";
import { ChartCanvas, syncEngineBars } from "./ChartCanvas";
import { ContextMenu } from "./ContextMenu";
import { IndicatorLegend } from "./IndicatorLegend";
import { IndicatorMenu } from "./IndicatorMenu";
import {
  ScriptMutationTracker,
  buildAnalysisNavigationParams,
  executeScriptDelete,
  executeScriptSave,
} from "./WorkspacePage";
import { compileScript } from "./script/compile";
import { ScriptDiffModal } from "./ScriptDiffModal";
import { ScriptEditor } from "./ScriptEditor";
import { ChartEngine } from "./engine/ChartEngine";

function bar(openTime: number, close: string, high = close): InstrumentBar {
  return {
    open_time: openTime,
    open: close,
    high,
    low: close,
    close,
    volume: "100",
    source: "simulated",
  };
}

function mockEngineCanvas() {
  const ctx = {
    setTransform: vi.fn(), clearRect: vi.fn(), beginPath: vi.fn(), moveTo: vi.fn(), lineTo: vi.fn(),
    arc: vi.fn(), arcTo: vi.fn(), closePath: vi.fn(), stroke: vi.fn(), fill: vi.fn(), fillRect: vi.fn(),
    fillText: vi.fn(), setLineDash: vi.fn(), measureText: vi.fn(() => ({ width: 20 })),
  };
  const parent = {
    getBoundingClientRect: () => ({ left: 0, top: 0, width: 800, height: 400 }),
    addEventListener: vi.fn(), removeEventListener: vi.fn(), setPointerCapture: vi.fn(), style: { cursor: "" },
  };
  return {
    getContext: () => ctx,
    getBoundingClientRect: () => ({ left: 0, top: 0, width: 800, height: 400 }),
    parentElement: parent,
    width: 0, height: 0, style: { width: "", height: "" },
    addEventListener: vi.fn(), removeEventListener: vi.fn(),
  } as unknown as HTMLCanvasElement;
}

describe("planRender & syncEngineBars history sync", () => {
  afterEach(() => {
    vi.restoreAllMocks();
  });

  it("returns reset when same length has a middle bar changed", () => {
    const prev = [bar(100, "10"), bar(200, "20"), bar(300, "30")];
    const next = [bar(100, "10"), bar(200, "99"), bar(300, "30")];
    expect(planRender(prev, next)).toEqual({ mode: "reset" });
  });

  it("returns update when only the last bar changes or appends", () => {
    const prev = [bar(100, "10"), bar(200, "20"), bar(300, "30")];
    const updatedLast = [bar(100, "10"), bar(200, "20"), bar(300, "31")];
    const appended = [bar(100, "10"), bar(200, "20"), bar(300, "30"), bar(400, "40")];
    expect(planRender(prev, updatedLast)).toEqual({ mode: "update", from: 2 });
    expect(planRender(prev, appended)).toEqual({ mode: "update", from: 2 });
  });

  it("syncs prev=[A,B] -> next=[A,B_new,C] completely into ChartEngine bars", () => {
    vi.stubGlobal("ResizeObserver", class { observe = vi.fn(); disconnect = vi.fn(); });
    vi.stubGlobal("requestAnimationFrame", vi.fn(() => 1));
    vi.stubGlobal("cancelAnimationFrame", vi.fn());
    vi.stubGlobal("getComputedStyle", vi.fn(() => ({ getPropertyValue: () => "#ffffff" })));
    vi.stubGlobal("window", { devicePixelRatio: 1, matchMedia: vi.fn(() => ({ matches: false })) });

    const engine = new ChartEngine(mockEngineCanvas(), {
      symbol: "XAUUSD",
      sourceLabel: "Mô phỏng",
      priceDigits: 2,
      intervalMs: 300_000,
    });

    const rawA = bar(100, "3000");
    const rawB = bar(400, "3005");
    const rawBNew = bar(400, "3020", "3050");
    const rawC = bar(700, "3018");

    const toEngine = (items: InstrumentBar[]) => items.map((b) => ({
      t: b.open_time * 1000, o: Number(b.open), h: Number(b.high), l: Number(b.low), c: Number(b.close), v: Number(b.volume),
    }));

    syncEngineBars(engine, [], [rawA, rawB], toEngine([rawA, rawB]), false);
    syncEngineBars(engine, [rawA, rawB], [rawA, rawBNew, rawC], toEngine([rawA, rawBNew, rawC]), true);

    expect(engine.getBars()).toEqual(toEngine([rawA, rawBNew, rawC]));
    engine.destroy();
  });

  it("updates same-timestamp last bar when high decreases and low increases via syncEngineBars", () => {
    vi.stubGlobal("ResizeObserver", class { observe = vi.fn(); disconnect = vi.fn(); });
    vi.stubGlobal("requestAnimationFrame", vi.fn(() => 1));
    vi.stubGlobal("cancelAnimationFrame", vi.fn());
    vi.stubGlobal("getComputedStyle", vi.fn(() => ({ getPropertyValue: () => "#ffffff" })));
    vi.stubGlobal("window", { devicePixelRatio: 1, matchMedia: vi.fn(() => ({ matches: true })) });

    const engine = new ChartEngine(mockEngineCanvas(), {
      symbol: "XAUUSD",
      sourceLabel: "Mô phỏng",
      priceDigits: 2,
      intervalMs: 300_000,
    });

    const oldBar: InstrumentBar = {
      open_time: 1000,
      open: "100",
      high: "120",
      low: "80",
      close: "100",
      volume: "50",
      source: "simulated",
    };
    const newBar: InstrumentBar = {
      open_time: 1000,
      open: "100",
      high: "110",
      low: "90",
      close: "105",
      volume: "65",
      source: "simulated",
    };
    const toEngine = (b: InstrumentBar) => ({
      t: b.open_time * 1000,
      o: Number(b.open),
      h: Number(b.high),
      l: Number(b.low),
      c: Number(b.close),
      v: Number(b.volume),
    });

    syncEngineBars(engine, [], [oldBar], [toEngine(oldBar)], false);
    syncEngineBars(engine, [oldBar], [newBar], [toEngine(newBar)], true);

    expect(engine.getBars()).toEqual([toEngine(newBar)]);
    engine.destroy();
  });

  it("renders ContextMenu with 4 items and real price, and AlertsPanel with directionLabel and cancel button", () => {
    const menuHtml = renderToStaticMarkup(
      <ContextMenu
        open
        x={120}
        y={140}
        symbol="XAUUSD"
        price={3045.5}
        priceDigits={2}
        onClose={() => {}}
        onAddAlert={() => {}}
        onAskAssistant={() => {}}
        onDrawHorizontalLine={() => {}}
        onResetView={() => {}}
      />,
    );
    expect(menuHtml).toContain("Thêm cảnh báo tại 3.045,50");
    expect(menuHtml).toContain("Hỏi trợ lý về XAUUSD");
    expect(menuHtml).toContain("Vẽ đường ngang tại 3.045,50");
    expect(menuHtml).toContain("Đưa biểu đồ về mặc định");

    const panelHtml = renderToStaticMarkup(
      <AlertsPanel
        alerts={[
          {
            id: 7,
            instrument_id: 5,
            symbol: "XAUUSD",
            source: "simulated",
            direction: "cross_down",
            status: "active",
            target_price: "3010.00",
            created_at: "2026-12-12T09:00:00Z",
            triggered_at: null,
            triggered_price: null,
            email_status: null,
          },
        ]}
        alertsLoading={false}
        alertsError={false}
        onRetryAlerts={() => {}}
        onCancelAlert={() => {}}
        log={[]}
        logLoading={false}
        logError={false}
        onRetryLog={() => {}}
      />,
    );
    expect(panelHtml).toContain("cắt xuống");
    expect(panelHtml).toContain('aria-label="Hủy cảnh báo XAUUSD tại 3.010,00"');
  });

  it("renders IndicatorMenu and IndicatorLegend with prototype labels and aria-labels", () => {
    const menuHtml = renderToStaticMarkup(
      <IndicatorMenu
        open
        anchorRect={{ left: 300, bottom: 80 }}
        active={[{ t: "sma20" }, { t: "rsi" }]}
        onToggle={() => {}}
        onOpenScriptEditor={() => {}}
        onSelectTemplate={() => {}}
        onClose={() => {}}
      />,
    );
    expect(menuHtml).toContain("Tìm chỉ báo");
    expect(menuHtml).toContain("Tối đa 2 khung riêng");
    expect(menuHtml).toContain("Viết script");
    expect(menuHtml).toContain("VWAP");
    expect(menuHtml).toContain("Đang dùng");

    const legendHtml = renderToStaticMarkup(
      <IndicatorLegend
        active={[{ t: "sma20" }, { t: "rsi", hidden: true }]}
        onToggleHidden={() => {}}
        onRemove={() => {}}
      />,
    );
    expect(legendHtml).toContain('aria-label="Ẩn SMA 20"');
    expect(legendHtml).toContain('aria-label="Gỡ SMA 20"');
    expect(legendHtml).toContain('aria-label="Hiện RSI 14"');
    expect(legendHtml).toContain('aria-label="Gỡ RSI 14"');
  });

  it("isolates in-flight script save with non-aborting transport across selection switch, late conflict, and user switch", async () => {
    const scriptA: UserScript = {
      id: "scr-a",
      name: "Script A",
      code: 'indicator("A")\nplot(close)',
      kind: "indicator",
      created_at: "2026-12-13T09:00:00Z",
      updated_at: "2026-12-13T09:00:00.000001Z",
    };
    const scriptB: UserScript = {
      id: "scr-b",
      name: "Script B",
      code: 'indicator("B")\nplot(open)',
      kind: "indicator",
      created_at: "2026-12-13T09:05:00Z",
      updated_at: "2026-12-13T09:05:00.000001Z",
    };

    let currentUser = "u-1";
    let currentSession = 1;
    let selectedId: string | null = "scr-a";
    let items: UserScript[] = [scriptA, scriptB];
    const errors: { msg: string; conflict: boolean }[] = [];
    const toasts: string[] = [];

    // 1. Hold updateScript for A (transport ignores AbortSignal)
    let resolveA!: (v: UserScript) => void;
    const updateCalls: { id: string; base_updated_at: string; code: string }[] = [];
    const nonAbortingUpdate = vi.fn((id: string, body: { name: string; code: string; kind: "indicator" | "strategy"; base_updated_at: string }) => {
      updateCalls.push({ id, base_updated_at: body.base_updated_at, code: body.code });
      if (id === "scr-a") {
        return new Promise<UserScript>((resolve) => { resolveA = resolve; });
      }
      return Promise.resolve({ ...scriptB, code: body.code, updated_at: "2026-12-13T10:15:00Z" });
    });

    const acA = new AbortController();
    const saveAPromise = executeScriptSave({
      targetSaved: scriptA,
      name: "Script A",
      code: 'indicator("A")\nplot(high)',
      kind: "indicator",
      csrfToken: "csrf-1",
      signal: acA.signal,
      createFn: vi.fn(),
      updateFn: nonAbortingUpdate,
      isCurrentUser: () => currentUser === "u-1",
      isCurrentSession: () => currentSession === 1,
      onUpsertScript: (saved) => { items = [saved, ...items.filter((x) => x.id !== saved.id)]; },
      onSelectSavedId: (id) => { selectedId = id; },
      onToastSaved: () => { toasts.push("saved"); },
      onSaveError: (msg, conflict) => { errors.push({ msg, conflict }); },
      onSettledForSession: () => {},
    });

    // Switch to B while A is in-flight
    currentSession = 2;
    selectedId = "scr-b";
    acA.abort(); // even if aborted, nonAbortingUpdate still resolves below!

    resolveA({
      ...scriptA,
      code: 'indicator("A")\nplot(high)',
      updated_at: "2026-12-13T10:10:00.000002Z",
    });
    await saveAPromise;

    // A's updated_at IS updated in items, while selectedId stays "scr-b" and no toast/error leaked
    expect(items.find((s) => s.id === "scr-a")?.updated_at).toBe("2026-12-13T10:10:00.000002Z");
    expect(selectedId).toBe("scr-b");
    expect(toasts).toEqual([]);
    expect(errors).toEqual([]);

    // Next save for B uses B's id and B's base_updated_at
    const currentB = items.find((s) => s.id === "scr-b")!;
    await executeScriptSave({
      targetSaved: currentB,
      name: "Script B",
      code: 'indicator("B")\nplot(low)',
      kind: "indicator",
      csrfToken: "csrf-1",
      signal: new AbortController().signal,
      createFn: vi.fn(),
      updateFn: nonAbortingUpdate,
      isCurrentUser: () => currentUser === "u-1",
      isCurrentSession: () => currentSession === 2,
      onUpsertScript: (saved) => { items = [saved, ...items.filter((x) => x.id !== saved.id)]; },
      onSelectSavedId: (id) => { selectedId = id; },
      onToastSaved: () => { toasts.push("saved-b"); },
      onSaveError: (msg, conflict) => { errors.push({ msg, conflict }); },
      onSettledForSession: () => {},
    });
    expect(updateCalls[1]).toEqual({
      id: "scr-b",
      base_updated_at: "2026-12-13T09:05:00.000001Z",
      code: 'indicator("B")\nplot(low)',
    });
    expect(toasts).toEqual(["saved-b"]);

    // 2. Late 409 conflict on A after switching to unsaved template -> ignored cleanly
    let rejectConflict!: (e: unknown) => void;
    const conflictSave = executeScriptSave({
      targetSaved: scriptA,
      name: "Script A",
      code: "plot(close)",
      kind: "indicator",
      csrfToken: "csrf-1",
      signal: new AbortController().signal,
      createFn: vi.fn(),
      updateFn: () => new Promise((_, reject) => { rejectConflict = reject; }),
      isCurrentUser: () => currentUser === "u-1",
      isCurrentSession: () => currentSession === 2,
      onUpsertScript: () => {},
      onSelectSavedId: (id) => { selectedId = id; },
      onToastSaved: () => {},
      onSaveError: (msg, conflict) => { errors.push({ msg, conflict }); },
      onSettledForSession: () => {},
    });
    currentSession = 3;
    selectedId = null;
    rejectConflict(new ApiError(409, { code: "script_conflict", message: "Xung đột" }));
    await conflictSave;
    expect(errors).toEqual([]);
    expect(selectedId).toBeNull();

    // 3. Account switch u-1 -> u-2 while non-aborting save resolves late -> completely ignored
    let resolveLateUser!: (v: UserScript) => void;
    const userSave = executeScriptSave({
      targetSaved: null,
      name: "From U1",
      code: "plot(close)",
      kind: "indicator",
      csrfToken: "csrf-1",
      signal: new AbortController().signal,
      createFn: () => new Promise((resolve) => { resolveLateUser = resolve; }),
      updateFn: vi.fn(),
      isCurrentUser: () => currentUser === "u-1",
      isCurrentSession: () => currentSession === 3,
      onUpsertScript: (saved) => { items = [saved, ...items]; },
      onSelectSavedId: (id) => { selectedId = id; },
      onToastSaved: () => { toasts.push("leaked"); },
      onSaveError: () => {},
      onSettledForSession: () => {},
    });
    currentUser = "u-2";
    currentSession = 4;
    resolveLateUser({ ...scriptA, id: "from-u1" });
    await userSave;
    expect(items.some((s) => s.id === "from-u1")).toBe(false);
    expect(toasts).toEqual(["saved-b"]);
  });

  it("handles Case A (late DELETE A preserves B selection) and Case B (late PUT A after DELETE A never resurrects A) with non-aborting transport", async () => {
    const scriptA: UserScript = {
      id: "scr-a",
      name: "Script A",
      code: "plot(close)",
      kind: "indicator",
      created_at: "2026-12-13T09:00:00Z",
      updated_at: "2026-12-13T09:00:00.000001Z",
    };
    const scriptB: UserScript = {
      id: "scr-b",
      name: "Script B",
      code: "plot(open)",
      kind: "indicator",
      created_at: "2026-12-13T09:05:00Z",
      updated_at: "2026-12-13T09:05:00.000001Z",
    };

    // Case A: start DELETE A while A is selected, switch to B before DELETE A resolves
    let selectedId: string | null = "scr-a";
    let items: UserScript[] = [scriptA, scriptB];
    const seqMap = new Map<string, number>();
    let seq = 0;

    let resolveDelA!: () => void;
    const delSeqA = ++seq;
    seqMap.set("scr-a", delSeqA);
    const delACtrl = new AbortController();
    const delAPromise = executeScriptDelete({
      script: scriptA,
      csrfToken: "csrf",
      signal: delACtrl.signal,
      deleteFn: () => new Promise<void>((resolve) => { resolveDelA = resolve; }),
      isCurrentUser: () => true,
      canApplyToScript: (id) => seqMap.get(id) === delSeqA,
      isSelectedScript: (id) => selectedId === id,
      onRemoveScript: (id) => { items = items.filter((s) => s.id !== id); },
      onClearSelection: () => { selectedId = null; },
      onToastDeleted: () => {},
      onDeleteError: () => {},
    });

    // Switch to B and abort signal (transport ignores abort)
    selectedId = "scr-b";
    delACtrl.abort();
    resolveDelA();
    await delAPromise;

    expect(items.map((s) => s.id)).toEqual(["scr-b"]);
    expect(selectedId).toBe("scr-b");

    // Case B: PUT A starts (seq 2), DELETE A starts & completes (seq 3), then late PUT A resolves (non-aborting)
    items = [scriptA, scriptB];
    let resolvePutA!: (v: UserScript) => void;
    const putSeqA = ++seq;
    seqMap.set("scr-a", putSeqA);
    const putAPromise = executeScriptSave({
      targetSaved: scriptA,
      name: "Script A",
      code: "plot(high)",
      kind: "indicator",
      csrfToken: "csrf",
      signal: new AbortController().signal,
      createFn: vi.fn(),
      updateFn: () => new Promise<UserScript>((resolve) => { resolvePutA = resolve; }),
      isCurrentUser: () => true,
      isCurrentSession: () => false,
      canApplyToScript: (id) => seqMap.get(id) === putSeqA,
      onUpsertScript: (saved) => { items = [saved, ...items.filter((s) => s.id !== saved.id)]; },
      onSelectSavedId: (id) => { selectedId = id; },
      onToastSaved: () => {},
      onSaveError: () => {},
      onSettledForSession: () => {},
    });

    const delSeq2 = ++seq;
    seqMap.set("scr-a", delSeq2);
    await executeScriptDelete({
      script: scriptA,
      csrfToken: "csrf",
      signal: new AbortController().signal,
      deleteFn: () => Promise.resolve(),
      isCurrentUser: () => true,
      canApplyToScript: (id) => seqMap.get(id) === delSeq2,
      isSelectedScript: (id) => selectedId === id,
      onRemoveScript: (id) => { items = items.filter((s) => s.id !== id); },
      onClearSelection: () => { selectedId = null; },
      onToastDeleted: () => {},
      onDeleteError: () => {},
    });
    expect(items.map((s) => s.id)).toEqual(["scr-b"]);

    // Late PUT A resolves -> must NOT resurrect A in items or change selectedId
    resolvePutA({ ...scriptA, code: "plot(high)", updated_at: "2026-12-13T10:30:00Z" });
    await putAPromise;
    expect(items.map((s) => s.id)).toEqual(["scr-b"]);
    expect(selectedId).toBe("scr-b");
  });

  it("handles BUG 44-C (failed PUT after DELETE starts never discards DELETE 204) and BUG 44-D1/D2 (failed DELETE never discards PUT 200 t2) with non-aborting transport", async () => {
    const scriptA: UserScript = {
      id: "scr-a",
      name: "Script A",
      code: "plot(close)",
      kind: "indicator",
      created_at: "2026-12-13T09:00:00Z",
      updated_at: "2026-12-13T09:00:00.000001Z",
    };
    const scriptB: UserScript = {
      id: "scr-b",
      name: "Script B",
      code: "plot(open)",
      kind: "indicator",
      created_at: "2026-12-13T09:05:00Z",
      updated_at: "2026-12-13T09:05:00.000001Z",
    };

    // 1. Synchronous lock guarantees on ScriptMutationTracker (Cases C, E, F, G, H)
    const tracker = new ScriptMutationTracker();
    const delSeq = tracker.tryBeginDelete("scr-a");
    expect(delSeq).not.toBeNull();
    expect(tracker.isDeleting("scr-a")).toBe(true);
    expect(tracker.tryBeginDelete("scr-a")).toBeNull(); // Case E: duplicate DELETE blocked
    expect(tracker.tryBeginSave("scr-a", 1)).toBeNull(); // Case C: PUT A blocked while DELETE A pending
    const saveBSeq = tracker.tryBeginSave("scr-b", 2); // Case F: Save B allowed
    expect(saveBSeq).not.toBeNull();
    tracker.endSave("scr-b", 2, saveBSeq!);
    tracker.endDelete("scr-a", delSeq!);
    expect(tracker.isDeleting("scr-a")).toBe(false); // Case G: unlocked after DELETE fails
    const saveASeq = tracker.tryBeginSave("scr-a", 1);
    expect(saveASeq).not.toBeNull();
    expect(tracker.tryBeginSave("scr-a", 3)).toBeNull(); // Case H: A still blocked across session B -> A switch
    expect(tracker.tryBeginDelete("scr-a")).not.toBeNull(); // Case B: DELETE A allowed while PUT A pending

    // 2. Concurrent execution fallback: even if PUT 404 runs after DELETE A starts, DELETE 204 still removes & unlinks A (BUG 44-C)
    const cTracker = new ScriptMutationTracker();
    let items: UserScript[] = [scriptA, scriptB];
    let selectedId: string | null = "scr-a";
    let currentUser = "u-1";
    let resolveDel!: () => void;
    const cDelSeq = cTracker.tryBeginDelete("scr-a")!;
    const delPromise = executeScriptDelete({
      script: scriptA,
      csrfToken: "csrf",
      signal: new AbortController().signal,
      deleteFn: () => new Promise<void>((r) => { resolveDel = r; }),
      isCurrentUser: () => currentUser === "u-1",
      canApplyToScript: (id) => cTracker.confirmDeleteSuccess(id),
      isSelectedScript: (id) => selectedId === id,
      onRemoveScript: (id) => { items = items.filter((s) => s.id !== id); },
      onClearSelection: () => { selectedId = null; },
      onToastDeleted: () => {},
      onDeleteError: () => {},
      onSettledForUser: () => cTracker.endDelete("scr-a", cDelSeq),
    });

    const saveErrors: string[] = [];
    await executeScriptSave({
      targetSaved: scriptA,
      name: "Script A",
      code: "plot(high)",
      kind: "indicator",
      csrfToken: "csrf",
      signal: new AbortController().signal,
      createFn: vi.fn(),
      updateFn: () => Promise.reject(new ApiError(404, { code: "not_found", message: "Not found" })),
      isCurrentUser: () => currentUser === "u-1",
      isCurrentSession: () => true,
      canApplyToScript: (id) => cTracker.confirmSaveSuccess(id, 999),
      onUpsertScript: () => {},
      onSelectSavedId: (id) => { selectedId = id; },
      onToastSaved: () => {},
      onSaveError: (m) => saveErrors.push(m),
      onSettledForUser: () => {},
    });
    expect(saveErrors).toHaveLength(1);

    resolveDel();
    await delPromise;
    expect(items.map((s) => s.id)).toEqual(["scr-b"]);
    expect(selectedId).toBeNull();
    expect(cTracker.isConfirmedDeleted("scr-a")).toBe(true);

    // 3. BUG 44-D1 & D2: PUT A 200 (t2) with DELETE A failing before PUT arrives (D1) and after PUT arrives (D2)
    for (const order of ["D1", "D2"] as const) {
      const dTracker = new ScriptMutationTracker();
      let dItems: UserScript[] = [scriptA, scriptB];
      let dSelected: string | null = "scr-a";
      let editorText = "plot(high)";
      const putOp = dTracker.tryBeginSave("scr-a", 1)!;
      let resolvePut!: (v: UserScript) => void;
      const putP = executeScriptSave({
        targetSaved: scriptA,
        name: "Script A",
        code: "plot(high)",
        kind: "indicator",
        csrfToken: "csrf",
        signal: new AbortController().signal,
        createFn: vi.fn(),
        updateFn: () => new Promise<UserScript>((r) => { resolvePut = r; }),
        isCurrentUser: () => true,
        isCurrentSession: () => true,
        canApplyToScript: (id) => dTracker.confirmSaveSuccess(id, putOp),
        onUpsertScript: (saved) => { dItems = [saved, ...dItems.filter((x) => x.id !== saved.id)]; },
        onSelectSavedId: (id) => { dSelected = id; },
        onToastSaved: () => {},
        onSaveError: () => {},
        onSettledForUser: () => dTracker.endSave("scr-a", 1, putOp),
      });

      const dDelOp = dTracker.tryBeginDelete("scr-a")!;
      let rejectDel!: (e: unknown) => void;
      const delErrors: unknown[] = [];
      const delP = executeScriptDelete({
        script: scriptA,
        csrfToken: "csrf",
        signal: new AbortController().signal,
        deleteFn: () => new Promise<void>((_, rej) => { rejectDel = rej; }),
        isCurrentUser: () => true,
        canApplyToScript: (id) => dTracker.confirmDeleteSuccess(id),
        isSelectedScript: (id) => dSelected === id,
        onRemoveScript: (id) => { dItems = dItems.filter((s) => s.id !== id); },
        onClearSelection: () => { dSelected = null; },
        onToastDeleted: () => {},
        onDeleteError: (e) => delErrors.push(e),
        onSettledForUser: () => dTracker.endDelete("scr-a", dDelOp),
      });

      // User types codeV3 while PUT A is still in flight
      editorText = "plot(hl2)";

      if (order === "D1") {
        rejectDel(new Error("delete failed"));
        await delP;
        resolvePut({ ...scriptA, code: "plot(high)", updated_at: "2026-12-13T10:40:00.000002Z" });
        await putP;
      } else {
        resolvePut({ ...scriptA, code: "plot(high)", updated_at: "2026-12-13T10:40:00.000002Z" });
        await putP;
        // During pending DELETE A after PUT finished, Save A remains locked until DELETE settles
        expect(dTracker.isDeleting("scr-a")).toBe(true);
        rejectDel(new Error("delete failed"));
        await delP;
      }

      expect(delErrors).toHaveLength(1);
      expect(dItems.find((s) => s.id === "scr-a")?.updated_at).toBe("2026-12-13T10:40:00.000002Z");
      expect(dItems.find((s) => s.id === "scr-a")?.code).toBe("plot(high)");
      expect(dSelected).toBe("scr-a");
      expect(editorText).toBe("plot(hl2)");
      expect(dTracker.isDeleting("scr-a")).toBe(false);
    }

    // 4. Cases J & K: Account switch (u-1 -> u-2) or unmount during DELETE with non-aborting transport leaks nothing
    let staleRemoved = false;
    let staleCleared = false;
    let staleError = false;
    let resolveLateDelete!: () => void;
    let rejectLateDelete!: (e: unknown) => void;
    let settledCalled = false;
    const lateDelOk = executeScriptDelete({
      script: scriptA,
      csrfToken: "csrf",
      signal: new AbortController().signal,
      deleteFn: () => new Promise<void>((r) => { resolveLateDelete = r; }),
      isCurrentUser: () => currentUser === "u-1",
      canApplyToScript: () => true,
      isSelectedScript: () => true,
      onRemoveScript: () => { staleRemoved = true; },
      onClearSelection: () => { staleCleared = true; },
      onToastDeleted: () => { staleRemoved = true; },
      onDeleteError: () => { staleError = true; },
      onSettledForUser: () => { settledCalled = true; },
    });
    const lateDelErr = executeScriptDelete({
      script: scriptA,
      csrfToken: "csrf",
      signal: new AbortController().signal,
      deleteFn: () => new Promise<void>((_, rej) => { rejectLateDelete = rej; }),
      isCurrentUser: () => currentUser === "u-1",
      canApplyToScript: () => true,
      isSelectedScript: () => true,
      onRemoveScript: () => { staleRemoved = true; },
      onClearSelection: () => { staleCleared = true; },
      onToastDeleted: () => { staleRemoved = true; },
      onDeleteError: () => { staleError = true; },
      onSettledForUser: () => { settledCalled = true; },
    });
    currentUser = "u-2";
    resolveLateDelete();
    rejectLateDelete(new Error("late failure"));
    await Promise.all([lateDelOk, lateDelErr]);
    expect(staleRemoved).toBe(false);
    expect(staleCleared).toBe(false);
    expect(staleError).toBe(false);
    expect(settledCalled).toBe(false);
  });
});

describe("buildAnalysisNavigationParams", () => {
  it("includes active symbol and portfolio id when present, omitting nullish values", () => {
    expect(buildAnalysisNavigationParams("ETHUSDT", "pf-1")).toEqual({ s: "ETHUSDT", p: "pf-1" });
    expect(buildAnalysisNavigationParams("ETHUSDT", null)).toEqual({ s: "ETHUSDT" });
    expect(buildAnalysisNavigationParams(null, "pf-1")).toEqual({ p: "pf-1" });
    expect(buildAnalysisNavigationParams(null, null)).toBeUndefined();
  });
});

describe("ChartCanvas overlay layout", () => {
  it("renders OHLC legend and indicator legend inside a shared chart-overlay-top flow container", () => {
    const html = renderToStaticMarkup(
      <ChartCanvas
        symbol="BTCUSDT"
        interval="1m"
        chartType="candle"
        seriesKey="1::1m::live"
        sourceLabel="Trực tiếp"
        priceDigits={2}
        bars={[bar(100, "45000")]}
        indicators={[{ t: "sma20" }]}
        onToggleIndicatorHidden={() => {}}
        onRemoveIndicator={() => {}}
      />,
    );
    expect(html).toContain('class="chart-overlay-top"');
    const overlayIdx = html.indexOf('class="chart-overlay-top"');
    const legendIdx = html.indexOf('class="legend"');
    const indIdx = html.indexOf('class="ind-legend"');
    expect(overlayIdx).toBeGreaterThan(-1);
    expect(legendIdx).toBeGreaterThan(overlayIdx);
    expect(indIdx).toBeGreaterThan(legendIdx);
  });

  it("renders the copilot bar with fix, optimize, undo, phase, and disabled-profile actions", () => {
    const html = renderToStaticMarkup(
      <ScriptEditor
        code={'indicator("I")\nplot(close)'}
        selectedTemplateId="ma"
        selectedSavedName={null}
        compileError={{ line: 3, message: "Sai cú pháp" }}
        saveError={null}
        saveConflict={false}
        compiledActive={null}
        saving={false}
        canSave={false}
        onSelectTemplate={() => {}}
        onCodeChange={() => {}}
        onRun={() => {}}
        onSave={() => {}}
        copilotRunning={true}
        copilotPhaseLabel="Đang kiểm tra cú pháp… Tự sửa lỗi (1/2)"
        hasBacktestStats={true}
        canUndoAiApply={true}
        assistantDisabled={false}
        onCopilotCreate={() => {}}
        onCopilotFix={() => {}}
        onCopilotOptimize={() => {}}
        onCopilotStop={() => {}}
        onUndoAiApply={() => {}}
        onOpenProfile={() => {}}
      />,
    );
    expect(html).toContain("Tạo bằng AI");
    expect(html).toContain("Sửa lỗi dòng 3 bằng AI");
    expect(html).toContain("Nhờ AI phân tích &amp; tối ưu");
    expect(html).toContain("Dừng");
    expect(html).toContain("Hoàn tác thay đổi AI");
    expect(html).toContain("Tự sửa lỗi (1/2)");
  });

  it("shows the profile CTA in the copilot bar when the assistant is disabled", () => {
    const html = renderToStaticMarkup(
      <ScriptEditor
        code={'indicator("I")\nplot(close)'}
        selectedTemplateId="ma"
        selectedSavedName={null}
        compileError={null}
        saveError={null}
        saveConflict={false}
        compiledActive={null}
        saving={false}
        canSave={false}
        onSelectTemplate={() => {}}
        onCodeChange={() => {}}
        onRun={() => {}}
        onSave={() => {}}
        assistantDisabled={true}
        onCopilotCreate={() => {}}
        onOpenProfile={() => {}}
      />,
    );
    expect(html).toContain("Mở Hồ sơ để bật trợ lý AI");
  });

  it("renders ScriptDiffModal with diff, kind, summary, and the three actions", () => {
    const compiled = compileScript('strategy("S")\nplot(close)\nplot(open)');
    if (!compiled.ok) throw new Error(compiled.error.message);
    const html = renderToStaticMarkup(
      <ScriptDiffModal
        proposal={{
          kind: "strategy",
          name: "S",
          code: 'strategy("S")\nplot(close)\nplot(open)',
          summary: "Thêm đường open",
          compiled: compiled.program,
          autoFixRounds: 1,
        }}
        currentCode={'strategy("S")\nplot(close)'}
        onApply={() => {}}
        onApplyAndRun={() => {}}
        onClose={() => {}}
      />,
    );
    expect(html).toContain("Chiến lược");
    expect(html).toContain("Thêm đường open");
    expect(html).toContain("plot(open)");
    expect(html).toContain("Áp dụng vào trình soạn");
    expect(html).toContain("Áp dụng &amp; Chạy thử");
    expect(html).toContain(">Hủy<");
  });

  it("renders SidePanel with Thông số mã section open by default and al/ev collapsed by default", () => {
    const inst = {
      id: 42,
      symbol: "EURUSD",
      name: "Euro / US Dollar",
      kind: "forex",
      source: "simulated",
      quote_currency: "USD",
      price_decimals: 4,
      sort_order: 1,
      asset_id: null,
      is_live: false,
      last: "1.0850",
      day_change_pct: "0.32",
      flagged: false,
      spark: [1.08, 1.085],
    };
    const html = renderToStaticMarkup(
      <SidePanel
        instruments={[inst]}
        selectedSymbol="EURUSD"
        activeInstrument={inst}
        bars={[]}
        chartInterval="1h"
        alerts={[]}
        alertsLoading={false}
        alertsError={false}
        onRetryAlerts={() => {}}
        alertLog={[]}
        alertLogLoading={false}
        alertLogError={false}
        onRetryAlertLog={() => {}}
        events={[]}
        eventsLoading={false}
        eventsError={false}
        onRetryEvents={() => {}}
        onSelectSymbol={() => {}}
        onToggleFlag={() => {}}
        onPlannedFeature={() => {}}
      />,
    );
    expect(html).toContain('data-sec="wl" aria-expanded="true"');
    expect(html).toContain('data-sec="sym" aria-expanded="true"');
    expect(html).toContain("Thông số mã");
    expect(html).toContain('data-sec="al" aria-expanded="false"');
    expect(html).toContain('data-sec="ev" aria-expanded="false"');
  });
});
