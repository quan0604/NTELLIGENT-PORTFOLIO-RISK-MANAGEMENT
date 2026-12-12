import { describe, expect, it } from "vitest";
import { ApiError } from "../../api/client";
import { mapPriceAlert, normalizeTargetPrice, type PriceAlert, type PriceAlertWire } from "../../api/workspace";
import {
  alertErrorMessage,
  alertsForChart,
  createTriggerTracker,
  directionLabel,
  emailStatusLabel,
  formatAlertLine,
  formatUtcTime,
  isInPriceAxis,
  priceAtY,
  priceToTargetText,
} from "./alert-model";

function alert(overrides: Partial<PriceAlert> & { id: number }): PriceAlert {
  return {
    instrument_id: 1,
    symbol: "BTCUSDT",
    source: "binance_spot",
    direction: "cross_up",
    status: "active",
    target_price: "67005.37",
    created_at: "2026-12-12T13:00:00Z",
    triggered_at: null,
    triggered_price: null,
    email_status: null,
    ...overrides,
  };
}

describe("nhãn trạng thái email", () => {
  it("phân biệt đủ bốn nhánh", () => {
    expect(emailStatusLabel("pending")).toBe("Đang gửi");
    expect(emailStatusLabel("sent")).toBe("Đã gửi email");
    expect(emailStatusLabel("failed")).toBe("Gửi email lỗi");
    expect(emailStatusLabel("skipped")).toBe("Chưa cấu hình email");
    const labels = new Set(["pending", "sent", "failed", "skipped"].map((s) => emailStatusLabel(s as PriceAlert["email_status"])));
    expect(labels.size).toBe(4);
  });

  it("cảnh báo chưa kích hoạt không có nhãn email", () => {
    expect(emailStatusLabel(null)).toBe("");
  });
});

describe("dòng cảnh báo", () => {
  it("có mã, hướng và mức giá theo định dạng tiếng Việt", () => {
    expect(directionLabel("cross_up")).toBe("vượt lên");
    expect(directionLabel("cross_down")).toBe("xuống dưới");
    expect(formatAlertLine(alert({ id: 1 }))).toBe("BTCUSDT vượt lên 67.005,37");
    expect(formatAlertLine(alert({ id: 2, symbol: "XAUUSD", direction: "cross_down", target_price: "3750" }))).toBe(
      "XAUUSD xuống dưới 3.750",
    );
  });
});

describe("đổi toạ độ Y sang giá", () => {
  const linear = { coordinateToPrice: (y: number) => 1000 - y * 2 };

  it("đổi đúng theo hàm chuyển mẫu của series", () => {
    expect(priceAtY(linear, 100)).toBe(800);
    expect(priceAtY(linear, 0)).toBe(1000);
  });

  it("trả null khi toạ độ không hữu hạn hoặc series chưa có giá", () => {
    expect(priceAtY(linear, Number.NaN)).toBeNull();
    expect(priceAtY({ coordinateToPrice: () => null }, 10)).toBeNull();
    expect(priceAtY({ coordinateToPrice: () => -5 }, 10)).toBeNull();
  });

  it("vùng trục giá là phần bên phải của chart, tính từ chiều rộng priceScale", () => {
    expect(isInPriceAxis(739.9, 800, 60)).toBe(false);
    expect(isInPriceAxis(740, 800, 60)).toBe(true);
    expect(isInPriceAxis(799, 800, 60)).toBe(true);
  });

  it("giá đích lấy từ con trỏ được làm tròn theo số lẻ của mã và không âm", () => {
    expect(priceToTargetText(67005.3712, 2)).toBe("67005.37");
    expect(priceToTargetText(3750.4, 0)).toBe("3750");
    expect(priceToTargetText(0, 2)).toBeNull();
    expect(priceToTargetText(Number.NaN, 2)).toBeNull();
  });
});

describe("lọc đường cảnh báo theo mã và nguồn", () => {
  const alerts = [
    alert({ id: 1 }),
    alert({ id: 2, source: "simulated" }),
    alert({ id: 3, instrument_id: 2, symbol: "XAUUSD", source: "binance_futures" }),
    alert({ id: 4, status: "triggered" }),
    alert({ id: 5, status: "cancelled" }),
  ];

  it("chỉ vẽ cảnh báo đang chạy của đúng mã và đúng nguồn đang hiển thị", () => {
    expect(alertsForChart(alerts, 1, "binance_spot").map((item) => item.id)).toEqual([1]);
    expect(alertsForChart(alerts, 1, "simulated").map((item) => item.id)).toEqual([2]);
  });

  it("khi xem dữ liệu mô phỏng thì không vẽ đường của cảnh báo Binance", () => {
    expect(alertsForChart(alerts, 1, "simulated").some((item) => item.source.startsWith("binance"))).toBe(false);
  });

  it("chưa có nguồn hoặc chưa có mã thì không vẽ gì", () => {
    expect(alertsForChart(alerts, 1, null)).toEqual([]);
    expect(alertsForChart(alerts, null, "binance_spot")).toEqual([]);
  });
});

describe("chống toast trùng", () => {
  it("lần tải đầu có lịch sử đã kích hoạt thì không hiện toast", () => {
    const tracker = createTriggerTracker();
    const history = [alert({ id: 1, status: "triggered", triggered_at: "2026-12-12T12:00:00Z" })];
    expect(tracker.observe(history)).toEqual([]);
  });

  it("mã mới được backend xác nhận chỉ hiện một lần, kể cả tải lại nhiều lần hoặc đổi riêng trạng thái email", () => {
    const tracker = createTriggerTracker();
    tracker.observe([]);
    const fired = alert({ id: 7, status: "triggered", triggered_price: "67010", email_status: "pending" });
    expect(tracker.observe([fired]).map((item) => item.id)).toEqual([7]);
    expect(tracker.observe([fired])).toEqual([]);
    expect(tracker.observe([{ ...fired, email_status: "sent" }])).toEqual([]);
    expect(tracker.observe([{ ...fired, email_status: "sent" }, alert({ id: 8, status: "triggered" })]).map((item) => item.id)).toEqual([8]);
  });

  it("nhiều mã mới trong cùng một lượt tải đều được báo đúng một lần", () => {
    const tracker = createTriggerTracker();
    tracker.observe([]);
    const batch = [alert({ id: 10, status: "triggered" }), alert({ id: 11, status: "triggered" })];
    expect(tracker.observe(batch).map((item) => item.id)).toEqual([10, 11]);
    expect(tracker.observe(batch)).toEqual([]);
  });

  it("tải đầu thất bại (chưa quan sát lần nào) thì lần tải thành công sau đó vẫn coi là lần đầu", () => {
    const tracker = createTriggerTracker();
    const history = [alert({ id: 20, status: "triggered" })];
    expect(tracker.observe(history)).toEqual([]);
    expect(tracker.observe(history)).toEqual([]);
  });
});

describe("thời gian UTC", () => {
  it("hiển thị UTC, đổi từ múi giờ khác", () => {
    expect(formatUtcTime("2026-12-12T13:30:05Z")).toBe("12/12/2026 13:30:05 UTC");
    expect(formatUtcTime("2026-12-12T20:30:05+07:00")).toBe("12/12/2026 13:30:05 UTC");
  });
});

describe("giá đích gửi lên API", () => {
  it("chuỗi thập phân dương, tối đa 8 chữ số lẻ, được chuẩn hoá", () => {
    expect(normalizeTargetPrice("67005.37")).toBe("67005.37");
    expect(normalizeTargetPrice(" 12.5 ")).toBe("12.5");
    expect(normalizeTargetPrice("00012.50")).toBe("12.5");
    expect(normalizeTargetPrice("0.00000001")).toBe("0.00000001");
  });

  it("từ chối giá không dương, quá 8 chữ số lẻ, không phải số, hoặc quá 16 chữ số nguyên", () => {
    expect(normalizeTargetPrice("0")).toBeNull();
    expect(normalizeTargetPrice("-1")).toBeNull();
    expect(normalizeTargetPrice("1.123456789")).toBeNull();
    expect(normalizeTargetPrice("abc")).toBeNull();
    expect(normalizeTargetPrice("1e3")).toBeNull();
    expect(normalizeTargetPrice("")).toBeNull();
    expect(normalizeTargetPrice("12345678901234567")).toBeNull();
  });
});

describe("thông báo lỗi khi đặt hoặc sửa cảnh báo", () => {
  it("dịch các mã lỗi của hợp đồng sang tiếng Việt dễ hiểu", () => {
    expect(alertErrorMessage(new ApiError(422, { code: "price_unavailable", message: "x" }))).toContain("Chưa có giá hợp lệ");
    expect(alertErrorMessage(new ApiError(409, { code: "target_equals_price", message: "x" }))).toContain("trùng giá hiện tại");
    expect(alertErrorMessage(new ApiError(409, { code: "alert_limit", message: "x" }))).toContain("tối đa 50");
    expect(alertErrorMessage(new ApiError(409, { code: "not_active", message: "x" }))).toContain("không còn đang chạy");
  });

  it("mã lạ dùng thông điệp của máy chủ", () => {
    expect(alertErrorMessage(new ApiError(500, { code: "internal", message: "Máy chủ bận." }))).toBe("Máy chủ bận.");
  });
});

describe("ánh xạ phản hồi backend", () => {
  it("giữ đúng các trường của hợp đồng và bỏ trường lạ", () => {
    const wire: PriceAlertWire = {
      id: 3,
      instrument_id: 1,
      symbol: "BTCUSDT",
      source: "simulated",
      direction: "cross_down",
      status: "triggered",
      target_price: "67000",
      created_at: "2026-12-12T13:00:00Z",
      triggered_at: "2026-12-12T13:05:00Z",
      triggered_price: "66990",
      email_status: "sent",
      extra: "bỏ",
    } as PriceAlertWire;
    expect(mapPriceAlert(wire)).toEqual({
      id: 3,
      instrument_id: 1,
      symbol: "BTCUSDT",
      source: "simulated",
      direction: "cross_down",
      status: "triggered",
      target_price: "67000",
      created_at: "2026-12-12T13:00:00Z",
      triggered_at: "2026-12-12T13:05:00Z",
      triggered_price: "66990",
      email_status: "sent",
    });
  });
});
