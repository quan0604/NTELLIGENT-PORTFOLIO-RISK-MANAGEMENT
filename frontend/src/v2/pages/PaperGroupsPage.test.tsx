import { renderToStaticMarkup } from "react-dom/server";
import { afterEach, describe, expect, it, vi } from "vitest";
import { getPaperGroups } from "../../api/resources";
import type { PaperGroup } from "../../api/types";
import { PaperGroupList, PaperGroupsPage, upsertPaperGroup } from "./PaperGroupsPage";

const OWNED: PaperGroup = { id: "g-1", name: "Lớp A", join_code: "ABC12345", portfolio_id: "p-1", start_cash: "100000000", currency: "VND", start_date: "2026-01-01", end_date: "2026-12-31" };
const JOINED: PaperGroup = { ...OWNED, id: "g-2", name: "Lớp B", join_code: null, portfolio_id: "p-2" };

describe("tải danh sách nhóm giấy", () => {
  afterEach(() => {
    vi.unstubAllGlobals();
  });

  it("gọi GET /api/v1/paper-groups và trả về đúng mục trong items", async () => {
    const fetchMock = vi.fn(async (_input: RequestInfo | URL, _init?: RequestInit) =>
      new Response(JSON.stringify({ items: [OWNED, JOINED] }), { status: 200, headers: { "Content-Type": "application/json" } }),
    );
    vi.stubGlobal("fetch", fetchMock);

    const result = await getPaperGroups();

    expect(result.items.map((item) => item.id)).toEqual(["g-1", "g-2"]);
    const [url, init] = fetchMock.mock.calls[0];
    expect(url).toBe("/api/v1/paper-groups");
    expect(init?.method ?? "GET").toBe("GET");
  });

  it("lỗi máy chủ được ném ra để trang hiện trạng thái lỗi có nút thử lại", async () => {
    vi.stubGlobal("fetch", vi.fn(async () =>
      new Response(JSON.stringify({ error: { code: "internal", message: "Lỗi nội bộ." } }), { status: 500, headers: { "Content-Type": "application/json" } }),
    ));

    await expect(getPaperGroups()).rejects.toMatchObject({ status: 500, code: "internal" });
  });

  it("đưa nhóm vừa tạo hoặc tham gia lên đầu, thay bản cũ cùng id thay vì nhân đôi", () => {
    expect(upsertPaperGroup([OWNED], JOINED).map((item) => item.id)).toEqual(["g-2", "g-1"]);
    const renamed = { ...OWNED, name: "Lớp A đổi tên" };
    expect(upsertPaperGroup([OWNED, JOINED], renamed)).toEqual([renamed, JOINED]);
  });

  it("danh sách hiện tên nhóm, đánh dấu nhóm đang mở và không in mã tham gia", () => {
    const markup = renderToStaticMarkup(<PaperGroupList groups={[OWNED, JOINED]} activeId="g-2" onSelect={() => {}} />);
    expect(markup).toContain("Lớp A");
    expect(markup).toContain("Lớp B");
    expect(markup).toContain('aria-pressed="true"');
    expect(markup).not.toContain("ABC12345");
  });

  it("trang mở ra ở trạng thái đang tải, không còn câu yêu cầu tham gia lại bằng mã", () => {
    const markup = renderToStaticMarkup(<PaperGroupsPage csrfToken="csrf" group={null} onGroup={() => {}} />);
    expect(markup).toContain("Đang tải danh sách nhóm");
    expect(markup).not.toContain("tham gia lại");
  });
});
