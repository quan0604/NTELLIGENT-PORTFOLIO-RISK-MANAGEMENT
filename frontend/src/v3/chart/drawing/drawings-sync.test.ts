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
});
