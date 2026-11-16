# Sườn triển khai TV3 Dữ liệu và phân tích

**Giao việc.** Phụ trách giá, Accounting Engine, định giá, TWR, Risk Engine và dữ liệu kiểm chứng theo [bảy task của TV3](03_TV3_Du_lieu_Phan_tich.md). Làm T03 trước. Mỗi kết quả tính cần có đầu vào, kỳ tính, đơn vị và ít nhất một ca có đáp án để thành viên khác tái hiện.

## Khởi động với T03

1. Đọc [quyết định kỹ thuật](00_Ke_hoach_tong.md#quyết-định-kỹ-thuật-dùng-chung) và [ca kế toán mẫu](../backend/tests/fixtures/accounting_basic.json). Kiểm lại tiền mặt 498 USD, giá vốn 502 USD sau mua, lãi đã thực hiện 38,20 USD sau bán và NAV cuối 1.097 USD.
2. Soạn `docs/tv3/quy-uoc-tinh.md`. Ghi cách tính giá vốn, lãi lỗ, NAV, ảnh hưởng của nạp/rút, công thức rủi ro và điều kiện chưa đủ dữ liệu.
3. Bổ sung dữ liệu đối chiếu cho TWR bằng 0% khi chỉ nạp/rút, drawdown 25% cho chuỗi 100 → 120 → 90 và trường hợp giá thiếu. Thống nhất đầu vào và định dạng ngày với TV2, cách hiển thị với TV1.
4. Mở pull request cho T03 trên nhánh `tv3/t03-quy-uoc-tinh` sau khi có nhánh nền. TV2 tái tính một ca từ dữ liệu mẫu. [Chi tiết T03](03_TV3_Du_lieu_Phan_tich.md#t03).

## Vị trí làm việc theo task

| Task | Vị trí | Bàn giao chính |
|---|---|---|
| [T03](03_TV3_Du_lieu_Phan_tich.md#t03) | `docs/tv3/`, `backend/tests/fixtures/` | Công thức, giả định và đáp án tính tay. |
| [T06](03_TV3_Du_lieu_Phan_tich.md#t06) | `backend/app/market_data/`, `backend/tests/fixtures/` | Mã tài sản, nhập CSV, dữ liệu sạch và ca nhập lại. |
| [T09](03_TV3_Du_lieu_Phan_tich.md#t09) | `backend/app/analytics/`, `backend/tests/` | Accounting Engine và ca mua/bán/nạp/rút để TV2 ráp T08. |
| [T12](03_TV3_Du_lieu_Phan_tich.md#t12) | `backend/app/analytics/`, `backend/app/market_data/` | NAV/TWR theo phiên, kết nối giá và ca lỗi nguồn. |
| [T15](03_TV3_Du_lieu_Phan_tich.md#t15) | `backend/app/analytics/`, `backend/tests/` | Chỉ số rủi ro, tương quan, số mẫu và lý do chưa tính được. |
| [T18](03_TV3_Du_lieu_Phan_tich.md#t18) | `backend/tests/fixtures/`, `docs/tv3/` | Dữ liệu demo và kết quả so engine, API và Dashboard. |
| [T21](03_TV3_Du_lieu_Phan_tich.md#t21) | `docs/tv3/` | Tài liệu thuật toán, kết quả kiểm thử và ví dụ bảo vệ. |

Giữ xử lý giá qua mạng ở module dữ liệu thị trường. Module tính toán nhận dữ liệu qua tham số để chạy ca kiểm thử offline. Chạy `uv run --locked pytest` từ `backend/` và ghi cách kiểm tra trong pull request. [Quy trình GitHub](08_Workflow_GitHub.md).
