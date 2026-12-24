# Hồ sơ bảo mật (SEC-02)

> **Cập nhật 2026-12-23 (ứng viên `07fa52b0aaa50bd72d6d99f9bafb61460ae9dbab`):** đã tái lập ba báo cáo
> Grype trực tiếp trên digest GHCR, nâng base/uv, build/push image mới và có CI đúng SHA. Chi tiết và các
> cổng còn **BLOCKED** xem [SEC-02-xu-ly-scan-07fa52b.md](SEC-02-xu-ly-scan-07fa52b.md). Đây là hồ sơ kỹ
> thuật, chưa phải nghiệm thu. Registry digest của `07fa52b` đã có; các dòng trạng thái cũ bên dưới giữ làm
> lịch sử, nghiệm thu vẫn BLOCKED vì còn quyết định Critical/High OS và QA độc lập.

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
| [rollback-runbook.md](rollback-runbook.md) | Hoàn nguyên ingress/CSP/HSTS và staging (kèm diễn tập cục bộ Task 4) |
| [ngoai-le-de-xuat.md](ngoai-le-de-xuat.md) | Phân nhóm và phê duyệt của Quân (`2026-12-22`) cho `G5` và `EX-G1..EX-G5` (hạn `2027-06-30`) |
| [khao-sat-import-rate-limit.md](khao-sat-import-rate-limit.md) | Khảo sát full-stack Task 3 và quyết định giữ Baseline `30r/m, burst=30` |

Bằng chứng thô nằm trong [bang-chung/](bang-chung/) (gồm [sec02-task4-staging-matrix.md](bang-chung/sec02-task4-staging-matrix.md) và [sec02-bao-cao-tong-hop-4-task.md](bang-chung/sec02-bao-cao-tong-hop-4-task.md)). Không có tệp nào trong thư mục này là tự nghiệm thu: QA độc lập và chủ dự án vẫn phải kiểm và ký. SEC-02 hiện vẫn **BLOCKED** do: chưa có registry digest (`@sha256:...`), CA công khai/HSTS thật, Google OAuth F11 thật, full E2E matrix và QA độc lập cuối. (Ngoại lệ tạm `EX-PIP-PILLOW-01` cho `pillow==13.0.0 GHSA-rr9w-vmjp-9cg9` đã được Quân duyệt đến `2027-02-28`.)
