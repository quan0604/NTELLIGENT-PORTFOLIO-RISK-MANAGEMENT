import { describe, expect, it } from "vitest";
import type { EconomicEvent } from "../../api/market";
import type { InstrumentRow } from "../../api/workspace";
import { marketHash } from "../market/market-model";
import {
  INTERVAL_OPTIONS,
  RANGE_PRESETS,
  analysisLinkFor,
  calendarActualText,
  countryFlag,
  filterByTab,
  groupInstruments,
  parseWorkspaceHash,
  priceDigitsOf,
  searchRows,
  setFlagInRows,
  workspaceHash,
  workspaceLinkForAsset,
  FlagGate,
  runFlagWrite,
} from "./workspace-model";

describe("hash và khung của Bàn biểu đồ", () => {
  it("đọc mã và khung từ hash", () => {
    expect(parseWorkspaceHash("#/bieu-do?s=BTCUSDT&i=1h")).toEqual({ symbol: "BTCUSDT", interval: "1h" });
  });

  it("hash thiếu mã hoặc khung không hợp lệ thì rơi về 5 phút và mã null", () => {
    expect(parseWorkspaceHash("#/bieu-do")).toEqual({ symbol: null, interval: "5m" });
    expect(parseWorkspaceHash("#/bieu-do?s=XAUUSD&i=7m")).toEqual({ symbol: "XAUUSD", interval: "5m" });
    expect(parseWorkspaceHash("#/bieu-do?s=%20%20&i=1d")).toEqual({ symbol: null, interval: "1d" });
  });

  it("mã trong hash được chuyển thành chữ hoa", () => {
    expect(parseWorkspaceHash("#/bieu-do?s=btcusdt")).toEqual({ symbol: "BTCUSDT", interval: "5m" });
  });

  it("workspaceHash tạo đúng chuỗi và đọc lại được", () => {
    expect(workspaceHash("XAUUSD", "5m")).toBe("#/bieu-do?s=XAUUSD&i=5m");
    expect(parseWorkspaceHash(workspaceHash("XAUUSD", "5m"))).toEqual({ symbol: "XAUUSD", interval: "5m" });
    expect(workspaceHash(null, "1d")).toBe("#/bieu-do?i=1d");
  });

  it("có đủ sáu khung giờ theo đúng thứ tự", () => {
    expect(INTERVAL_OPTIONS.map((option) => option.value)).toEqual(["1m", "5m", "15m", "1h", "4h", "1d"]);
  });

  it("RANGE_PRESETS 1D dùng khung 5 phút với 288 nến", () => {
    expect(RANGE_PRESETS["1D"].interval).toBe("5m");
    expect(RANGE_PRESETS["1D"].bars(new Date("2026-12-12T12:00:00Z"))).toBe(288);
  });

  it("RANGE_PRESETS YTD đếm từ đầu năm theo UTC; 5Y và ALL bị chặn ở 1500 nến", () => {
    const now = new Date("2026-12-12T12:00:00Z");
    expect(RANGE_PRESETS.YTD.bars(now)).toBe(346);
    expect(RANGE_PRESETS["5Y"].bars(now)).toBe(1500);
    expect(RANGE_PRESETS.ALL.bars(now)).toBe(1500);
  });

  it("priceDigitsOf lấy số chữ số thập phân của mã", () => {
    expect(priceDigitsOf({ price_decimals: 4 })).toBe(4);
    expect(priceDigitsOf({ price_decimals: 2 })).toBe(2);
  });
});

function row(over: Partial<InstrumentRow> & Pick<InstrumentRow, "id" | "symbol" | "kind">): InstrumentRow {
  return {
    name: over.symbol,
    source: "simulated",
    quote_currency: "USD",
    price_decimals: 2,
    sort_order: 0,
    asset_id: null,
    is_live: false,
    last: null,
    day_change_pct: null,
    flagged: false,
    ...over,
  };
}

const CATALOG: InstrumentRow[] = [
  row({ id: 1, symbol: "BTCUSDT", name: "Bitcoin / Tether", kind: "crypto", sort_order: 1, day_change_pct: "2.50", flagged: true }),
  row({ id: 2, symbol: "ETHUSDT", name: "Ethereum / Tether", kind: "crypto", sort_order: 2, day_change_pct: "-3.00" }),
  row({ id: 5, symbol: "XAUUSD", name: "Vàng / Mỹ kim", kind: "commodity", sort_order: 5, day_change_pct: "-0.40" }),
  row({ id: 6, symbol: "EURUSD", name: "Euro / Mỹ kim", kind: "forex", sort_order: 6, day_change_pct: "0.00" }),
  row({ id: 10, symbol: "SPX", name: "S&P 500", kind: "index", sort_order: 10, day_change_pct: "-1.10" }),
  row({ id: 13, symbol: "NVDA", name: "NVIDIA", kind: "stock", sort_order: 13, day_change_pct: "1.20" }),
  row({ id: 16, symbol: "SPY", name: "SPDR S&P 500 ETF", kind: "etf", sort_order: 16, day_change_pct: null }),
];

describe("danh mục mã: nhóm, tab và tìm kiếm", () => {
  it("nhóm Yêu thích đứng đầu và mã gắn cờ vẫn nằm trong nhóm gốc", () => {
    const groups = groupInstruments(CATALOG);
    expect(groups.map((group) => group.label)).toEqual(["Yêu thích", "Crypto", "Hàng hóa", "Forex", "Chỉ số", "Cổ phiếu", "ETF"]);
    expect(groups[0].rows.map((item) => item.symbol)).toEqual(["BTCUSDT"]);
    expect(groups[1].rows.map((item) => item.symbol)).toEqual(["BTCUSDT", "ETHUSDT"]);
  });

  it("không có mã gắn cờ thì không có nhóm Yêu thích", () => {
    const none = CATALOG.map((item) => ({ ...item, flagged: false }));
    expect(groupInstruments(none)[0].label).toBe("Crypto");
  });

  it("tab Tăng chỉ có mã tăng, sắp từ cao xuống thấp", () => {
    expect(filterByTab(CATALOG, "gainers").map((item) => item.symbol)).toEqual(["BTCUSDT", "NVDA"]);
  });

  it("tab Giảm chỉ có mã giảm, sắp từ thấp lên cao; mã 0 và null bị bỏ", () => {
    expect(filterByTab(CATALOG, "losers").map((item) => item.symbol)).toEqual(["ETHUSDT", "SPX", "XAUUSD"]);
  });

  it("tab Tất cả giữ thứ tự sort_order", () => {
    expect(filterByTab(CATALOG, "all").map((item) => item.symbol)).toEqual([
      "BTCUSDT", "ETHUSDT", "XAUUSD", "EURUSD", "SPX", "NVDA", "SPY",
    ]);
  });

  it("tìm 'bít' không khớp; 'btc' khớp BTCUSDT; 'nvidia' khớp NVDA theo tên", () => {
    expect(searchRows(CATALOG, "bít", "all")).toEqual([]);
    expect(searchRows(CATALOG, "btc", "all").map((item) => item.symbol)).toEqual(["BTCUSDT"]);
    expect(searchRows(CATALOG, "nvidia", "all").map((item) => item.symbol)).toEqual(["NVDA"]);
  });

  it("lọc theo loại khi tìm kiếm", () => {
    expect(searchRows(CATALOG, "", "crypto").map((item) => item.symbol)).toEqual(["BTCUSDT", "ETHUSDT"]);
    expect(searchRows(CATALOG, "", "forex").map((item) => item.symbol)).toEqual(["EURUSD"]);
  });

  it("setFlagInRows đổi cờ đúng mã và không sửa mảng gốc", () => {
    const updated = setFlagInRows(CATALOG, 5, true);
    expect(updated.find((item) => item.id === 5)?.flagged).toBe(true);
    expect(updated.find((item) => item.id === 1)?.flagged).toBe(true);
    expect(CATALOG.find((item) => item.id === 5)?.flagged).toBe(false);
  });
});

const EVENT: EconomicEvent = {
  id: "us-claims",
  release_at: "2026-12-12T13:30:00Z",
  country: "US",
  title: "Đơn xin trợ cấp thất nghiệp",
  importance: 2,
  unit: "",
  previous: "210",
  forecast: "225",
  actual: null,
  released: false,
  surprise: null,
  is_simulated: true,
};

describe("lịch kinh tế trên cột phải", () => {
  it("sự kiện chưa công bố hiện — ở cột thực tế, dù API đã có số", () => {
    expect(calendarActualText({ ...EVENT, released: false, actual: "218" })).toBe("—");
  });

  it("sự kiện đã công bố có actual thì hiện đúng số từ API", () => {
    expect(calendarActualText({ ...EVENT, released: true, actual: "218" })).toBe("218");
  });

  it("đã công bố nhưng chưa có actual thì vẫn hiện —", () => {
    expect(calendarActualText({ ...EVENT, released: true, actual: null })).toBe("—");
  });

  it("cờ quốc gia suy ra từ mã hai chữ cái; mã không hợp lệ thì rỗng", () => {
    expect(countryFlag("US")).toBe("🇺🇸");
    expect(countryFlag("vn")).toBe("🇻🇳");
    expect(countryFlag("")).toBe("");
    expect(countryFlag("U1")).toBe("");
  });
});

describe("liên kết hai chiều giữa Thị trường và Bàn biểu đồ", () => {
  const AAPL = row({ id: 12, symbol: "AAPL", name: "Apple Inc.", kind: "stock", asset_id: 42 });
  const BTC = row({ id: 1, symbol: "BTCUSDT", name: "Bitcoin / Tether", kind: "crypto", asset_id: null });
  const XAU = row({ id: 5, symbol: "XAUUSD", name: "Vàng / Mỹ kim", kind: "commodity", asset_id: null });
  const ROWS = [AAPL, BTC, XAU];

  it("AAPL đi được hai chiều: từ Thị trường sang Bàn biểu đồ và ngược lại", () => {
    expect(workspaceLinkForAsset("42", ROWS)).toBe("#/bieu-do?s=AAPL&i=5m");
    expect(analysisLinkFor(AAPL, "7")).toBe(marketHash("42", "7", "tong-quan"));
  });

  it("BTCUSDT và XAUUSD thiếu asset_id thì không có liên kết phân tích", () => {
    expect(analysisLinkFor(BTC, "7")).toBeNull();
    expect(analysisLinkFor(XAU, null)).toBeNull();
  });

  it("tài sản không có instrument tương ứng thì không có liên kết sang Bàn biểu đồ", () => {
    expect(workspaceLinkForAsset("99", ROWS)).toBeNull();
  });
});

/** Promise điều khiển được: test quyết định lúc nào yêu cầu ghi xong hoặc lỗi. */
function deferred() {
  let resolve!: () => void;
  let reject!: (reason: unknown) => void;
  const promise = new Promise<void>((res, rej) => {
    resolve = res;
    reject = rej;
  });
  return { promise, resolve, reject };
}

/** Bộ giả lập: trạng thái cờ theo mã, danh sách yêu cầu ghi đang giữ, và lịch sử trạng thái chờ. */
function flagHarness() {
  const gate = new FlagGate();
  const flags = new Map<number, boolean>([[1, false], [2, false]]);
  const writes: { id: number; on: boolean; pending: ReturnType<typeof deferred> }[] = [];
  const busyHistory: ReadonlySet<number>[] = [];
  let errors = 0;
  const start = (id: number, on: boolean) =>
    runFlagWrite({
      gate,
      id,
      on,
      write: () => {
        const pending = deferred();
        writes.push({ id, on, pending });
        return pending.promise;
      },
      setLocal: (value) => flags.set(id, value),
      onBusyChange: (ids) => busyHistory.push(ids),
      onError: () => {
        errors += 1;
      },
    });
  return {
    gate,
    flags,
    writes,
    start,
    errors: () => errors,
    lastBusy: () => busyHistory[busyHistory.length - 1],
  };
}

describe("thao tác cờ theo từng mã", () => {
  it("bấm cùng mã từ Watchlist và hộp tìm kiếm khi yêu cầu đầu còn chờ chỉ gửi một yêu cầu ghi", async () => {
    const h = flagHarness();
    const first = h.start(1, true);
    const second = h.start(1, false);
    expect(await second).toBe(false);
    expect(h.writes).toHaveLength(1);
    expect(h.lastBusy()?.has(1)).toBe(true);
    h.writes[0].pending.resolve();
    expect(await first).toBe(true);
  });

  it("bấm mã khác trong lúc chờ vẫn gửi được yêu cầu", async () => {
    const h = flagHarness();
    const first = h.start(1, true);
    const other = h.start(2, true);
    expect(h.writes.map((write) => write.id)).toEqual([1, 2]);
    h.writes.forEach((write) => write.pending.resolve());
    await Promise.all([first, other]);
  });

  it("yêu cầu thành công giữ trạng thái mới và mở lại nút", async () => {
    const h = flagHarness();
    const done = h.start(1, true);
    h.writes[0].pending.resolve();
    await done;
    expect(h.flags.get(1)).toBe(true);
    expect(h.gate.isBusy(1)).toBe(false);
    expect(h.lastBusy()?.size).toBe(0);
    expect(h.errors()).toBe(0);
  });

  it("yêu cầu lỗi hoàn đúng trạng thái, báo lỗi, mở lại nút và cho phép thử lại", async () => {
    const h = flagHarness();
    const failed = h.start(1, true);
    expect(h.flags.get(1)).toBe(true);
    h.writes[0].pending.reject(new Error("mạng"));
    await failed;
    expect(h.flags.get(1)).toBe(false);
    expect(h.errors()).toBe(1);
    expect(h.gate.isBusy(1)).toBe(false);
    const retry = h.start(1, true);
    expect(h.writes).toHaveLength(2);
    h.writes[1].pending.resolve();
    expect(await retry).toBe(true);
    expect(h.flags.get(1)).toBe(true);
  });
});
