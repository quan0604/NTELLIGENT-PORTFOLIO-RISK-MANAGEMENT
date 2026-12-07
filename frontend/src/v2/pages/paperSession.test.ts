import { describe, expect, it } from "vitest";
import { paperSessionPreview } from "./paperSession";

describe("phiên giấy XSTC dự kiến", () => {
  const sessions = ["2026-11-03", "2026-11-04"];
  it("trước cutoff dùng phiên hiện tại; đúng cutoff chuyển phiên sau", () => {
    expect(paperSessionPreview("XSTC", new Date("2026-11-03T07:44:59Z"), sessions)).toBe("2026-11-03");
    expect(paperSessionPreview("XSTC", new Date("2026-11-03T07:45:00Z"), sessions)).toBe("2026-11-04");
  });
  it("không đoán khi thiếu phiên kế tiếp hoặc chưa có cutoff của sàn", () => {
    expect(paperSessionPreview("XSTC", new Date("2026-11-04T08:00:00Z"), sessions)).toBeNull();
    expect(paperSessionPreview("XNAS", new Date("2026-11-03T07:00:00Z"), sessions)).toBeNull();
    expect(paperSessionPreview("XSTC", new Date("2026-11-03T07:00:00Z"), [])).toBeNull();
  });
});
