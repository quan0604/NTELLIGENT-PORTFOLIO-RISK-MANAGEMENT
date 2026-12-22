# Hồ sơ bảo mật (SEC-02)

Thư mục này chứa hồ sơ triển khai SEC-02 trên nhánh `sec/sec-02`, xuất phát từ `v3/thi-truong`
tại `793c3c7f09f16ce1a1f24b3a577536cf38cfeab9`. Lượt **SEC-02-FIX2** nằm trên nhánh riêng
`sec/sec-02-fix2`, sản phẩm ứng viên `0d344de14c02a41560ac5fb65bcca7736a7d87fa` (sinh từ hồ sơ FIX1
`07f2e9549eda8489037ee29da19af90ad0440790`); chi tiết ở mục 14 của
[SEC-02-ban-giao.md](SEC-02-ban-giao.md).

| Tệp | Nội dung |
|---|---|
| [SEC-02-ban-giao.md](SEC-02-ban-giao.md) | Bàn giao tổng hợp: phạm vi, kết quả, SHA, cấu hình staging đã che, ma trận quyền, bằng chứng, phần chưa làm/BLOCKED; mục 14 là FIX2 |
| [bi-mat-va-du-lieu.md](bi-mat-va-du-lieu.md) | Danh mục bí mật, quyền tối thiểu, runbook cấp/xoay/thu hồi; danh mục dữ liệu, retention, truy cập/xóa, xử lý sự cố; allowlist log |
| [audit-va-phan-quyen.md](audit-va-phan-quyen.md) | Danh sách audit event, tách quyền ghi/đọc-xuất, runbook xuất và phục hồi audit |
| [chuoi-cung-ung.md](chuoi-cung-ung.md) | CI scan dependency/secret, SBOM, định danh image, provenance, chính sách ngoại lệ (cập nhật FIX2) |
| [backlog-sec-03.md](backlog-sec-03.md) | Passkey, recovery, xác nhận thao tác nhạy cảm (không triển khai trong SEC-02) |
| [rollback-runbook.md](rollback-runbook.md) | Hoàn nguyên ingress/CSP/HSTS và staging |
| [ngoai-le-de-xuat.md](ngoai-le-de-xuat.md) | Phân nhóm 39 phát hiện / 22 giá trị gitleaks (FIX2, toàn lịch sử, đã che) và thông tin cần để chủ dự án duyệt ngoại lệ |

Bằng chứng thô nằm trong [bang-chung/](bang-chung/). Không có tệp nào trong thư mục này là tự nghiệm thu:
QA độc lập và chủ dự án vẫn phải kiểm và ký. SEC-02 vẫn **BLOCKED** cho tới khi đủ CI run, registry digest,
secret scan được duyệt, staging bắt buộc, QA độc lập và rollback.
