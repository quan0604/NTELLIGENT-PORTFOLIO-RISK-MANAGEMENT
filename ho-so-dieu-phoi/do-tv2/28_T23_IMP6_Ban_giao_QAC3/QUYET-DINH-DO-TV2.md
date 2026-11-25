# DO TV2 · Hoàn tất hồ sơ bàn giao IMP-6

**Ứng viên** `5b8a9ec683cc1ecda3b6d224071d90f5eecf2201`  
**Tree** `bf4adc90007561a8cac1d573559b9f0d20ba1cec`  
**Nhánh** `tv2/t23-kien-truc-api-ci-v2` (local). Nền `f72e384741c9ee42bb153a47376990457fc70141`. Không có commit thay đổi ứng viên trong lượt bàn giao.

| Mục QA | Hồ sơ trình TV1 |
|---|---|
| T23-01 | Xác nhận DO TV2 theo hồ sơ 26 và quyết định này. Manifest được dựng từ Git blob của 15 đường dẫn thay đổi, so khớp 15/15 với manifest IMPLEMENT. Bằng chứng IMP-6 khớp 18/18 theo byte trong thư mục gói bàn giao. |
| T23-02 | Bản ma trận DO TV2 v1.0 dựa trên T22-IMP-10 `92a3218776955553d184f27285340451e28d38f9`, đối chiếu đủ 43 mã. Duyệt nguồn hợp đồng cho 15 dòng đã bổ sung, gồm 2 dòng planned. Trong 15 dòng T23 còn chờ trước đó, chốt nguồn cho 7 dòng và tiếp tục xử lý 8 dòng. 10 dòng T24 và 3 dòng T34/V5 giữ mở. Chưa có phê duyệt chuyển mốc cho 8 dòng T23. TV1 xác nhận bản đồng bộ trước khi ghi kết quả tái kiểm. |
| T23-04 | BLOCKED. Tra GitHub Actions theo SHA ứng viên chưa thấy run do PR kích hoạt. Chưa có ủy quyền push/PR trong lượt này. Ba job cần chứng cứ khi có run là Backend, hợp đồng và FX-0 tĩnh; Frontend; FX-0 demo-flow 67/67. |

**F7-03** `MT-04-13/14` là hợp đồng v2 planned. Hai ví dụ có `tham_so.dimension` và response tương ứng về kiểu. Runtime v1 trả 422 `validation_error/invalid_choice`, theo QAC-3. UI v1 chưa bật hai tab. Việc duyệt planned xác nhận phạm vi triển khai. TV2 còn phải rà tính nhất quán nhóm sàn và đơn vị dữ liệu mẫu, ghi trong ma trận.

TV1 có thể dùng lại kết quả PASS cùng SHA và tái kiểm T23-01/02/04 theo hồ sơ mới. Giữ nguyên verdict đã ghi của QAC-1/QAC-2 và biên bản QAC-3. Chờ ủy quyền trước khi cập nhật remote. Nếu sửa tài liệu nằm trong commit ứng viên, cung cấp SHA/tree mới, diff và bằng chứng theo SHA mới. Bản ma trận này đã có phiên bản, chờ TV1 đồng bộ vào nhánh T22.
