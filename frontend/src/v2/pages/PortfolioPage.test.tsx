import { describe, expect, it, vi } from "vitest";
import { renderToStaticMarkup } from "react-dom/server";
import type { Portfolio } from "../../api/types";
import { ApiError } from "../../api/client";

const { usePortfolioDataMock } = vi.hoisted(() => ({ usePortfolioDataMock: vi.fn() }));

vi.mock("../portfolio/hooks", async (importOriginal) => {
  const actual = await importOriginal<typeof import("../portfolio/hooks")>();
  return { ...actual, usePortfolioData: usePortfolioDataMock };
});

import { PortfolioPage } from "./PortfolioPage";

const portfolio: Portfolio = {
  id: "portfolio-b4",
  name: "Danh mục kiểm thử",
  description: "",
  base_currency: "VND",
  transaction_count: 0,
  created_at: "2026-11-01T00:00:00Z",
  updated_at: "2026-11-01T00:00:00Z",
};

describe("trang Danh mục khi analytics lỗi", () => {
  it("vẫn hiển thị thẻ AI độc lập để dùng ngày chốt do người dùng chọn", () => {
    usePortfolioDataMock.mockReturnValue({
      loading: false,
      error: new ApiError(422, { code: "validation_error", message: "Ngày chốt không hợp lệ." }),
      dashboard: null,
      holdings: null,
      retry: vi.fn(),
    });

    const html = renderToStaticMarkup(
      <PortfolioPage
        portfolios={{ loading: false, items: [portfolio], error: null, retry: vi.fn() }}
        selectedId={portfolio.id}
        csrfToken="csrf-test"
        userId="user-test"
        onCreated={vi.fn()}
      />,
    );

    expect(html).toContain("Tóm tắt AI");
    expect(html).toContain("HTTP 422");
    expect(html).toContain("Chọn ngày chốt ở trên để tạo tóm tắt.");
    expect(html).toContain('disabled=""');
  });
});
