// Nguồn dữ liệu Dashboard. Bản build mặc định đọc API thật của danh mục; chế độ dữ liệu mẫu
// chỉ bật khi đặt tường minh VITE_DASHBOARD_DATA_SOURCE=sample (giống trang Rủi ro của T13).
export const sampleDataSourceEnabled = import.meta.env.VITE_DASHBOARD_DATA_SOURCE === "sample";
