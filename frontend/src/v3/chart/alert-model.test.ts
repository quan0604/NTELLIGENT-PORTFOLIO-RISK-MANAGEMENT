import { describe, expect, it, vi } from "vitest";
import type { PriceAlert } from "../../api/workspace";
import type { QuoteEvent } from "../../v2/workspace/live-model";
import {
  AlertSyncGate,
  AlertTriggerTracker,
  QuotePriceTracker,
  diffTriggeredAlerts,
  directionLabel,
  emailStatusLabel,
  filterChartAlerts,
  shouldRefreshOnQuote,
  submitAlertWithSessionGuard,
  suggestAlertPrice,
  suggestSeriesAlertPrice,
} from "./alert-model";

function makeAlert(overrides: Partial<PriceAlert> = {}): PriceAlert {
  return {
    id: 1,
    instrument_id: 5,
    symbol: "XAUUSD",
    source: "simulated",
    direction: "cross_up",
    status: "active",
    target_price: "3050.00",
    created_at: "2026-12-12T09:00:00Z",
    triggered_at: null,
    triggered_price: null,
    email_status: null,
    ...overrides,
  };
}

function makeQuote(overrides: Partial<QuoteEvent> = {}): QuoteEvent {
  return {
    id: 5,
    symbol: "XAUUSD",
    source: "simulated",
    price: "3055.00",
    day_change_pct: "0.50",
    state: "live",
    ts: 1_765_530_000,
    ...overrides,
  };
}

describe("alert-model", () => {
  it("maps all directionLabel branches", () => {
    expect(directionLabel("cross_up")).toBe("cắt lên");
    expect(directionLabel("cross_down")).toBe("cắt xuống");
    expect(directionLabel("other" as PriceAlert["direction"])).toBe("other");
  });

  it("maps all emailStatusLabel branches", () => {
    expect(emailStatusLabel("sent")).toBe("Đã gửi email");
    expect(emailStatusLabel("failed")).toBe("Gửi email lỗi");
    expect(emailStatusLabel("skipped")).toBe("Đã bỏ qua");
    expect(emailStatusLabel("pending")).toBe("Đang gửi");
    expect(emailStatusLabel(null)).toBe("Đang gửi");
  });

  it("computes Alt+A price from cursor when valid, else 0.3% above last price, or null when missing", () => {
    expect(
      suggestAlertPrice({ cursorPrice: 3045.678, lastPrice: 3032.5, priceDigits: 2 }),
    ).toBe("3045.68");

    expect(
      suggestAlertPrice({ cursorPrice: null, lastPrice: 3000, priceDigits: 2 }),
    ).toBe("3009.00");

    expect(
      suggestAlertPrice({ cursorPrice: null, lastPrice: null, priceDigits: 2 }),
    ).toBeNull();

    expect(
      suggestAlertPrice({ cursorPrice: 0, lastPrice: 0, priceDigits: 2 }),
    ).toBeNull();
  });

  it("filters chart alerts strictly by instrument_id, actual source (never null), and active status", () => {
    const alerts = [
      makeAlert({ id: 1, instrument_id: 5, source: "simulated", status: "active" }),
      makeAlert({ id: 2, instrument_id: 5, source: "binance_spot", status: "active" }),
      makeAlert({ id: 3, instrument_id: 1, source: "simulated", status: "active" }),
      makeAlert({ id: 4, instrument_id: 5, source: "simulated", status: "cancelled" }),
    ];
    expect(filterChartAlerts(alerts, 5, "simulated").map((a) => a.id)).toEqual([1]);
    expect(filterChartAlerts(alerts, 5, "binance_spot").map((a) => a.id)).toEqual([2]);
    // Khi seriesSource === null (chưa xác định nguồn thực tế), không được vẽ cảnh báo
    expect(filterChartAlerts(alerts, 5, null)).toEqual([]);
    expect(filterChartAlerts(alerts, null, "simulated")).toEqual([]);
  });

  it("detects quote crossing only when instrument_id and source match", () => {
    const alerts = [
      makeAlert({ id: 1, instrument_id: 5, source: "simulated", direction: "cross_up", target_price: "3050.00" }),
      makeAlert({ id: 2, instrument_id: 5, source: "simulated", direction: "cross_down", target_price: "3000.00" }),
    ];

    expect(shouldRefreshOnQuote(alerts, makeQuote({ price: "3051.00" }), 3049)).toBe(true);
    expect(shouldRefreshOnQuote(alerts, makeQuote({ price: "3040.00" }), 3035)).toBe(false);
    expect(shouldRefreshOnQuote(alerts, makeQuote({ price: "2999.00" }), 3001)).toBe(true);
    // Sai nguồn không kích hoạt làm mới
    expect(shouldRefreshOnQuote(alerts, makeQuote({ source: "binance_spot", price: "3051.00" }), 3049)).toBe(false);
    // Sai mã không kích hoạt làm mới
    expect(shouldRefreshOnQuote(alerts, makeQuote({ id: 99, price: "3051.00" }), 3049)).toBe(false);
    // Giá không hợp lệ
    expect(shouldRefreshOnQuote(alerts, makeQuote({ price: "0" }), 3049)).toBe(false);
  });

  it("deduplicates triggered alert toasts across polling and SSE replays", () => {
    const seen = new Set<number>();
    const prev = [makeAlert({ id: 10, target_price: "3050.00" })];
    const next: PriceAlert[] = [];
    const log = [
      makeAlert({
        id: 10,
        status: "triggered",
        triggered_price: "3051.20",
        triggered_at: "2026-12-12T10:00:00Z",
        email_status: "sent",
      }),
    ];

    const first = diffTriggeredAlerts(prev, next, log, seen);
    expect(first.map((a) => a.id)).toEqual([10]);

    // Lần poll/replay tiếp theo không phát lại toast cho id 10
    const second = diffTriggeredAlerts(prev, next, log, seen);
    expect(second).toEqual([]);
  });

  it("serializes/gates refresh generations so stale refresh cannot resurrect cancelled alert, delete created alert, or overwrite newer refresh", () => {
    const gate = new AlertSyncGate();
    const r1 = gate.beginRefresh("user-a");
    // Trong lúc R1 đang chạy, người dùng hủy hoặc tạo cảnh báo rồi R2 chạy xong trước
    gate.noteMutation("user-a");
    const r2 = gate.beginRefresh("user-a");
    expect(gate.canApply(r2)).toBe(true);
    gate.markApplied(r2);

    // R1 nhả về muộn sau khi R2 đã xong -> phải bị loại bỏ
    expect(gate.canApply(r1)).toBe(false);

    // Nếu R3 được yêu cầu trong lúc R2 đang chạy (chưa markApplied), R3 không bị mất
    const r3 = gate.beginRefresh("user-a");
    expect(gate.canApply(r3)).toBe(true);
    expect(gate.canApply(r2)).toBe(false);

    // Đổi tài khoản -> mọi request của user-a đều vô hiệu
    gate.reset("user-b");
    expect(gate.canApply(r3)).toBe(false);

    // Unmount / rời #/bieu-do trong lúc quote-crossing refresh đang chạy -> invalidate vô hiệu hóa request đang chờ
    const r4 = gate.beginRefresh("user-b");
    gate.invalidate();
    expect(gate.canApply(r4)).toBe(false);
  });

  it("rejects delivered stale GET payload after cancel+create+newer GET even when transport does not abort", async () => {
    const gate = new AlertSyncGate();
    let state = [makeAlert({ id: 201, target_price: "3080.00" })];

    let resolveGet1!: (items: PriceAlert[]) => void;
    const get1Promise = new Promise<PriceAlert[]>((resolve) => {
      resolveGet1 = resolve;
    });

    const t1 = gate.beginRefresh("u-a");
    const applyGet1 = get1Promise.then((items) => {
      if (gate.canApply(t1)) {
        gate.markApplied(t1);
        state = items;
      }
    });

    // Hủy 201 và tạo 202 trong lúc GET #1 đang bị giữ
    gate.noteMutation("u-a");
    state = state.filter((a) => a.id !== 201);
    const created202 = makeAlert({ id: 202, target_price: "3085.00" });
    gate.noteMutation("u-a");
    state = [created202, ...state];

    // GET #2 hoàn tất trước với [202]
    const t2 = gate.beginRefresh("u-a");
    if (gate.canApply(t2)) {
      gate.markApplied(t2);
      state = [created202];
    }

    // Nhả GET #1 mang payload cũ [201] (transport không abort) -> không được ghi đè state [202]
    resolveGet1([makeAlert({ id: 201, target_price: "3080.00" })]);
    await applyGet1;

    expect(state.map((a) => a.id)).toEqual([202]);
  });

  it("preserves trigger notification when alert disappears from active while /log fails, then emits once when /log succeeds", () => {
    const tracker = new AlertTriggerTracker();
    tracker.seedActive([makeAlert({ id: 10 }), makeAlert({ id: 11 })]);

    // Người dùng tự hủy alert 11 -> không bao giờ phát toast kích hoạt
    tracker.noteLocalCancel(11);

    // Lần refresh 1: active mất cả 10 và 11, nhưng /log lỗi (null)
    const first = tracker.reconcile([], null);
    expect(first).toEqual([]);

    // Lần refresh 2: /log thành công và có bản ghi triggered cho id 10
    const log10 = makeAlert({
      id: 10,
      status: "triggered",
      triggered_price: "3052.00",
      triggered_at: "2026-12-12T10:01:00Z",
      email_status: "sent",
    });
    const second = tracker.reconcile([], [log10]);
    expect(second.map((a) => a.id)).toEqual([10]);

    // Lần refresh 3: không lặp toast
    const third = tracker.reconcile([], [log10]);
    expect(third).toEqual([]);
  });

  it("retains pending trigger across staggered active->log 200 responses and evicts cancelled-elsewhere alerts after bounded polls", () => {
    const tracker = new AlertTriggerTracker();
    // Lượt 1: active có alert 10 và alert 20
    tracker.seedActive([makeAlert({ id: 10 }), makeAlert({ id: 20 })]);

    // Lượt 2: active không còn 10 và 20; log trả 200 nhưng chưa có 10
    expect(tracker.reconcile([], [], 1_000)).toEqual([]);

    // Lượt 3: active vẫn không có 10; log trả triggered alert 10 -> đúng 1 toast
    const log10 = makeAlert({
      id: 10,
      status: "triggered",
      triggered_price: "3052.00",
      triggered_at: "2026-12-12T10:01:00Z",
      email_status: "sent",
    });
    expect(tracker.reconcile([], [log10], 2_000).map((a) => a.id)).toEqual([10]);

    // Lượt 4: polling lại -> không phát lặp
    expect(tracker.reconcile([], [log10], 3_000)).toEqual([]);

    // Alert 20 bị hủy từ nơi khác (không bao giờ vào log): sau khi đủ cả số lượt (>=3) VÀ TTL (>=60s) mới bị loại
    for (let i = 0; i < 5; i += 1) {
      expect(tracker.reconcile([], [log10], 10_000 + i * 1_000)).toEqual([]);
    }
    // Sau 60s (từ t=1_000 -> t=75_000) và >=3 lượt -> đã bị loại
    expect(tracker.reconcile([], [log10], 75_000)).toEqual([]);
    expect(tracker.reconcile([], [log10, makeAlert({ id: 20, status: "triggered" })], 76_000)).toEqual([]);
  });

  it("does not drop pending trigger when many rapid empty /log refreshes occur within a few seconds before triggered arrives", () => {
    const tracker = new AlertTriggerTracker();
    tracker.seedActive([makeAlert({ id: 30 })]);

    // 10 lượt refresh liên tiếp diễn ra trong 2 giây (mỗi lượt cách 200ms) đều trả log rỗng
    for (let i = 0; i < 10; i += 1) {
      expect(tracker.reconcile([], [], 1_000 + i * 200)).toEqual([]);
    }

    // Sau 3 giây, log trả triggered cho id 30 -> vẫn phải phát đúng 1 toast!
    const log30 = makeAlert({
      id: 30,
      status: "triggered",
      triggered_price: "3055.00",
      triggered_at: "2026-12-12T10:02:00Z",
      email_status: "sent",
    });
    expect(tracker.reconcile([], [log30], 4_000).map((a) => a.id)).toEqual([30]);
    expect(tracker.reconcile([], [log30], 5_000)).toEqual([]);
  });

  it("bounds pendingTriggerIds memory to MAX_PENDING_ENTRIES without crashing", () => {
    const tracker = new AlertTriggerTracker();
    const many = Array.from({ length: 250 }, (_, i) => makeAlert({ id: 1000 + i }));
    tracker.seedActive(many);
    tracker.reconcile([], [], 1_000);
    expect(tracker.pendingCount()).toBeLessThanOrEqual(200);
  });

  it("isolates previous quote prices by (instrument_id, source) and ignores down/stale quotes", () => {
    const tracker = new QuotePriceTracker();
    const alerts = [
      makeAlert({ id: 1, instrument_id: 5, source: "simulated", direction: "cross_up", target_price: "3050.00" }),
    ];

    // Quote sai nguồn (binance_spot) giá 3040 đến trước quote đúng nguồn (simulated) giá 3060
    const wrongSource = makeQuote({ id: 5, source: "binance_spot", price: "3040.00", state: "live" });
    expect(tracker.checkAndRecord(alerts, wrongSource)).toBe(false);

    // Quote simulated đầu tiên giá 3045 -> không dùng 3040 của binance_spot
    const simLow = makeQuote({ id: 5, source: "simulated", price: "3045.00", state: "simulated" });
    expect(tracker.checkAndRecord(alerts, simLow)).toBe(false);

    // Quote simulated tiếp theo cắt lên 3051 -> phát hiện cắt mức
    const simCross = makeQuote({ id: 5, source: "simulated", price: "3051.00", state: "simulated" });
    expect(tracker.checkAndRecord(alerts, simCross)).toBe(true);

    // Quote trạng thái down/stale bị bỏ qua
    const downQuote = makeQuote({ id: 5, source: "simulated", price: "3055.00", state: "down" });
    expect(tracker.checkAndRecord(alerts, downQuote)).toBe(false);

    // Đổi tài khoản/nguồn -> dọn sạch mốc giá cũ
    tracker.clear();
    expect(tracker.getPrevPrice(5, "simulated")).toBeNull();
  });

  it("does not use mismatched-source quote or fallback instrument source when seriesSource is null or differs", () => {
    const wrongQuote = makeQuote({ id: 5, source: "binance_spot", price: "9999.00", state: "live" });
    // seriesSource === null và không có bar -> trả null, không dùng quote hay instrument.last
    expect(
      suggestSeriesAlertPrice({
        cursorPrice: null,
        lastBarClose: null,
        seriesSource: null,
        instrumentSource: "simulated",
        instrumentLast: "3032.50",
        quote: wrongQuote,
        priceDigits: 2,
      }),
    ).toBeNull();

    // seriesSource === "simulated" nhưng quote là "binance_spot" và không có nến/quote khớp nguồn:
    // KHÔNG được dùng instrumentLast kể cả khi instrumentSource === seriesSource!
    expect(
      suggestSeriesAlertPrice({
        cursorPrice: null,
        lastBarClose: null,
        seriesSource: "simulated",
        instrumentSource: "simulated",
        instrumentLast: "3000.00",
        quote: wrongQuote,
        priceDigits: 2,
      }),
    ).toBeNull();

    // Chỉ khi có quote khớp đúng nguồn (simulated) và trạng thái hợp lệ mới gợi ý giá từ quote
    const simQuote = makeQuote({ id: 5, source: "simulated", price: "3000.00", state: "simulated" });
    expect(
      suggestSeriesAlertPrice({
        cursorPrice: null,
        lastBarClose: null,
        seriesSource: "simulated",
        instrumentSource: "binance_spot",
        instrumentLast: "9999.00",
        quote: simQuote,
        priceDigits: 2,
      }),
    ).toBe("3009.00");
  });

  it("ignores late createPriceAlert resolution after session/drawer token changes", async () => {
    let resolveCreate!: (val: PriceAlert) => void;
    const pending = new Promise<PriceAlert>((resolve) => {
      resolveCreate = resolve;
    });
    let activeToken = 1;
    const onCreated = vi.fn();
    const onClose = vi.fn();

    const submitPromise = submitAlertWithSessionGuard({
      run: () => pending,
      captureToken: () => activeToken,
      isTokenCurrent: (t) => t === activeToken,
      onSuccess: (created) => {
        onCreated(created);
        onClose();
      },
      onError: () => {},
      onFinally: () => {},
    });

    // Đổi tài khoản / đóng mở drawer trước khi request hoàn tất
    activeToken = 2;
    resolveCreate(makeAlert({ id: 99 }));
    await submitPromise;

    expect(onCreated).not.toHaveBeenCalled();
    expect(onClose).not.toHaveBeenCalled();
  });
});
