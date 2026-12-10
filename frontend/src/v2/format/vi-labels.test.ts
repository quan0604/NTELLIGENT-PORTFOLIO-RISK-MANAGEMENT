import { describe, expect, it } from "vitest";
import { formatViDateTime, localizeAlertText, reportPeriodLabel } from "./vi-labels";

describe("nhãn thông báo (L6)", () => {
  it("thay mã loại cảnh báo đã biết bằng nhãn tiếng Việt", () => {
    expect(localizeAlertText("Quy tắc price_change đã bắn")).toBe("Quy tắc Biến động giá đã bắn");
    expect(localizeAlertText("weight_above, drawdown_below")).toBe("Tỷ trọng vượt ngưỡng, Sụt giảm");
    expect(localizeAlertText("missing_price và sync_failed")).toBe("Thiếu giá và Đồng bộ thất bại");
  });

  it("không đoán thêm: mã lạ hoặc mã chỉ là một phần của từ khác giữ nguyên", () => {
    expect(localizeAlertText("price_change_v2")).toBe("price_change_v2");
    expect(localizeAlertText("Nội dung do máy chủ gửi")).toBe("Nội dung do máy chủ gửi");
  });

  it("thời gian ISO có micro giây thành dạng vi-VN theo giờ Việt Nam, không lộ chuỗi gốc", () => {
    const text = formatViDateTime("2026-12-10T13:14:01.913062Z");
    expect(text).toContain("10/12/2026");
    // 13:14 UTC là 20:14 giờ Việt Nam (UTC+7).
    expect(text).toContain("20:14");
    expect(text).not.toContain("T13");
    expect(text).not.toContain("913062");
    expect(text).not.toContain("Z");
  });

  it("chuỗi thời gian không đọc được hiện thông báo rõ ràng", () => {
    expect(formatViDateTime("không phải ngày")).toBe("Không rõ thời gian");
  });
});

describe("nhãn kỳ báo cáo (L6)", () => {
  it("bốn loại kỳ có nhãn tiếng Việt", () => {
    expect(reportPeriodLabel("month")).toBe("Kỳ tháng");
    expect(reportPeriodLabel("quarter")).toBe("Kỳ quý");
    expect(reportPeriodLabel("year")).toBe("Kỳ năm");
    expect(reportPeriodLabel("custom")).toBe("Kỳ tùy chọn");
  });

  it("mã kỳ lạ hiện 'Kỳ khác' thay vì lộ mã máy", () => {
    expect(reportPeriodLabel("weekly")).toBe("Kỳ khác");
  });
});
