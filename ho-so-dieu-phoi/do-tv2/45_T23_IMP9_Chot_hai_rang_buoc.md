# 45 · DO TV2 · T23-IMP-9 · Rà soát ứng viên 4612f5a

**25/11/2026 · B0 · Cần sửa hai ràng buộc schema trước push.**

Git xác nhận 4612f5a0e70103d3e9b349f2fd5735ca593b52dd, tree 4232349c5582d2f7ed7404aa9a5d235d141bd980, parent 4ad0dad1a0505e24a329ee65ea154643c0278300. Diff check sạch, manifest 10/10 khớp. GitHub xác nhận PR #38 vẫn mở tại c0cb28b. Agent báo checker 36/36 ca tự kiểm, F-02 exit 0 và pytest PostgreSQL 1108 passed. CI/FX-0 của ứng viên chưa đo.

## Quyết định

Duyệt cách giữ createTransaction dùng schema runtime v1 và công bố biến thể planned TransactionCreateV2, TransactionV2, ErrorV2 cho hợp đồng v2. Giữ cùng endpoint. Duyệt chênh lệch FX-1, LĐ-V2-02 và LĐ-V2-04 theo bàn giao.

- TransactionV2 yêu cầu có khóa exchange_mic, nhưng schema cha vẫn cho phép null. Giao dịch tài sản cần MIC dạng chuỗi có giá trị.
- ErrorDetailV2 giới hạn currency là null với insufficient_quantity khi trường xuất hiện. Schema hiện vẫn nhận payload thiếu trường. Hợp đồng v2 yêu cầu có trường với giá trị null.

## Phiếu giao · T23-IMP-9 · IMPLEMENT TV2

Tạo commit nối tiếp trên 4612f5a0e70103d3e9b349f2fd5735ca593b52dd, nhánh local tv2/t23-imp9-chot-hop-dong-v1. Giới hạn sửa OpenAPI và checker.

1. TransactionV2: với buy, sell, stock_dividend, yêu cầu exchange_mic là chuỗi có giá trị. Thêm ca âm null và chuỗi rỗng.
2. ErrorDetailV2: với insufficient_quantity, yêu cầu có currency và giá trị null. Thêm ca âm thiếu trường, giữ ca dương null.
3. Gắn chỉ dẫn tại createTransaction đến ba schema planned theo request, 201 và 409, giữ các schema runtime v1 đang tham chiếu. Checker tiếp tục xác thực các mẫu v2.
4. Chạy checker mẫu, F-02 và T08/T11. Bàn giao SHA/tree, diff check, kết quả ca âm và manifest cập nhật. Sau khi Chủ dự án ủy quyền, push fast-forward lên PR #38 và lấy CI 3/3, FX-0 67/67 trên cùng SHA. DO ghim ứng viên rồi phát T23-QAC-7 cho QA_TESTER TV1.
