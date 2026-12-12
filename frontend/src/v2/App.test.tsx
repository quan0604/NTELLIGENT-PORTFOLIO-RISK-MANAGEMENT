import { renderToStaticMarkup } from "react-dom/server";
import { describe, expect, it } from "vitest";
import {
  BottomNav,
  IMPLEMENTED_PAGE_IDS,
  NAV_ITEMS,
  SignedInShell,
  V2App,
  hashAfterPortfolioChange,
  pageFromHash,
  visibleNavItems,
} from "./App";
import type { SessionContextValue, SessionRole } from "./session";
import { ThemeProvider } from "./ThemeProvider";
import { THEME_LABELS } from "./theme";
import { MarketPage, MarketPicker, pickerOptions } from "./market/MarketPage";

function sessionValue(role: SessionRole): SessionContextValue {
  return {
    status: "signed-in",
    role,
    csrfToken: "csrf-test",
    userId: "user-test",
    error: null,
    notice: null,
    signIn: () => undefined,
    signOut: async () => undefined,
    retry: () => undefined,
    clearNotice: () => undefined,
  };
}

function render(role: SessionRole = "user"): string {
  return renderToStaticMarkup(
    <ThemeProvider>
      <SignedInShell session={sessionValue(role)} />
    </ThemeProvider>,
  ).replace(/<!-- -->/g, "");
}

describe("khung v2 (L1)", () => {
  it("có thanh trên với logo, tìm mã, chọn danh mục, thông báo, tài khoản và đăng xuất", () => {
    const html = render();
    expect(html).toContain('<header class="v2-topbar"');
    expect(html).toContain("IPRM");
    expect(html).toContain('aria-label="Tìm mã nhanh"');
    expect(html).toContain('for="v2-portfolio"');
    expect(html).toContain("Chọn danh mục");
    expect(html).toContain('aria-label="Thông báo"');
    expect(html).toContain('aria-label="Tài khoản"');
    expect(html).toContain("Đăng xuất");
  });

  it("chọn danh mục vô hiệu khi đang tải, và nói rõ điều đó (L3)", () => {
    const html = render();
    expect(html).toMatch(/<select[^>]*disabled/);
    expect(html).toContain("Đang tải danh mục…");
    expect(html).toContain("Đang tải danh sách danh mục.");
  });

  it("có sidebar thu gọn và thanh điều hướng dưới", () => {
    const html = render();
    expect(html).toContain('class="v2-sidebar"');
    expect(html).toContain('aria-expanded="true"');
    expect(html).toContain('class="v2-bottom-nav"');
    expect(html).toContain('aria-label="Điều hướng chính"');
  });

  it("chủ đề có ba lựa chọn đúng nhãn, mặc định theo hệ điều hành", () => {
    const html = render();
    expect(html).toContain(THEME_LABELS.system);
    expect(html).toContain(THEME_LABELS.light);
    expect(html).toContain(THEME_LABELS.dark);
    const systemInput = html.match(/<input[^>]*value="system"[^>]*>/)?.[0] ?? "";
    expect(systemInput).toContain('checked=""');
  });

  it("mỗi mục điều hướng có nhãn tiếng Việt và lát phụ trách; Khung và trạng thái không nằm trong menu (L4)", () => {
    expect(NAV_ITEMS.map((item) => item.label)).toEqual([
      "Danh mục",
      "Giao dịch",
      "Rủi ro",
      "Nhập sao kê",
      "Thị trường",
      "Bàn biểu đồ",
      "Danh sách theo dõi",
      "Bộ lọc mã",
      "So sánh chỉ số",
      "Nhóm giấy",
      "Lệnh giấy",
      "Cảnh báo",
      "Báo cáo",
      "Hồ sơ rủi ro",
      "Quản trị",
    ]);
    expect(NAV_ITEMS.map((item) => item.slice)).toEqual(["L3", "L4", "L5", "B2", "V3", "V3", "B2", "B2", "B2", "B3", "B3", "B3", "B4", "L5", "L6"]);
  });

  it("hash rỗng mở Danh mục, không mở trang khung mẫu (L4)", () => {
    const html = render();
    expect(html).toContain('<h1>Danh mục</h1>');
    expect(html).not.toContain("Khung và trạng thái dùng chung");
    expect(html).not.toContain("Tệp vượt 2 MB");
  });

  it("menu desktop và thanh dưới không có liên kết tới trang khung", () => {
    for (const role of ["user", "admin"] as const) {
      const html = render(role);
      expect(html).not.toContain('href="#/khung"');
      expect(html).not.toContain("Khung và trạng thái");
    }
    expect(renderToStaticMarkup(<BottomNav page="danh-muc" items={visibleNavItems("user")} />)).not.toContain("#/khung");
  });

  it("logo trên thanh trên trỏ về Danh mục", () => {
    expect(render()).toContain('class="v2-brand" href="#/danh-muc"');
  });
});

describe("cổng phiên v2 (L6)", () => {
  it("trong lúc chờ /auth/me, chỉ hiện trạng thái đang kiểm phiên, chưa lộ khung", () => {
    const html = renderToStaticMarkup(<V2App />).replace(/<!-- -->/g, "");
    expect(html).toContain("Đang kiểm tra phiên đăng nhập…");
    expect(html).not.toContain('class="v2-topbar"');
    expect(html).not.toContain("Chào mừng trở lại");
  });

  it("không có phiên thì không hiện thanh điều hướng yêu cầu đăng nhập", () => {
    expect(render("user")).not.toContain("Quản trị");
    expect(render(null)).not.toContain("Quản trị");
  });
});

describe("chọn trang theo hash", () => {
  it("hash hợp lệ chọn đúng trang", () => {
    expect(pageFromHash("#/giao-dich")).toBe("giao-dich");
    expect(pageFromHash("#danh-muc")).toBe("danh-muc");
  });

  it("hash lạ hoặc rỗng về Danh mục (L4)", () => {
    expect(pageFromHash("")).toBe("danh-muc");
    expect(pageFromHash("#/khong-co")).toBe("danh-muc");
  });

  it("tuyến khung vẫn mở trực tiếp được bằng #/khung dù không nằm trong menu", () => {
    expect(pageFromHash("#/khung")).toBe("khung");
    expect(NAV_ITEMS.map((item) => item.id)).not.toContain("khung");
  });

  it("#/ma mở trang Thị trường, có hay không có mã và tab", () => {
    expect(pageFromHash("#/ma")).toBe("ma");
    expect(pageFromHash("#/ma?a=3&tab=tong-quan")).toBe("ma");
    expect(NAV_ITEMS.find((item) => item.id === "ma")).toMatchObject({ label: "Thị trường", slice: "V3" });
    expect(NAV_ITEMS.find((item) => item.id === "bieu-do")).toMatchObject({ label: "Bàn biểu đồ", slice: "V3" });
    expect(pageFromHash("#/bieu-do?s=XAUUSD&i=5m")).toBe("bieu-do");
    expect(IMPLEMENTED_PAGE_IDS).toContain("bieu-do");
  });

  it("trang Thị trường đã triển khai nên không rơi vào trang chờ", () => {
    expect(IMPLEMENTED_PAGE_IDS).toContain("ma");
    expect(IMPLEMENTED_PAGE_IDS).toContain("khung");
  });
});

describe("đổi danh mục giữ mã đang xem", () => {
  it("ở trang Thị trường giữ mã và tab, chỉ đổi tham số danh mục", () => {
    expect(hashAfterPortfolioChange("#/ma?a=3&tab=ky-thuat", "p2")).toBe("#/ma?a=3&tab=ky-thuat&p=p2");
    expect(hashAfterPortfolioChange("#/ma?a=3&tab=tong-quan&p=p1", "p2")).toBe("#/ma?a=3&tab=tong-quan&p=p2");
  });

  it("ở trang Thị trường chưa có mã thì chỉ giữ trang và danh mục", () => {
    expect(hashAfterPortfolioChange("#/ma", "p2")).toBe("#/ma?p=p2");
  });

  it("các trang khác giữ hành vi cũ", () => {
    expect(hashAfterPortfolioChange("#/danh-muc", "p2")).toBe("#/danh-muc?p=p2");
    expect(hashAfterPortfolioChange("#/rui-ro?p=p1", "p2")).toBe("#/rui-ro?p=p2");
  });
});

describe("T36 điều hướng báo cáo", () => {
  it("có đường vào trang báo cáo định kỳ", () => {
    expect(NAV_ITEMS.map((item) => item.id)).toContain("bao-cao");
    expect(pageFromHash("#/bao-cao")).toBe("bao-cao");
  });
});
describe("quyền Quản trị và điều hướng mobile (G-UI1-IMP-1-R1)", () => {
  it("tài khoản thường và chưa có phiên không thấy Quản trị; admin thấy đủ sáu mục", () => {
    expect(visibleNavItems("user").map((item) => item.id)).not.toContain("quan-tri");
    expect(visibleNavItems(null).map((item) => item.id)).not.toContain("quan-tri");
    expect(visibleNavItems("admin").map((item) => item.id)).toContain("quan-tri");
    expect(visibleNavItems("admin")).toHaveLength(NAV_ITEMS.length);
  });

  it("giao diện mặc định không đưa Quản trị vào bất kỳ thanh nào khi chưa có phiên admin", () => {
    expect(render("user")).not.toContain("Quản trị");
  });

  it("admin có mục Quản trị trong sidebar", () => {
    const html = render("admin");
    expect(html).toContain('href="#/quan-tri"');
    expect(html).toContain("Quản trị");
  });

  it("thanh dưới hiện bốn mục đầu và nút Thêm; Hồ sơ rủi ro nằm trong Thêm", () => {
    const html = renderToStaticMarkup(<BottomNav page="danh-muc" items={visibleNavItems("user")} />);
    expect(html).toContain('aria-controls="v2-bottom-more-panel"');
    expect(html).toContain('aria-expanded="false"');
    expect(html).toContain("<span>Thêm</span>");
    expect(html).toMatch(/<div id="v2-bottom-more-panel" class="v2-bottom-more-panel" hidden=""/);
    const panel = html.slice(html.indexOf('id="v2-bottom-more-panel"'));
    expect(panel).toContain("Hồ sơ rủi ro");
    expect(panel).not.toContain("Quản trị");
  });

  it("admin có Quản trị trong Thêm; trang đang mở trong Thêm được đánh dấu và có aria-current", () => {
    const html = renderToStaticMarkup(<BottomNav page="quan-tri" items={visibleNavItems("admin")} />);
    const panel = html.slice(html.indexOf('id="v2-bottom-more-panel"'));
    expect(panel).toContain("Quản trị");
    expect(panel).toMatch(/class="v2-bottom-more-link is-active" aria-current="page"[^>]*>/);
    expect(html).toMatch(/class="v2-bottom-link is-active"[^>]*aria-controls="v2-bottom-more-panel"/);
  });

  it("mục chính không có aria-current khi trang đang mở nằm trong Thêm", () => {
    const html = renderToStaticMarkup(<BottomNav page="ho-so-rui-ro" items={visibleNavItems("user")} />);
    const primary = html.slice(0, html.indexOf('id="v2-bottom-more-panel"'));
    expect(primary).not.toContain('aria-current="page"');
  });
});

describe("trang Thị trường: chọn mã", () => {
  it("khi địa chỉ đã có mã vẫn hiện bộ chọn Chọn mã (không chỉ có chữ trên tiêu đề)", () => {
    const html = renderToStaticMarkup(<MarketPage hash="#/ma?a=3&tab=tong-quan" portfolioId={null} />).replace(
      /<!-- -->/g,
      "",
    );
    expect(html).toContain('for="mk-asset-picker"');
    expect(html).toContain("Chọn mã");
    expect(html).toContain('<select id="mk-asset-picker"');
  });

  it("bộ chọn dùng control select gốc, giá trị là asset ID và có sàn để phân biệt mã trùng tên", () => {
    const html = renderToStaticMarkup(
      <MarketPicker
        value="2"
        catalogError={false}
        onChange={() => undefined}
        options={[
          { id: "1", label: "FPT · HOSE" },
          { id: "2", label: "MSA · HOSE" },
          { id: "9", label: "MSA · HNX" },
        ]}
      />,
    ).replace(/<!-- -->/g, "");
    expect(html).toMatch(/<option value="1">FPT · HOSE<\/option>/);
    expect(html).toMatch(/<option value="2"[^>]*selected=""[^>]*>MSA · HOSE<\/option>/);
    expect(html).toMatch(/<option value="9">MSA · HNX<\/option>/);
  });

  it("chỉ lấy mã có asset ID, giữ mã đang xem khi nó không nằm trong danh mục", () => {
    const catalog = [
      { symbol: "FPT", name: "FPT", asset_type: "stock", sector: null, currency: "VND", exchange: "HOSE", id: "1" },
      { symbol: "BAD", name: "Bỏ qua", asset_type: "stock", sector: null, currency: "VND", exchange: "HOSE" },
    ] as const;
    expect(pickerOptions(catalog, "1", "FPT · HOSE")).toEqual([{ id: "1", label: "FPT · HOSE" }]);
    expect(pickerOptions(catalog, "7", "Mã đang xem")).toEqual([
      { id: "7", label: "Mã đang xem" },
      { id: "1", label: "FPT · HOSE" },
    ]);
  });

  it("báo lỗi danh mục bằng vùng thông báo, bộ chọn vẫn giữ mã hiện tại", () => {
    const html = renderToStaticMarkup(
      <MarketPicker value="3" catalogError onChange={() => undefined} options={[{ id: "3", label: "Mã đang xem" }]} />,
    );
    expect(html).toContain('role="status"');
    expect(html).toContain("Không tải được danh sách mã.");
    expect(html).toContain('value="3"');
  });
});
