import { renderToStaticMarkup } from "react-dom/server";
import { describe, expect, it } from "vitest";
import { ApiError } from "../../api/client";
import { ReportDrawer } from "./ReportDrawer";
import {
  TransactionDrawer,
  buildTransactionPayload,
  formatTransactionError,
  shouldShowSymbolField,
} from "./TransactionDrawer";

describe("TransactionDrawer v2 payload & error handling", () => {
  it("includes portfolio currency on deposit and withdrawal", () => {
    expect(
      buildTransactionPayload({
        kind: "deposit",
        isoDate: "2026-09-01",
        portfolioCurrency: "VND",
        parsedPrice: 1000000,
        trimmedSymbol: "",
        matchedAssetId: null,
        qtyText: "",
        feeString: "0",
      }),
    ).toEqual({
      type: "deposit",
      trade_date: "2026-09-01",
      amount: "1000000",
      currency: "VND",
    });

    expect(
      buildTransactionPayload({
        kind: "withdrawal",
        isoDate: "2026-09-01",
        portfolioCurrency: "USD",
        parsedPrice: 500,
        trimmedSymbol: "",
        matchedAssetId: null,
        qtyText: "",
        feeString: "0",
      }),
    ).toEqual({
      type: "withdrawal",
      trade_date: "2026-09-01",
      amount: "500",
      currency: "USD",
    });
  });

  it("omits currency from buy and sell even when matchedAssetId is present", () => {
    const buyPayload = buildTransactionPayload({
      kind: "buy",
      isoDate: "2026-10-13",
      portfolioCurrency: "VND",
      parsedPrice: 69567,
      trimmedSymbol: "MSA",
      matchedAssetId: "asset-msa",
      qtyText: "100",
      feeString: "10435",
    });

    expect(buyPayload).toEqual({
      type: "buy",
      trade_date: "2026-10-13",
      asset_id: "asset-msa",
      quantity: "100",
      price: "69567",
      fee: "10435",
    });
    expect("currency" in buyPayload).toBe(false);
  });

  it("hides symbol field and sends currency without symbol for dividend", () => {
    expect(shouldShowSymbolField("dividend")).toBe(false);
    expect(shouldShowSymbolField("deposit")).toBe(false);
    expect(shouldShowSymbolField("buy")).toBe(true);
    expect(shouldShowSymbolField("sell")).toBe(true);

    const divPayload = buildTransactionPayload({
      kind: "dividend",
      isoDate: "2026-10-13",
      portfolioCurrency: "VND",
      parsedPrice: 250000,
      trimmedSymbol: "FPT",
      matchedAssetId: null,
      qtyText: "",
      feeString: "0",
    });

    expect(divPayload).toEqual({
      type: "dividend",
      trade_date: "2026-10-13",
      amount: "250000",
      currency: "VND",
    });
    expect("symbol" in divPayload).toBe(false);
  });

  it("surfaces 422 missing_fx detail message and request id", () => {
    const err = new ApiError(422, {
      code: "validation_error",
      message: "Dữ liệu không hợp lệ.",
      request_id: "req_14j9g8h2x4yv",
      details: [
        {
          field: "trade_date",
          code: "missing_fx",
          message: "Thiếu tỷ giá USD/VND ngày 01/09/2026.",
        },
      ],
    });

    const formatted = formatTransactionError(err);
    expect(formatted).toContain("Thiếu tỷ giá USD/VND ngày 01/09/2026.");
    expect(formatted).toContain("req_14j9g8h2x4yv");
  });

  it("uses form-grid-2 class for two-column rows in TransactionDrawer and ReportDrawer", () => {
    const txHtml = renderToStaticMarkup(
      <TransactionDrawer
        open={true}
        portfolioId="pf-1"
        portfolioCurrency="VND"
        cash={10000000}
        csrfToken="csrf"
        onClose={() => {}}
        onCreated={() => {}}
      />,
    );
    const reportHtml = renderToStaticMarkup(
      <ReportDrawer
        open={true}
        portfolioId="pf-1"
        csrfToken="csrf"
        onClose={() => {}}
        onCreated={() => {}}
      />,
    );
    expect(txHtml).toContain('class="form-grid-2"');
    expect(reportHtml).toContain('class="form-grid-2"');
  });
});
