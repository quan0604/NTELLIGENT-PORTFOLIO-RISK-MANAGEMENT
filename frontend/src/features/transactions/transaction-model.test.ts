import { describe, expect, it } from "vitest";
import {
  buildTransactionPayload,
  createIdempotencyKey,
  createEmptyTransactionDraft,
  formatDecimal,
  formatMoney,
  formatShortfall,
  formatSignedMoney,
  MIN_TRANSACTION_DATE,
  newYorkDateInputValue,
  snapshotTransactionSubmission,
  sortTransactions,
  transactionIssueMatches,
  validateTransactionDraft,
  type TransactionDraft,
} from "./transaction-model";
import type { Transaction } from "../../api/types";
import type { ApiErrorDetail } from "../../api/client";

const draft: TransactionDraft = {
  type: "buy",
  tradeDate: "2026-10-14",
  exchange: "",
  assetId: "",
  symbol: "DEMO",
  amount: "1000.00",
  quantity: "5.25",
  price: "100.00",
  fee: "2.00",
  fxFrom: "VND",
  fxTo: "USD",
  fxRate: "",
  note: "test",
};

describe("transaction payloads", () => {
  it.each([
    ["deposit", { type: "deposit", trade_date: "2026-10-14", amount: "1000.00", note: "test" }],
    ["withdrawal", { type: "withdrawal", trade_date: "2026-10-14", amount: "1000.00", note: "test" }],
    ["fee", { type: "fee", trade_date: "2026-10-14", amount: "1000.00", note: "test" }],
    ["dividend", { type: "dividend", trade_date: "2026-10-14", amount: "1000.00", symbol: "DEMO", note: "test" }],
  ] as const)("sends only fields valid for %s", (type, expected) => {
    expect(buildTransactionPayload({ ...draft, type })).toEqual(expected);
  });

  it.each(["buy", "sell"] as const)("sends string quantities and prices for %s", (type) => {
    expect(buildTransactionPayload({ ...draft, type })).toEqual({
      type,
      trade_date: "2026-10-14",
      symbol: "DEMO",
      quantity: "5.25",
      price: "100.00",
      fee: "2.00",
      note: "test",
    });
  });

  it("omits blank optional values and does not leak fields from another type", () => {
    expect(buildTransactionPayload({
      ...draft,
      type: "buy",
      fee: "",
      note: "  ",
    })).toEqual({
      type: "buy",
      trade_date: "2026-10-14",
      symbol: "DEMO",
      quantity: "5.25",
      price: "100.00",
    });

    expect(buildTransactionPayload({ ...draft, type: "dividend", symbol: "" })).toEqual({
      type: "dividend",
      trade_date: "2026-10-14",
      amount: "1000.00",
      note: "test",
    });
  });

  it("preserves the exact decimal string form and snapshots retries", () => {
    const payload = buildTransactionPayload({ ...draft, quantity: "5.00", price: "100.0", fee: "0.00" });
    const attempt = snapshotTransactionSubmission("retry-key-1234", payload);

    expect(attempt.idempotencyKey).toBe("retry-key-1234");
    expect(attempt.payload).toMatchObject({ quantity: "5.00", price: "100.0", fee: "0.00" });
    expect(Object.isFrozen(attempt)).toBe(true);
    expect(Object.isFrozen(attempt.payload)).toBe(true);
    expect(snapshotTransactionSubmission(attempt.idempotencyKey, attempt.payload)).toEqual(attempt);
  });
});

describe("transaction validation and display", () => {
  it("uses New York calendar dates and accepts only positive decimal amounts", () => {
    const date = new Date("2026-10-16T02:30:00.000Z");
    expect(newYorkDateInputValue(date)).toBe("2026-10-15");
    expect(createEmptyTransactionDraft(date).tradeDate).toBe("2026-10-15");

    const errors = validateTransactionDraft({ ...draft, type: "deposit", amount: "0.00" });
    expect(errors.amount).toMatch(/lớn hơn 0/);
    expect(validateTransactionDraft({ ...draft, type: "deposit", amount: "1000.25" }, "2026-10-15")).toEqual({});
  });

  it("applies contract date bounds, precision and integer digit limits", () => {
    expect(MIN_TRANSACTION_DATE).toBe("2015-01-01");
    expect(validateTransactionDraft({ ...draft, tradeDate: "2014-12-31" }, "2026-10-15").trade_date).toContain("2015-01-01");
    expect(validateTransactionDraft({ ...draft, tradeDate: "2026-10-16" }, "2026-10-15").trade_date).toContain("New York");
    expect(validateTransactionDraft({ ...draft, quantity: "1.1234567" }, "2026-10-15").quantity).toContain("6 chữ số");
    expect(validateTransactionDraft({ ...draft, price: "1.12345" }, "2026-10-15").price).toContain("4 chữ số");
    expect(validateTransactionDraft({ ...draft, fee: "1.001" }, "2026-10-15").fee).toContain("2 chữ số");
    expect(validateTransactionDraft({ ...draft, amount: "1234567890123.00", type: "deposit" }, "2026-10-15").amount).toContain("12 chữ số");
    expect(validateTransactionDraft({ ...draft, quantity: " 5.00" }, "2026-10-15").quantity).toContain("chuỗi số");
    expect(validateTransactionDraft({ ...draft, fee: "0.00" }, "2026-10-15")).toEqual({});
  });

  it("creates contract-valid idempotency keys", () => {
    expect(createIdempotencyKey()).toMatch(/^[A-Za-z0-9_-]{8,64}$/);
  });

  it("formats exact decimal strings for USD and quantities", () => {
    expect(formatDecimal("1234567.5")).toBe("1.234.567,5");
    expect(formatMoney("1097")).toBe("1.097,00 USD");
    expect(formatSignedMoney("38.20")).toBe("+38,20 USD");
    expect(formatSignedMoney("-2.00")).toBe("−2,00 USD");
  });

  it("matches API affected-row identifiers and formats shortfall by error code", () => {
    const transaction: Transaction = {
      id: "txn-existing",
      trade_date: "2026-10-15",
      sequence: 7,
      type: "buy",
      symbol: "DEMO",
      quantity: "5",
      price: "100.00",
      amount: null,
      fee: "0.00",
      note: null,
      created_at: "2026-10-15T09:00:00Z",
    };
    const backdatedIssue: ApiErrorDetail = {
      field: "amount",
      code: "insufficient_cash",
      message: "Số dư tiền mặt không đủ.",
      transaction_id: "txn-existing",
      sequence: 7,
      trade_date: "2026-10-15",
      shortfall: "12.50",
    };
    expect(transactionIssueMatches(transaction, backdatedIssue)).toBe(true);
    expect(formatShortfall(backdatedIssue)).toBe("12,50 USD");
    expect(formatShortfall({ ...backdatedIssue, field: "quantity", shortfall: "2", code: "insufficient_quantity", symbol: "DEMO" })).toBe("2 cổ phần · DEMO");
    expect(transactionIssueMatches(transaction, { ...backdatedIssue, transaction_id: null })).toBe(true);
  });

  it("orders history by trade date and then sequence", () => {
    const item = (id: string, trade_date: string, sequence: number): Transaction => ({
      id,
      trade_date,
      sequence,
      type: "deposit",
      symbol: null,
      quantity: null,
      price: null,
      amount: "1.00",
      fee: "0.00",
      note: null,
      created_at: `${trade_date}T09:00:00Z`,
    });

    expect(sortTransactions([
      item("later", "2026-10-15", 3),
      item("same-day-second", "2026-10-14", 2),
      item("same-day-first", "2026-10-14", 1),
    ]).map((transaction) => transaction.id)).toEqual([
      "same-day-first",
      "same-day-second",
      "later",
    ]);
  });
});

describe("B1 · payload v2 và đơn vị tiền", () => {
  it("gửi asset_id khi tài sản có định danh", () => {
    expect(buildTransactionPayload({ ...draft, assetId: "42" })).toEqual({
      type: "buy",
      trade_date: "2026-10-14",
      asset_id: "42",
      quantity: "5.25",
      price: "100.00",
      fee: "2.00",
      note: "test",
    });
  });

  it("cổ tức cổ phiếu gửi asset_id và số lượng", () => {
    expect(buildTransactionPayload({ ...draft, type: "stock_dividend", assetId: "42", quantity: "250" })).toEqual({
      type: "stock_dividend",
      trade_date: "2026-10-14",
      asset_id: "42",
      quantity: "250",
      note: "test",
    });
  });

  it("đổi ngoại tệ gửi tiền nguồn, tiền đích, số tiền và tỷ giá VND/USD", () => {
    expect(buildTransactionPayload({
      ...draft,
      type: "fx_exchange",
      fxFrom: "VND",
      fxTo: "USD",
      amount: "25400000",
      fxRate: "25400",
      fee: "0",
    })).toEqual({
      type: "fx_exchange",
      trade_date: "2026-10-14",
      fx_from: "VND",
      fx_to: "USD",
      amount: "25400000",
      fx_rate: "25400",
      fee: "0",
      note: "test",
    });
  });

  it("danh mục VND gửi currency cho giao dịch tiền; mua không asset_id bị chặn", () => {
    expect(buildTransactionPayload({ ...draft, type: "deposit", amount: "254000000" }, "VND")).toEqual({
      type: "deposit",
      trade_date: "2026-10-14",
      amount: "254000000",
      currency: "VND",
      note: "test",
    });
    expect(() => buildTransactionPayload({ ...draft, assetId: "" }, "VND")).toThrow(/asset_id/);
  });

  it("thiếu tiền mặt hiện đúng đơn vị VND/USD từ details.currency", () => {
    expect(formatShortfall({
      code: "insufficient_cash", message: "x", currency: "VND",
      shortfall: "1200000", field: "amount",
    })).toBe("1.200.000 VND");
    expect(formatShortfall({
      code: "insufficient_cash", message: "x", currency: "USD",
      shortfall: "12.30", field: "quantity",
    })).toBe("12,30 USD");
  });
});

describe("B1 · kiểm tra cổ tức cổ phiếu và tỷ giá", () => {
  it("stock_dividend chỉ cần asset_id và số lượng, không đòi amount", () => {
    const errors = validateTransactionDraft(
      { ...draft, type: "stock_dividend", exchange: "XSTC", assetId: "42", quantity: "250", amount: "" },
      "2026-10-15",
      "VND",
      true,
    );
    expect(errors).toEqual({});
  });

  it("fx_exchange đòi tiền nguồn, tỷ giá và hai tiền khác nhau", () => {
    const errors = validateTransactionDraft(
      { ...draft, type: "fx_exchange", fxFrom: "VND", fxTo: "VND", amount: "", fxRate: "" },
      "2026-10-15",
      "VND",
      true,
    );
    expect(errors.fx_to).toContain("khác nhau");
    expect(errors.amount).toBeTruthy();
    expect(errors.fx_rate).toBeTruthy();
  });
});
