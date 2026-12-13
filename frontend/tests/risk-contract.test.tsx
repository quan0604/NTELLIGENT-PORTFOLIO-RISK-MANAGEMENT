import { renderToStaticMarkup } from "react-dom/server";
import { afterEach, describe, expect, it, vi } from "vitest";
import { ApiError, messageWithRequestId } from "../src/api/client";
import { getRiskProfile, saveRiskProfile } from "../src/api/resources";
import type { RiskProfile } from "../src/api/types";
import { getRisk } from "../src/features/risk/risk-data";
import type { RiskAnalytics, RiskMetric, RiskPeriod } from "../src/features/risk/risk-data";
import { RiskFailure, RiskReport } from "../src/v2/risk/RiskView";
import { ProfileForm } from "../src/v2/profile/ProfileForm";
import {
  EMPTY_DRAFT,
  draftFromProfile,
  saveRiskDraft,
  type ProfileApi,
  type RiskDraft,
  type SaveOutcome,
} from "../src/v2/profile/profile-logic";
import { examples } from "../../docs/hop-dong/mau/rui-ro.json";
import { examples as profileExamples } from "../../docs/hop-dong/mau/ho-so-rui-ro.json";

// Hợp đồng T13 và T05 được render bằng giao diện v2 (src/v2), không dùng bản v1.
const responseExamples = examples.filter(example => example.status === 200);
const errorExamples = examples.filter(example => example.status !== 200);
const metricNames = ["Volatility", "Sharpe", "Mức sụt giảm tối đa (MDD)"];

afterEach(() => {
  vi.unstubAllGlobals();
});

function formatExpected(value: string | null, unit: RiskMetric["unit"]): string {
  if (value === null) return "—";
  return `${value.replace(".", ",")}${unit === "percent" ? "%" : ""}`;
}

function profileExample(name: string) {
  const found = profileExamples.find(example => example.name === name);
  if (!found) throw new Error(`Thiếu ví dụ hồ sơ: ${name}`);
  return found;
}

function jsonResponse(body: unknown, status = 200): Response {
  return Response.json(body, { status });
}

describe("T13 · ví dụ getRisk từ OpenAPI (giao diện v2)", () => {
  it("bao phủ cả 22 ca trong tài liệu hợp đồng", () => {
    expect(responseExamples).toHaveLength(18);
    expect(errorExamples).toHaveLength(4);
  });

  it.each(responseExamples)("hiện đúng $name", ({ response }) => {
    const data = response as RiskAnalytics;
    const html = renderToStaticMarkup(<RiskReport data={data} />);
    const cards = html.match(/<article class="v2-card risk-metric"[^>]*>.*?<\/article>/g) ?? [];
    expect(cards).toHaveLength(3);
    expect(html).toContain(`<time dateTime="${data.as_of}">${data.as_of}</time>`);
    expect(html).toContain(data.period.start);
    expect(html).toContain(data.period.end);

    [data.metrics.volatility, data.metrics.sharpe, data.metrics.max_drawdown].forEach((metric, index) => {
      expect(cards[index]).toContain(metricNames[index]);
      expect(cards[index]).toContain(`data-status="${metric.status}"`);
      expect(cards[index]).toContain(`<strong class="risk-value">${formatExpected(metric.value, metric.unit)}</strong>`);
      expect(cards[index]).toContain(`<dt>Số quan sát</dt><dd>${metric.observations ?? "—"}</dd>`);
      expect(cards[index]).toContain(`dateTime="${metric.as_of}"`);
      if (metric.value === null) expect(cards[index]).toMatch(/<p class="v2-muted">[^<]+<\/p>/);
    });

    const { concentration, correlation } = data;
    const position = concentration.largest_position_symbol;
    expect(html).toContain(`Vị thế lớn nhất${position ? ` · ${position}` : ""}`);
    for (const weight of [concentration.largest_position, concentration.cash_weight]) {
      expect(html).toContain(`<strong>${formatExpected(weight.value, weight.unit)}</strong>`);
    }
    for (const entry of [...concentration.by_symbol, ...concentration.by_sector]) {
      const label = "symbol" in entry ? entry.symbol : entry.sector === "unclassified" ? "Chưa phân loại" : entry.sector;
      expect(html).toContain(`<tr data-status="${entry.status}"><th scope="row">${label}</th><td>${formatExpected(entry.value, entry.unit)}`);
    }

    for (const cell of correlation.matrix.flat()) {
      const value = formatExpected(cell.value, cell.unit);
      expect(html).toContain(`aria-label="${cell.pair.join(" / ")} · ${value} · ${cell.observations} cặp quan sát`);
      if (cell.status === "insufficient_data") expect(html).toContain("Thiếu mẫu");
      if (cell.status === "undefined") expect(html).toContain("Phương sai 0");
    }

    if (correlation.symbols_total > correlation.symbols.length) {
      expect(html).toContain(`Hiển thị ${correlation.symbols.length} / ${correlation.symbols_total} mã đang nắm giữ`);
    }
    if (data.data_status === "missing_prices") {
      expect(html).toContain(`Thiếu giá đóng cửa tại ${data.missing_prices_total} cặp mã và phiên`);
      for (const missing of data.missing_prices) {
        expect(html).toContain(`${missing.symbol} · <time dateTime="${missing.date}">${missing.date}</time>`);
      }
    }
    if (data.data_status === "no_data") expect(html).toContain("Chưa có giao dịch tính đến ngày chốt.");
    if (concentration.cash_weight.reason === "no_positions") expect(html).toContain("NAV bằng 0 tại ngày chốt.");
  });

  it.each(errorExamples)("hiện đúng lỗi API $name", async ({ response, status }) => {
    vi.stubGlobal("fetch", vi.fn().mockResolvedValue(jsonResponse(response, status)));
    let error: unknown;
    try {
      await getRisk("p-1", "ALL", "");
    } catch (failure) {
      error = failure;
    }
    expect(error).toBeInstanceOf(ApiError);
    const apiError = error as ApiError;
    const html = renderToStaticMarkup(<RiskFailure error={apiError} onRetry={() => undefined} />);
    expect(apiError.status).toBe(status);
    expect(apiError.code).toBe(response.error?.code);
    expect(html).toContain('role="alert"');
    expect(html).toContain(messageWithRequestId(apiError, "Chưa tải được."));
    expect(html).toContain(response.error?.message);
    expect(html).toContain(response.error?.request_id);
    for (const detail of response.error?.details ?? []) expect(html).toContain(detail.message);
    // 404 và 422 không có nút thử lại; lỗi khác vẫn có.
    expect(html.includes("Thử lại")).toBe(status !== 404 && status !== 422);
  });
});

describe("T13 · nhãn ngành chưa phân loại (v2)", () => {
  it("đổi khóa unclassified của hợp đồng thành Chưa phân loại", () => {
    const data = responseExamples[0].response as RiskAnalytics;
    const html = renderToStaticMarkup(<RiskReport data={data} />);
    expect(data.concentration.by_sector.map(entry => entry.sector)).toContain("unclassified");
    expect(html).toContain('<th scope="row">Chưa phân loại</th>');
    expect(html).not.toContain('<th scope="row">unclassified</th>');
  });
});

describe("T13 · tải rủi ro danh mục (v2)", () => {
  it("giữ ngày chọn, hiển thị ngày thực trả về và mã hóa ID", async () => {
    const example = examples.find(item => item.tinh_huong === "thu_bay");
    expect(example).toBeDefined();
    const data = { ...example?.response, portfolio_id: "p/a" } as RiskAnalytics;
    const fetchMock = vi.fn().mockResolvedValue(jsonResponse(data));
    const { signal } = new AbortController();
    vi.stubGlobal("fetch", fetchMock);

    const result = await getRisk("p/a", data.period.type, "2026-10-17", signal);

    expect(fetchMock).toHaveBeenCalledWith(
      `/api/v1/portfolios/p%2Fa/risk?period=${data.period.type}&as_of=2026-10-17`,
      expect.objectContaining({ method: "GET", credentials: "include", signal }),
    );
    expect(result.as_of).toBe("2026-10-16");
  });

  it("bỏ tham số ngày khi để trống và từ chối dữ liệu lẫn danh mục", async () => {
    const data = responseExamples[0].response as RiskAnalytics;
    const fetchMock = vi.fn().mockResolvedValue(jsonResponse(data));
    vi.stubGlobal("fetch", fetchMock);
    const period: RiskPeriod = data.period.type;

    await expect(getRisk("p-1", period, "")).rejects.toThrow("không khớp danh mục");
    expect(fetchMock).toHaveBeenCalledWith(`/api/v1/portfolios/p-1/risk?period=${period}`, expect.anything());
  });
});

const savedProfile: RiskProfile = {
  ...(profileExample("Lưu hồ sơ thành công").response as RiskProfile),
};

describe("T05 · đọc hồ sơ rủi ro (v2)", () => {
  it("tải hồ sơ đã lưu và hiện nhóm rủi ro, giá trị đúng với hợp đồng", async () => {
    const fetchMock = vi.fn().mockResolvedValue(jsonResponse(profileExample("Đọc hồ sơ đã lưu").response));
    vi.stubGlobal("fetch", fetchMock);

    const profile = await getRiskProfile();
    const draft = draftFromProfile(profile);
    const html = renderToStaticMarkup(
      <ProfileForm
        draft={draft}
        profile={profile}
        fieldErrors={{}}
        saving={false}
        loadError={null}
        saveError={null}
        success={null}
        notConfigured={false}
        onChange={() => undefined}
        onSubmit={() => undefined}
        onRetryLoad={() => undefined}
      />,
    );

    expect(fetchMock).toHaveBeenCalledWith("/api/v1/profile/risk", expect.objectContaining({ method: "GET" }));
    expect(html).toContain("Cân bằng");
    expect(html).toContain('value="10"');
    expect(html).toContain('value="20.00"');
    expect(html).toContain("Lưu thay đổi");
  });

  it("chưa có hồ sơ (404 risk_profile_not_set) là lỗi có mã, không phải lỗi tải", async () => {
    const response = profileExample("Chưa thiết lập hồ sơ, giao diện hiện form trống").response;
    vi.stubGlobal("fetch", vi.fn().mockResolvedValue(jsonResponse(response, 404)));
    const error = await getRiskProfile().then(() => null, (failure: unknown) => failure);
    expect(error).toBeInstanceOf(ApiError);
    expect((error as ApiError).code).toBe("risk_profile_not_set");
  });
});

/** Thu hẹp kết quả về nhánh lưu thất bại; nếu lưu thành công thì ca kiểm tra đã sai. */
function expectFailure(outcome: SaveOutcome): Extract<SaveOutcome, { ok: false }> {
  if (outcome.ok) throw new Error("kỳ vọng lưu thất bại");
  return outcome;
}

/** Dựng API lưu hồ sơ với hai hàm giả, để kiểm đúng thứ tự: lưu rồi tải lại. */
function profileApi(save: ProfileApi["save"], load: ProfileApi["load"]): ProfileApi {
  return { save, load };
}

const validDraft: RiskDraft = {
  ...draftFromProfile(savedProfile),
  loss_tolerance_pct: " 20.00 ",
};

describe("T05 · lưu hồ sơ rủi ro (v2)", () => {
  it("lưu rồi tải lại từ máy chủ, hiện đúng bản vừa tải", async () => {
    const reloaded: RiskProfile = { ...savedProfile, horizon_years: 12, risk_category: "aggressive" };
    const save = vi.fn().mockResolvedValue(savedProfile);
    const load = vi.fn().mockResolvedValue(reloaded);

    const outcome = await saveRiskDraft(validDraft, "csrf-1", profileApi(save, load));

    expect(save).toHaveBeenCalledWith(expect.objectContaining({ horizon_years: 10, loss_tolerance_pct: "20.00" }), "csrf-1");
    expect(load).toHaveBeenCalledTimes(1);
    expect(outcome).toEqual({ ok: true, profile: reloaded, reloaded: true });
  });

  it("chưa có CSRF thì không gọi máy chủ", async () => {
    const save = vi.fn();
    const load = vi.fn();
    const outcome = await saveRiskDraft(validDraft, null, profileApi(save, load));
    expect(save).not.toHaveBeenCalled();
    expect(outcome).toMatchObject({ ok: false, message: expect.stringContaining("mã bảo vệ phiên") });
  });

  it("kiểm tra hợp lệ trước khi gửi: giá trị ngoài miền không gọi API và giữ lỗi theo trường", async () => {
    const save = vi.fn();
    const load = vi.fn();
    const draft: RiskDraft = { ...validDraft, horizon_years: "0", loss_tolerance_pct: "150" };
    const outcome = await saveRiskDraft(draft, "csrf-1", profileApi(save, load));

    expect(save).not.toHaveBeenCalled();
    expect(load).not.toHaveBeenCalled();
    expect(outcome).toEqual({
      ok: false,
      message: "",
      fieldErrors: {
        horizon_years: "Thời hạn đầu tư từ 1 đến 50 năm.",
        loss_tolerance_pct: "Nhập mức từ 0 đến 100 điểm phần trăm.",
      },
    });
  });

  it("ca lưu thất bại từ máy chủ (422): lấy lỗi theo trường, không tải lại, bản nháp còn nguyên", async () => {
    const response = profileExample("Lưu hồ sơ, giá trị ngoài miền cho phép").response;
    vi.stubGlobal("fetch", vi.fn().mockResolvedValue(jsonResponse(response, 422)));
    const load = vi.fn();
    const draftBefore = { ...validDraft };

    const outcome = await saveRiskDraft(validDraft, "csrf-1", {
      save: saveRiskProfile,
      load,
    });

    expect(load).not.toHaveBeenCalled();
    expect(validDraft).toEqual(draftBefore);
    const failed = expectFailure(outcome);
    expect(failed.fieldErrors).toEqual({
      horizon_years: "Thời hạn đầu tư từ 1 đến 50 năm.",
      loss_tolerance_pct: "Mức tổn thất chấp nhận từ 0 đến 100.",
    });
    expect(failed.message).toContain("Dữ liệu không hợp lệ.");
    expect(failed.message).toContain((response as { error: { request_id: string } }).error.request_id);

    const html = renderToStaticMarkup(
      <ProfileForm
        draft={validDraft}
        profile={savedProfile}
        fieldErrors={failed.fieldErrors}
        saving={false}
        loadError={null}
        saveError={failed.message}
        success={null}
        notConfigured={false}
        onChange={() => undefined}
        onSubmit={() => undefined}
        onRetryLoad={() => undefined}
      />,
    );
    expect(html).toContain('role="alert"');
    expect(html).toContain("Thời hạn đầu tư từ 1 đến 50 năm.");
    // Bản nháp của người dùng vẫn còn nguyên, kể cả khoảng trắng đang gõ.
    expect(html).toContain('value=" 20.00 "');
  });

  it("lỗi mạng hoặc 500 không có lỗi theo trường: báo thông điệp kèm mã yêu cầu, bản nháp còn nguyên", async () => {
    const body = { error: { code: "internal_error", message: "Lỗi máy chủ.", details: [], request_id: "req_01TESTSAVE" } };
    vi.stubGlobal("fetch", vi.fn().mockResolvedValue(jsonResponse(body, 500)));
    const load = vi.fn();

    const outcome = await saveRiskDraft(validDraft, "csrf-1", { save: saveRiskProfile, load });

    expect(load).not.toHaveBeenCalled();
    const failed = expectFailure(outcome);
    expect(failed.fieldErrors).toEqual({});
    expect(failed.message).toContain("Lỗi máy chủ.");
    expect(failed.message).toContain("req_01TESTSAVE");
  });

  it("đã lưu nhưng tải lại lỗi: vẫn báo lưu thành công, đánh dấu chưa tải lại", async () => {
    const save = vi.fn().mockResolvedValue(savedProfile);
    const load = vi.fn().mockRejectedValue(new Error("mạng"));
    const outcome = await saveRiskDraft(validDraft, "csrf-1", profileApi(save, load));
    expect(outcome).toEqual({ ok: true, profile: savedProfile, reloaded: false });
  });
});
