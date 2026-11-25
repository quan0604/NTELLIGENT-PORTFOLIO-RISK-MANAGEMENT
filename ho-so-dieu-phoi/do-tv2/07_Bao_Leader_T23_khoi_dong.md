# 07 · Báo Leader · Bản sẵn chuyển

DO TV2 → LEADER · 21:24 +07, 22/11/2026  
main `f72e384741c9ee42bb153a47376990457fc70141` · thay đổi remote: PR #37 đã merge tại đúng nền, chưa thấy SHA mới hơn trong kết quả GitHub cho nhánh mặc định · nguồn kiểm: GitHub PR, danh sách nhánh/commit và `origin/main` cục bộ.

| Task | Lượt IMP/QAN/QAC | Nhánh/gói @ SHA | Kết quả/verdict | Quyết định DO | PR/main | Bước tiếp |
|---|---|---|---|---|---|---|
| T23 | IMP-1 | `tv2/t23-kien-truc-api-ci-v2` đề xuất @ nền `f72e384741c9ee42bb153a47376990457fc70141` | Đủ đầu vào bắt đầu, chờ ứng viên | Mở lượt IMPLEMENT cục bộ | PR #37 là PR tài liệu nền, T23 chưa có PR | Chuyển phiếu IMPLEMENT, chốt tiền mặt, thu gói ứng viên |
| T23 | QAC-1 · TV1 | Chờ SHA T23/T22/T24 | Chờ đầu vào | Phiếu QA đã soạn | — | Leader giao sau khi DO rà và đóng băng SHA |
| T24 | QAC-1 · TV2 | Chờ SHA T24 và T23 | Chờ đầu vào | Phiếu QA đã soạn | — | Ghim đầu vào, tính độc lập ít nhất 14 ca trước khi mở đáp án |

Hồ sơ tại `C:\workspace\iprm-t23-do-f72e384\Dieu_phoi_v2\`, các số 01–07. Phát hiện cần Leader chốt sớm là `cash` chuỗi trong v1 và mảng trong khung v2. Đề xuất giữ chuỗi tương thích và thêm `cash_by_currency`. Ghi nhận `job_runs` cần chế độ smoke QA trong T23 trong khi migration sản phẩm thuộc T32. Chờ ma trận T22, fixture T24, SHA ứng viên và khả năng giao QA runtime. Hạn cảnh báo V1 06/12/2026 (+07).

`git ls-remote` gặp lỗi kết nối. GitHub xác nhận PR và trả kết quả nhánh/commit. Repo gốc hạn chế ghi Git metadata, nên DO dùng checkout độc lập dưới `C:\workspace`. Báo cáo đang ở trạng thái bản soạn cục bộ chờ chuyển qua kênh được ủy quyền.
