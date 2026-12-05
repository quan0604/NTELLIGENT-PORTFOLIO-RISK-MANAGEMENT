# Phiếu phân tuyến Leader → TV2 · T34 E6 / FX-3

**Trạng thái:** ghi nhận từ kiểm thử V3S4a ngày 05/12/2026. TV3 không sửa service/API trong nhánh này. Leader xác nhận chủ sở hữu và thứ tự tích hợp.

| Mã | Sai lệch hoặc thiếu | Giá trị hiện tại / kỳ vọng | Tệp sở hữu hoặc vùng cần rà | Đề nghị phân tuyến |
|---|---|---|---|---|
| T34-E6-KY | TWR kỳ tùy chọn dùng hiệu suất toàn lịch sử | FX-1 03–04/11: PDF/XLSX `4,93%`; kỳ từ NAV 99.962.500 đến 104.932.500 VND là `4,97%` | `backend/app/services/reports.py` (đang gọi performance tại ngày cuối mà không truyền kỳ); nếu cần `backend/app/services/analytics_v2.py` | Giao TV2 sửa tính TWR theo đúng kỳ và thêm ca hồi quy PDF/XLSX. |
| T34-E6-BENCH | Thiếu so sánh benchmark và beta | Không có ô tương ứng trong báo cáo | `backend/app/services/reports.py`, `backend/app/services/benchmark.py`, `backend/app/api/v1/benchmarks.py` | TV2 đối chiếu cùng benchmark/as_of/kỳ/tiền cơ sở; cập nhật hợp đồng nếu thiếu trường. |
| T34-E6-ALLOC | Thiếu phân bổ theo sàn và tiền | Báo cáo chỉ lấy `symbol` và `sector`; API v2 hiện không cung cấp đầy đủ dimension exchange/currency | `backend/app/services/reports.py`, `backend/app/services/analytics_v2.py`, `backend/app/schemas/analytics_v2.py`, `docs/hop-dong/openapi.yaml` | Leader chốt API/contract trước khi TV2 mở rộng report. |
| T34-E6-TAX | Thiếu cột thuế giao dịch | Bảng hiện xuất quantity/price/amount/fee, chưa có tax | `backend/app/services/reports.py`, đối chiếu `backend/app/services/transactions.py` | TV2 thêm cột theo phản hồi API và kiểm cả PDF/XLSX. |
| FX3-FACTS-CASH | Facts pack dùng `cash=0 VND`, thiếu cash tổng quy đổi và lãi FX tiền mặt | FX-3 D2: `cash_total_base=129.500.000 VND`; `cash_fx_gain_base=2.500.000 VND` theo dữ liệu/đối chiếu hiện có | `backend/app/services/assistant.py`, `backend/app/services/analytics_v2.py`, `backend/app/analytics/multicurrency.py`, `backend/app/schemas/analytics_v2.py` | Phối hợp trạng thái PR #57 (V2S-C, open, chưa merge); Leader chốt phụ thuộc rồi TV2 ánh xạ facts pack/report theo contract. |

## Bằng chứng

- `t34-report-custom-period.json`: tái hiện TWR kỳ sai.
- `fx3-facts-runtime.json`: facts pack runtime sau dựng fixture.
- `t34-report-download-checksums.json`: sáu tệp PDF/XLSX được đối chiếu SHA-256.
- PR #57 đang open: [V2S-C](https://github.com/quan0604/NTELLIGENT-PORTFOLIO-RISK-MANAGEMENT/pull/57).

Các thiếu sót nêu trên vẫn chặn nghiệm thu đầy đủ T34; chúng không được xem là lỗi của bộ kiểm TWR/FX-8 đã PASS.
