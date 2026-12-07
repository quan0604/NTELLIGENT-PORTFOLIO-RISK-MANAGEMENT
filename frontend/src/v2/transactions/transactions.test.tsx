import { renderToStaticMarkup } from "react-dom/server";
import { afterEach, describe, expect, it, vi } from "vitest";
import { ApiError } from "../../api/client";
import { createTransaction } from "../../api/resources";
import type { Holdings, Transaction, TransactionList } from "../../api/types";
import { formatShortfall } from "../../features/transactions/transaction-model";
import { TransactionForm } from "./TransactionForm";
import { TransactionHistory, amountOrDetailLabel } from "./History";
import { formFieldErrors, insufficientIssue, IN_FUTURE_MESSAGE, NON_TRADING_SESSION_MESSAGE } from "./errors";
import { clampPage, HISTORY_PAGE_SIZE, lastPageIndex, loadLedgerPage, pageWindow } from "./ledger";

afterEach(() => vi.unstubAllGlobals());

function text(markup: string): string {
  return markup.replace(/<!-- -->/g, "").replace(/<[^>]+>/g, " ").replace(/\s+/g, " ").trim();
}

function transaction(overrides: Partial<Transaction> & { id: string; sequence: number }): Transaction {
  return {
    trade_date: "2026-10-15",
    type: "deposit",
    symbol: null,
    quantity: null,
    price: null,
    amount: "100.00",
    fee: "0.00",
    note: null,
    created_at: "2026-10-15T09:00:00Z",
    ...overrides,
  };
}

const holdings: Holdings = {
  portfolio_id: "p1",
  currency: "USD",
  as_of: "2026-10-19",
  cash: "498.00",
  realized_pnl: "0.00",
  positions: [],
};

describe("L4 · phân trang lịch sử theo hợp đồng limit/offset", () => {
  it("tính trang cuối, kẹp trang và cửa sổ hiển thị", () => {
    expect(HISTORY_PAGE_SIZE).toBe(20);
    expect(lastPageIndex(0)).toBe(0);
    expect(lastPageIndex(20)).toBe(0);
    expect(lastPageIndex(41)).toBe(2);
    expect(clampPage(-3, 45)).toBe(0);
    expect(clampPage(9, 45)).toBe(2);

    expect(pageWindow(0, 20, 45, 20)).toEqual({
      currentPage: 0, totalPages: 3, hasPrev: false, hasNext: true, rangeStart: 1, rangeEnd: 20,
    });
    expect(pageWindow(40, 20, 45, 5)).toEqual({
      currentPage: 2, totalPages: 3, hasPrev: true, hasNext: false, rangeStart: 41, rangeEnd: 45,
    });
    expect(pageWindow(0, 20, 0, 0)).toMatchObject({ currentPage: 0, totalPages: 1, rangeStart: 0, rangeEnd: 0 });
  });

  it("tải đúng limit/offset, giữ thứ tự tăng dần và kèm số dư", async () => {
    const descending = [
      transaction({ id: "later", sequence: 3, trade_date: "2026-10-16" }),
      transaction({ id: "same-day-second", sequence: 2, trade_date: "2026-10-14" }),
      transaction({ id: "same-day-first", sequence: 1, trade_date: "2026-10-14" }),
    ];
    const list: TransactionList = { total: 45, limit: 20, offset: 40, items: descending };
    const request = vi.fn(async (input: RequestInfo | URL) => {
      const path = String(input);
      if (path.includes("/transactions?")) return Response.json(list);
      if (path.endsWith("/holdings")) return Response.json(holdings);
      return new Response(null, { status: 404 });
    });
    vi.stubGlobal("fetch", request);

    const snapshot = await loadLedgerPage("p1", 2);

    expect(request.mock.calls.map(([path]) => String(path))).toEqual([
      "/api/v1/portfolios/p1/transactions?limit=20&offset=40",
      "/api/v1/portfolios/p1/holdings",
    ]);
    expect(snapshot.transactions.map((item) => item.id)).toEqual(["same-day-first", "same-day-second", "later"]);
    expect(snapshot).toMatchObject({ total: 45, limit: 20, offset: 40, holdings });
  });
});

describe("L4 · câu UI riêng cho lỗi 409 và non_trading_session", () => {
  it("gắn non_trading_session vào ngày với câu tiếng Việt riêng", () => {
    const error = new ApiError(422, {
      code: "validation_error",
      message: "Dữ liệu không hợp lệ.",
      details: [{ field: "trade_date", code: "non_trading_session", message: "2026-10-17 là ngày nghỉ XNYS." }],
    });
    expect(formFieldErrors(error)).toEqual({ trade_date: NON_TRADING_SESSION_MESSAGE });
    expect(NON_TRADING_SESSION_MESSAGE).toContain("XNYS");
  });

  it("gắn in_future vào ngày", () => {
    const error = new ApiError(422, {
      code: "validation_error",
      message: "x",
      details: [{ field: "trade_date", code: "in_future", message: "future" }],
    });
    expect(formFieldErrors(error)).toMatchObject({ trade_date: IN_FUTURE_MESSAGE });
  });

  it("thiếu tiền mặt gắn vào ô API chỉ định kèm số còn thiếu", () => {
    const error = new ApiError(409, {
      code: "insufficient_cash",
      message: "Số dư không đủ.",
      details: [{
        field: "quantity", code: "insufficient_cash", message: "Thiếu tiền mặt.",
        transaction_id: null, sequence: null, trade_date: "2026-10-15", shortfall: "504.00",
      }],
    });
    const issue = insufficientIssue(error);
    expect(issue?.field).toBe("quantity");
    expect(formFieldErrors(error).quantity).toContain("Không đủ tiền mặt");
    expect(formFieldErrors(error).quantity).toContain("504,00 USD");
    if (issue) expect(formatShortfall(issue.detail)).toBe("504,00 USD");
  });

  it("thiếu số lượng khi bán báo bằng cổ phần", () => {
    const error = new ApiError(409, {
      code: "insufficient_quantity",
      message: "Thiếu số lượng.",
      details: [{
        field: "quantity", code: "insufficient_quantity", message: "x",
        symbol: "AAPL", transaction_id: null, sequence: null, trade_date: "2026-10-15", shortfall: "2",
      }],
    });
    const message = formFieldErrors(error).quantity;
    expect(message).toContain("Không đủ số lượng");
    expect(message).toContain("2 cổ phần · AAPL");
  });
});

describe("L4 · định dạng số tiền vi-VN theo đồng tiền danh mục", () => {
  it("dòng mua hiện số lượng × đơn giá; nạp/rút hiện số tiền", () => {
    const buy = transaction({ id: "b", sequence: 2, type: "buy", symbol: "AAPL", quantity: "5", price: "100.00", amount: null, fee: "2.00" });
    expect(amountOrDetailLabel(buy, "USD")).toBe("5,00 × 100,00 USD/cổ phần");
    const deposit = transaction({ id: "d", sequence: 1, amount: "1000.00" });
    expect(amountOrDetailLabel(deposit, "USD")).toBe("1.000,00 USD");
  });
});

describe("L4 · danh sách lịch sử", () => {
  it("danh mục trống hiện trạng thái rỗng, không hiện bảng", () => {
    const html = renderToStaticMarkup(
      <TransactionHistory
        transactions={[]} total={0} limit={20} offset={0} currency="USD" holdings={null}
        affectedIssue={null} loadError={false} busy={false}
        onAdd={() => undefined} onPrev={() => undefined} onNext={() => undefined}
      />,
    );
    expect(text(html)).toContain("Danh mục chưa có giao dịch");
    expect(html).not.toContain("<table");
  });

  it("hiện đúng số dòng của trang, tổng và nút chuyển trang", () => {
    const items = [
      transaction({ id: "a", sequence: 1, trade_date: "2026-10-13", amount: "1000.00" }),
      transaction({ id: "b", sequence: 2, trade_date: "2026-10-14", type: "buy", symbol: "AAPL", quantity: "5", price: "100.00", amount: null, fee: "2.00" }),
    ];
    const html = renderToStaticMarkup(
      <TransactionHistory
        transactions={items} total={45} limit={20} offset={40} currency="USD" holdings={holdings}
        affectedIssue={null} loadError={false} busy={false}
        onAdd={() => undefined} onPrev={() => undefined} onNext={() => undefined}
      />,
    );
    const shown = text(html);
    expect(shown).toContain("45 giao dịch");
    expect(shown).toContain("1.000,00 USD");
    expect(shown).toContain("5,00 × 100,00 USD/cổ phần");
    expect(shown).toContain("Trang 3/3");
    const nextButton = html.match(/<button[^>]*>Trang sau<\/button>/)?.[0] ?? "";
    expect(nextButton).toContain("disabled");
  });

  it("đánh dấu dòng bị ảnh hưởng và dòng sau ngày chốt", () => {
    const affected = transaction({ id: "aff", sequence: 7, trade_date: "2026-10-15", amount: "10.00" });
    const html = renderToStaticMarkup(
      <TransactionHistory
        transactions={[affected]} total={1} limit={20} offset={0} currency="USD"
        holdings={{ ...holdings, as_of: "2026-10-14" }}
        affectedIssue={{ field: "amount", code: "insufficient_cash", message: "x", transaction_id: "aff", sequence: 7, trade_date: "2026-10-15", shortfall: "10.00" }}
        loadError={false} busy={false}
        onAdd={() => undefined} onPrev={() => undefined} onNext={() => undefined}
      />,
    );
    expect(html).toContain("v2-tx-row-affected");
    expect(text(html)).toContain("Bị ảnh hưởng");
    expect(text(html)).toContain("Sau ngày chốt");
  });
});

describe("L4 · form chỉ có bốn loại giao dịch", () => {
  it("hiện nạp, rút, mua, bán và các ô theo hợp đồng", () => {
    const html = renderToStaticMarkup(
      <TransactionForm
        csrfToken="csrf"
        onCancel={() => undefined}
        onSubmit={async () => undefined}
        onAffectedIssue={() => undefined}
        onCheckLedger={async () => true}
      />,
    );
    const shown = text(html);
    expect(shown).toContain("Nạp tiền");
    expect(shown).toContain("Rút tiền");
    expect(shown).toContain("Mua");
    expect(shown).toContain("Bán");
    expect(shown).not.toContain("Phí riêng");
    expect(shown).not.toContain("Cổ tức tiền mặt");
    expect(html).toContain('id="transaction-type"');
    expect(html).toContain('id="transaction-date"');
    expect(html).toContain('id="transaction-amount"');
    expect(html).toContain('id="transaction-note"');
  });
});

describe("L4 · mất phản hồi và gửi lại chỉ ghi một giao dịch", () => {
  it("gửi lại cùng Idempotency-Key không tăng tổng và không đổi số dư lần hai", async () => {
    const committed = transaction({ id: "txn-2", sequence: 2, amount: "500.00" });
    let postAttempts = 0;
    let committedTotal = 1;

    const request = vi.fn(async (input: RequestInfo | URL, init?: RequestInit) => {
      const path = String(input);
      if (init?.method === "POST") {
        postAttempts += 1;
        if (postAttempts === 1) {
          // Server đã ghi nhưng phản hồi bị mất.
          committedTotal = 2;
          throw new TypeError("connection dropped after the server committed");
        }
        return Response.json(committed, { status: 201, headers: { "Idempotent-Replayed": "true" } });
      }
      if (path.includes("/transactions?")) {
        const items = committedTotal === 2
          ? [transaction({ id: "txn-1", sequence: 1 }), committed]
          : [transaction({ id: "txn-1", sequence: 1 })];
        return Response.json({ total: committedTotal, limit: 20, offset: 0, items });
      }
      if (path.endsWith("/holdings")) return Response.json({ ...holdings, cash: committedTotal === 2 ? "500.00" : "1000.00" });
      return new Response(null, { status: 404 });
    });
    vi.stubGlobal("fetch", request);

    const payload = { type: "deposit" as const, trade_date: "2026-10-15", amount: "500.00" };

    // Lần gửi đầu: API đã ghi nhưng trình duyệt mất phản hồi.
    await expect(createTransaction("p1", payload, "csrf", "same-key-9")).rejects.toThrow("connection dropped");
    const afterDrop = await loadLedgerPage("p1", 0);
    expect(afterDrop.total).toBe(2);
    expect(afterDrop.transactions.filter((item) => item.id === "txn-2")).toHaveLength(1);

    // Gửi lại đúng yêu cầu với cùng khóa: API trả bản ghi cũ, không thêm dòng.
    const replay = await createTransaction("p1", payload, "csrf", "same-key-9");
    expect(replay.replayed).toBe(true);
    const afterReplay = await loadLedgerPage("p1", 0);
    expect(afterReplay.total).toBe(2);
    expect(afterReplay.transactions.filter((item) => item.id === "txn-2")).toHaveLength(1);

    const posts = request.mock.calls.filter(([, options]) => (options as RequestInit | undefined)?.method === "POST");
    expect(posts.map(([, options]) => new Headers((options as RequestInit).headers).get("Idempotency-Key"))).toEqual([
      "same-key-9", "same-key-9",
    ]);
    expect(posts[0][1]?.body).toBe(posts[1][1]?.body);
  });
});
