# Leader · Theo dõi v2 đợt 1 (cổng V1), phán quyết 4 điểm chờ và lời nhắn cho 3 TV

Lập lúc 23:15, ngày 24/11/2026 (UTC+07).

## 1. Đã xác minh trên remote và trên máy

**`main` = `f72e384`.** Chưa có PR v2 nào được merge. Nghĩa là **0/18 task v2 hoàn thành trên `main`**. Đợt 1 đang ở bước QA chéo vòng cuối.

| Task | Chủ / Kiểm | Ứng viên mới nhất | Nhánh trên remote | QA chéo | Trạng thái |
|---|---|---|---|---|---|
| T23 · Kiến trúc, hợp đồng API v2, `worker`, CI | TV2 / TV1 | `c0cb28b327fda6132acfd9b21604e29be28753ee` (cây `0c828f6`), 10 commit | ✅ `tv2/t23-kien-truc-api-ci-v2`, **PR #38 OPEN** | **T23-QAC-6 PASS** (TV1): CI run 45411107444 thành công; checker 65/161/200/24; pytest 1108 passed; frontend 82/82 | Đạt phần kỹ thuật. Còn chờ **4 quyết định của Leader** (mục 2). Các vòng trước: QAC-1/2 FAIL, QAC-3/4 BLOCKED, QAC-5 FAIL |
| T24 · Đặc tả, fixture FX-1…7, oracle v2 | TV3 / TV2 | `86d91ded1c52284bed045ec0f67e831124d7627a` (IMP-5, chốt mốc FX-6), 9 commit | ✅ `tv3/t24-imp5-fx6-cutoff`, chưa có PR | **T24-QAC-3** (TV2): cặp ghim `1117aa6` + T23 `8c265e3` PASS; F5-05 trên `86d91de` PASS kỹ thuật | Verdict tích hợp `86d91de` + T23 **chưa ban hành**, vì DO TV2 chưa xác nhận nâng mốc T24 lên `86d91de` |
| T22 · Luồng người dùng, wireframe, ma trận trường | TV1 / TV3 | `9913e59` (IMP-17); nhánh cục bộ đã tiến thêm `397523b` | ❌ **Chưa push.** `tv1/t22-luong-wireframe-v2` và `tv1/t22-imp17-f02` chỉ có trên máy | **T22-QAC-3 FAIL** và **T22-QAC-4 FAIL** (TV3): 2 dòng F-02 sai (MT-05-07, MT-08-06). Ma trận 148 dòng: 101 khớp, 16 chờ, 28 v1, 3 sửa | Bị chặn bởi 2 lỗi và 4 quyết định |

**Điểm tốt**
- Ba TV đều vào việc ngay sau khi PR #37 merge.
- Đã có CI trên GitHub Actions chạy bộ hồi quy FX-0.
- QA chéo đúng vai: TV1 kiểm TV2, TV2 kiểm TV3, TV3 kiểm TV1.

**Vấn đề quy trình**
1. **Quá nhiều vòng trong hai ngày:** T22 tới IMP-17, T23 tới QAC-6, T24 tới IMP-5.
   - Nguyên nhân: ba task V1 phụ thuộc vòng tròn qua hợp đồng, mà hợp đồng chưa có điểm chốt.
   - Mỗi lần T23 đổi thì T22 và T24 phải chạy lại.
2. **T22 chưa push**, nên QA phải kiểm trên máy và không có PR.
3. **Vi phạm đóng băng SHA:** nhánh T22 nhận commit `397523b` đúng lúc TV3 đang chạy QAC-4.
4. **Chưa thấy hồ sơ Leader v2 nào.** Phiên Leader kế thừa có thể chưa mở. Bốn câu hỏi gửi Leader trong biên bản QA chưa ai trả lời. Leader hiện tại trả lời ở mục 2.

**Chưa xác minh:** hồ sơ DO v2 của TV1 và TV3 (không thấy thư mục `dieu-phoi-v2` trên máy); bình luận trên PR #38.

## 2. Phán quyết của Leader cho 4 điểm chờ (LĐ-V2-01…04)

Hiệu lực ngay. DO TV2 đưa vào hợp đồng. Chủ dự án có quyền đổi.

| Mã | Dòng ma trận | Phán quyết |
|---|---|---|
| **LĐ-V2-01** | MT-06-04 · Định danh tài sản | Yêu cầu tạo giao dịch dùng **`asset_id`**, bắt buộc với `buy`, `sell`, `stock_dividend`. Phản hồi luôn kèm `symbol` và `exchange_mic` để hiển thị. Trường `symbol` trong yêu cầu chỉ giữ để tương thích v1: chấp nhận khi đúng một tài sản đang hoạt động có mã đó; nếu trùng ở nhiều sàn trả `422 ambiguous_symbol`. Form UI chọn sàn rồi chọn mã, gửi `asset_id` |
| **LĐ-V2-02** | MT-06-09 · `fx_exchange` | Trường: `fx_from`, `fx_to` (USD/VND, phải khác nhau), `amount` (số tiền nguồn, > 0), `fx_rate`, `fee`. **`fx_rate` luôn là số VND cho 1 USD (cặp USD/VND) ở cả hai chiều.** Đổi VND→USD: đích = `amount / fx_rate`. Đổi USD→VND: đích = `amount × fx_rate`. Làm tròn ROUND_HALF_UP **một lần** theo độ chính xác của tiền đích (USD 2 chữ số, VND 0). **Phí** tính bằng tiền nguồn, trừ **thêm** vào tiền nguồn (tiền nguồn giảm `amount + fee`). **Không** dùng cách "rate = số đơn vị đích cho 1 đơn vị nguồn" như TV1 đề xuất, vì 1/25.400 làm tròn 8 chữ số thì 254.000.000 VND ra 9.999,98 USD, sai FX-3 (10.000,00 USD) |
| **LĐ-V2-03** | MT-06-10 · `insufficient_cash` | `details[0]` thêm **`currency`**: loại tiền của khoản tiền mặt bị âm. `shortfall` ghi theo đúng loại tiền đó và độ chính xác của nó. `insufficient_quantity` giữ đơn vị cổ phần, `currency = null`. UI hiện "Thiếu {shortfall} {currency}" |
| **LĐ-V2-04** | MT-09-01 · Lịch sử nhập | `ImportBatch` thêm các trường **`file_name`** (tên gốc đã làm sạch: chỉ tên tệp, không đường dẫn, bỏ ký tự điều khiển, tối đa 120 ký tự), **`template_code`**, **`created_at`** (bắt buộc), **`committed_at`** (nullable), **`created_by_display`**. Không lưu nội dung tệp gốc, theo `01` mục 5 |

**Hai lỗi F-02 của T22**, sửa theo hợp đồng `c0cb28b`, không đổi hợp đồng:
- **MT-05-07 · alpha.** API trả tỷ lệ thập phân năm hoá, ví dụ `0.00504000`. UI nhân 100 **đúng một lần** rồi làm tròn 2 chữ số: **0,50%**. Ma trận ghi rõ quy tắc này. Áp cùng quy tắc cho TE, `excess_return` và mọi trường tỷ lệ khác của E4.
- **MT-08-06 · `sample[]`.** Bắt buộc, kiểu mảng, **không nullable**. Có thể là mảng rỗng. UI hiện tối đa 20 dòng.

## 3. Cách đóng V1 nhanh nhất (theo cổng, không chờ lịch)

1. **T23-IMP-9 (TV2), làm ngay:**
   - Đưa LĐ-V2-01…04 vào `openapi.yaml` và ví dụ. Chạy lại checker và CI.
   - Đây là lần đổi hợp đồng **cuối cùng của V1**.
   - Đóng băng SHA mới làm **mốc hợp đồng V1**. Mọi thay đổi sau đó đi qua PR riêng, theo `03` mục 3.
2. **T23-QAC-7 (TV1), rút gọn:**
   - Chỉ kiểm phần chênh lệch so với `c0cb28b`: 4 phán quyết và CI xanh.
   - Dùng lại QAC-6, kèm lệnh diff chứng minh.
3. **DO TV2 xác nhận nâng mốc T24 lên `86d91de`.**
   - Ban hành verdict tích hợp `86d91de` + T23 mốc V1. Dự kiến PASS, theo QAC-3.
   - Nếu 4 phán quyết làm đổi ví dụ FX, TV3 làm T24-IMP-6 nhỏ để đồng bộ.
4. **T22-IMP-18 (TV1):**
   - Sửa MT-05-07 và MT-08-06.
   - Chuyển MT-06-04/09/10 và MT-09-01 sang "đã khớp" theo hợp đồng mốc V1.
   - **Push nhánh lên remote, đóng băng SHA**, rồi mới gửi DO TV3.
5. **T22-QAC-5 (TV3):** kiểm F-02, kiểm 4 dòng quyết định, kiểm số dòng "chờ" còn lại (chỉ còn các dòng thuộc task sau, như T34 và V5).
6. **Merge V1** bằng merge commit, theo thứ tự:
   1. PR T24;
   2. PR #38 (T23);
   3. PR T22;
   4. PR chốt tracker V1: ghi D-V2-01…05 và LĐ-V2-01…04 vào `Ke_hoach_v2/00` mục 8 và 9, cập nhật `09`.

**Mở đợt 2 song song, không chờ V1 đóng hẳn:**
- **T25 (TV3)** phát ngay trên nền T24 `86d91de`, vì phụ thuộc duy nhất là T24, đã PASS kỹ thuật. Nếu T24-IMP-6 xảy ra thì merge lại.
- **T26 (TV2)** dựng trước migration `0006` và adapter từ hợp đồng mốc V1, ngay khi T23-IMP-9 đóng băng.
- **T27 (TV1)** dựng trước UI đa tiền tệ từ wireframe T22 và ví dụ hợp đồng.
- Kiểm lại cả ba khi có đầu ra thật của T25.

## 4. Lời nhắn của Leader

### Gửi cả 3 TV

```text
LEADER → DO TV1, DO TV2, DO TV3 · 23:15 +07 ngày 24/11/2026 · Tình hình V1 và cách đóng nhanh.

Ghi nhận: cả ba vào việc ngay, CI đã chạy, QA chéo đúng vai.
main vẫn f72e384, chưa task v2 nào merge. T23 QAC-6 PASS; T24 PASS kỹ thuật; T22 còn 2 dòng F-02 FAIL.

Vướng chính: hợp đồng chưa có điểm chốt, nên ba task chạy lại vòng tròn
(T22 tới IMP-17, T23 tới QAC-6, T24 tới IMP-5). Từ nay:
1) Leader đã chốt 4 điểm chờ: LĐ-V2-01…04 (tệp Leader 29, mục 2).
   Đây là lần đổi hợp đồng cuối cùng của V1.
2) T23-IMP-9 đóng băng "mốc hợp đồng V1". Sau mốc đó, đổi hợp đồng phải qua PR riêng có QA chéo.
   Mọi lượt khác lấy mốc này làm nền, không chạy theo commit mới của nhánh khác.
3) Đóng băng SHA khi đã giao QA: KHÔNG commit thêm vào nhánh đang được kiểm.
   (T22 vừa vi phạm: 397523b xuất hiện giữa QAC-4.)
4) Mọi ứng viên phải nằm trên remote trước khi giao QA. Nhánh cục bộ không được tính.
5) Theo cổng, không theo lịch: task nào đủ đầu vào thì làm ngay. T25 phát ngay. T26, T27 được dựng trước.
6) Ghi hồ sơ DO v2 thành tệp trên máy:
   docs\tv1\dieu-phoi-v2\, docs\tv3\dieu-phoi-v2\, Dieu_phoi_v2\ của phiên TV2.
   Chỉ quyết định có tệp mới được Leader tính.
Thứ tự merge V1: T24 → #38 (T23) → T22 → PR chốt tracker V1. Chỉ dùng merge commit.
```

### Gửi DO TV2

```text
LEADER → DO TV2 · 24/11 23:15 · T23 gần xong. Làm ngay theo thứ tự:
1) T23-IMP-9: đưa LĐ-V2-01…04 vào openapi.yaml và ví dụ, gồm:
   - asset_id cho giao dịch, lỗi 422 ambiguous_symbol;
   - fx_exchange với fx_rate luôn là VND/1 USD, phí bằng tiền nguồn, làm tròn một lần theo tiền đích;
   - currency trong insufficient_cash;
   - ImportBatch thêm file_name, template_code, created_at, committed_at, created_by_display.
   Checker và CI phải xanh. Push lên PR #38. Đóng băng SHA và gọi đó là "mốc hợp đồng V1". Báo SHA.
2) Giao TV1 làm T23-QAC-7 rút gọn: chỉ phần chênh so với c0cb28b; dùng lại QAC-6 kèm lệnh diff.
3) Xác nhận nâng mốc T24 lên 86d91de. Ban hành verdict tích hợp T24 86d91de + mốc V1 (T24-QAC-3 dự kiến PASS).
   Gửi DO TV3, đồng gửi Leader.
4) Sau mốc V1: dựng trước T26 (migration 0006, exchanges, fx_rates, adapter fixture) trên nhánh mới từ main.
   Merge T25 vào khi T25 PASS.
5) Gói manifest tổng cho T23: base cộng delta cộng evidence, theo góp ý của T22-QAC-3.
Không merge PR #38 trước khi T24 vào main và Chủ dự án ra lệnh.
```

### Gửi DO TV3 (Chủ dự án dán sang Codex)

```text
LEADER → DO TV3 · 24/11 23:15 · T24 đạt kỹ thuật. Mở đợt 2 cho TV3 ngay.
1) T24: chờ DO TV2 xác nhận nâng mốc 86d91de và verdict tích hợp.
   Nếu LĐ-V2-01…04 làm đổi ví dụ trong FX, làm T24-IMP-6 nhỏ để đồng bộ, rồi đóng băng.
   Khi verdict PASS: ghi hồ sơ nghiệm thu, soạn thân PR T24 (tv3/t24-imp5-fx6-cutoff → main).
   Người mở PR do Chủ dự án giao (tiền lệ: agent TV2).
2) T25-IMP-1 phát NGAY: nhánh tv3/t25-engine-vn-fx tạo từ 86d91de.
   Làm fees_vn, accounting đa tiền tệ (stock_dividend, fx_exchange theo LĐ-V2-02), fx_convert, NAV và TWR quy đổi.
   FX-0 phải bằng từng byte với v1. Gửi DO TV2 yêu cầu T25-QAC-1 khi bàn giao.
3) T22-QAC-5: khi DO TV1 gửi SHA T22 ĐÃ PUSH, kiểm:
   - 2 dòng F-02 (alpha nhân 100 đúng một lần → 0,50%; sample[] không nullable);
   - 4 dòng LĐ-V2-01…04;
   - các dòng còn "chờ" chỉ còn những dòng thuộc task sau.
   Không kiểm SHA cục bộ.
4) Ghi hồ sơ tại docs\tv3\dieu-phoi-v2\. Báo Leader SHA và verdict.
```

### Gửi DO TV1 (Chủ dự án dán sang Codex)

```text
LEADER → DO TV1 · 24/11 23:15 · T22 chỉ còn 2 dòng F-02 và 4 dòng chờ. Đóng trong một lượt.
1) T22-IMP-18 trên nhánh tv1/t22-luong-wireframe-v2:
   - MT-05-07: alpha, TE, excess_return là tỷ lệ thập phân; UI nhân 100 đúng một lần, làm tròn 2 chữ số (0.00504000 → 0,50%);
   - MT-08-06: sample[] bắt buộc, kiểu mảng, không nullable, có thể rỗng; UI hiện tối đa 20 dòng;
   - MT-06-04/09/10, MT-09-01: chuyển "đã khớp" theo LĐ-V2-01…04 và hợp đồng mốc V1 (DO TV2 báo SHA).
     LĐ-V2-02 KHÔNG theo đề xuất "rate = đích/1 nguồn" vì sai số làm tròn. fx_rate luôn là VND/1 USD.
2) PUSH nhánh lên remote, đóng băng SHA, rồi mới gửi DO TV3 yêu cầu T22-QAC-5.
   Không commit thêm trong lúc TV3 kiểm.
   Nhánh tv1/t22-imp17-f02 cục bộ: gộp vào nhánh chính hoặc bỏ, ghi rõ trong hồ sơ.
3) T23-QAC-7 cho TV2: chỉ kiểm phần chênh so với c0cb28b, gồm 4 phán quyết và CI. Dùng lại QAC-6 kèm diff.
4) Dựng trước T27 (UI đa thị trường, đa tiền tệ) trên nhánh mới từ main, theo wireframe T22 và ví dụ hợp đồng mốc V1.
   Nối API thật khi T26 có bàn giao.
5) Ghi hồ sơ tại docs\tv1\dieu-phoi-v2\. Báo Leader SHA đã push.
```
