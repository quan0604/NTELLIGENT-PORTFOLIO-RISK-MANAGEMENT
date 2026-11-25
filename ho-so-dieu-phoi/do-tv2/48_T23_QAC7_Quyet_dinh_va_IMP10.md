# 48 · DO TV2 · Quyết định sau T23-QAC-7 và phiếu T23-IMP-10

**25/11/2026 · B0. Giữ verdict T23-QAC-7 FAIL trên 0dcd9759de9c620f6a433aa67ebfcd7480843c1d, tree ef78bbc12d74195364fb377f45dc6d60408b3bdf. PR #38 vẫn mở tại SHA này.**

DO tái kiểm payload đầy đủ qua cả TransactionCreate và TransactionCreateV2 bằng validator của repo trên checkout sạch. VND fee "0" đạt, "0.50" và "1.5" lỗi đúng tại fee vì nhánh điều kiện fx_from=VND. USD fee "0.50" đạt, "0.5" và "0" cũng lọt. Thu hẹp QAC7-F1: thiếu ràng buộc đúng hai chữ số cho USD trong fx_exchange và thiếu ca hồi quy hai tiền. Mô tả fee còn dễ đọc thành USD cho cả hai chiều. Số tiền ghi nợ được tính theo fx_from, với amount + fee theo quyết định Leader.

Giữ MT-06-09 chờ. T23-02 FAIL, T23-07 FAIL/PARTIAL, các PASS T23-04/08 và TLS vẫn ghi theo đúng ứng viên cũ. Mục tiêu IMP-10 là hợp đồng planned. Đường runtime v1 và giá trị mặc định/khả năng bỏ fee hiện có giữ theo hợp đồng hiện hành. QAC-8 sẽ xác nhận delta và CI mới.

## T23-IMP-10 · IMPLEMENT TV2

- Nền 0dcd9759de9c620f6a433aa67ebfcd7480843c1d. Dùng checkout sạch riêng. Phạm vi OpenAPI, checker và ví dụ FX liên quan nếu cần. PR đích #38.
- Trong nhánh fx_exchange, khi có fee, áp định dạng theo fx_from. VND không âm, 0 chữ số lẻ. USD không âm, đúng 2 chữ số lẻ. Giữ giới hạn phần nguyên hiện có. Giữ fee của buy/sell v1, chiều và đơn vị tỷ giá, công thức, quy tắc làm tròn và fixture T24 theo mốc.
- Bổ sung ca qua toàn payload fx_exchange và schema request được liên kết tại createTransaction. VND "0"/"1500" đạt, "0.50"/"1.5" bị từ chối. USD "0.00"/"0.50" đạt, "0"/"0.5" bị từ chối. Kiểm lỗi trỏ tới fee. Chỉnh mô tả theo fx_from và minh họa tổng ghi nợ đúng tiền nguồn.
- Bàn giao SHA/tree, diff check, checker mẫu/F-02, hồi quy runtime T08/T11 và manifest. Khi Chủ dự án ủy quyền push SHA mới, cập nhật PR #38 fast-forward, xác minh CI 3/3 và FX-0 67/67. Giao QAC-8 cho QA_TESTER TV1 sau khi DO ghim SHA trên remote.

[PR #38](https://github.com/quan0604/NTELLIGENT-PORTFOLIO-RISK-MANAGEMENT/pull/38) · [CI cũ](https://github.com/quan0604/NTELLIGENT-PORTFOLIO-RISK-MANAGEMENT/actions/runs/45546623930)
