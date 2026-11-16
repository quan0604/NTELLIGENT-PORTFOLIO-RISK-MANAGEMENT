import { afterEach, describe, expect, it, vi } from "vitest";
import { ApiError, fieldErrorsFrom } from "./client";
import { createTransaction, getAllTransactions, getAssets, getHoldings } from "./resources";
import type { Transaction, TransactionCreate } from "./types";

afterEach(() => vi.unstubAllGlobals());

// Simulated OpenAPI-shaped responses for T08. These mocks do not prove live API integration.

function transaction(id: string, sequence: number): Transaction {
  return {
    id,
    sequence,
    trade_date: "2026-10-15",
    type: "deposit",
    symbol: null,
    quantity: null,
    price: null,
    amount: "1.00",
    fee: "0.00",
    note: null,
    created_at: "2026-10-15T09:00:00Z",
  };
}

describe("transaction API resources", () => {
  it("searches only the shared asset catalogue", async () => {
    const simulatedAssets = {
      items: [{
        symbol: "DEMO",
        name: "Demo Equity",
        asset_type: "equity",
        sector: null,
        currency: "USD",
        exchange: "XNYS",
      }],
    };
    const request = vi.fn().mockResolvedValue(Response.json(simulatedAssets));
    vi.stubGlobal("fetch", request);

    await expect(getAssets("SPY & QQQ")).resolves.toEqual(simulatedAssets);

    expect(request.mock.calls[0][0]).toBe("/api/v1/assets?q=SPY+%26+QQQ");
    expect((request.mock.calls[0][1] as RequestInit).credentials).toBe("include");
  });

  it("posts the selected transaction fields with the T04 CSRF header", async () => {
    const payload: TransactionCreate = {
      type: "buy",
      trade_date: "2026-10-14",
      symbol: "DEMO",
      quantity: "5",
      price: "100.00",
      fee: "2.00",
    };
    const request = vi.fn().mockResolvedValue(Response.json(transaction("txn-1", 2), { status: 201 }));
    vi.stubGlobal("fetch", request);

    const result = await createTransaction("portfolio/1", payload, "csrf-session", "retry-key-0001");

    const [path, options] = request.mock.calls[0] as [string, RequestInit];
    const headers = new Headers(options.headers);
    expect(path).toBe("/api/v1/portfolios/portfolio%2F1/transactions");
    expect(options.method).toBe("POST");
    expect(options.credentials).toBe("include");
    expect(headers.get("X-CSRF-Token")).toBe("csrf-session");
    expect(headers.get("Idempotency-Key")).toBe("retry-key-0001");
    expect(JSON.parse(options.body as string)).toEqual(payload);
    expect(result).toEqual({ transaction: transaction("txn-1", 2), replayed: false });
  });

  it("identifies a 201 response replayed from the same idempotency key", async () => {
    const request = vi.fn().mockResolvedValue(Response.json(transaction("txn-1", 2), {
      status: 201,
      headers: { "Idempotent-Replayed": "true" },
    }));
    vi.stubGlobal("fetch", request);

    await expect(createTransaction("portfolio-1", {
      type: "deposit", trade_date: "2026-10-15", amount: "5.00",
    }, "csrf", "retry-key-0001")).resolves.toMatchObject({
      transaction: { id: "txn-1", sequence: 2 },
      replayed: true,
    });
  });

  it("reuses the identical key and decimal payload after an uncertain network result", async () => {
    const payload: TransactionCreate = {
      type: "buy", trade_date: "2026-10-15", symbol: "DEMO", quantity: "5.00", price: "100.0",
    };
    const request = vi.fn()
      .mockRejectedValueOnce(new TypeError("connection dropped after the server committed"))
      .mockResolvedValueOnce(Response.json(transaction("txn-2", 3), { status: 201, headers: { "Idempotent-Replayed": "true" } }));
    vi.stubGlobal("fetch", request);

    await expect(createTransaction("portfolio-1", payload, "csrf", "retry-key-0001")).rejects.toThrow("connection dropped");
    const retry = await createTransaction("portfolio-1", payload, "csrf", "retry-key-0001");

    const firstOptions = request.mock.calls[0][1] as RequestInit;
    const secondOptions = request.mock.calls[1][1] as RequestInit;
    expect(new Headers(firstOptions.headers).get("Idempotency-Key")).toBe("retry-key-0001");
    expect(new Headers(secondOptions.headers).get("Idempotency-Key")).toBe("retry-key-0001");
    expect(firstOptions.body).toBe('{"type":"buy","trade_date":"2026-10-15","symbol":"DEMO","quantity":"5.00","price":"100.0"}');
    expect(secondOptions.body).toBe(firstOptions.body);
    expect(retry.replayed).toBe(true);
  });

  it("surfaces idempotency key reuse as a distinct API error", async () => {
    const request = vi.fn().mockResolvedValue(Response.json({ error: {
      code: "idempotency_key_reused",
      message: "Khóa này đã dùng cho một giao dịch khác trong danh mục.",
      details: [],
    } }, { status: 409 }));
    vi.stubGlobal("fetch", request);

    await expect(createTransaction("portfolio-1", {
      type: "deposit", trade_date: "2026-10-15", amount: "10.00",
    }, "csrf", "retry-key-0001")).rejects.toMatchObject({
      status: 409,
      code: "idempotency_key_reused",
    });
  });

  it.each([
    ["trade_date", "non_trading_session", "2026-09-07 là ngày nghỉ XNYS."],
    ["quantity", "out_of_range", "Quantity × price phải từ 0,01 đến 1.000.000.000.000 USD. Hiện là 0.0000000001 USD."],
  ])("preserves the API's %s validation detail for the form", async (field, code, message) => {
    vi.stubGlobal("fetch", vi.fn().mockResolvedValue(Response.json({ error: {
      code: "validation_error",
      message: "Dữ liệu không hợp lệ.",
      details: [{ field, code, message }],
    } }, { status: 422 })));

    let caught: unknown;
    try {
      await createTransaction("portfolio-1", {
        type: "buy", trade_date: "2026-09-07", symbol: "DEMO", quantity: "0.0000001", price: "0.001",
      }, "csrf", "retry-key-0001");
    } catch (error) {
      caught = error;
    }

    expect(caught).toBeInstanceOf(ApiError);
    expect(fieldErrorsFrom(caught)).toEqual({ [field]: message });
    expect((caught as ApiError).details[0]).toMatchObject({ field, code, message });
  });

  it.each([
    [422, "validation_error", [{ field: "price", code: "too_many_decimals", message: "Đơn giá tối đa 4 chữ số sau dấu thập phân." }]],
    [409, "insufficient_cash", [{
      field: "quantity", code: "insufficient_cash", message: "Thiếu tiền mặt.",
      transaction_id: null, sequence: null, trade_date: "2026-10-15", shortfall: "12.00",
    }]],
  ])("allows a corrected request to reuse its unconsumed key after %s", async (status, code, details) => {
    const request = vi.fn()
      .mockResolvedValueOnce(Response.json({ error: { code, message: "Request rejected", details } }, { status }))
      .mockResolvedValueOnce(Response.json(transaction("txn-corrected", 4), { status: 201 }));
    vi.stubGlobal("fetch", request);
    const key = "same-retry-key-01";

    await expect(createTransaction("portfolio-1", {
      type: "buy", trade_date: "2026-10-15", symbol: "DEMO", quantity: "5", price: "100.00000",
    }, "csrf", key)).rejects.toMatchObject({ status, code });
    const corrected = await createTransaction("portfolio-1", {
      type: "buy", trade_date: "2026-10-15", symbol: "DEMO", quantity: "4.0", price: "100.00",
    }, "csrf", key);

    expect(corrected.transaction.id).toBe("txn-corrected");
    expect(request.mock.calls.map(([, options]) => new Headers((options as RequestInit).headers).get("Idempotency-Key"))).toEqual([key, key]);
    expect(JSON.parse((request.mock.calls[1][1] as RequestInit).body as string)).toMatchObject({ quantity: "4.0", price: "100.00" });
  });

  it("loads every transaction page in API order", async () => {
    const firstPage = Array.from({ length: 500 }, (_, index) => transaction(`txn-${index + 1}`, index + 1));
    const secondPage = [transaction("txn-501", 501)];
    const request = vi.fn()
      .mockResolvedValueOnce(Response.json({ total: 501, limit: 500, offset: 0, items: firstPage }))
      .mockResolvedValueOnce(Response.json({ total: 501, limit: 500, offset: 500, items: secondPage }));
    vi.stubGlobal("fetch", request);

    const items = await getAllTransactions("portfolio-1");

    expect(items).toHaveLength(501);
    expect(request.mock.calls.map(([path]) => path)).toEqual([
      "/api/v1/portfolios/portfolio-1/transactions?limit=500&offset=0",
      "/api/v1/portfolios/portfolio-1/transactions?limit=500&offset=500",
    ]);
  });

  it("lets the API select its default holdings cutoff and reads the as-of payload", async () => {
    const holdings = {
      portfolio_id: "portfolio-1",
      currency: "USD",
      as_of: "2026-10-15",
      cash: "737.00",
      realized_pnl: "38.20",
      positions: [{
        symbol: "DEMO",
        quantity: "3",
        average_cost: "100.40",
        cost_basis: "301.20",
        realized_pnl: "38.20",
      }],
    };
    const request = vi.fn().mockResolvedValue(Response.json(holdings));
    vi.stubGlobal("fetch", request);

    await expect(getHoldings("portfolio-1")).resolves.toEqual(holdings);
    expect(request.mock.calls[0][0]).toBe("/api/v1/portfolios/portfolio-1/holdings");
  });
});
