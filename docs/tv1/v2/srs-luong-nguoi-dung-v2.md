# T22 · SRS v2 — Đặc tả luồng người dùng (IPRM v2, đợt 1)

**Task:** T22-IMP-1 · **Vai:** TV1 · **Nhánh:** `tv1/t22-luong-wireframe-v2`
**Nền:** `main` @ `f72e384741c9ee42bb153a47376990457fc70141`
**Nguồn:** `Ke_hoach_v2/00` (phạm vi E1–E9), `01` mục 6, `02` (đặc tả nghiệp vụ), `03` (khung hợp đồng API v2),
`04` mục 3.3, 3.5, 5, 7, `05` mục T22, `08`. Nền cũ: SRS v1 (UC-01…UC-06), wireframe v1
(`docs/tv1/wireframe.md`) và hợp đồng API v1 (`docs/hop-dong/openapi.yaml`).
**Trạng thái:** khung đợt 1. Các điểm phụ thuộc T23 (OpenAPI 2.0.0, JSON examples) và T24 (đặc tả nghiệp vụ,
fixture FX-1…FX-7) được đánh dấu **chờ T23/T24** và sẽ chốt lại trước cổng V1.

## 0. Phạm vi và quy ước

### 0.1 Phạm vi

Tám nhóm luồng của T22, trên nền chức năng v1.0 (đăng nhập, danh mục, giao dịch, Dashboard, rủi ro, quản trị):

| Nhóm | Luồng | Use case | Màn hình |
| --- | --- | --- | --- |
| E2 | Tạo danh mục VND/USD, khóa đổi tiền cơ sở | UC-V2-01 | SCR-V2-01, SCR-V2-02, SCR-V2-03, SCR-V2-04, SCR-V2-06 |
| E3 | Nhập sao kê CSV/XLSX: xem trước, xác nhận, kết quả | UC-V2-02 | SCR-V2-08, 09 |
| E4 | So sánh danh mục với chỉ số tham chiếu | UC-V2-03 | SCR-V2-04, SCR-V2-05, SCR-V2-12 |
| E7 | Danh sách theo dõi và lọc mã | UC-V2-04 | SCR-V2-10, 11 |
| E5 | Đặt cảnh báo, nhận thông báo in-app/email (MailHog) | UC-V2-05 | SCR-V2-13, 14, 15 |
| E8 | Lớp giao dịch giấy: tham gia, đặt lệnh, trạng thái, xếp hạng | UC-V2-06 | SCR-V2-16…18 |
| E6 | Tạo báo cáo PDF/XLSX, theo dõi trạng thái, tải về | UC-V2-07 | SCR-V2-19 |
| E9 | Bật trợ lý AI, tạo tóm tắt, xem tin mô phỏng | UC-V2-08 | SCR-V2-07, 20, 21 |

Ngoài phạm vi (theo `00` mục 2): đặt lệnh thật, khuyến nghị đầu tư, giá realtime, thanh toán/đám mây,
trái phiếu/phái sinh/crypto.

### 0.2 Quy ước hiển thị (áp cho mọi màn hình)

| Quy ước | Nội dung |
| --- | --- |
| Tiền | Luôn kèm loại tiền. **VND**: 0 chữ số thập phân, phân cách nghìn dấu chấm (`25.037.500 ₫`). **USD**: 2 chữ số (`1.018,00 USD`). Tiền cơ sở in đậm ở NAV; tiền khác hiện trong ngoặc ở dòng quy đổi |
| `as_of` | Mọi số liệu phân tích và mọi bảng giá ghi ngày chốt dạng `YYYY-MM-DD`; thiếu thì ghi “chưa có ngày chốt” |
| Giá trị không xác định | Hiện **“—”** kèm lý do (`status`, `reason`, `observations`). **Không** hiện 0 thay cho “chưa có số liệu” |
| Giá trị 0 thật | Hiện `0` (hoặc `0,00`) kèm đơn vị; nhãn trạng thái riêng nếu API trả `status=ok` |
| Dữ liệu mô phỏng | Gắn nhãn **“Dữ liệu mô phỏng”** khi API trả `is_simulated=true`, theo dữ liệu API, không theo chế độ build (bài học F4) |
| Nguồn giá | Ghi `price_source` (`Bộ dữ liệu mẫu`, `Tệp CSV`, `Twelve Data`, `Nhiều nguồn`) cạnh mọi bảng giá/NAV |
| Câu miễn trừ AI | Nguyên văn ở mục 0.3, hiện tại mọi vị trí có nội dung AI |
| Lỗi | Thông báo trung tính, không lộ chi tiết lỗi hệ thống; 401 → màn đăng nhập; 403/404 → “Không có quyền truy cập” / “Không tìm thấy”; 409 → trạng thái xung đột; 429 → hạn mức; 422 → lỗi dữ liệu kèm trường; 503 → tạm ngưng |

### 0.3 Câu miễn trừ AI (nguyên văn, `04` mục 3.5)

> Nội dung do trợ lý AI tạo từ số liệu của chính danh mục và tin tức tổng hợp, chỉ nhằm mô tả, không phải
> khuyến nghị hay tư vấn đầu tư. Số liệu có thể là dữ liệu mô phỏng. Hãy kiểm tra lại trước khi ra quyết định.

Vị trí áp dụng: thẻ “Tóm tắt AI” (SCR-V2-20), tab “Tin tức” (SCR-V2-21), phần tóm tắt AI trong báo cáo
PDF/XLSX (SCR-V2-19), màn hình xác nhận bật trợ lý AI (SCR-V2-07).

## 1. UC-V2-01 · Tạo danh mục VND/USD

**Mục tiêu.** Người dùng tạo danh mục thật với tiền cơ sở VND hoặc USD; mặc định VND cho tài khoản mới;
danh mục tạo ở v1 giữ USD. Khóa đổi tiền cơ sở sau giao dịch đầu tiên.

**Tác nhân.** Nhà đầu tư cá nhân (chủ danh mục).

**Tiền điều kiện.** Đã đăng nhập; phiên hợp lệ.

**Luồng chính.**
1. Ở SCR-V2-01 bấm **Tạo danh mục** → mở SCR-V2-02.
2. Nhập tên danh mục.
3. Chọn **Tiền cơ sở**: `VND` (mặc định với tài khoản tạo mới từ v2) hoặc `USD`. Danh mục cũ tạo ở v1 hiển thị
   `USD` và khóa, kèm chú thích “Danh mục tạo ở v1 dùng USD”.
4. Chọn **Loại danh mục**: `Thật` (mặc định) hoặc `Giấy`. Danh mục giấy chỉ tạo được từ luồng UC-V2-06.
5. Xác nhận → API `POST /portfolios` với `{name, base_currency, kind}` → mở SCR-V2-03 (danh mục mới, rỗng).
6. Nạp tiền: chọn loại tiền nạp (VND/USD) và số tiền; mua/bán phải chọn sàn trước khi chọn mã; phí và thuế
   dự kiến hiện theo biểu phí.
7. Sau giao dịch đầu tiên, ô **Tiền cơ sở** chuyển sang chỉ đọc, kèm chú thích “Đã khóa sau giao dịch đầu tiên”.

**Luồng thay thế và lỗi.**

| Tình huống | Phản hồi API | Hiển thị |
| --- | --- | --- |
| Thiếu tên | 422 `validation_error` | Lỗi tại ô tên, giữ dữ liệu đã nhập |
| Tiền cơ sở không hợp lệ | 422 `validation_error` | Danh sách chỉ có VND/USD |
| Đổi tiền cơ sở khi đã có giao dịch | 422 `base_currency_locked` (**chờ T23** xác nhận mã lỗi) | Ô chuyển chỉ đọc từ trước; nếu vẫn gửi, hiện lỗi “Không đổi được tiền cơ sở sau giao dịch đầu tiên” |
| Nạp tiền khác loại tiền danh mục | Hợp lệ (đa tiền tệ) | Tiền mặt tách theo loại tiền ở SCR-V2-03 |
| Mất mạng/500 | — | Banner “Không tạo được danh mục”, nút **Thử lại**; không mất dữ liệu form |

**Hậu điều kiện.** Danh mục tồn tại với `base_currency`; nếu đã có giao dịch thì `base_currency` bất biến.

**Màn hình & API.** SCR-V2-01 (`GET /portfolios`), SCR-V2-02 (`POST /portfolios`), SCR-V2-03
(`GET /portfolios/{id}/holdings`, `POST /portfolios/{id}/transactions`), SCR-V2-04 (`GET …/valuation`,
`/performance`, `/allocation`).

**Tiêu chí nghiệm thu (T27 kiểm).** Tạo danh mục VND → nhãn tiền VND; nạp VND; mua mã HOSE có phí/thuế đúng
FX-1; thử đổi tiền cơ sở sau giao dịch → bị chặn và có thông báo; danh mục v1 (USD) hiển thị y hệt v1.0 (FX-0).

**Chờ T23/T24.** Mã lỗi `base_currency_locked`; `kind` trong `POST /portfolios`; **hình dạng `cash`** (xem 1.1);
quy tắc lô/bước giá và biểu phí của FX-1.

### 1.1 Tương thích `holdings.cash` với client v1 (phát hiện T22-IMP-2)

**Sự thật hợp đồng v1.** Client v1 đọc `holdings.cash` **trực tiếp như một số Decimal** (`cash: "498.00"`), không
đọc qua trường phụ. Vì vậy thêm một trường `cash_amount` riêng **không giữ được tương thích** nếu `cash` bị đổi
thành mảng: client v1 vẫn đọc `cash`, nhận mảng và hỏng. Mô tả cũ ở ma trận (`MT-03-05`, “`cash_amount` deprecated”)
là **sai** và đã được sửa ở IMP-2.

**Ba phương án để TV2 chốt ở T23.**

| Phương án | Hình dạng `holdings` | Tương thích client v1 | Ghi chú |
| --- | --- | --- | --- |
| **A (T23 485c160 đang dùng)** | Giữ `cash` là **chuỗi Decimal kế thừa** cho client v1; thêm `cash_by_currency[{currency, amount, amount_base}]` và `cash_total_base` | **Có** (chỉ thêm trường) | Danh mục USD một tiền tệ: `cash` = số tiền mặt; **đa tiền tệ: `cash` không phải tổng quy đổi** — tổng là `cash_total_base` (ngữ nghĩa `cash` đa tiền tệ chờ DO TV2 xác nhận, F4-02) |
| B | `cash` thành **mảng** `cash[]` ở mọi danh mục | **Không** (breaking) | Phải bump hợp đồng 2.0 và tuyên bố dừng client v1; cần quyết định của DO TV2/Leader |
| C | `cash` thành **object** `{amount, currency}` | **Không** (breaking) | Như B, không có lợi thêm so với A |

**Ba ca đối chiếu bắt buộc** (dùng cho ma trận mục 6, test T26 và Playwright T27):

| Ca | Dữ liệu (T23 `mau/v2.json`) | Kỳ vọng client v1 | Kỳ vọng UI v2 |
| --- | --- | --- | --- |
| 1 · USD v1 rỗng | `cash="0.00"`, `cash_by_currency=[]`, `cash_total_base="0.00"` | Đọc được `0.00` (không lỗi kiểu) | Hiện `0,00 USD` — **không** “—”; tổng `0,00 USD` |
| 2 · USD v1 có giao dịch | `cash="498.00"`, `cash_by_currency=[{USD,"498.00","498.00"}]` | Đọc được `498.00` | Hiện `498,00 USD`; tổng `498,00 USD` |
| 3 · Danh mục đa tiền tệ | `cash="0.00"`, `cash_by_currency=[{USD,500,12700000},{VND,25000000,25000000}]`, `cash_total_base="37700000.00"` | Đọc được `0.00` nhưng **không** phải tổng | Hiện từng loại tiền + tổng `37.700.000 ₫`; **không** lấy `cash` làm tổng |
| 4 · Thiếu FX | `cash="0.00"`, `cash_by_currency=[{USD,500,amount_base=null}]`, `cash_total_base=null`, `data_status="missing_fx"`, `missing_fx=[{USD,VND,2026-10-15}]` | Đọc được số dư USD `500.00`; phần quy đổi `null` | Số dư USD vẫn hiện; ô quy đổi **“—”**; **tổng quy đổi “—”** kèm cảnh báo thiếu tỷ giá (quyết định DO TV2, T22-IMP-5) |

**Quyết định hiển thị khi thiếu FX (DO TV2, T22-IMP-5):** số dư từng loại tiền còn đọc được vẫn hiển thị;
ô quy đổi bị thiếu và **tổng tiền mặt quy đổi hiển thị “—”** kèm cảnh báo thiếu tỷ giá; không thay bằng 0.
Riêng ca số dư thực bằng 0 (`data_status=ok`, `cash_total_base="0.00"`) vẫn hiển thị `0,00` — 0 là số thật.

Trạng thái: **T23-IMP-3 `afa70aa` đã xác nhận** — `cash` là chuỗi Decimal kế thừa, đa tiền tệ không phải
tổng; thiếu FX để `cash_total_base=null`; số dư 0 vẫn `"0.00"`. Nếu DO TV2 giao SHA mới, kiểm lại phần thay đổi.


## 2. UC-V2-02 · Nhập sao kê CSV/XLSX, xem trước, xác nhận, kết quả

**Mục tiêu.** Nhập nhanh giao dịch từ tệp sao kê qua mẫu ánh xạ; xem lỗi từng dòng trước khi ghi; ghi
idempotent, không tạo trùng khi nhập lại.

**Tác nhân.** Chủ danh mục.

**Tiền điều kiện.** Đã chọn danh mục; tệp CSV ≤ 2 MB hoặc XLSX ≤ 2 MB, ≤ 5.000 dòng.

**Luồng chính.**
1. SCR-V2-08 bước 1: chọn **Mẫu ánh xạ** (`GET /import-templates`) và tải tệp lên.
2. Hệ thống `POST /portfolios/{id}/imports` (`multipart`) → `import_batch` trạng thái `preview`.
3. Bước 2 hiện **Kết quả phân tích**: `rows_total`, `rows_ok`, `rows_error`; bảng 20 dòng mẫu đã chuẩn hoá;
   bảng lỗi từng dòng (`row`, `field`, `code`, `message`).
4. Bước 3 chọn chế độ ghi: **Toàn bộ hoặc không ghi** (`all_or_nothing`, mặc định) hoặc **Chỉ ghi dòng hợp lệ**
   (`valid_only`).
5. Lấy `response.id` từ HTTP 202 của `uploadImport` làm `{batch_id}` cho `commitImport` trên cùng danh mục.
6. Bước 4 hiện **Kết quả**: số giao dịch mới tạo, số dòng đã có từ trước, liên kết sang SCR-V2-03 và
   SCR-V2-09 (lịch sử nhập).

**Luồng thay thế và lỗi.**

| Tình huống | Phản hồi API | Hiển thị |
| --- | --- | --- |
| Tệp quá cỡ (> 2 MB) | 413 `file_too_large` | Chặn trước khi tải lên nếu biết cỡ; nếu server trả, hiện “Tệp vượt 2 MB” |
| Sai loại tệp | 422 `unsupported_file` | “Chỉ nhận CSV hoặc XLSX” |
| Quá 5.000 dòng | 422 `too_many_rows` | Hiện giới hạn dòng |
| Không khớp mẫu | 422 `template_mismatch` | Chỉ rõ cột thiếu so với mẫu |
| 0 dòng hợp lệ | `preview` với `rows_ok=0` | Trạng thái rỗng có hướng dẫn (“Sửa tệp rồi tải lại”), nút xác nhận bị khóa |
| 0 dòng lỗi | `rows_error=0` | Ẩn bảng lỗi, hiện “Tất cả 30 dòng hợp lệ” |
| Nhập lại cùng tệp | Commit trả số mới = 0 | “Không có giao dịch mới; 25 dòng đã có từ trước” |
| Batch không còn preview | 409 `batch_not_preview` | Về bước 1, thông báo batch đã được ghi |
| Tệp có dòng lỗi nhưng chọn `all_or_nothing` | 422 `validation_error` | Không ghi dòng nào; nêu số dòng lỗi |

**Hậu điều kiện.** Không ghi một phần (trừ khi chọn `valid_only`); nhập lại cùng tệp cho 0 dòng mới.

**Màn hình & API.** SCR-V2-08 (`GET /import-templates`, `POST …/imports`, `POST …/imports/{batch_id}/commit`),
SCR-V2-09 (`GET …/imports`).

**Hợp đồng `sample[]` (T23 c0cb28b).** `ImportBatch.sample` là **mảng bắt buộc**, không nullable (nằm trong
`required` của `ImportBatch`); mỗi phần tử là object dòng đã chuẩn hoá. `[]` là **trạng thái rỗng hợp lệ**
(tệp không có dòng mẫu để hiện) và UI ghi “Không có dòng mẫu”. `null` hoặc thiếu trường là **sai hợp đồng**:
UI coi là lỗi dữ liệu, không vẽ bảng và ghi log `contract_violation`. UI chỉ hiển thị **tối đa 20 dòng** đầu
của `sample[]`; giới hạn này là của UI, không phải `maxItems` của hợp đồng (FX-4: tệp 30 dòng, 25 hợp lệ/5 lỗi).

**Tiêu chí nghiệm thu (T30 kiểm).** FX-4: 25 dòng hợp lệ / 5 dòng lỗi đúng lý do; nhập lại 0 dòng mới;
`sample[]` là mảng (kể cả `[]`), không bao giờ `null`.

**Chờ T23/T24.** Tên trường trong `errors[]`; danh sách `code` chuẩn; mẫu ánh xạ hệ thống và 2 mẫu mô phỏng
(FX-4). `sample[]` đã chốt theo T23 `c0cb28b`.

## 3. UC-V2-03 · Xem danh mục so với chỉ số tham chiếu

**Mục tiêu.** So sánh hiệu suất danh mục với VN-Index/VN30/S&P 500 bằng chuỗi chỉ số hoá, beta, alpha, TE, IR.

**Tác nhân.** Chủ danh mục.

**Tiền điều kiện.** Danh mục có ≥ 2 quan sát hợp lệ; chỉ số có chuỗi giá.

**Luồng chính.**
1. Ở SCR-V2-04 bấm **So sánh chỉ số** → SCR-V2-12.
2. Chọn **Chỉ số** (`GET /benchmarks`), **Kỳ** (1M/3M/6M/YTD/1Y/Tất cả), **Ngày chốt** tuỳ chọn.
3. Hệ thống `GET /portfolios/{id}/benchmark?code=&period=&as_of=` → vẽ biểu đồ chồng hai chuỗi
   (`portfolio_index`, `benchmark_index` cùng gốc 100 tại ngày bắt đầu kỳ).
4. Hiện các thẻ: **Beta**, **Alpha (năm hoá)**, **Tracking error**, **Information ratio**, **Lợi suất vượt**.
5. Nếu chỉ số khác tiền cơ sở, hiện ghi chú quy đổi: “Chỉ số được quy đổi theo tỷ giá về {base_currency}”.

**Luồng thay thế và lỗi.**

| Tình huống | Phản hồi API | Hiển thị |
| --- | --- | --- |
| < 20 cặp quan sát | 200 với `status=insufficient_data` | Thẻ hiện “—” kèm “Cần ≥ 20 phiên có lợi suất; hiện có N” |
| Var(chỉ số) = 0 | `status=undefined`, `reason=zero_variance` | “—” kèm “Chỉ số không biến động trong kỳ” |
| Thiếu ngày chung | 200, chuỗi ngắn hơn | Ghi rõ số cặp dùng được và danh sách ngày bị loại |
| Chỉ số không có dữ liệu | 404/422 (**chờ T23**) | Trạng thái lỗi có nút thử lại |
| Danh mục chưa có giao dịch | `data_reason=no_transactions` | Trạng thái rỗng, ẩn biểu đồ |

**Hậu điều kiện.** Không đổi dữ liệu.

**Hợp đồng `alpha` (T23 c0cb28b · T24 86d91de FX-5).** `response.alpha` là **tỷ lệ năm hoá** (annualized),
kiểu **chuỗi thập phân** hoặc `null`; API trả tỷ lệ thô, không trả phần trăm. UI nhân **100 đúng một lần**,
làm tròn **2 chữ số thập phân** (`ROUND_HALF_UP`) rồi hiển thị kiểu Việt kèm `%`:
`0.00504000` → `0,50%`; `0` → `0,00%` (hợp lệ, không thay bằng “—”). Khi `alpha = null`, UI hiện “—” kèm nhãn
theo **`alpha_status`** của chính chỉ số: `insufficient_data` → “Cần ≥ 20 phiên có lợi suất”; `undefined` →
“Chỉ số không biến động trong kỳ”; `missing_prices` → “Thiếu giá trong kỳ”. UI **không** dùng `status`/`reason`
tổng để suy lý do alpha vì T23 và T24 chưa thống nhất hai trường này (F7-11).

**Màn hình & API.** SCR-V2-12, thẻ tóm tắt trên SCR-V2-04.

**Tiêu chí nghiệm thu (T30 kiểm).** FX-5: β = 1,20; alpha `0.00504000` hiển thị `0,50%` (×100 đúng một lần,
2 lẻ); ca phẳng và ca 19 cặp: `alpha=null`, “—” + nhãn theo `alpha_status` (`undefined` / `insufficient_data`);
alpha `0` hiển thị `0,00%`.

**Chờ T23/T24.** Mã lỗi khi chỉ số không tồn tại; định nghĩa `excess_return` cùng kỳ; trường `converted_currency`.
Alpha: cần fixture `alpha=0` và hợp nhất `status`/`reason` giữa T23 và T24 (F7-11).

## 4. UC-V2-04 · Quản lý danh sách theo dõi và lọc mã

**Mục tiêu.** Tạo/sửa/xoá danh sách theo dõi (tối đa 10 danh sách × 100 mã); lọc mã theo sàn, loại, ngành,
khoảng giá, biến động.

**Tác nhân.** Người dùng đã đăng nhập.

**Tiền điều kiện.** Có quyền đọc danh mục mã.

**Luồng chính.**
1. SCR-V2-10 hiện danh sách theo dõi; **Tạo danh sách** (`POST /watchlists`) hoặc chọn danh sách có sẵn.
2. **Thêm mã** (`POST /watchlists/{id}/items`); bỏ mã (`DELETE …/items`).
3. Bảng giá có `as_of`, giá đóng cửa, thay đổi so với phiên trước, nguồn giá và nhãn mô phỏng.
4. SCR-V2-11 **Bộ lọc mã**: `GET /screener` với `exchange`, `asset_type`, `sector`, `price_min`, `price_max`,
   `change_days`, `change_min`, `change_max`, `sort`, `page`; phân trang.
5. Không có cột điểm/khuyến nghị ở bất kỳ màn hình nào.

**Luồng thay thế và lỗi.**

| Tình huống | Phản hồi API | Hiển thị |
| --- | --- | --- |
| Vượt 10 danh sách | 422 (**chờ T23**) | “Tối đa 10 danh sách”; nút tạo bị khóa |
| Vượt 100 mã/danh sách | 422 (**chờ T23**) | “Danh sách đã đủ 100 mã” |
| Mã không có giá phiên | 200, `price=null` | Hiện “—” kèm `as_of` gần nhất và nhãn thiếu giá |
| Bộ lọc không có kết quả | 200 `items=[]` | Trạng thái rỗng “Không mã nào khớp bộ lọc”, nút **Xoá bộ lọc** |
| Trang vượt số trang | 200 rỗng | Về trang cuối |

**Hậu điều kiện.** Danh sách theo dõi lưu theo người dùng.

**Màn hình & API.** SCR-V2-10 (`GET/POST /watchlists`, `POST/DELETE …/items`, `GET …/quotes`), SCR-V2-11
(`GET /screener`, `GET /assets`).

**Tiêu chí nghiệm thu (T30 kiểm).** Tạo danh sách, thêm/bớt mã; lọc theo sàn/ngành/khoảng giá trả đúng tập mã;
không có trường điểm.

**Chờ T23/T24.** Mã lỗi giới hạn; cấu trúc `quotes[]`; tham số `change_days` tính theo phiên nào.

## 5. UC-V2-05 · Đặt cảnh báo và xem thông báo (in-app, email MailHog)

**Mục tiêu.** Tạo quy tắc cảnh báo theo tỷ trọng/sụt giảm/biến động/thiếu giá/lỗi đồng bộ; nhận thông báo
trong app và email ở môi trường demo.

**Tác nhân.** Chủ danh mục; quản trị viên chạy đánh giá (`POST /admin/alerts/evaluate`).

**Tiền điều kiện.** Danh mục có dữ liệu; đã bật kênh nhận.

**Luồng chính.**
1. SCR-V2-13 **Quản lý quy tắc**: tạo quy tắc (`POST /alert-rules`) chọn loại `weight_above`,
   `drawdown_below`, `price_change`, `missing_price`, `sync_failed`, nhập ngưỡng, chọn kênh
   `in_app`/`email`/`telegram` (telegram tuỳ chọn), bật/tắt.
2. Quản trị viên chạy đánh giá một lượt: `POST /admin/alerts/evaluate` với `{as_of}`.
3. Khi quy tắc kích hoạt: hiện ở SCR-V2-14 (lịch sử kích hoạt) và SCR-V2-15 (chuông + danh sách thông báo,
   `GET /notifications?unread=`), gửi email demo qua MailHog.
4. Đánh dấu đã đọc (`POST /notifications/{id}/read`); số chưa đọc giảm.

**Luồng thay thế và lỗi.**

| Tình huống | Phản hồi API | Hiển thị |
| --- | --- | --- |
| Giá trị bằng ngưỡng | Không kích hoạt (quy tắc `03`) | Không có thông báo; ghi chú “Chỉ kích hoạt khi vượt ngưỡng” |
| Trong thời gian cooldown | Không gửi lặp (`dedupe_key`) | Không có thông báo trùng |
| Kênh email lỗi SMTP | 202/200 kèm `delivery=email_failed` (**chờ T23**) | Banner “Email chưa gửi được, đã ghi trong app” |
| Quy tắc `sync_failed` với người dùng thường | Chỉ quản trị viên thấy | Ẩn khỏi danh sách của người dùng |
| Chưa có thông báo | `items=[]` | Trạng thái rỗng “Chưa có thông báo” |

**Hậu điều kiện.** Thông báo được lưu; không gửi lặp.

**Màn hình & API.** SCR-V2-13 (`GET/POST/PATCH/DELETE /alert-rules`), SCR-V2-14 (`GET /alert-rules/{id}/events`),
SCR-V2-15 (`GET /notifications`, `POST /notifications/{id}/read`).

**Tiêu chí nghiệm thu (T33 kiểm).** FX-7: bằng ngưỡng không kích hoạt; dưới/trên kích hoạt đúng; ca lặp lại
trong cooldown không gửi thêm; ảnh MailHog đã che bí mật.

**Chờ T23/T24.** Trường `delivery`/`channel_status`; mã lỗi cấu hình kênh; giờ cooldown mặc định 24 h (T24 chốt).

## 6. UC-V2-06 · Tham gia lớp giao dịch giấy, đặt lệnh, xem trạng thái và xếp hạng

**Mục tiêu.** Lớp học/câu lạc bộ tạo nhóm vốn ảo; thành viên đặt lệnh khớp theo giá đóng cửa; xem trạng thái
lệnh và bảng xếp hạng; không lộ nắm giữ của người khác.

**Tác nhân.** Chủ nhóm (tạo nhóm), thành viên (tham gia, đặt lệnh).

**Tiền điều kiện.** Đã đăng nhập; nhóm còn mở.

**Luồng chính.**
1. SCR-V2-16: chủ nhóm tạo nhóm `POST /paper-groups` `{name, start_cash, currency, start_date, end_date}` →
   nhận `join_code`. Thành viên nhập mã: `POST /paper-groups/join` → hệ thống tạo danh mục `kind='paper'`
   với `deposit` nguồn `paper`. Phản hồi tạo hoặc tham gia nhóm cung cấp `join_code`. Khi tham gia, HTTP 200 trả `portfolio_id` của người gọi trong đúng nhóm để điều hướng. Join lặp dùng cùng danh mục của nhóm.
2. SCR-V2-17: đặt lệnh `POST /portfolios/{id}/paper-orders` `{asset_id, side, quantity}`. Trước khi gửi hiện
   dự kiến: lô hợp lệ, phí/thuế, phiên sẽ khớp (đóng cửa hôm nay hoặc phiên kế tiếp nếu sau giờ đóng cửa).
3. Danh sách lệnh `GET /portfolios/{id}/paper-orders` hiện `pending`, `filled`, `rejected` + lý do; lệnh khớp
   tạo giao dịch `buy`/`sell` nguồn `paper`.
4. SCR-V2-18: bảng xếp hạng `GET /paper-groups/{id}/leaderboard?as_of=` — hạng, tên hiển thị, TWR, MDD, số lệnh;
   **không** hiện nắm giữ người khác.

**Luồng thay thế và lỗi.**

| Tình huống | Phản hồi API | Hiển thị |
| --- | --- | --- |
| Sai lô (FX-6 B2) | 201, `status=rejected`, `reject_reason=invalid_lot_size`; lượng 150, `fill_price` và `transaction_id` null | Hiện lệnh bị từ chối, gợi ý lô hợp lệ |
| Danh mục không phải paper | 422 `not_paper_portfolio` | Ẩn form lệnh |
| Nhóm đã đóng | 409 `group_closed` | “Nhóm đã kết thúc”, chỉ xem xếp hạng |
| Thiếu tiền/số lượng | 422 `insufficient_cash` / `insufficient_quantity` | Lỗi tại ô, hiện số thiếu |
| Thiếu giá đóng cửa | Lệnh `pending`; quá 3 phiên → `rejected/missing_prices` | Hiện lý do, không tự hủy |
| Người ngoài nhóm xem xếp hạng | 404 | “Không tìm thấy nhóm” |

**Hậu điều kiện.** Lệnh và giao dịch liên kết (`transaction_id`); xếp hạng theo TWR, hòa xét MDD rồi thời điểm
tham gia.

**Cutoff FX-6 (T22-IMP-12).** `createPaperOrder` ghi `order_time` do **máy chủ** tạo khi chấp nhận lệnh (ISO 8601
có offset, ví dụ `2026-11-03T14:44:00+07:00`), `order_date` là **ngày địa phương**; `timezone` (IANA, theo lịch
sàn) và `close_time` (HH:MM, XSTC mô phỏng `14:45`) lấy từ lịch sàn; `cutoff_rule` = `current_session` khi đặt
trước cutoff, `next_session` khi bằng hoặc sau cutoff. Ba ca XSTC `Asia/Ho_Chi_Minh` ngày 03/11/2026:
14:44 → phiên 03/11 giá 10100 (`current_session`); 14:45 và 14:46 → phiên 04/11 giá 10200 (`next_session`).
Trạng thái hợp đồng: **planned T32**; runtime v1 chưa có lệnh giấy.

**Màn hình & API.** SCR-V2-16 (`POST /paper-groups`, `POST /paper-groups/join`), SCR-V2-17
(`POST/GET …/paper-orders`), SCR-V2-18 (`GET …/leaderboard`).

**Tiêu chí nghiệm thu (T33 kiểm).** FX-6: 3 người, giá khớp, phí/thuế, TWR và hạng đúng; người ngoài nhận 404.

**Chờ T23/T24.** Cấu trúc lệnh (`status`, `reason`, `session_date`, `transaction_id`); quy tắc giờ đóng cửa;
mã lỗi lô; fixture FX-6.

## 7. UC-V2-07 · Tạo báo cáo PDF/XLSX, theo dõi trạng thái, tải về

**Mục tiêu.** Tạo báo cáo định kỳ tháng/quý/năm với số liệu lấy từ cùng service API; theo dõi job; tải tệp có
kiểm quyền và hiện SHA-256.

**Tác nhân.** Chủ danh mục.

**Tiền điều kiện.** Danh mục có dữ liệu tại `as_of`.

**Luồng chính.**
1. SCR-V2-19 chọn kỳ (`period_kind`, `period_start`, `period_end`), định dạng (`pdf`/`xlsx`), tuỳ chọn
   kèm **tóm tắt AI** (mặc định tắt).
2. `POST /portfolios/{id}/reports` → **202** kèm `report_job`; danh sách hiện trạng thái `queued/running/ready/failed`.
3. Poll `GET …/reports/{job_id}` đến `ready`; hiện `file_sha256`, dung lượng, thời điểm tạo.
4. **Tải báo cáo** `GET …/reports/{job_id}/file` (kiểm quyền); nếu có tóm tắt AI thì tệp chứa phần tóm tắt
   + câu miễn trừ nguyên văn.
5. Lịch sử báo cáo ở cùng màn hình (`GET …/reports`).

**Luồng thay thế và lỗi.**

| Tình huống | Phản hồi API | Hiển thị |
| --- | --- | --- |
| Job `failed` | 200 `status=failed`, `reason` | “Không tạo được báo cáo” + lý do, nút **Thử lại** |
| Tải báo cáo người khác | 404 | “Không tìm thấy báo cáo” |
| Chưa có dữ liệu kỳ | 422 (**chờ T23**) | Chặn tạo, gợi ý chọn kỳ khác |
| Tạo khi đang có job chạy | 409 (**chờ T23**) | “Đang tạo báo cáo khác”; nút chờ |
| Báo cáo rỗng (không giao dịch) | `ready` với tệp ghi “Không có giao dịch trong kỳ” | Xem được nhưng ghi rõ |

**Hậu điều kiện.** Tệp lưu có kiểm quyền; SHA-256 hiện trên UI khớp tệp tải về.

**Màn hình & API.** SCR-V2-19 (`POST/GET /portfolios/{id}/reports`, `GET …/{job_id}`, `GET …/{job_id}/file`).

**Tiêu chí nghiệm thu (T36 kiểm).** Báo cáo tháng cho FX-3 khớp API ở mọi ô số; SHA-256 khớp; có/không tóm tắt
AI đúng lựa chọn; câu miễn trừ có mặt khi kèm AI.

**Chờ T23/T24.** Trạng thái job, mã lỗi, cấu trúc `report_job`; đặc tả nội dung báo cáo T34.

## 8. UC-V2-08 · Bật trợ lý AI, tạo tóm tắt, xem tin tức mô phỏng

**Mục tiêu.** Người dùng bật trợ lý (mặc định tắt); tạo tóm tắt danh mục có dẫn dữ kiện; đọc tin tức mô phỏng
theo mã đang nắm; thấy rõ câu miễn trừ và hạn mức 20 lượt/người/ngày.

**Tác nhân.** Chủ danh mục.

**Tiền điều kiện.** Đã đăng nhập; trợ lý đã bật ở SCR-V2-07.

**Luồng chính.**
1. SCR-V2-07: công tắc **Trợ lý AI** (mặc định tắt) kèm giải thích dữ liệu gửi đi; bật → hiện câu miễn trừ và
   nút **Tạo tóm tắt** trong thẻ AI.
2. SCR-V2-20 thẻ **Tóm tắt AI**: bấm tạo → `POST /portfolios/{id}/assistant/summary` `{as_of?, period?}`;
   trạng thái đang tải; có kết quả hiện `headline`, các câu, mục **Dữ liệu còn thiếu**, câu miễn trừ, bộ đếm
   **còn N/20 lượt hôm nay**, nút 👍/👎 (`POST /assistant/feedback`).
3. Mỗi câu có nút/tooltip **dữ kiện dẫn**: `id`, `value`, `unit`, `source`, `as_of` (gói dữ kiện T34).
4. SCR-V2-21 tab **Tin tức**: `GET /portfolios/{id}/assistant/news?as_of=&days=7`; mỗi tin có tóm tắt, mã,
   nguồn, ngày, link (`target=_blank`, `rel="noopener noreferrer"`), nhãn mô phỏng; câu miễn trừ ở chân tab.
5. `GET /assistant/usage` cập nhật bộ đếm sau mỗi lượt.

**Luồng thay thế và lỗi.**

| Tình huống | Phản hồi API | Hiển thị |
| --- | --- | --- |
| Chưa bật trợ lý | 403/422 (**chờ T23**) hoặc API không gọi | Thẻ AI hiện “Trợ lý AI đang tắt” + nút **Bật trong Hồ sơ** |
| Hết lượt (429) | 429 `ai_quota_exceeded` | “Đã dùng đủ 20 lượt hôm nay”, bộ đếm 0/20, không nút tạo |
| Nhà cung cấp lỗi/tắt (503) | 503 `ai_unavailable` | “Trợ lý tạm ngưng”, nút **Thử lại** |
| Đầu ra không đạt (422) | 422 `ai_output_rejected` | “Chưa tạo được tóm tắt phù hợp”, không chi tiết kỹ thuật |
| Kết quả lấy từ cache | 200 `cached=true` | Không trừ lượt; ghi chú “Tóm tắt đã có cho dữ liệu này” |
| Thiếu dữ liệu nền | 200 với `data_gaps[]` | Mục “Dữ liệu còn thiếu” liệt kê lý do |
| Tin không có | 200 `items=[]` | “Chưa có tin cho mã đang nắm” |

**Hậu điều kiện.** Bản tóm tắt lưu theo `facts_sha256`; lượt dùng cộng vào hạn mức ngày (20/người/ngày).

**Màn hình & API.** SCR-V2-07 (bật/tắt, `GET/PATCH` hồ sơ — **chờ T23** endpoint), SCR-V2-20
(`POST …/assistant/summary`, `GET /assistant/usage`, `POST /assistant/feedback`), SCR-V2-21
(`GET …/assistant/news`).

**Tiêu chí nghiệm thu (T36 kiểm).** Stub FX-8: tiêu đề + câu đúng, mỗi câu dẫn đúng dữ kiện, **0 câu khuyến nghị**,
0 số không nguồn, câu miễn trừ luôn hiện; các trạng thái 429/422/503 và chưa bật hiển thị trung tính.

**Chờ T23/T24.** Endpoint bật/tắt trợ lý; schema `ai_summary` (facts, `usage`), trường `remaining`/`limit`;
mã lỗi chưa bật; nội dung tin mô phỏng (FX-8).

## 9. Câu hỏi mở (chờ T23/T24 chốt trước V1)

| Mã | Câu hỏi | Ảnh hưởng | Trạng thái |
| --- | --- | --- | --- |
| Q-T22-01 | Mã lỗi `base_currency_locked` và mã lỗi giới hạn watchlist | UC-V2-01, UC-V2-04 | chờ T23 |
| Q-T22-02 | Endpoint bật/tắt trợ lý AI và mã lỗi “chưa bật” | UC-V2-08 | chờ T23 |
| Q-T22-03 | Cấu trúc `cash[]`, `cash_amount` deprecated; `cash_total_base` | UC-V2-01, UC-V2-04 | chờ T23 |
| Q-T22-04 | Trường `delivery`/`channel_status` khi email lỗi | UC-V2-05 | chờ T23 |
| Q-T22-05 | `calendar=union|primary` cho lợi suất ngày | UC-V2-03 | chờ T24 |
| Q-T22-06 | Giờ đóng cửa từng sàn và quy tắc “sau giờ” | UC-V2-06 | chờ T24 |
| Q-T22-07 | Khung `report_job` và nội dung báo cáo chi tiết | UC-V2-07 | chờ T23/T24 |
