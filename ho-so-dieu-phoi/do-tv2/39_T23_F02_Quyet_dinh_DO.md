# 39 · Quyết định DO TV2 về F-02

Ứng viên rà soát a39ca187b400793cf3d2614a889fba5e58993c13, tree 320f9ba1d0f8e5afd80c7c56881f7084f5371e79, parent 0507b795dd2947d26c980c3372feb3697c4df530. Diff 3 tệp, +58/−1, diff check exit 0. Đây là mốc rà soát, head nghiệm thu còn chờ.

| Mã | Quyết định DO | Ca kiểm giao QA |
|---|---|---|
| MT-08-02 | Duyệt dùng uploadImport 202 response.id cho commitImport {batch_id}. | Upload rồi commit cùng ID và cùng danh mục. |
| MT-16-03 | Duyệt response.join_code của createPaperGroup/joinPaperGroup. Dùng ví dụ T23 làm nguồn ma trận. | Kiểm cả tạo và tham gia nhóm, xác minh mã mời khớp. |
| MT-16-04 | OPEN. Dùng portfolio_id gắn đúng group_id ngay trong phản hồi join hoặc cung cấp cách tra cứu xác định theo group_id. Gỡ hướng dẫn chọn danh mục giấy mới nhất. | Người dùng có hai nhóm và nhiều danh mục giấy. Join từng nhóm rồi join lặp. Mỗi lần phải nhận đúng danh mục của nhóm và của người gọi. |
| MT-17-05 | Duyệt 201 với status=rejected và reject_reason=invalid_lot_size cho FX-6 B2. T24 86d91de xác nhận 150 với lô 100. | Kiểm lượng vẫn 150, giá khớp và transaction_id null. Đồng bộ mục lỗi trong kế hoạch T23 và SRS/ma trận T22. |

IMPLEMENT TV2 xử lý MT-16-04 và đồng bộ mô tả sai lô trong Ke_hoach_v2/03_Hop_dong_API_v2.md. Rà các câu mới trong OpenAPI đang mở rộng 201 sang lỗi nghiệp vụ khác và tuyên bố 422 chỉ dành cho lỗi schema. Giới hạn thay đổi theo quyết định sai lô, hoặc đưa quy tắc rộng hơn lên DO kèm căn cứ. Bàn giao diff, SHA/tree, checker, ca kiểm và manifest trên ứng viên mới.

TV1 cập nhật SRS/ma trận sau quyết định và xác minh T23-04/08 trên head cuối. TV3 tái kiểm F-02 trên bộ SHA được các DO xác nhận. Run 45396477635 chỉ áp dụng cho 0507b79. Sau khi được ủy quyền cập nhật PR #38, lấy CI/FX-0 đúng head nghiệm thu. Giữ biên bản cũ theo SHA và theo dõi riêng phê duyệt thay đổi demo-flow.ps1 theo hồ sơ 38.

Manifest kèm theo băm byte Git blob của ba tệp trong diff ứng viên a39ca187. Các ca kiểm trong bảng là tiêu chí bàn giao QA.
