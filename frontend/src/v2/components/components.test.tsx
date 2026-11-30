import { renderToStaticMarkup } from "react-dom/server";
import { describe, expect, it } from "vitest";
import { NumberField } from "./NumberField";
import { EmptyState, ErrorState, HttpStatusState, MetricValue, Skeleton } from "./States";
import { NUMBER_RULES } from "../format/vi-number";

/** renderToStaticMarkup chèn <!-- --> giữa các nút văn bản; bỏ đi để so chuỗi hiển thị. */
function text(markup: string): string {
  return markup.replace(/<!-- -->/g, "").replace(/<[^>]+>/g, " ").replace(/\s+/g, " ").trim();
}

describe("trạng thái dùng chung (L2)", () => {
  it("khung xương có role status, aria-busy và nhãn đọc được", () => {
    const html = renderToStaticMarkup(<Skeleton label="Đang tải danh mục" />);
    expect(html).toContain('role="status"');
    expect(html).toContain('aria-busy="true"');
    expect(text(html)).toContain("Đang tải danh mục…");
  });

  it("trạng thái rỗng có tiêu đề và nội dung", () => {
    const html = renderToStaticMarkup(<EmptyState title="Chưa có danh mục" body="Tạo danh mục đầu tiên." />);
    expect(text(html)).toBe("Chưa có danh mục Tạo danh mục đầu tiên.");
  });

  it("lỗi có role alert và nút thử lại khi có onRetry", () => {
    const html = renderToStaticMarkup(<ErrorState title="Lỗi" body="Thử lại." onRetry={() => undefined} />);
    expect(html).toContain('role="alert"');
    expect(html).toContain("<button");
  });

  it("429 có Retry-After thì nút thử lại bị khóa đến khi hết thời gian chờ", () => {
    const html = renderToStaticMarkup(<HttpStatusState status={429} retryAfter="30" onRetry={() => undefined} />);
    expect(text(html)).toContain("HTTP 429");
    expect(text(html)).toContain("Thử lại sau 30 giây.");
    expect(html).toContain("disabled");
  });

  it("401 không có nút thử lại", () => {
    const html = renderToStaticMarkup(<HttpStatusState status={401} onRetry={() => undefined} />);
    expect(html).not.toContain("<button");
    expect(text(html)).toContain("Phiên đăng nhập đã hết hạn");
  });

  it("413 hiện giới hạn 2 MB và không nhắc ngưỡng 3 MB của Nginx", () => {
    const html = renderToStaticMarkup(<HttpStatusState status={413} onRetry={() => undefined} />);
    expect(text(html)).toContain("2 MB (2.097.152 byte)");
    expect(text(html)).not.toContain("3 MB");
  });

  it("giá trị thiếu hiện — kèm lý do", () => {
    const html = renderToStaticMarkup(<MetricValue value={null} unit="USD" missingReason="Thiếu giá đóng cửa" />);
    expect(text(html)).toBe("— Thiếu giá đóng cửa");
    expect(html).toContain('aria-label="Thiếu dữ liệu: Thiếu giá đóng cửa"');
  });

  it("giá trị 0 thực vẫn hiện 0, không bị coi là thiếu", () => {
    const html = renderToStaticMarkup(<MetricValue value={0} unit="USD" missingReason="Chưa có số dư" />);
    expect(text(html)).toBe("0 USD");
    expect(html).not.toContain("—");
  });

  it("chuỗi \"0\" cũng hiện 0", () => {
    expect(text(renderToStaticMarkup(<MetricValue value="0" missingReason="x" />))).toBe("0");
  });
});

describe("ô số vi-VN (LĐ-UI-08)", () => {
  it("giá trị ban đầu 1.500 hiện dòng xem trước 1.500,00 USD", () => {
    const html = renderToStaticMarkup(
      <NumberField label="Giá (USD)" rule={NUMBER_RULES.priceUsd} unit="USD / cổ phần" initialText="1.500" />,
    );
    expect(text(html)).toContain("Xem trước: 1.500,00 USD / cổ phần");
    expect(html).not.toContain("aria-invalid");
  });

  it("giá trị sai nhóm nghìn hiện lỗi cạnh ô, không hiện xem trước", () => {
    const html = renderToStaticMarkup(
      <NumberField label="Giá (USD)" rule={NUMBER_RULES.priceUsd} unit="USD / cổ phần" initialText="1.5" />,
    );
    expect(text(html)).toContain("Dùng dấu phẩy cho phần thập phân, ví dụ 1,5");
    expect(text(html)).not.toContain("Xem trước");
    expect(html).toContain('aria-invalid="true"');
  });

  it("ô trống không hiện dòng xem trước hay lỗi", () => {
    const html = renderToStaticMarkup(<NumberField label="Giá (USD)" rule={NUMBER_RULES.priceUsd} />);
    expect(text(html)).not.toContain("Xem trước");
    expect(text(html)).not.toContain("Sai định dạng");
  });
});
