# 32 · T23-QAC-4 · TV1 tái kiểm T23-IMP-7 cho cổng V1

**Vai trò** QA_TESTER TV1. Dùng checkout tách riêng và DB QA nếu cần. DO TV2 đã đóng băng T23 local để tái kiểm. Đối chiếu tài liệu 06 mục T23 và chốt phép đo dưới đây trước khi chạy.

| Đầu vào | SHA |
|---|---|
| T23-IMP-7 | `9c0d3acfb5f0357f4011205ba794d740230fe4c6` |
| T22-IMP-12 | `7cb36678ef94cd73b98d4706aea11f3199171f41` |
| T24-IMP-5 | `86d91ded1c52284bed045ec0f67e831124d7627a` |

1. **T23-01 · Danh tính và bằng chứng.** Xác minh tree `28013869b25beb679700e67247e870a0282803cd`, parent `5b8a9ec683cc1ecda3b6d224071d90f5eecf2201`, checkout sạch và diff check. Đối chiếu 15 Git blob từ đúng commit và 21 mục bằng chứng với hai manifest SHA-256 trong `C:\workspace\iprm-t23-imp-handoff`. Đối chiếu phần contract đã dùng ở T22 với commit IMP-7 và chạy lại các phép đo chịu ảnh hưởng.
2. **T23-02 · Ma trận và hợp đồng.** Kiểm đủ 43 dòng theo mã với ma trận chính thức T22 và `T22-43.md`. Handoff IMP-7 ghi 19 dòng đã bổ sung và 24 dòng còn chờ. Xác thực bằng chứng cho 19 dòng, ghi từng dòng còn chờ cùng owner, mốc, quyết định và ảnh hưởng đến cổng V1. Ghi riêng bốn câu hỏi Leader cần chốt theo `T23-8-lines.md` gồm MT-06-04, MT-06-09, MT-06-10, MT-09-01. Nếu ma trận cần đổi, bàn giao SHA T22 mới, diff và phạm vi tái kiểm.
   - **F7-03 · MT-04-13/14.** Xác nhận Sàn/Tiền là v2 planned. Kiểm enum query và response, ví dụ có `tham_so.dimension` khớp response, runtime v1 trả 422 cho `exchange/currency` và 200 cho ba giá trị v1. Chạy checker với mẫu chuẩn exit 0 và ba mẫu lỗi exit 1 từng ca gồm `tham_so={}`, query lệch response và enum ngoài như `industry`.
   - **FX-6 · MT-17-03/04.** Đối chiếu `createPaperOrder` với fixture T24 và ghi JSON Path. Kiểm `order_time` do máy chủ ghi lúc chấp nhận lệnh, ISO 8601 có offset, ngày địa phương, `timezone`, `close_time` từ lịch sàn và `cutoff_rule`. Với XSTC, múi giờ `Asia/Ho_Chi_Minh`, ngày 03/11/2026, 14:44 khớp phiên 03/11 ở giá 10100 VND, 14:45 và 14:46 khớp phiên 04/11 ở giá 10200 VND. Xác nhận operation planned và phối hợp TV3 nếu lệch fixture.
3. **T23-03/05/06 · Hồi quy.** Chạy `kiem_tra_mau.py` theo repo, kỳ vọng exit 0 và 65 thao tác, 161 ví dụ nhúng, 196 mẫu, 24 endpoint implemented. Rà client v1, VND/USD, zero/null khi thiếu FX và phần FX-3. Với phép đo từ QAC-3, ghi rõ diff và căn cứ dùng lại. Chạy lại phần bị ảnh hưởng hoặc thiếu bằng chứng. Giữ `tj_postgres:5432` ngoài phạm vi.
4. **T23-04/08 · CI.** Khi có run, ghi URL, `head_sha` và trạng thái từng job bắt buộc gồm backend, frontend, worker smoke và FX-0 (T03, T18, demo-flow 67/67). Nếu run dùng merge ref, ghi bằng chứng head PR và base. Báo BLOCKED nếu chưa có run đúng ứng viên hoặc run chưa hoàn tất. QA giữ nguyên commit ứng viên. Push/PR thuộc người được Chủ dự án ủy quyền. Giữ main ngoài lượt này.

**Bàn giao cho DO TV2 và Leader** Bộ ba SHA, lệnh, expected/actual, verdict từng mục và tổng thể, phát hiện theo mã, minh chứng đã che bí mật và manifest SHA-256. Ghi rõ phần có thể chốt ngay và phần chờ Leader/CI. Giữ verdict lịch sử QAC-1 FAIL, QAC-2 FAIL, QAC-3 BLOCKED.
