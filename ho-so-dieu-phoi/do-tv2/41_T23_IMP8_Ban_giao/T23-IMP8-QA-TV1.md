# 41 · T23-IMP-8 · Bàn giao DO TV2 và QA_TESTER TV1

- PR #38 đang mở. Head c0cb28b327fda6132acfd9b21604e29be28753ee, tree 0c828f69eabc721f451eca674658c312d7c52d54, base f72e384741c9ee42bb153a47376990457fc70141.
- Ứng viên local 4e5a6dfddf84c049739f1daa86829fa82fb73bb3 dùng parent e4c602e9a798a35eabc3d4a5800d54964ee58635. Do CLI GitHub không xác thực trong phiên, GitHub connector tạo commit cùng tree với parent 0507b795dd2947d26c980c3372feb3697c4df530 và cập nhật ref fast-forward, có đối chiếu head cũ.
- Diff so với head cũ gồm 7 tệp, +342/−10. Diff check exit 0. Xem T23-IMP8.patch và GIT-BLOBS-SHA256.txt.
- Checker F-02 và OpenAPI PASS. Dữ liệu chứng minh ở mức hợp đồng planned. Upload/commit cùng batch-1 và portfolio-1. Chuỗi A → B → A lặp cho danh mục A, B, A của người gọi, mã mời khớp. FX-6 B2 mua 150 với lô 100 trả 201 rejected/invalid_lot_size, fill_session/fill_price/transaction_id null.
- demo-flow.ps1 đã gỡ callback toàn tiến trình và SkipCertificateCheck. CI chép riêng chứng chỉ công khai từ edge, giới hạn trust bằng SSL_CERT_FILE/SSL_CERT_DIR cho tiến trình demo và dọn thư mục khi bước kết thúc. Kiểm OpenSSL cục bộ PASS khi trust và hostname đúng, từ chối chứng chỉ không tin cậy và hostname sai. Docker API local từ chối truy cập, demo-flow 67/67 lấy bằng chứng từ GitHub Actions.

## Tái kiểm

QA_TESTER TV1 đối chiếu head/base và run 45411107444. Kiểm các job backend, frontend, FX-0, hai test TLS âm và demo-flow 67/67 trước khi chốt T23-04/08 và phát hiện QAC-5. Phối hợp TV3 tái kiểm F-02 trên bộ SHA đã chốt. Giữ PR mở chờ nghiệm thu.

- PR https://github.com/quan0604/NTELLIGENT-PORTFOLIO-RISK-MANAGEMENT/pull/38
- Run https://github.com/quan0604/NTELLIGENT-PORTFOLIO-RISK-MANAGEMENT/actions/runs/45411107444

## Kết quả CI đã xác minh

Run 45411107444 trên đúng head c0cb28b327fda6132acfd9b21604e29be28753ee hoàn tất. Backend 138504805001 PASS (1108 passed), frontend 138504805693 PASS, FX-0 138509101760 PASS (hai ca TLS âm bị từ chối và demo-flow 67/67). Trích log đã lọc nằm trong ci-verified-excerpts.txt. Hồ sơ sẵn sàng để TV1 tái kiểm độc lập. Verdict QA và nghiệm thu thuộc lượt kế tiếp.
