# TV2 · Backend, tích hợp, tác vụ nền, AI, đóng gói v2

**Người kiểm tra các task của TV2:** TV1.

**TV2 kiểm chéo các task của TV3:** T24, T25, T28, T31, T34, T39.

**Tài liệu cần đọc:** [00](00_Tong_quan_v2.md), [01](01_Kien_truc_va_du_lieu_v2.md), [03](03_Hop_dong_API_v2.md), [04](04_Tro_ly_AI.md).

**Quy ước chung cho mọi task:**
- Mỗi migration có `downgrade` và có kiểm thử nâng cấp trên dữ liệu v1.
- Mỗi tác vụ nền có lệnh CLI chạy một lượt.
- Mỗi nhà cung cấp bên ngoài có bản stub hoặc fixture.
- Bộ hồi quy FX-0 (T03, T18, `demo-flow` 67/67) phải đạt ở mọi PR.

## T23

### Kiến trúc v2, schema và hợp đồng API v2

| Thông tin | Nội dung |
|---|---|
| Bắt đầu | Tuần 1 |
| Bàn giao | Cuối tuần 2 |
| Task phụ thuộc để nghiệm thu | [T22](05_Task_TV1_Giao_dien_v2.md#t22), [T24](07_Task_TV3_Du_lieu_Thuat_toan_v2.md#t24) |
| Người kiểm tra | TV1 |

**Đầu vào.** Mã và hợp đồng v1.0, tài liệu 01 và 03.

**Công việc**
- **Kiến trúc và ERD v2:**
  - Chốt ERD v2 và sơ đồ thành phần (có `worker`, `mailhog`).
  - Viết danh sách migration 0006–0009.
- **Hợp đồng API v2:**
  - Viết `openapi.yaml` 2.0.0 và ví dụ JSON cho mọi endpoint mới và endpoint sửa.
  - Mở rộng `kiem_tra_mau.py`.
- **Khung `worker`:** dựng APScheduler, bảng `job_runs` và lệnh CLI mẫu.
- **Khung CI:** tạo GitHub Actions chạy test backend, test frontend và bộ hồi quy FX-0.

**Đầu ra.**
- ERD và kiến trúc v2.
- `openapi.yaml` 2.0.0, ví dụ JSON.
- Khung `worker`.
- Workflow CI chạy được.

**Cách kiểm tra.**
- TV1 kiểm ma trận trường T22 khớp hợp đồng.
- `kiem_tra_mau.py` thoát 0.
- CI chạy xanh trên `main` v1.0 cộng phần khung.

## T26

### Sàn, tiền tệ, tỷ giá và API đa tiền tệ

| Thông tin | Nội dung |
|---|---|
| Bắt đầu | Tuần 3 |
| Bàn giao | Cuối tuần 4 |
| Task phụ thuộc để nghiệm thu | [T25](07_Task_TV3_Du_lieu_Thuat_toan_v2.md#t25) |
| Người kiểm tra | TV1 |

**Đầu vào.** Engine T25, fixture FX-0 đến FX-3, migration plan.

**Công việc**
- **Migration `0006_exchanges_currency`:**
  - Tạo bảng `exchanges`, `trading_calendars`, `fee_schedules`, `fx_rates`.
  - Sửa ràng buộc `portfolios`, `assets`, `transactions`, `price_history`.
  - Gán mặc định cho dữ liệu v1.
- **Dữ liệu và nhà cung cấp:**
  - Danh mục mã VN mô phỏng: 20 mã trên 3 sàn, có ngành.
  - Lịch VN demo.
  - Adapter giá VN và adapter tỷ giá, mỗi adapter có bản fixture.
  - Lệnh `sync-fx` chạy một lượt.
- **API:** sửa các endpoint ở [03 mục 1](03_Hop_dong_API_v2.md). Thêm `/exchanges`, `/fee-schedules`, `/fx-rates`, `/admin/fx-sync`.
- **Phí và thuế:** tự tính theo `fee_schedules` khi client không gửi.
- **Kiểm quyền và bảo mật:** viết ca cho mọi endpoint mới.

**Đầu ra.** Migration, adapter, CLI, API đa thị trường và đa tiền tệ, kiểm thử tích hợp.

**Cách kiểm tra.**
- TV1 kiểm API trả đúng FX-1, FX-2, FX-3.
- Danh mục USD v1 trả số liệu y hệt v1.0 (FX-0).
- Nâng cấp DB chứa dữ liệu T18 thành công, số dòng trước và sau khớp. `downgrade` chạy được.

## T29

### Nhập sao kê, chỉ số tham chiếu, danh sách theo dõi, bộ lọc

| Thông tin | Nội dung |
|---|---|
| Bắt đầu | Tuần 5 |
| Bàn giao | Cuối tuần 6 |
| Task phụ thuộc để nghiệm thu | [T28](07_Task_TV3_Du_lieu_Thuat_toan_v2.md#t28) |
| Người kiểm tra | TV1 |

**Đầu vào.** Bộ ánh xạ và engine chỉ số tham chiếu của T28. Fixture FX-4, FX-5.

**Công việc**
- **Migration** `0007_imports_watchlists_benchmarks`.
- **Nhập sao kê:**
  - Upload, phân tích cú pháp, xem trước, commit với hai chế độ.
  - Khoá idempotent cho từng dòng.
  - Giới hạn tệp: 2 MB, 5.000 dòng. Không lưu tệp gốc.
  - Chống CSV injection.
- **Chỉ số tham chiếu:** chuỗi VN-Index, VN30, S&P 500 mô phỏng; API `/portfolios/{id}/benchmark`.
- **Theo dõi và bộ lọc:** API danh sách theo dõi và `/screener`. Thêm chỉ mục DB cho bộ lọc.
- **Bảo mật:** giới hạn tốc độ nhập sao kê. Ca bảo mật: tệp quá cỡ, tệp sai loại, truy cập lần nhập của người khác.

**Đầu ra.** API và kiểm thử cho E3, E4, E7.

**Cách kiểm tra.**
- TV1 nhập FX-4 qua API: kết quả khớp đáp án. Nhập lại tạo 0 dòng mới.
- Kết quả chỉ số tham chiếu khớp FX-5.
- Bộ lọc trả đúng tập mã theo từng điều kiện.

## T32

### Tác vụ nền, cảnh báo, thông báo, giao dịch giấy

| Thông tin | Nội dung |
|---|---|
| Bắt đầu | Tuần 7 |
| Bàn giao | Cuối tuần 8 |
| Task phụ thuộc để nghiệm thu | [T31](07_Task_TV3_Du_lieu_Thuat_toan_v2.md#t31) |
| Người kiểm tra | TV1 |

**Đầu vào.** Engine khớp lệnh giấy và engine đánh giá cảnh báo của T31. Fixture FX-6, FX-7.

**Công việc**
- **Migration** `0008_alerts_notifications_paper`.
- **Lịch trong `worker`:**
  - đồng bộ giá cuối phiên theo từng sàn;
  - khớp lệnh giấy;
  - đánh giá cảnh báo.
  - Lệnh CLI cho mỗi việc: `match-paper-orders --as-of`, `evaluate-alerts --as-of`.
- **Thông báo:**
  - Thông báo trong app.
  - Email qua SMTP; demo dùng MailHog.
  - Telegram là tuỳ chọn.
  - Chống gửi lặp theo `dedupe_key` và `cooldown`.
- **API:** nhóm giao dịch giấy, tham gia nhóm, lệnh, bảng xếp hạng (chỉ thành viên xem), quy tắc cảnh báo, thông báo, `/admin/alerts/evaluate`.
- **Bảo mật:**
  - Thành viên không xem được giao dịch của nhau.
  - Mã tham gia ngẫu nhiên, đủ dài.
  - Giới hạn số nhóm và số quy tắc cảnh báo mỗi người.

**Đầu ra.** `worker` hoạt động, API giao dịch giấy và cảnh báo, kênh gửi thông báo.

**Cách kiểm tra.**
- TV1 chạy FX-6 bằng 3 tài khoản và CLI khớp lệnh: giá, phí, thuế, TWR, thứ hạng khớp đáp án.
- FX-7 kích hoạt đúng; email hiện trong MailHog; không gửi lặp.
- Chạy lại cùng `as_of` không tạo thêm sự kiện.

## T35

### Dịch vụ báo cáo và dịch vụ trợ lý AI

| Thông tin | Nội dung |
|---|---|
| Bắt đầu | Tuần 9 |
| Bàn giao | Cuối tuần 10 |
| Task phụ thuộc để nghiệm thu | [T34](07_Task_TV3_Du_lieu_Thuat_toan_v2.md#t34) |
| Người kiểm tra | TV1 |

**Đầu vào.**
- Đặc tả báo cáo, gói dữ kiện và bộ đánh giá FX-8 của T34.
- Thiết kế AI ở [04](04_Tro_ly_AI.md).
- Quyết định D-V2-03, D-V2-04.

**Công việc**
- **Migration** `0009_reports_ai`.
- **Báo cáo:**
  - Sinh PDF (WeasyPrint hoặc in PDF bằng Playwright) và XLSX (`openpyxl`).
  - Số liệu lấy từ **cùng service với API**.
  - Lưu `file_sha256`. Tải tệp có kiểm quyền.
  - Có lịch tạo báo cáo hằng tháng (tuỳ chọn) và CLI `build-report`.
- **Dịch vụ AI:**
  - Interface `AiProvider` với hai bản `StubProvider` và `AnthropicProvider`. `AnthropicProvider` dùng SDK `anthropic`, model theo `IPRM_AI_MODEL`, `output_config` có `effort` và `format`, prompt caching cho phần system, kiểm `stop_reason`.
  - Dựng gói dữ kiện; lưu kết quả theo `facts_sha256`; hạn mức `ai_usage`.
  - Hai lớp hàng rào G1 và G2; thử lại đúng 1 lần.
  - Câu miễn trừ cố định.
  - Tóm tắt tin theo lô qua Batches API trong `worker`.
- **Nguồn tin:** adapter tin tức gồm fixture FX-8 và một nguồn thật trong danh sách cho phép (nếu Chủ dự án duyệt). Có bước làm sạch nội dung.
- **Bảo mật:** ca bảo mật cho tiêm lệnh qua tin, vượt hạn mức, tải báo cáo của người khác. Kiểm log và bằng chứng không chứa khoá.

**Đầu ra.** API báo cáo, API trợ lý, `worker` tóm tắt tin, kết quả chạy bộ đánh giá ở chế độ stub.

**Cách kiểm tra.**
- TV1 tạo báo cáo FX-3: khớp API.
- Bộ đánh giá FX-8 ở chế độ stub đạt mọi chỉ tiêu tự động: G1, G2, schema, chống tiêm lệnh.
- Ca 429 và ca 503 đúng mã lỗi.
- **Lượt chạy với khoá thật** là lượt riêng, chỉ chạy khi Chủ dự án cấp khoá và duyệt chi phí.

## T38

### Bảo mật, CI và đóng gói v2.0

| Thông tin | Nội dung |
|---|---|
| Bắt đầu | Tuần 11 |
| Bàn giao | Cuối tuần 12 |
| Task phụ thuộc để nghiệm thu | [T37](05_Task_TV1_Giao_dien_v2.md#t37), [T39](07_Task_TV3_Du_lieu_Thuat_toan_v2.md#t39) |
| Người kiểm tra | TV1 |

**Đầu vào.** `main` sau khi đủ T22–T36, công cụ đóng gói của v1 (`make-package`).

**Công việc**
- **Kiểm bảo mật v2:** mở rộng `kiem-tra-bao-mat` thêm khoảng 15 ca (theo [01 mục 5](01_Kien_truc_va_du_lieu_v2.md)).
- **Script v2:**
  - `demo-seed` v2: dữ liệu VN, nhiều tiền, nhóm lớp học, quy tắc cảnh báo.
  - `demo-flow` v2: giữ 67 bước của v1 và thêm các bước v2.
- **README v2:**
  - Cách đặt `.env` đúng quyền, bao gồm trên NTFS.
  - Mật khẩu admin khi seed lại (bài học QAC2-F3).
  - Chế độ AI stub và AI thật.
  - Hạn chế đã biết.
- **Đóng gói:**
  - ZIP từ SHA trên `main`, có `VERSION`, `MANIFEST.txt`, `SHA256SUMS`.
  - Dựng sạch bằng `--no-cache`.
  - CI tự chạy `demo-flow` v2 trên stack dựng từ gói.

**Đầu ra.** Gói ứng viên v2.0, README v2, kết quả kiểm bảo mật, CI xanh.

**Cách kiểm tra (T38-QAC, do TV1 làm).**
- Dựng từ đúng ZIP.
- 5 dịch vụ lâu dài và `worker` đều healthy.
- `demo-flow` v2 và kiểm bảo mật v2 đạt.
- Đối chiếu nội dung gói với `git archive` của SHA nguồn.
