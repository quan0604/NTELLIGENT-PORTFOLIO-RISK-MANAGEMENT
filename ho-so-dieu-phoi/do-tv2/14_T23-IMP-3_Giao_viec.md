# 14 · IMPLEMENT · T23-IMP-3 · Phiếu giao theo mốc T22/T24 mới

Phiếu này cập nhật đầu vào và tiêu chí kiểm của hồ sơ 12. Giao IMPLEMENT TV2 sửa hợp đồng OpenAPI v2, ví dụ và bằng chứng trên một ứng viên mới.

| Đầu vào | SHA |
|---|---|
| T23-IMP-2 · điểm xuất phát | `485c16079609b4c32ccffe027975fd0245eba070` |
| T22-IMP-5 · ma trận, ca UI | `422eaedfb4f16c73cfd20cdb63aebb116300774d` |
| T24-IMP-3 · fixture/oracle do DO TV3 bàn giao | `52f90f02b0f536a9b25aac1990217f2888685570` |

Nền main đã kiểm cục bộ là `f72e384741c9ee42bb153a47376990457fc70141`. Làm trên checkout sạch riêng của nhánh `tv2/t23-kien-truc-api-ci-v2`, kiểm lại remote trước khi sửa và giữ SHA IMP-2 để truy vết.

1. **Tiền mặt và thiếu FX.** Sửa schema và ví dụ Holdings/Valuation để `cash_total_base: null` khi thiếu tỷ giá cần thiết. Giữ số dư nguyên tệ, trả `amount_base: null` trên dòng thiếu FX và cung cấp `missing_fx` cùng trạng thái/lý do. Số dư thực bằng 0 vẫn biểu diễn là chuỗi Decimal 0. Giữ kiểu chuỗi `cash` cho client v1, ghi nghĩa của `cash` ở danh mục đa tiền và dùng `cash_total_base` làm tổng v2. Kiểm USD rỗng/có giao dịch, đa tiền đủ và thiếu FX, rồi đối chiếu ba ca T22-IMP-5 gồm thiếu FX đúng, số dư 0 và thiếu FX sai tổng. Chốt với Leader ngữ nghĩa trường cũ và mặc định tài khoản cũ bỏ `base_currency` trước khi khóa.
2. **AI, lỗi và Risk.** Dùng nguyên văn câu miễn trừ tại tài liệu 04 `3.5. Bổ sung ví dụ `422 ai_output_rejected` và ví dụ Risk v2 thiếu dữ liệu có null, status và reason phù hợp. Chốt ánh xạ `base_currency_locked`, lỗi giới hạn watchlist 10 danh sách/100 mã và hợp đồng opt-in AI với Leader/TV1.
3. **Đối chiếu theo SHA mới.** Ghim hai đầu vào trong `fx-map.md`. Rà FX-1…7 và các dòng T22 bị ảnh hưởng theo operationId, JSON Path, đơn vị, trạng thái và giá trị. Kiểm FX-3 `calendar=union|primary`, `primary_exchange`, `422 primary_exchange_required` và hai ca sàn nghỉ / sàn mở thiếu close. Ghi F5-05 về timezone/close_time của FX-6 cho DO TV3, giữ đáp án T24 theo đúng bản bàn giao.
4. **Kiểm và bàn giao.** Chạy checker, backend/frontend, FX-0 gồm T03, T18 oracle/runtime và demo-flow 67/67 trên stack riêng dựng từ SHA ứng viên. Ghi nguồn build và image ID. Rà smoke worker theo phạm vi thay đổi. Bàn giao SHA commit/tree mới, diff check, hai SHA đầu vào, bảng xử lý F01…04 và F5 liên quan, log cùng hai manifest SHA-256 cho Git blobs và bằng chứng đã che. Ghi CI run đúng SHA khi có ủy quyền push. Giữ `tj_postgres:5432` ngoài phạm vi, dùng dữ liệu mô phỏng và DB QA riêng.

DO TV2 rà hợp đồng mới để cung cấp SHA đối chiếu cho T24-QAC-1 và trình Leader giao TV1 kiểm T23. Phiếu QA T24 đã có đầu vào T24, verdict liên nhóm cần SHA hợp đồng T23 được xác nhận.
