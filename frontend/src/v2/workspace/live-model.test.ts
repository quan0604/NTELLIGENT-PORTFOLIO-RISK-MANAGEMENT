import { describe, expect, it } from "vitest";
import type { InstrumentBar } from "../../api/workspace";
import {
  GenerationGate,
  STREAM_WATCH_LIMIT,
  applyBar,
  applyQuote,
  badgeLabel,
  buildStreamUrl,
  canResync,
  mergeHistory,
  pickBadge,
  planRender,
  staleState,
  withFlash,
  type BadgeInput,
  type BarEvent,
  type QuoteEvent,
  type StreamKey,
  type WatchRow,
} from "./live-model";

const KEY: StreamKey = { id: "1", interval: "5m" };
const NOW = 1_765_500_100_000;

function bar(open_time: number, close: string, source = "binance_spot"): InstrumentBar {
  return { open_time, open: "100", high: "110", low: "90", close, volume: "5", source };
}

function barEvent(open_time: number, close: string, overrides: Partial<BarEvent> = {}): BarEvent {
  return { ...bar(open_time, close), id: 1, interval: "5m", ...overrides };
}

function row(id: number, overrides: Partial<WatchRow> = {}): WatchRow {
  return {
    id,
    symbol: `SYM${id}`,
    name: `Mã ${id}`,
    kind: "crypto",
    source: "binance_spot",
    quote_currency: "USDT",
    price_decimals: 2,
    sort_order: id,
    asset_id: null,
    is_live: true,
    last: "100",
    day_change_pct: "1.00",
    flagged: false,
    ...overrides,
  };
}

function quote(overrides: Partial<QuoteEvent> = {}): QuoteEvent {
  return {
    id: 1,
    symbol: "SYM1",
    price: "101",
    ts: 1_765_500_001,
    state: "live",
    source: "binance_spot",
    day_change_pct: "1.25",
    ...overrides,
  };
}

function badge(overrides: Partial<BadgeInput> = {}) {
  return pickBadge({
    connection: "open",
    status: { mode: "live", state: "live", updated_at: 1_765_500_100 },
    quote: { state: "live", source: "binance_spot", at: NOW - 1000 },
    seriesSource: "binance_spot",
    now: NOW,
    staleMs: 20_000,
    ...overrides,
  });
}

describe("applyBar: ba nhánh theo open_time", () => {
  it("cùng open_time với nến cuối thì thay nến cuối và giữ nguyên các nến trước", () => {
    const bars = [bar(100, "1"), bar(200, "2")];
    const next = applyBar(bars, barEvent(200, "9"), KEY);
    expect(next).toEqual([bar(100, "1"), bar(200, "9")]);
    expect(next[0]).toBe(bars[0]);
    expect(bars[1].close).toBe("2");
  });

  it("mới hơn nến cuối thì thêm vào cuối", () => {
    const next = applyBar([bar(100, "1"), bar(200, "2")], barEvent(300, "3"), KEY);
    expect(next.map((item) => item.open_time)).toEqual([100, 200, 300]);
    expect(next[2].close).toBe("3");
  });

  it("cũ hơn nến cuối thì bỏ và trả đúng mảng cũ", () => {
    const bars = [bar(100, "1"), bar(200, "2")];
    expect(applyBar(bars, barEvent(150, "7"), KEY)).toBe(bars);
  });

  it("mảng rỗng thì nến đầu tiên được thêm", () => {
    expect(applyBar([], barEvent(100, "1"), KEY)).toEqual([bar(100, "1")]);
  });

  it("nến lưu vào mảng chỉ gồm các trường OHLCV, open_time và nguồn", () => {
    const [saved] = applyBar([], barEvent(100, "1"), KEY);
    expect(Object.keys(saved).sort()).toEqual(["close", "high", "low", "open", "open_time", "source", "volume"]);
  });
});

describe("applyBar: kiểm khóa", () => {
  it("sai mã thì bỏ và trả cùng mảng", () => {
    const bars = [bar(100, "1")];
    expect(applyBar(bars, barEvent(200, "5", { id: 2 }), KEY)).toBe(bars);
  });

  it("sai khung thì bỏ và trả cùng mảng", () => {
    const bars = [bar(100, "1")];
    expect(applyBar(bars, barEvent(200, "5", { interval: "1h" }), KEY)).toBe(bars);
  });
});

describe("applyQuote: giá và chiều nháy", () => {
  it("giá tăng thì nháy lên và cập nhật last, phần trăm trong ngày", () => {
    const result = applyQuote([row(1, { last: "100" })], quote({ price: "101", day_change_pct: "1.25" }));
    expect(result.flash).toBe("up");
    expect(result.rows[0].last).toBe("101");
    expect(result.rows[0].day_change_pct).toBe("1.25");
  });

  it("giá giảm thì nháy xuống", () => {
    const result = applyQuote([row(1, { last: "100" })], quote({ price: "99.5" }));
    expect(result.flash).toBe("down");
    expect(result.rows[0].last).toBe("99.5");
  });

  it("giá bằng nhau thì không nháy, dù phần trăm đổi", () => {
    const result = applyQuote([row(1, { last: "100", day_change_pct: "1.00" })], quote({ price: "100", day_change_pct: "1.10" }));
    expect(result.flash).toBeNull();
    expect(result.rows[0].day_change_pct).toBe("1.10");
  });

  it("không đụng cờ yêu thích", () => {
    const result = applyQuote([row(1, { flagged: true })], quote({ price: "102" }));
    expect(result.rows[0].flagged).toBe(true);
  });

  it("chưa có giá trước (last null) thì không nháy nhưng vẫn ghi giá", () => {
    const result = applyQuote([row(1, { last: null })], quote({ price: "101" }));
    expect(result.flash).toBeNull();
    expect(result.rows[0].last).toBe("101");
  });

  it("mã không có trong danh mục thì trả cùng mảng và không nháy", () => {
    const rows = [row(1)];
    const result = applyQuote(rows, quote({ id: 9, price: "5" }));
    expect(result.rows).toBe(rows);
    expect(result.flash).toBeNull();
  });
});

describe("withFlash: dấu nháy theo từng mã", () => {
  it("chỉ đổi đúng mã và tăng seq mỗi lần nháy để hoạt ảnh chạy lại", () => {
    const rows = [row(1), row(2, { flash: { dir: "down", seq: 4 } })];
    const once = withFlash(rows, 2, "up");
    expect(once[1].flash).toEqual({ dir: "up", seq: 5 });
    expect(once[0]).toBe(rows[0]);
    expect(withFlash(once, 1, "down")[0].flash).toEqual({ dir: "down", seq: 1 });
  });
});

describe("staleState: ngưỡng trễ", () => {
  it("đúng ngưỡng vẫn là live, quá ngưỡng một mili giây là stale", () => {
    expect(staleState(1000, 21_000, 20_000)).toBe("live");
    expect(staleState(1000, 21_001, 20_000)).toBe("stale");
  });
});

describe("pickBadge: nhãn huy hiệu theo mã đang xem", () => {
  it("quote live gần đây, nguồn thật, feed live thì Trực tiếp", () => {
    expect(badge()).toBe("live");
  });

  it("feed ở chế độ mô phỏng thì Mô phỏng", () => {
    expect(badge({ status: { mode: "simulated", state: "simulated", updated_at: null } })).toBe("simulated");
  });

  it("quote ở trạng thái simulated, nguồn simulated, hoặc chuỗi nến simulated đều là Mô phỏng", () => {
    expect(badge({ quote: { state: "simulated", source: "binance_spot", at: NOW } })).toBe("simulated");
    expect(badge({ quote: { state: "live", source: "simulated", at: NOW } })).toBe("simulated");
    expect(badge({ seriesSource: "simulated" })).toBe("simulated");
  });

  it("đang nối lại thì ưu tiên hơn trạng thái quote cũ", () => {
    expect(badge({ connection: "reconnecting" })).toBe("reconnecting");
  });

  it("lỗi kết nối hiện Đang nối lại… ngay cả với mã đang mô phỏng", () => {
    const simulatedStatus = { mode: "simulated" as const, state: "simulated" as const, updated_at: null };
    expect(badge({ connection: "reconnecting", status: simulatedStatus })).toBe("reconnecting");
    expect(badge({ connection: "reconnecting", quote: { state: "simulated", source: "binance_spot", at: NOW } })).toBe("reconnecting");
    expect(badge({ connection: "reconnecting", seriesSource: "simulated" })).toBe("reconnecting");
  });

  it("đang kết nối lần đầu, chưa có quote, mà nguồn đã là mô phỏng thì vẫn Mô phỏng", () => {
    expect(badge({ connection: "connecting", quote: null, seriesSource: "simulated", status: null })).toBe("simulated");
    expect(badge({ connection: "connecting", quote: null, status: { mode: "simulated", state: "simulated", updated_at: null } })).toBe("simulated");
  });

  it("quote down thì Mất kết nối, quote stale thì Trễ", () => {
    expect(badge({ quote: { state: "down", source: "binance_spot", at: NOW } })).toBe("down");
    expect(badge({ quote: { state: "stale", source: "binance_spot", at: NOW } })).toBe("stale");
  });

  it("quá 20 giây không có quote của mã đang xem thì không còn Trực tiếp", () => {
    expect(badge({ quote: { state: "live", source: "binance_spot", at: NOW - 20_000 } })).toBe("live");
    expect(badge({ quote: { state: "live", source: "binance_spot", at: NOW - 20_001 } })).toBe("stale");
  });

  it("trạng thái tổng live nhưng chưa có quote của mã đang xem thì không Trực tiếp", () => {
    expect(badge({ quote: null })).toBe("stale");
  });

  it("feed down khi chưa có quote của mã thì Mất kết nối", () => {
    expect(badge({ quote: null, status: { mode: "live", state: "down", updated_at: null } })).toBe("down");
  });

  it("mô phỏng rồi phục hồi thì quay về Trực tiếp", () => {
    expect(badge({ status: { mode: "simulated", state: "simulated", updated_at: null } })).toBe("simulated");
    expect(badge()).toBe("live");
  });

  it("nhãn tiếng Việt đúng chữ", () => {
    expect(badgeLabel("live")).toBe("Trực tiếp");
    expect(badgeLabel("stale")).toBe("Trễ");
    expect(badgeLabel("down")).toBe("Mất kết nối");
    expect(badgeLabel("simulated")).toBe("Mô phỏng");
    expect(badgeLabel("reconnecting")).toBe("Đang nối lại…");
  });
});

describe("mergeHistory: REST và SSE", () => {
  it("phản hồi REST cũ không đè nến SSE mới hơn vừa nhận", () => {
    const fetched = [bar(100, "1"), bar(200, "2")];
    const live = [bar(200, "9")];
    expect(mergeHistory(fetched, live)).toEqual([bar(100, "1"), bar(200, "9")]);
  });

  it("nến SSE mới hơn phản hồi REST được bổ sung vào sau, giữ thứ tự thời gian", () => {
    const merged = mergeHistory([bar(100, "1"), bar(200, "2")], [bar(300, "3")]);
    expect(merged.map((item) => item.open_time)).toEqual([100, 200, 300]);
  });

  it("không có nến SSE thì trả đúng lịch sử REST", () => {
    const fetched = [bar(100, "1"), bar(200, "2")];
    expect(mergeHistory(fetched, [])).toEqual(fetched);
  });
});

describe("planRender: update hay setData", () => {
  it("cùng mảng thì không làm gì", () => {
    const bars = [bar(100, "1")];
    expect(planRender(bars, bars)).toEqual({ mode: "none" });
  });

  it("nến cuối thay đổi, cùng độ dài thì update từ nến cuối", () => {
    const prev = [bar(100, "1"), bar(200, "2")];
    expect(planRender(prev, [bar(100, "1"), bar(200, "9")])).toEqual({ mode: "update", from: 1 });
  });

  it("thêm một nến mới thì update từ nến cuối cũ (cả nến cũ đã khép và nến mới)", () => {
    const prev = [bar(100, "1"), bar(200, "2")];
    expect(planRender(prev, [bar(100, "1"), bar(200, "2"), bar(300, "3")])).toEqual({ mode: "update", from: 1 });
  });

  it("nến phía trước đổi (ví dụ lịch sử được nạp thêm ở đầu) thì setData", () => {
    const prev = [bar(200, "2"), bar(300, "3")];
    expect(planRender(prev, [bar(100, "1"), bar(200, "2"), bar(300, "3")])).toEqual({ mode: "reset" });
  });

  it("mảng ngắn đi hoặc rỗng thì setData", () => {
    const prev = [bar(100, "1"), bar(200, "2")];
    expect(planRender(prev, [bar(100, "1")])).toEqual({ mode: "reset" });
    expect(planRender(prev, [])).toEqual({ mode: "reset" });
    expect(planRender([], prev)).toEqual({ mode: "reset" });
  });

  it("thêm nến nhưng nến trước đó khác nội dung thì setData", () => {
    const prev = [bar(100, "1"), bar(200, "2")];
    expect(planRender(prev, [bar(100, "5"), bar(200, "2"), bar(300, "3")])).toEqual({ mode: "reset" });
  });
});

describe("canResync: giới hạn tần suất", () => {
  it("lần đầu luôn được phép; trong khoảng chặn thì không; sau khoảng chặn thì được", () => {
    expect(canResync(null, NOW, 5000)).toBe(true);
    expect(canResync(NOW - 4999, NOW, 5000)).toBe(false);
    expect(canResync(NOW - 5000, NOW, 5000)).toBe(true);
  });
});

describe("GenerationGate: callback của lượt cũ bị bỏ", () => {
  it("đổi A→B→A nhanh thì callback của hai lượt A cũ không còn hiệu lực", () => {
    const gate = new GenerationGate();
    const firstA = gate.open();
    const b = gate.open();
    const secondA = gate.open();
    expect(gate.isCurrent(firstA)).toBe(false);
    expect(gate.isCurrent(b)).toBe(false);
    expect(gate.isCurrent(secondA)).toBe(true);
  });

  it("invalidate khi rời trang làm mọi callback đang chờ mất hiệu lực", () => {
    const gate = new GenerationGate();
    const token = gate.open();
    gate.invalidate();
    expect(gate.isCurrent(token)).toBe(false);
  });
});

describe("buildStreamUrl: URL và danh sách theo dõi", () => {
  it("đúng dạng, luôn gồm mã đang xem", () => {
    expect(buildStreamUrl({ id: "3", interval: "5m" }, ["1", "2"])).toBe("/api/v1/stream?bar=3:5m&watch=1,2,3");
  });

  it("thứ tự đầu vào không đổi chuỗi và mã trùng bị bỏ, để giá đổi không mở lại luồng", () => {
    const first = buildStreamUrl({ id: "2", interval: "1h" }, ["10", "2", "1", "2"]);
    const second = buildStreamUrl({ id: "2", interval: "1h" }, ["1", "10", "2"]);
    expect(first).toBe(second);
    expect(first).toBe("/api/v1/stream?bar=2:1h&watch=1,2,10");
  });

  it("tối đa 50 mã và vẫn có mã đang xem", () => {
    const ids = Array.from({ length: 60 }, (_, index) => String(index + 1));
    const url = buildStreamUrl({ id: "60", interval: "1d" }, ids);
    const watch = new URL(url, "http://localhost").searchParams.get("watch")?.split(",") ?? [];
    expect(watch).toHaveLength(STREAM_WATCH_LIMIT);
    expect(watch).toContain("60");
  });
});
