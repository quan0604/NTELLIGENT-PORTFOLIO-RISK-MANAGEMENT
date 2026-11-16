import { describe, expect, it } from "vitest";
import {
  affectedDateFromMessages,
  buildTransactionPayload,
  createEmptyTransactionDraft,
  formatDecimal,
  formatMoney,
  formatSignedMoney,
  sortTransactions,
  validateTransactionDraft,
  type TransactionDraft,
} from "./transaction-model";
import type { Transaction } from "../../api/types";

const draft: TransactionDraft = {
  type: "buy",
  tradeDate: "2026-10-14",
  symbol: "DEMO",
  amount: "1000.00",
  quantity: "5.25",
  price: "100.00",
  fee: "2.00",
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
});

describe("transaction validation and display", () => {
  it("keeps a local ISO calendar date and accepts only positive decimal amounts", () => {
    const date = new Date(2026, 9, 15, 23, 30);
    expect(createEmptyTransactionDraft(date).tradeDate).toBe("2026-10-15");

    const errors = validateTransactionDraft({ ...draft, type: "deposit", amount: "0.00" });
    expect(errors.amount).toBe("Số tiền phải là số USD lớn hơn 0.");
    expect(validateTransactionDraft({ ...draft, type: "deposit", amount: "1000.25" })).toEqual({});
  });

  it("formats exact decimal strings for USD and quantities", () => {
    expect(formatDecimal("1234567.5")).toBe("1.234.567,5");
    expect(formatMoney("1097")).toBe("1.097,00 USD");
    expect(formatSignedMoney("38.20")).toBe("+38,20 USD");
    expect(formatSignedMoney("-2.00")).toBe("−2,00 USD");
  });

  it("finds the first affected trade date returned by the API", () => {
    expect(affectedDateFromMessages(["Chỉ còn 3 DEMO vào ngày 2026-10-15."])).toBe("2026-10-15");
    expect(affectedDateFromMessages(["Số lượng không đủ."])).toBeNull();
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
