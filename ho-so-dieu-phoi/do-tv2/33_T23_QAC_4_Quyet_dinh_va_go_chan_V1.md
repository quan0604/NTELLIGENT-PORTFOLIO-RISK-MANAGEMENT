# 33 · Quyết định DO TV2 sau T23-QAC-4 và đầu việc gỡ chặn V1

DO TV2 ghi nhận QAC-4 BLOCKED. T23-01/03/05/06 PASS, T23-02/07 PARTIAL và T23-04/08 BLOCKED. Giữ T23-IMP-7 đóng băng ở 9c0d3acfb5f0357f4011205ba794d740230fe4c6, tree 28013869b25beb679700e67247e870a0282803cd. Hồ sơ đã nghiệm qua QA gồm 15/15 Git blob và 21/21 mục bằng chứng. Nguồn verdict là báo cáo QA tại C:/iprm-t23-qac4-official-evidence/BAO-CAO-T23-QAC-4.md.

## Phiếu giao DO TV1 · Đồng bộ và đề xuất SHA ma trận T22

- Đối chiếu diff từ T22 7cb36678ef94cd73b98d4706aea11f3199171f41 đến 4d5b8eda3c8b31e6afe2c03c926287e1abaeeab9. Dùng 4d5b8ed làm ứng viên đối chiếu. Xác minh từng dòng đổi trạng thái và bàn giao SHA/tree/manifest ma trận đề xuất.
- Đối chiếu đủ 43 mã với T23-IMP-7 và T24 86d91ded1c52284bed045ec0f67e831124d7627a. Gắn bằng chứng QA cho 19 dòng đã kiểm, giữ Sàn/Tiền v2 planned. Rà MT-17-06/07/08 với ba ca cutoff FX-6. Với 24 dòng chờ trong hồ sơ IMP-7, ghi trạng thái thực tế, bằng chứng hoặc owner/mốc/quyết định còn thiếu. Đối chiếu số đếm 71/46 và 91/26 theo từng mã, kể cả các dòng ngoài nhóm 43 nếu chúng thay đổi.
- DO TV2 đối chiếu bộ ba SHA sau khi nhận bàn giao. QA_TESTER TV1 tái kiểm T23-02/07 trên đúng bộ SHA đã xác nhận. Dùng lại bằng chứng theo phạm vi diff. Verdict QAC-1 đến QAC-4 giữ theo hồ sơ lịch sử.

## Đầu việc CI · DO TV2 và người được Chủ dự án ủy quyền

- Dùng nhánh tv2/t23-kien-truc-api-ci-v2 và thân PR nháp trong hồ sơ IMP-7. Sau khi được ủy quyền, đưa đúng commit đã đóng băng lên origin và mở PR. Ghi URL PR, URL run, head_sha, base và kết quả từng job bắt buộc gồm backend/frontend/worker/FX-0. Nếu workflow chạy trên merge ref, xác minh head PR và base của run. Giữ main ngoài lượt này.
- Nếu chưa có quyền hoặc run đúng SHA chưa hoàn tất, T23-04/08 giữ BLOCKED. Khi có bằng chứng, QA_TESTER TV1 kiểm lại. Demo-flow 67/67 local dùng làm bằng chứng hồi quy cục bộ.

## Nháp báo Leader

QAC-4 BLOCKED trên bộ T22 7cb3667 · T23 9c0d3ac · T24 86d91de. Ma trận T22 cần đồng bộ 19 dòng đã kiểm và xử lý trạng thái các dòng còn chờ. Đề nghị chốt MT-06-04 (định danh tài sản đa thị trường), MT-06-09 (payload và chiều tỷ giá FX), MT-06-10 (chi tiết lỗi thiếu tiền), MT-09-01 (metadata lịch sử import). Cần Chủ dự án chỉ định người push/PR để lấy CI đúng commit. Chờ xác nhận bộ SHA, QA và CI trước khi đề xuất nghiệm thu V1.
