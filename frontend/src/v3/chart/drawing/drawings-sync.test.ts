import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { ApiError } from "../../../api/client";
import type { DrawingsDocument } from "../../../api/drawings";
import { DrawingsSyncManager } from "./drawings-sync";
import type { Drawing } from "./types";

function makeDrawing(id: string, tool: Drawing["tool"] = "trend"): Drawing {
  return {
    id,
    tool,
    points: [{ t: 1_765_500_000_000, p: 3000 }],
    style: { color: "#2BC4A4", width: 1.6, dash: false },
    locked: false,
    hidden: false,
  };
}

function deferred<T>() {
  let resolve!: (val: T) => void;
  let reject!: (err: unknown) => void;
  const promise = new Promise<T>((res, rej) => {
    resolve = res;
    reject = rej;
  });
  return { promise, resolve, reject };
}

describe("DrawingsSyncManager", () => {
  beforeEach(() => {
    vi.useFakeTimers();
  });

  afterEach(() => {
    vi.useRealTimers();
  });

  it("preserves local drawings when initial GET resolves late with empty drawings", async () => {
    const getDeferred = deferred<DrawingsDocument>();
    const putCalls: { instId: number | string; base_version: number; ids: string[] }[] = [];
    const itemsLog: string[][] = [];

    const mgr = new DrawingsSyncManager({
      getDrawings: () => getDeferred.promise,
      putDrawings: async (instId, payload) => {
        putCalls.push({ instId, base_version: payload.base_version, ids: payload.drawings.map((d) => d.id) });
        return { version: payload.base_version + 1, drawings: payload.drawings };
      },
      onItems: (_key, items) => itemsLog.push(items.map((d) => d.id)),
      onLoadState: () => {},
      onToast: () => {},
    });

    mgr.activateSession("u1", 5, "csrf-1");

    // Draw fib-retracement while initial GET is still pending
    const fib = makeDrawing("fib-1", "fib-retracement");
    mgr.scheduleSave([fib]);

    // Release late empty GET (version 0, drawings [])
    getDeferred.resolve({ version: 0, drawings: [] });
    await vi.runAllTimersAsync();

    // Draw horizontal after GET resolved
    const horiz = makeDrawing("horiz-1", "horizontal");
    mgr.scheduleSave([fib, horiz]);
    await vi.advanceTimersByTimeAsync(850);

    expect(itemsLog[itemsLog.length - 1]).toEqual(["fib-1", "horiz-1"]);
    expect(putCalls.length).toBeGreaterThanOrEqual(1);
    expect(putCalls[putCalls.length - 1].ids).toEqual(["fib-1", "horiz-1"]);
    mgr.dispose();
  });

  it("serializes consecutive PUTs so second PUT sends version 1 instead of causing self-409", async () => {
    const put1 = deferred<DrawingsDocument>();
    const put2 = deferred<DrawingsDocument>();
    const putCalls: { base_version: number; ids: string[]; aborted: boolean }[] = [];
    let putIdx = 0;

    const mgr = new DrawingsSyncManager({
      getDrawings: async () => ({ version: 0, drawings: [] }),
      putDrawings: (_instId, payload, _csrf, signal) => {
        const idx = putIdx++;
        const entry = { base_version: payload.base_version, ids: payload.drawings.map((d) => d.id), aborted: false };
        signal?.addEventListener("abort", () => {
          entry.aborted = true;
        });
        putCalls.push(entry);
        return idx === 0 ? put1.promise : put2.promise;
      },
      onItems: () => {},
      onLoadState: () => {},
      onToast: () => {},
    });

    mgr.activateSession("u1", 5, "csrf-1");
    await vi.runAllTimersAsync();

    const d1 = makeDrawing("d1");
    mgr.scheduleSave([d1]);
    await vi.advanceTimersByTimeAsync(850);
    expect(putCalls).toHaveLength(1);
    expect(putCalls[0].base_version).toBe(0);

    // While PUT 1 is still in flight, user draws d2 and debounce fires
    const d2 = makeDrawing("d2", "horizontal");
    mgr.scheduleSave([d1, d2]);
    await vi.advanceTimersByTimeAsync(850);

    // Must NOT abort PUT 1 and must NOT send PUT 2 concurrently with stale version 0
    expect(putCalls[0].aborted).toBe(false);
    expect(putCalls).toHaveLength(1);

    // PUT 1 resolves with version 1; PUT 2 must automatically follow with base_version=1 and [d1, d2]
    put1.resolve({ version: 1, drawings: [d1] });
    await vi.advanceTimersByTimeAsync(10);

    expect(putCalls).toHaveLength(2);
    expect(putCalls[1].base_version).toBe(1);
    expect(putCalls[1].ids).toEqual(["d1", "d2"]);

    put2.resolve({ version: 2, drawings: [d1, d2] });
    await vi.advanceTimersByTimeAsync(10);
    mgr.dispose();
  });

  it("reports GET error with retry and never overwrites server drawings with empty PUT", async () => {
    let shouldFail = true;
    let putCalled = false;
    const loadStates: { loading: boolean; error: boolean }[] = [];
    const itemsByKey = new Map<string, string[]>();

    const mgr = new DrawingsSyncManager({
      getDrawings: async () => {
        if (shouldFail) throw new ApiError(500, { code: "internal_error", message: "fail", request_id: "req-1" });
        return { version: 3, drawings: [makeDrawing("srv-1")] };
      },
      putDrawings: async (_instId, payload) => {
        putCalled = true;
        return { version: 4, drawings: payload.drawings };
      },
      onItems: (key, items) => itemsByKey.set(key, items.map((d) => d.id)),
      onLoadState: (_key, st) => loadStates.push({ loading: st.loading, error: st.error }),
      onToast: () => {},
    });

    mgr.activateSession("u1", 5, "csrf-1");
    await vi.runAllTimersAsync();

    expect(loadStates[loadStates.length - 1]).toEqual({ loading: false, error: true });
    // Even if user draws while GET failed, PUT must not fire until GET succeeds
    mgr.scheduleSave([makeDrawing("local-1")]);
    await vi.advanceTimersByTimeAsync(900);
    expect(putCalled).toBe(false);

    // Retry succeeds -> merges server drawing with local draft and flushes PUT
    shouldFail = false;
    mgr.retryLoad();
    await vi.runAllTimersAsync();

    expect(loadStates[loadStates.length - 1]).toEqual({ loading: false, error: false });
    expect(itemsByKey.get("u1::5")).toEqual(["srv-1", "local-1"]);
    expect(putCalled).toBe(true);
    mgr.dispose();
  });

  it("flushes unsaved draft when switching instruments quickly in same account and isolates across accounts", async () => {
    const putByInst: { instId: number | string; ids: string[] }[] = [];
    const uiItems = new Map<string, string[]>();

    const mgr = new DrawingsSyncManager({
      getDrawings: async () => ({ version: 0, drawings: [] }),
      putDrawings: async (instId, payload) => {
        putByInst.push({ instId, ids: payload.drawings.map((d) => d.id) });
        return { version: payload.base_version + 1, drawings: payload.drawings };
      },
      onItems: (key, items) => uiItems.set(key, items.map((d) => d.id)),
      onLoadState: () => {},
      onToast: () => {},
    });

    mgr.activateSession("u1", 5, "csrf-1");
    await vi.runAllTimersAsync();

    // Draw on instrument 5 and switch immediately to instrument 1 before 800ms debounce
    mgr.scheduleSave([makeDrawing("xau-1")]);
    mgr.activateSession("u1", 1, "csrf-1");
    await vi.runAllTimersAsync();

    expect(putByInst.some((c) => c.instId === 5 && c.ids.join(",") === "xau-1")).toBe(true);
    expect(uiItems.get("u1::1")).toEqual([]);
    mgr.dispose();
  });

  it("reloads latest drawings on real 409 conflict", async () => {
    let getCount = 0;
    const toasts: string[] = [];
    let latestIds: string[] = [];

    const mgr = new DrawingsSyncManager({
      getDrawings: async () => {
        getCount += 1;
        if (getCount === 1) return { version: 0, drawings: [] };
        return { version: 9, drawings: [makeDrawing("other-session-1")] };
      },
      putDrawings: async () => {
        throw new ApiError(409, { code: "drawings_conflict", message: "conflict", request_id: "req-409" });
      },
      onItems: (_key, items) => {
        latestIds = items.map((d) => d.id);
      },
      onLoadState: () => {},
      onToast: (title) => toasts.push(title),
    });

    mgr.activateSession("u1", 5, "csrf-1");
    await vi.runAllTimersAsync();

    mgr.scheduleSave([makeDrawing("mine-1")]);
    await vi.advanceTimersByTimeAsync(850);

    expect(toasts).toContain("Bản vẽ đã thay đổi ở nơi khác");
    expect(latestIds).toEqual(["other-session-1"]);
    mgr.dispose();
  });

  it("BUG 28-F: reloads session A after A -> B -> A while initial GET A was pending, even when transport ignores AbortSignal", async () => {
    const getA1 = deferred<DrawingsDocument>();
    const getA2 = deferred<DrawingsDocument>();
    let getACount = 0;
    const putCalls: { instId: number | string; base_version: number; ids: string[] }[] = [];
    const itemsByKey = new Map<string, string[]>();

    const mgr = new DrawingsSyncManager({
      getDrawings: (instId) => {
        if (instId === 5) {
          getACount += 1;
          return getACount === 1 ? getA1.promise : getA2.promise;
        }
        return Promise.resolve({ version: 0, drawings: [] });
      },
      putDrawings: async (instId, payload) => {
        putCalls.push({ instId, base_version: payload.base_version, ids: payload.drawings.map((d) => d.id) });
        return { version: payload.base_version + 1, drawings: payload.drawings };
      },
      onItems: (key, items) => itemsByKey.set(key, items.map((d) => d.id)),
      onLoadState: () => {},
      onToast: () => {},
    });

    // Open A (XAUUSD = 5), draw fib while GET A #1 is pending
    mgr.activateSession("u1", 5, "csrf-1");
    const fib = makeDrawing("fib-1", "fib-retracement");
    mgr.scheduleSave([fib]);

    // Switch A -> B (BTCUSDT = 1) -> A (XAUUSD = 5)
    mgr.activateSession("u1", 1, "csrf-1");
    await vi.runAllTimersAsync();
    mgr.activateSession("u1", 5, "csrf-1");

    // Must have started GET A #2!
    expect(getACount).toBe(2);

    // Draw horizontal after returning to A
    const horiz = makeDrawing("horiz-1", "horizontal");
    mgr.scheduleSave([fib, horiz]);

    // Transport ignores AbortSignal and resolves old GET A #1 with stale empty/different data -> must be ignored!
    getA1.resolve({ version: 99, drawings: [makeDrawing("stale-1")] });
    await vi.runAllTimersAsync();
    expect(itemsByKey.get("u1::5")).toEqual(["fib-1", "horiz-1"]);

    // Resolve GET A #2 -> merges cleanly and flushes PUT with both drawings
    getA2.resolve({ version: 0, drawings: [] });
    await vi.runAllTimersAsync();

    expect(itemsByKey.get("u1::5")).toEqual(["fib-1", "horiz-1"]);
    expect(putCalls.some((p) => p.instId === 5 && p.base_version === 0 && p.ids.join(",") === "fib-1,horiz-1")).toBe(true);
    mgr.dispose();
  });

  it("BUG 28-G: refresh GET resolving before or after delete PUT never resurrects deleted drawing or regresses serverVersion", async () => {
    const fibA = makeDrawing("fib-a", "fib-retracement");
    const srvB = makeDrawing("srv-b", "horizontal");

    // Case 1: GET refresh resolves BEFORE delete PUT runs
    let getStep = 0;
    const refreshGet1 = deferred<DrawingsDocument>();
    const putCalls1: { base_version: number; ids: string[] }[] = [];
    const items1: string[][] = [];

    const mgr1 = new DrawingsSyncManager({
      getDrawings: () => {
        getStep += 1;
        if (getStep === 1) return Promise.resolve({ version: 1, drawings: [fibA] });
        if (getStep === 2) return Promise.resolve({ version: 0, drawings: [] }); // inst B
        return refreshGet1.promise; // refresh GET on A
      },
      putDrawings: async (_id, payload) => {
        putCalls1.push({ base_version: payload.base_version, ids: payload.drawings.map((d) => d.id) });
        return { version: payload.base_version + 1, drawings: payload.drawings };
      },
      onItems: (key, items) => {
        if (key === "u1::5") items1.push(items.map((d) => d.id));
      },
      onLoadState: () => {},
      onToast: () => {},
    });

    mgr1.activateSession("u1", 5, "csrf-1");
    await vi.runAllTimersAsync();
    mgr1.activateSession("u1", 1, "csrf-1");
    await vi.runAllTimersAsync();
    mgr1.activateSession("u1", 5, "csrf-1");

    // Delete fibA while refresh GET is pending
    mgr1.scheduleSave([]);
    // Refresh GET resolves with version 1 [fibA, srvB] (srvB is an untouched server drawing)
    refreshGet1.resolve({ version: 1, drawings: [fibA, srvB] });
    await vi.runAllTimersAsync();

    // fibA must NOT be resurrected; srvB is preserved; PUT sends base_version=1 without fibA
    expect(items1[items1.length - 1]).toEqual(["srv-b"]);
    expect(putCalls1[putCalls1.length - 1]).toEqual({ base_version: 1, ids: ["srv-b"] });
    mgr1.dispose();

    // Case 2: Delete PUT succeeds (version 1 -> 2) BEFORE stale refresh GET (version 1) resolves
    let getStep2 = 0;
    const refreshGet2 = deferred<DrawingsDocument>();
    const putCalls2: { base_version: number; ids: string[] }[] = [];
    const items2: string[][] = [];

    const mgr2 = new DrawingsSyncManager({
      getDrawings: () => {
        getStep2 += 1;
        if (getStep2 === 1) return Promise.resolve({ version: 1, drawings: [fibA] });
        if (getStep2 === 2) return Promise.resolve({ version: 0, drawings: [] });
        return refreshGet2.promise;
      },
      putDrawings: async (_id, payload) => {
        putCalls2.push({ base_version: payload.base_version, ids: payload.drawings.map((d) => d.id) });
        return { version: payload.base_version + 1, drawings: payload.drawings };
      },
      onItems: (key, items) => {
        if (key === "u1::5") items2.push(items.map((d) => d.id));
      },
      onLoadState: () => {},
      onToast: () => {},
    });

    mgr2.activateSession("u1", 5, "csrf-1");
    await vi.runAllTimersAsync();
    mgr2.activateSession("u1", 1, "csrf-1");
    await vi.runAllTimersAsync();
    mgr2.activateSession("u1", 5, "csrf-1");

    // Delete fibA and let 800ms PUT complete (serverVersion becomes 2)
    mgr2.scheduleSave([]);
    await vi.advanceTimersByTimeAsync(850);
    expect(putCalls2).toEqual([{ base_version: 1, ids: [] }]);

    // Now stale refresh GET (version 1) resolves -> must NOT resurrect fibA or regress serverVersion to 1
    refreshGet2.resolve({ version: 1, drawings: [fibA] });
    await vi.runAllTimersAsync();

    expect(items2[items2.length - 1]).toEqual([]);
    // Next edit must send base_version=2, not 1
    mgr2.scheduleSave([srvB]);
    await vi.advanceTimersByTimeAsync(850);
    expect(putCalls2[1]).toEqual({ base_version: 2, ids: ["srv-b"] });
    mgr2.dispose();
  });

  it("BUG 28-H: treats newer server version on refresh GET during local edit as conflict instead of overwriting other session", async () => {
    const drawA = { ...makeDrawing("A", "horizontal"), points: [{ t: 1_765_500_000_000, p: 10 }] };
    const drawB = { ...makeDrawing("B", "horizontal"), points: [{ t: 1_765_500_000_000, p: 20 }] };
    const drawB99 = { ...makeDrawing("B", "horizontal"), points: [{ t: 1_765_500_000_000, p: 99 }] };
    const drawC = { ...makeDrawing("C", "horizontal"), points: [{ t: 1_765_500_000_000, p: 30 }] };

    // Case 1: Server v1 has A=10, B=20. Other session edits B=99 (v2). Local deletes A while refresh GET is pending.
    let getStep1 = 0;
    const refresh1 = deferred<DrawingsDocument>();
    const putCalls1: { base_version: number; drawings: Drawing[] }[] = [];
    const toasts1: string[] = [];
    let latestItems1: Drawing[] = [];

    const mgr1 = new DrawingsSyncManager({
      getDrawings: () => {
        getStep1 += 1;
        if (getStep1 === 1) return Promise.resolve({ version: 1, drawings: [drawA, drawB] });
        if (getStep1 === 2) return Promise.resolve({ version: 0, drawings: [] });
        return refresh1.promise;
      },
      putDrawings: async (_id, payload) => {
        putCalls1.push({ base_version: payload.base_version, drawings: payload.drawings });
        return { version: payload.base_version + 1, drawings: payload.drawings };
      },
      onItems: (key, items) => {
        if (key === "u1::5") latestItems1 = items;
      },
      onLoadState: () => {},
      onToast: (title) => toasts1.push(title),
    });

    mgr1.activateSession("u1", 5, "csrf-1");
    await vi.runAllTimersAsync();
    mgr1.activateSession("u1", 1, "csrf-1");
    await vi.runAllTimersAsync();
    mgr1.activateSession("u1", 5, "csrf-1");

    // Local deletes A (keeps B=20) while refresh GET is pending
    mgr1.scheduleSave([drawB]);
    // Refresh GET returns v2 with A=10, B=99
    refresh1.resolve({ version: 2, drawings: [drawA, drawB99] });
    await vi.runAllTimersAsync();

    // Must NOT send PUT overwriting B=99 with B=20! Must adopt server v2 & warn user.
    expect(putCalls1).toHaveLength(0);
    expect(toasts1).toContain("Bản vẽ đã thay đổi ở nơi khác");
    expect(latestItems1.map((d) => `${d.id}=${d.points[0].p}`)).toEqual(["A=10", "B=99"]);

    // Subsequent edit must use base_version=2
    mgr1.scheduleSave([drawA, drawB99, drawC]);
    await vi.advanceTimersByTimeAsync(850);
    expect(putCalls1).toHaveLength(1);
    expect(putCalls1[0].base_version).toBe(2);
    mgr1.dispose();

    // Case 2: Other session deleted B (v2 has only A=10). Local keeps/edits B while refresh GET is pending.
    let getStep2 = 0;
    const refresh2 = deferred<DrawingsDocument>();
    const putCalls2: { base_version: number; drawings: Drawing[] }[] = [];
    const toasts2: string[] = [];
    let latestItems2: Drawing[] = [];

    const mgr2 = new DrawingsSyncManager({
      getDrawings: () => {
        getStep2 += 1;
        if (getStep2 === 1) return Promise.resolve({ version: 1, drawings: [drawA, drawB] });
        if (getStep2 === 2) return Promise.resolve({ version: 0, drawings: [] });
        return refresh2.promise;
      },
      putDrawings: async (_id, payload) => {
        putCalls2.push({ base_version: payload.base_version, drawings: payload.drawings });
        return { version: payload.base_version + 1, drawings: payload.drawings };
      },
      onItems: (key, items) => {
        if (key === "u1::5") latestItems2 = items;
      },
      onLoadState: () => {},
      onToast: (title) => toasts2.push(title),
    });

    mgr2.activateSession("u1", 5, "csrf-1");
    await vi.runAllTimersAsync();
    mgr2.activateSession("u1", 1, "csrf-1");
    await vi.runAllTimersAsync();
    mgr2.activateSession("u1", 5, "csrf-1");

    // Local edits A=10 and keeps B=20 while refresh GET is pending
    mgr2.scheduleSave([drawA, drawB, drawC]);
    // Refresh GET returns v2 with only A=10 (B was deleted by other session)
    refresh2.resolve({ version: 2, drawings: [drawA] });
    await vi.runAllTimersAsync();

    // Must NOT resurrect B via PUT; adopts server v2 [A=10] and warns user
    expect(putCalls2).toHaveLength(0);
    expect(toasts2).toContain("Bản vẽ đã thay đổi ở nơi khác");
    expect(latestItems2.map((d) => d.id)).toEqual(["A"]);
    mgr2.dispose();
  });
});
