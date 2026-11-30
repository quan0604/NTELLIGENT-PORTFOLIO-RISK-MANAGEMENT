import { describe, expect, it } from "vitest";
import { SHARED_STATUSES, isSharedStatus, parseRetryAfter, statusCopy } from "./status";

describe("Retry-After", () => {
  it("đọc số giây nguyên", () => {
    expect(parseRetryAfter("30")).toBe(30);
    expect(parseRetryAfter(" 0 ")).toBe(0);
  });
  it("đọc ngày HTTP thành số giây còn lại, không âm", () => {
    const now = Date.parse("2026-11-30T10:00:00Z");
    expect(parseRetryAfter("Mon, 30 Nov 2026 10:01:30 GMT", now)).toBe(90);
    expect(parseRetryAfter("Mon, 30 Nov 2026 09:59:00 GMT", now)).toBe(0);
  });
  it("thiếu hoặc sai thì null", () => {
    expect(parseRetryAfter(null)).toBeNull();
    expect(parseRetryAfter("")).toBeNull();
    expect(parseRetryAfter("ngày mai")).toBeNull();
    expect(parseRetryAfter("-5")).toBeNull();
  });
});

describe("nhóm trạng thái dùng chung", () => {
  it("có đủ 401, 403, 404, 409, 413, 422, 429 và 503", () => {
    expect([...SHARED_STATUSES]).toEqual([401, 403, 404, 409, 413, 422, 429, 503]);
    expect(isSharedStatus(429)).toBe(true);
    expect(isSharedStatus(500)).toBe(false);
  });

  it("429 đọc Retry-After và báo số giây cần chờ", () => {
    const copy = statusCopy(429, "30");
    expect(copy.title).toBe("Quá nhiều yêu cầu");
    expect(copy.body).toBe("Thử lại sau 30 giây.");
    expect(copy.retryAfterSeconds).toBe(30);
    expect(copy.retryable).toBe(true);
  });

  it("429 không có Retry-After thì không bịa số giây", () => {
    const copy = statusCopy(429, null);
    expect(copy.retryAfterSeconds).toBeNull();
    expect(copy.body).toBe("Thử lại sau ít phút.");
  });

  it("503 có hoặc không có Retry-After", () => {
    expect(statusCopy(503, "120").body).toBe("Thử lại sau 120 giây.");
    expect(statusCopy(503).body).toBe("Thử lại sau ít phút.");
    expect(statusCopy(503).retryable).toBe(true);
  });

  it("401 và 403 không gợi ý thử lại vô ích", () => {
    expect(statusCopy(401).retryable).toBe(false);
    expect(statusCopy(403).retryable).toBe(false);
    expect(statusCopy(404).retryable).toBe(false);
  });

  it("413 ghi giới hạn 2 MB (2.097.152 byte)", () => {
    const copy = statusCopy(413);
    expect(copy.title).toBe("Tệp quá lớn");
    expect(copy.body).toContain("2 MB (2.097.152 byte)");
    expect(copy.body).not.toContain("3 MB");
  });

  it("409 và 422 cho phép tải lại hoặc sửa rồi gửi lại", () => {
    expect(statusCopy(409).retryable).toBe(true);
    expect(statusCopy(422).body).toBe("Kiểm tra các ô được đánh dấu rồi gửi lại.");
  });
});
