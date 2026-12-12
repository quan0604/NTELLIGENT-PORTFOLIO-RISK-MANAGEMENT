/**
 * Khung Cảnh báo ở cột phải. Hiện tiêu đề và trạng thái trống; nội dung cảnh báo giá thuộc Task 25.
 */
export function AlertsPanel() {
  return (
    <section className="ws-panel ws-alerts" aria-label="Cảnh báo">
      <h2 className="ws-panel-title">Cảnh báo</h2>
      <p className="ws-panel-empty">Chưa có cảnh báo</p>
    </section>
  );
}
