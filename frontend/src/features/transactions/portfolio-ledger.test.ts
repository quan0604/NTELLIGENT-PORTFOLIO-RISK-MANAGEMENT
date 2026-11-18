import { afterEach, describe, expect, it, vi } from "vitest";
import { createTransaction } from "../../api/resources";
import type { Holdings, Transaction, TransactionCreate, TransactionList } from "../../api/types";
import { loadPortfolioLedger } from "./portfolio-ledger";

afterEach(() => vi.unstubAllGlobals());

function transaction(id: string, sequence: number): Transaction {
  return {
    id,
    sequence,
    trade_date: "2026-11-17",
    type: "deposit",
    symbol: null,
    quantity: null,
    price: null,
    amount: "100.00",
    fee: "0.00",
    note: null,
    created_at: "2026-11-17T09:00:00Z",
  };
}

const holdings: Holdings = {
  portfolio_id: "portfolio-1",
  currency: "USD",
  as_of: "2026-11-17",
  cash: "200.00",
  realized_pnl: "0.00",
  positions: [],
};

function transactionList(items: Transaction[]): TransactionList {
  return { total: items.length, limit: 500, offset: 0, items };
}

function ledgerResponse(path: string, items: Transaction[]): Response | null {
  if (path.includes("/transactions?")) return Response.json(transactionList(items));
  if (path.endsWith("/holdings")) return Response.json(holdings);
  return null;
}

const payload: TransactionCreate = {
  type: "deposit",
  trade_date: "2026-11-17",
  amount: "100.00",
};

describe("confirmed portfolio transaction count", () => {
  it("syncs a new transaction count only after the ledger reload succeeds", async () => {
    const first = transaction("txn-1", 1);
    const created = transaction("txn-2", 2);
    const items = [first, created];
    const request = vi.fn(async (input: RequestInfo | URL, init?: RequestInit) => {
      const path = String(input);
      if (init?.method === "POST") return Response.json(created, { status: 201 });
      return ledgerResponse(path, items) ?? new Response(null, { status: 404 });
    });
    vi.stubGlobal("fetch", request);

    let summaryCount = 1;
    const saved = await createTransaction("portfolio-1", payload, "csrf", "new-key-001");
    expect(saved.replayed).toBe(false);
    expect(summaryCount).toBe(1);

    const snapshot = await loadPortfolioLedger("portfolio-1", undefined, (count) => { summaryCount = count; });

    expect(snapshot?.transactions).toHaveLength(2);
    expect(summaryCount).toBe(2);
  });

  it("keeps the count stable across lost response, pre-replay reconciliation, replay, and reload", async () => {
    const committed = transaction("txn-2", 2);
    const items = [transaction("txn-1", 1), committed];
    let postAttempts = 0;
    const request = vi.fn(async (input: RequestInfo | URL, init?: RequestInit) => {
      const path = String(input);
      if (init?.method === "POST") {
        postAttempts += 1;
        if (postAttempts === 1) throw new TypeError("connection dropped after the server committed");
        return Response.json(committed, {
          status: 201,
          headers: { "Idempotent-Replayed": "true" },
        });
      }
      return ledgerResponse(path, items) ?? new Response(null, { status: 404 });
    });
    vi.stubGlobal("fetch", request);

    let summaryCount = 1;
    const confirmCount = (count: number) => { summaryCount = count; };
    await expect(createTransaction("portfolio-1", payload, "csrf", "same-key-001")).rejects.toThrow("connection dropped");
    expect(summaryCount).toBe(1);

    const beforeReplay = await loadPortfolioLedger("portfolio-1", undefined, confirmCount);
    expect(summaryCount).toBe(2);
    expect(beforeReplay?.transactions.filter((item) => item.id === committed.id)).toHaveLength(1);

    const replay = await createTransaction("portfolio-1", payload, "csrf", "same-key-001");
    expect(replay.replayed).toBe(true);
    expect(replay.transaction.id).toBe(committed.id);
    const afterReplay = await loadPortfolioLedger("portfolio-1", undefined, confirmCount);
    expect(summaryCount).toBe(2);
    expect(afterReplay?.transactions.filter((item) => item.id === committed.id)).toHaveLength(1);

    const afterPageReload = await loadPortfolioLedger("portfolio-1", undefined, confirmCount);
    expect(summaryCount).toBe(2);
    expect(afterPageReload?.transactions).toHaveLength(2);

    const postRequests = request.mock.calls.filter(([, options]) => options?.method === "POST");
    expect(postRequests).toHaveLength(2);
    expect(postRequests.map(([, options]) => new Headers(options?.headers).get("Idempotency-Key"))).toEqual([
      "same-key-001",
      "same-key-001",
    ]);
    expect(postRequests[0][1]?.body).toBe(postRequests[1][1]?.body);
  });

  it("preserves the last confirmed count on reload failure and updates after retry succeeds", async () => {
    const items = [transaction("txn-1", 1), transaction("txn-2", 2), transaction("txn-3", 3)];
    let failTransactions = true;
    const request = vi.fn(async (input: RequestInfo | URL) => {
      const path = String(input);
      if (path.includes("/transactions?")) {
        if (failTransactions) {
          return Response.json({ error: { code: "temporary_error", message: "temporary failure", details: [] } }, { status: 503 });
        }
        return Response.json(transactionList(items));
      }
      if (path.endsWith("/holdings")) return Response.json(holdings);
      return new Response(null, { status: 404 });
    });
    vi.stubGlobal("fetch", request);

    let summaryCount = 2;
    const confirmCount = (count: number) => { summaryCount = count; };
    await expect(loadPortfolioLedger("portfolio-1", undefined, confirmCount)).rejects.toMatchObject({ status: 503 });
    expect(summaryCount).toBe(2);

    failTransactions = false;
    const retry = await loadPortfolioLedger("portfolio-1", undefined, confirmCount);
    expect(retry?.transactions).toHaveLength(3);
    expect(summaryCount).toBe(3);
  });
});
