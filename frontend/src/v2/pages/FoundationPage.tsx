import { EmptyState, ErrorState, HttpStatusState, MetricValue, Skeleton } from "../components/States";
import { NumberField } from "../components/NumberField";
import { NUMBER_RULES } from "../format/vi-number";
import { SHARED_STATUSES } from "../status";

/**
 * Trang khung (L1/L2): kiểm khung, token, ô số vi-VN và toàn bộ nhóm trạng thái dùng chung.
 * Dữ liệu ở đây là mẫu tĩnh; các lát L3–L6 thay bằng dữ liệu thật.
 */
export function FoundationPage() {
  return (
    <div className="v2-page">
      <header className="v2-page-head">
        <h1>Khung và trạng thái dùng chung</h1>
        <p className="v2-muted">Lát L1 và L2. Nội dung nghiệp vụ nằm ở các lát sau.</p>
      </header>

      <section className="v2-panel" aria-labelledby="v2-numbers-title">
        <h2 id="v2-numbers-title">Ô số vi-VN (LĐ-UI-08)</h2>
        <div className="v2-grid-2">
          <NumberField
            label="Giá (USD)"
            rule={NUMBER_RULES.priceUsd}
            unit="USD / cổ phần"
            help="Dấu chấm nhóm nghìn, dấu phẩy thập phân. Tối đa 4 chữ số lẻ."
          />
          <NumberField
            label="Số tiền (USD)"
            rule={NUMBER_RULES.amountUsd}
            unit="USD"
            help="Tối đa 2 chữ số lẻ."
          />
        </div>
      </section>

      <section className="v2-panel" aria-labelledby="v2-metrics-title">
        <h2 id="v2-metrics-title">Giá trị thiếu và giá trị 0</h2>
        <dl className="v2-metrics">
          <div>
            <dt>Tiền mặt</dt>
            <dd>
              <MetricValue value="0" unit="USD" missingReason="Chưa có số dư" />
            </dd>
          </div>
          <div>
            <dt>Lãi/lỗ chưa thực hiện</dt>
            <dd>
              <MetricValue value={null} unit="USD" missingReason="Thiếu giá đóng cửa ngày chốt" />
            </dd>
          </div>
        </dl>
      </section>

      <section className="v2-panel" aria-labelledby="v2-states-title">
        <h2 id="v2-states-title">Đang tải, rỗng và lỗi</h2>
        <div className="v2-grid-2">
          <Skeleton label="Đang tải danh mục" />
          <EmptyState title="Chưa có danh mục" body="Tạo danh mục đầu tiên để bắt đầu theo dõi." />
          <ErrorState title="Không tải được dữ liệu" body="Kiểm tra kết nối rồi thử lại." code="Lỗi mạng" onRetry={() => undefined} />
        </div>
      </section>

      <section className="v2-panel" aria-labelledby="v2-http-title">
        <h2 id="v2-http-title">Trạng thái HTTP</h2>
        <div className="v2-grid-2">
          {SHARED_STATUSES.map((status) => (
            <HttpStatusState
              key={status}
              status={status}
              retryAfter={status === 429 || status === 503 ? "30" : null}
              onRetry={() => undefined}
            />
          ))}
        </div>
      </section>
    </div>
  );
}
