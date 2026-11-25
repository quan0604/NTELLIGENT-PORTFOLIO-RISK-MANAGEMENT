# 44 · T23-IMP-9 · Quyết định DO TV2

**25/11/2026 · B0 · Cần sửa trước khi giao QA.**

Git local xác nhận ứng viên 4ad0dad1a0505e24a329ee65ea154643c0278300, tree c3121b6779a07a10e49a3a7451bd387e4d1d6f7c, parent c0cb28b327fda6132acfd9b21604e29be28753ee. SHA dài trong báo cáo agent sai ở ký tự thứ tám. Diff đúng ba tệp (+862/−23), diff check sạch, manifest 6/6 khớp. PR #38 vẫn mở tại c0cb28b. Agent báo pytest 1108 passed với PostgreSQL. CI và demo-flow của ứng viên chờ đo.

## Quyết định

- Duyệt đường tương thích symbol của v1 khi mã định danh một tài sản đang hoạt động. buy/sell/stock_dividend theo hợp đồng planned yêu cầu asset_id. Chấp nhận tách ErrorDetailV2, với currency bắt buộc ở lỗi insufficient_cash v2 và null ở insufficient_quantity v2. Schema/ví dụ của runtime v1 tiếp tục theo payload v1.
- Duyệt created_at bắt buộc trong ImportBatch và các trường metadata còn lại theo hồ sơ Leader 29. committed_at nullable. Duyệt upload riêng cho batch-fx4-reimport và quy tắc liên kết ID.
- Đối chiếu fixture FX-1 của TV3 tại 86d91de: 1000 × 25000 × 0.0015 = 37500 VND. Đồng bộ ví dụ API từ fixture đã ghim. Công thức và fixture T24 giữ nguyên.

## Phiếu giao · T23-IMP-9 · Lượt sửa trước push · IMPLEMENT TV2

Nền 4ad0dad1a0505e24a329ee65ea154643c0278300 trên nhánh local tv2/t23-imp9-chot-hop-dong-v1. Tạo commit nối tiếp trong worktree riêng. Phạm vi ba tệp của IMP-9.

1. Giữ đường symbol v1 và khai báo planned riêng hoặc biến thể rõ ràng cho giao dịch tài sản v2. Ca âm v2 phải từ chối request thiếu asset_id và response thiếu symbol hoặc exchange_mic. Kiểm symbol duy nhất và 422 ambiguous_symbol ở đường tương thích.
2. Siết schema fx_exchange để từ chối fx_rate null. Giữ tỷ giá dương, hai chiều, ROUND_HALF_UP và phí theo tiền nguồn. Khớp mô tả về trường fee với schema và ví dụ.
3. Giữ ErrorDetail v1 cho hợp đồng v1. Ở biến thể planned, thêm ca âm thiếu currency và currency null với insufficient_cash, và ca currency null hợp lệ với insufficient_quantity. Kiểm shortfall USD/VND.
4. Sửa ví dụ createTransaction FX-1 VND theo fixture TV3. Request quantity 1000, response quantity 1000.000000, price 25000, response amount 25000000, fee 37500. Đồng bộ định danh trong ví dụ với quy tắc v2. Giữ created_at và liên kết batch ID nhập lại đã được duyệt.
5. Bàn giao SHA/tree/parent, diff check, kết quả checker mẫu/F-02, kiểm schema và T08/T11, manifest cập nhật. Sau khi được Chủ dự án ủy quyền push, cập nhật PR #38 bằng fast-forward, lấy CI 3/3 và FX-0 67/67 trên đúng SHA. DO ghim SHA trên remote trước khi phát T23-QAC-7 cho TV1.
