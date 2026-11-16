import { afterEach, describe, expect, it, vi } from "vitest";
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

    await createTransaction("portfolio/1", payload, "csrf-session");

    const [path, options] = request.mock.calls[0] as [string, RequestInit];
    const headers = new Headers(options.headers);
    expect(path).toBe("/api/v1/portfolios/portfolio%2F1/transactions");
    expect(options.method).toBe("POST");
    expect(options.credentials).toBe("include");
    expect(headers.get("X-CSRF-Token")).toBe("csrf-session");
    expect(JSON.parse(options.body as string)).toEqual(payload);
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
