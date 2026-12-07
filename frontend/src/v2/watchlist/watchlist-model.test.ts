import { describe, expect, it } from "vitest";
import { ApiError } from "../../api/client";
import type { Asset, Quote, Watchlist } from "../../api/types";
import {
  assetOptionLabel,
  quoteForItem,
  quoteCurrency,
  quotesAfterFetch,
  watchlistError,
  watchlistRows,
} from "./watchlist-model";

const stock: Asset = {
  id: "39",
  symbol: "ABC",
  name: "ABC demo",
  asset_type: "stock",
  sector: "Ngân hàng",
  currency: "VND",
  exchange: "XSTC",
};

const quote = (overrides: Partial<Quote> = {}): Quote => ({
  symbol: "ABC",
  exchange: "XSTC",
  as_of: "2026-11-17",
  close: "11100.00",
  change_percent: "-0.50",
  price_source: "fixture",
  is_simulated: true,
  currency: "VND",
  ...overrides,
});

describe("ghép giá theo mã và sàn", () => {
  it("không lấy giá của mã trùng tên ở sàn khác", () => {
    const item = { asset_id: "39", symbol: "ABC", exchange: "XSTC" };
    expect(quoteForItem(item, [quote({ exchange: "XNYS", close: "9.00" })])).toBeNull();
    expect(quoteForItem(item, [quote({ exchange: "XSTC" }), quote({ exchange: "XNYS" })]))
      .toMatchObject({ exchange: "XSTC" });
    expect(quoteForItem(item, [quote({ exchange: undefined })])).toMatchObject({ symbol: "ABC" });
  });

  it("mã thiếu giá được đánh dấu để hiện —", () => {
    const list: Watchlist = {
      id: "wl-1",
      name: "Theo dõi",
      items: [
        { asset_id: "39", symbol: "ABC", exchange: "XSTC" },
        { asset_id: "40", symbol: "XYZ", exchange: "XSTC" },
      ],
    };
    const rows = watchlistRows(list, [quote()]);
    expect(rows[0].missing).toBe(false);
    expect(rows[1].missing).toBe(true);
    expect(rows[1].quote).toBeNull();
  });

  it("tiền lấy từ quote, thiếu thì lấy từ tài sản", () => {
    expect(quoteCurrency(quote({ currency: undefined }), "VND")).toBe("VND");
    expect(quoteCurrency(null, "USD")).toBe("USD");
    expect(quoteCurrency(null, undefined)).toBeNull();
  });

  it("nhãn tài sản có sàn để phân biệt mã trùng", () => {
    expect(assetOptionLabel(stock)).toBe("ABC · XSTC · Cổ phiếu · Ngân hàng");
  });
});

describe("chống ghi đè do phản hồi đến muộn", () => {
  const base = { watchlistId: "wl-2", loading: true, items: [], error: null };

  it("bỏ phản hồi của danh sách trước", () => {
    const result = quotesAfterFetch(base, "wl-1", [quote({ symbol: "OLD" })], null);
    expect(result).toBe(base);
  });

  it("nhận phản hồi của đúng danh sách đang chọn", () => {
    const result = quotesAfterFetch(base, "wl-2", [quote({ symbol: "NEW" })], null);
    expect(result.loading).toBe(false);
    expect(result.items[0].symbol).toBe("NEW");
  });
});

describe("lỗi danh sách theo dõi", () => {
  it("giới hạn 10 danh sách và 100 mã có câu riêng", () => {
    const lists = new ApiError(422, {
      code: "validation_error",
      details: [{ field: "name", code: "limit_reached", message: "Tối đa 10 danh sách." }],
    });
    const items = new ApiError(422, {
      code: "validation_error",
      details: [{ field: "asset_id", code: "limit_reached", message: "Tối đa 100 mã." }],
    });
    expect(watchlistError(lists)).toContain("10 danh sách");
    expect(watchlistError(items)).toContain("100 mã");
  });

  it("404 dùng thông báo chung", () => {
    expect(watchlistError(new ApiError(404, { code: "not_found" }))).toContain("Không tìm thấy");
  });
});
