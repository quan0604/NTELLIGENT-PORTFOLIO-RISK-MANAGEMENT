import { readFileSync } from "node:fs";
import { fileURLToPath } from "node:url";
import { renderToStaticMarkup } from "react-dom/server";
import { describe, expect, it } from "vitest";
import { ApiError } from "../../api/client";
import { WhatIfDrawer, formatWhatIfError } from "./WhatIfDrawer";

describe("WhatIfDrawer error formatting & drawer layout", () => {
  it("surfaces 422 detail messages instead of generic 'Dữ liệu không hợp lệ.'", () => {
    const priceErr = new ApiError(422, {
      code: "validation_error",
      message: "Dữ liệu không hợp lệ.",
      request_id: "req_wi_price",
      details: [
        {
          field: "price",
          code: "price_unavailable",
          message: "Mã chưa có giá, hãy nhập giá.",
        },
      ],
    });
    const formattedPrice = formatWhatIfError(priceErr);
    expect(formattedPrice).toContain("Mã chưa có giá, hãy nhập giá.");
    expect(formattedPrice).toContain("req_wi_price");
    expect(formattedPrice).not.toContain("Dữ liệu không hợp lệ.");

    const fxErr = new ApiError(422, {
      code: "validation_error",
      message: "Dữ liệu không hợp lệ.",
      request_id: "req_wi_fx",
      details: [
        {
          field: "trade_date",
          code: "missing_fx",
          message: "Thiếu tỷ giá USD/VND ngày 28/12/2026.",
        },
      ],
    });
    expect(formatWhatIfError(fxErr)).toContain("Thiếu tỷ giá USD/VND ngày 28/12/2026.");
  });

  it("maps 409 insufficient_cash and insufficient_quantity to clear Vietnamese messages", () => {
    const cashErr = new ApiError(409, {
      code: "insufficient_cash",
      message: "Giao dịch làm số dư âm ở một mốc sự kiện.",
      request_id: "req_wi_cash",
    });
    expect(formatWhatIfError(cashErr)).toContain("Không đủ tiền mặt cho lệnh này.");
    expect(formatWhatIfError(cashErr)).toContain("req_wi_cash");

    const qtyErr = new ApiError(409, {
      code: "insufficient_quantity",
      message: "Không đủ số lượng.",
      request_id: "req_wi_qty",
    });
    expect(formatWhatIfError(qtyErr)).toContain("Danh mục không nắm đủ số lượng để bán.");
    expect(formatWhatIfError(qtyErr)).toContain("req_wi_qty");
  });

  it("wraps comparison table in .tbl-wrap with .whatif-tbl and uses .form-grid-2", () => {
    const html = renderToStaticMarkup(
      <WhatIfDrawer
        open={true}
        portfolioId="pf-1"
        csrfToken="csrf"
        defaultSymbol="MSA"
        onClose={() => {}}
      />,
    );
    expect(html).toContain('class="form-grid-2"');
    expect(html).toContain('class="tbl-wrap"');
    expect(html).toContain('class="tbl whatif-tbl"');
  });

  it("keeps drawer footer pinned with .drawer-b min-height: 0 and compact .whatif-tbl styles", () => {
    const css = readFileSync(fileURLToPath(new URL("../design/additions.css", import.meta.url)), "utf8");
    expect(css).toMatch(/\.drawer-b\s*\{[^}]*min-height:\s*0/);
    expect(css).toMatch(/\.whatif-tbl\s+th,\s*\.whatif-tbl\s+td\s*\{[^}]*padding:/);
    expect(css).toMatch(/\.whatif-tbl\s+td:first-child\s*\{[^}]*white-space:\s*normal/);
  });
});
