# T22 · Wireframe v2 — Màn hình mới và màn hình sửa

**Task:** T22-IMP-1 · **Nền:** `main` @ `f72e384741c9ee42bb153a47376990457fc70141`
**Nguồn:** `Ke_hoach_v2/05` mục T22, `02`, `03`, `04` mục 3.5/5/7; wireframe v1 (`docs/tv1/wireframe.md`).
**Trạng thái:** khung đợt 1; trường đánh dấu **chờ T23/T24** trong ma trận sẽ chốt khi có OpenAPI 2.0.0 và fixture.

## 0. Quy ước chung

- Tiền: VND `25.037.500 ₫` (0 lẻ, chấm nghìn); USD `1.018,00 USD` (2 lẻ). Luôn kèm loại tiền.
- Mọi số liệu ghi **ngày chốt** (`as_of`), **nguồn giá**; nhãn **“Dữ liệu mô phỏng”** khi `is_simulated=true`
  (theo API, không theo chế độ build — bài học F4).
- “—” cho giá trị chưa xác định, kèm lý do. `0` là giá trị thật, hiện kèm đơn vị và `status=ok`.
- Mỗi màn hình có đủ 4 nhóm trạng thái: **đang tải**, **rỗng**, **lỗi**, **thiếu dữ liệu**; bảng ở mục 2.
- Câu miễn trừ AI nguyên văn (`04` mục 3.5) xuất hiện ở: SCR-V2-07, 19 (khi kèm AI), 20, 21.

## 1. Danh mục màn hình

| ID | Màn hình | Loại | Đường dẫn | Trạng thái đặc thù |
| --- | --- | --- | --- | --- |
| SCR-V2-01 | Danh sách danh mục | sửa | `/portfolios` | Ledger rỗng; danh mục giấy tách nhóm |
| SCR-V2-02 | Tạo danh mục | sửa | `/portfolios/new` | Khóa tiền cơ sở sau giao dịch đầu |
| SCR-V2-03 | Chi tiết danh mục / nắm giữ | sửa | `/portfolios/{id}` | Cột sàn, tiền, tỷ giá, lãi giá/tỷ giá |
| SCR-V2-04 | Dashboard | sửa | `/portfolios/{id}/dashboard` | Đa tiền tệ, chỉ số, thẻ AI, chuông |
| SCR-V2-05 | Rủi ro | sửa | `/portfolios/{id}/risk` | `missing_fx`, beta so chỉ số |
| SCR-V2-06 | Form giao dịch | sửa | hộp thoại trong SCR-V2-03 | `stock_dividend`, `fx_exchange`, phí/thuế dự kiến |
| SCR-V2-07 | Hồ sơ và trợ lý AI | sửa | `/profile` | Công tắc AI mặc định tắt |
| SCR-V2-08 | Nhập sao kê (4 bước) | mới | `/portfolios/{id}/imports/new` | Preview 0 hợp lệ / 0 lỗi |
| SCR-V2-09 | Lịch sử nhập | mới | `/portfolios/{id}/imports` | Batch lỗi, batch đã ghi |
| SCR-V2-10 | Danh sách theo dõi | mới | `/watchlists` | 0 danh sách; 100 mã |
| SCR-V2-11 | Bộ lọc mã | mới | `/screener` | 0 kết quả; phân trang |
| SCR-V2-12 | So sánh chỉ số | mới | `/portfolios/{id}/benchmark` | < 20 cặp; phương sai 0 |
| SCR-V2-13 | Quy tắc cảnh báo | mới | `/alerts` | Bằng ngưỡng không kích hoạt |
| SCR-V2-14 | Lịch sử kích hoạt | mới | `/alerts/{id}/events` | Trong cooldown |
| SCR-V2-15 | Thông báo | mới | `/notifications` | 0 chưa đọc; email lỗi |
| SCR-V2-16 | Nhóm giao dịch giấy | mới | `/paper` | Chưa tham gia; nhóm đóng |
| SCR-V2-17 | Đặt lệnh giấy | mới | `/paper/{groupId}/orders` | Sai lô; thiếu tiền; pending |
| SCR-V2-18 | Bảng xếp hạng | mới | `/paper/{groupId}/leaderboard` | Người ngoài 404; 1 thành viên |
| SCR-V2-19 | Báo cáo | mới | `/portfolios/{id}/reports` | Job queued/running/failed |
| SCR-V2-20 | Thẻ “Tóm tắt AI” | mới | khối trong SCR-V2-04 | Chưa bật; 429/503/422; cache |
| SCR-V2-21 | Tab “Tin tức” | mới | tab trong SCR-V2-04 | 0 tin; nhãn mô phỏng |

## 2. Bảng trạng thái dùng chung

| Trạng thái | Quy tắc hiển thị | Ví dụ |
| --- | --- | --- |
| Đang tải | Skeleton cho khối số liệu; giữ tiêu đề; không hiện 0 tạm | Dashboard chờ `performance` |
| Rỗng | Hiện câu hướng dẫn + nút hành động chính; không hiện bảng rỗng không lý do | Danh mục chưa có giao dịch → “Thêm giao dịch” |
| Lỗi | Banner trung tính + **Thử lại**, giữ dữ liệu đã có | 500 khi tải valuation |
| Thiếu dữ liệu | “—” + lý do + `as_of` liên quan | Thiếu giá mã, `missing_fx` |
| Giá trị 0 | Hiện `0`/`0,00` + đơn vị + `status=ok`, **không** dùng “—” | Tiền mặt 0 VND, MDD 0,00% |
| Hạn mức AI | Hiện `còn N/20`; khi N=0 ẩn nút tạo, hiện thông báo 429 | SCR-V2-20 |
| Nhãn mô phỏng | Chip “Dữ liệu mô phỏng” cạnh nguồn giá/tỷ giá/chỉ số/tin | SCR-V2-04, 12, 20, 21 |

## 3. Đặc tả từng màn hình

### SCR-V2-01 · Danh sách danh mục (sửa)

```
┌ Danh mục của bạn ────────────────────────── [+ Tạo danh mục] ┐
│ Nhóm: Danh mục thật                                          │
│ ┌──────────────────────────────────────────────────────────┐│
│ │ ● Danh mục báo cáo T19      VND   NAV 271.950.000 ₫      ││
│ │   as_of 2026-10-19 · Bộ dữ liệu mẫu · [Dữ liệu mô phỏng] ││
│ └──────────────────────────────────────────────────────────┘│
│ Nhóm: Danh mục giấy (mô phỏng)                                │
│ ┌──────────────────────────────────────────────────────────┐│
│ │ ◌ Lớp 12A2 · vốn 100.000.000 ₫ · 3 thành viên            ││
│ └──────────────────────────────────────────────────────────┘│
│ (đang tải) khung xám 2 thẻ                                  │
│ (rỗng) “Chưa có danh mục. Tạo danh mục VND hoặc USD để bắt đầu.” │
└──────────────────────────────────────────────────────────────┘
```
- Thẻ hiện: tên, `base_currency`, NAV quy đổi + `as_of`, nguồn giá, chip mô phỏng; danh mục giấy có nhãn
  “Mô phỏng” và tách khỏi danh mục thật.
- Trạng thái: tải (skeleton), rỗng (CTA), lỗi (banner + thử lại), thiếu dữ liệu (NAV “—” + lý do).
- Nút tạo điều hướng SCR-V2-02.

### SCR-V2-02 · Tạo danh mục (sửa)

```
┌ Tạo danh mục ────────────────────────────────┐
│ Tên danh mục  [____________________]         │
│ Tiền cơ sở    ( ) VND   ( ) USD              │
│               ⓘ Tài khoản mới mặc định VND.  │
│                 Danh mục tạo ở v1 dùng USD.  │
│ Loại          (•) Thật  ( ) Giấy (từ lớp)    │
│ ⓘ Tiền cơ sở khóa sau giao dịch đầu tiên.    │
│ [Hủy]                            [Tạo danh mục] │
└──────────────────────────────────────────────┘
```
- Nếu là danh mục v1 (đã có giao dịch): ô tiền cơ sở **chỉ đọc**, kèm chú thích “Đã khóa sau giao dịch đầu tiên”.
- Lỗi tại trường: viền đỏ + câu lỗi; giữ dữ liệu. Nút bị khóa khi đang gửi.
- Phụ thuộc T23: mã lỗi `base_currency_locked`, trường `kind` trong `POST /portfolios`.

### SCR-V2-03 · Chi tiết danh mục / nắm giữ (sửa)

```
┌ ← Danh mục   “Danh mục báo cáo T19”  [Tiền cơ sở VND] [Xem Dashboard] [Xem rủi ro] ┐
│ Tiền mặt theo loại tiền                    Tổng quy đổi (VND) 86.932.500 ₫         │
│ ┌ VND 86.932.500 ₫ │ USD 0,00 USD │ …        as_of 2026-10-19 · Bộ dữ liệu mẫu     │
│ └ chip [Dữ liệu mô phỏng] nếu is_simulated                                          │
│ Nắm giữ | Số lượng | Sàn | Tiền | Giá vốn/cp | Giá hiện tại | Tỷ giá | GT quy đổi |  │
│         | Lãi do giá | Lãi do tỷ giá | T+2 (hiển thị)                               │
│ AAPL    | 5        | XNYS| USD  | 100,40     | 104,00       | 25.900| 2.687.200 ₫ |  │
│         |          |     |      |            |              |       | +9.350 ₫    |  │
│ (+18,00 USD)        |     |      |            |              |       | +0 ₫        |  │
│ Lịch sử giao dịch (bảng v1) · [＋ Thêm giao dịch]                                    │
└─────────────────────────────────────────────────────────────────────────────────────┘
```
- Cột bắt buộc: **Sàn**, **Tiền**, **Tỷ giá**, **GT quy đổi**, **Lãi do giá**, **Lãi do tỷ giá**; cột T+2 chỉ
  hiển thị thông tin (không ảnh hưởng số dư).
- Tiền mặt trình bày **theo từng loại tiền** (`cash_by_currency[]`), kèm dòng tổng quy đổi về tiền cơ sở.
- **Hợp đồng `cash` (quyết định DO TV2, T22-IMP-5):** UI v2 đọc chi tiết từ `cash_by_currency[]` và tổng từ
  `cash_total_base`; `holdings.cash` chỉ giữ cho client v1 (chuỗi Decimal), **không** dùng làm tổng quy đổi.
  Bốn ca: rỗng (`0,00 USD`); có giao dịch (`498,00 USD`); đa tiền tệ (từng loại tiền + `37.700.000 ₫`);
  **thiếu FX: số dư từng loại tiền vẫn hiện, ô quy đổi “—”, tổng quy đổi “—”** kèm cảnh báo thiếu tỷ giá.
- Trạng thái: chưa có giao dịch (rỗng + CTA), thiếu giá (`price=null` → “—” + `as_of` gần nhất), thiếu tỷ giá
  (`missing_fx` → “—” + cặp/ngày), NAV 0 (bảng rỗng + lý do “NAV bằng 0 tại ngày chốt”), lỗi tải (banner).
- Ma trận trường: MT-03-xx.

### SCR-V2-04 · Dashboard (sửa)

```
┌ Hiệu suất danh mục · “Danh mục báo cáo T19”        (chuông 🔔 3) [Xem rủi ro] ┐
│ Kỳ: Ngày 1T 3T 6T YTD 1N Tất cả      Ngày chốt [2026-10-19]                   │
│ Chốt phiên 2026-10-19 · Nguồn giá Bộ dữ liệu mẫu · [Dữ liệu mô phỏng]         │
│ ┌ NAV (VND) ─────────────┐ ┌ Tiền mặt theo loại ──────────────────────────┐  │
│ │ 271.950.000 ₫          │ │ VND 74.962.500 ₫ · USD 5.000,00 USD          │  │
│ │ = 10.000,00 USD        │ │ Tổng quy đổi 204.462.500 ₫                   │  │
│ └────────────────────────┘ └──────────────────────────────────────────────┘  │
│ ┌ Lãi do giá 12.950.000 ₫ ┐ ┌ Lãi do tỷ giá 5.000.000 ₫ ┐ ┌ TWR +1,80% ────┐  │
│ └─────────────────────────┘ └──────────────────────────┘ └────────────────┘  │
│ [Phân bổ: Mã | Ngành | Sàn | Tiền]        [So với chỉ số: VN-Index ▾]         │
│  … biểu đồ phân bổ …                       β 1,20 · α 2,4% · TE 8,1% · IR 0,3│
│ ┌ Tóm tắt AI ──────────────────────────────── [Tạo tóm tắt] còn 17/20 ─────┐ │
│ │ (nội dung ở SCR-V2-20)                                                    │ │
│ └───────────────────────────────────────────────────────────────────────────┘ │
└───────────────────────────────────────────────────────────────────────────────┘
```
- Thẻ số: NAV theo **tiền cơ sở**; tiền mặt **tách theo loại tiền**; **lãi do giá** và **lãi do tỷ giá** tách
  riêng, kèm ghi chú “Tổng hai phần bằng chênh lệch giá trị quy đổi” (đối chiếu FX-3).
- Thẻ chỉ số: khi < 20 cặp hoặc phương sai 0 → “—” + lý do.
- `missing_fx`: banner cảnh báo kèm danh sách cặp/ngày; các ô liên quan hiện “—”.
- Không có nhãn “Dữ liệu mô phỏng” theo build; chỉ theo `is_simulated`.

### SCR-V2-05 · Rủi ro (sửa)

- Thêm dòng **So với chỉ số**: beta/alpha/TE/IR (nếu UC-V2-03 có dữ liệu), cùng quy ước “—” + lý do;
  alpha (tỷ lệ năm) quy đổi **×100 đúng một lần → 2 lẻ** trước khi hiển thị % (`0,50%`), không làm tròn lại.
- Thêm trạng thái `missing_fx` bên cạnh `missing_prices`, danh sách cặp tiền/ngày.
- Phân bổ thêm chiều **Sàn** và **Tiền**.
- Giữ nguyên các khối v1 (Volatility, Sharpe, MDD, tập trung vốn, tương quan, thiếu giá).

### SCR-V2-06 · Form giao dịch (sửa)

```
┌ Thêm giao dịch ─────────────────────────────────────────────┐
│ Loại [Nạp ▾]  Ngày [2026-10-13]  Tiền [VND ▾]  Số tiền [____]│
│ ─ hoặc mua/bán ─                                            │
│ Sàn [HOSE ▾]  Mã [ABB ▾]  Số lượng [1.000]  Giá [25.000]     │
│ Phí dự kiến 37.500 ₫ · Thuế 0 ₫ · Tổng giá vốn 25.037.500 ₫  │
│ ⚠ Số lượng không đúng lô 100 (chỉ cảnh báo với sổ thật)      │
│ Loại mở rộng: Cổ tức cổ phiếu | Đổi tiền (A→B, tỷ giá)        │
│ [Hủy]                                      [Lưu giao dịch]  │
└──────────────────────────────────────────────────────────────┘
```
- Chọn **sàn trước**, mã lọc theo sàn; hiện phí/thuế **dự kiến** theo `fee_schedules`.
- `stock_dividend`: chỉ số lượng; `fx_exchange`: tiền nguồn, tiền đích, tỷ giá, phí.
- Lỗi: `non_trading_session` (ngày nghỉ), `insufficient_cash` (kèm `shortfall`), `insufficient_quantity`,
  `validation_error` (trường cụ thể).

### SCR-V2-07 · Hồ sơ và trợ lý AI (sửa)

```
┌ Hồ sơ ────────────────────────────────┐
│ Email: …                              │
│ Trợ lý AI        [ ] Tắt / [x] Bật    │
│ ⓘ Khi bật, số liệu đã tính của danh mục│
│   được gửi tới nhà cung cấp AI để tạo  │
│   tóm tắt. Không gửi email/tên/mã thật.│
│ ── nếu bật ──                          │
│ “Nội dung do trợ lý AI tạo …” (nguyên văn) │
│ Lượt dùng hôm nay: 3/20               │
└───────────────────────────────────────┘
```
- Công tắc mặc định **tắt**; bật hiện câu miễn trừ nguyên văn và bộ đếm; tắt lại ẩn thẻ AI ở Dashboard.

### SCR-V2-08 · Nhập sao kê, 4 bước (mới)

```
Bước 1/4 Chọn tệp            Bước 2/4 Xem trước
┌───────────────────────┐    ┌────────────────────────────────────────────┐
│ Mẫu [Chuẩn IPRM ▾]    │    │ 31 dòng · hợp lệ 25 · lỗi 6                │
│ [Chọn tệp…] dump.csv  │    │ Bảng 20 dòng mẫu (đã chuẩn hoá)            │
│ ⓘ CSV/XLSX ≤ 2 MB, ≤5.000│  │ Bảng lỗi: dòng 7 · date · non_trading_session│
│ [Tiếp tục]            │    │ (0 hợp lệ) “Không có dòng hợp lệ” + CTA    │
└───────────────────────┘    └────────────────────────────────────────────┘
Bước 3/4 Chế độ ghi          Bước 4/4 Kết quả
(•) Toàn bộ hoặc không ghi   Ghi 25 dòng · 0 dòng mới · 0 dòng đã có
( ) Chỉ ghi dòng hợp lệ      [Xem danh mục] [Tải tệp khác] [Lịch sử nhập]
[Xác nhận ghi]
```
- Trạng thái: đang tải (phân tích), rỗng (0 dòng trong tệp), lỗi tệp (413/422), thiếu dữ liệu (cột thiếu theo mẫu).
- Không ghi một phần ở chế độ mặc định; nút xác nhận khóa khi `rows_ok=0`.
- `sample[]` là mảng **bắt buộc, không nullable**: `[]` → “Không có dòng mẫu”; `null`/thiếu trường là **sai hợp đồng**
  (lỗi dữ liệu, không vẽ bảng). Bảng chỉ hiển thị **tối đa 20 dòng** đầu của `sample[]`.

### SCR-V2-09 · Lịch sử nhập (mới)

- Bảng: thời điểm, tệp, mẫu, `rows_total/ok/error`, trạng thái (`preview`, `committed`, `failed`), người thực hiện;
  mở rộng xem lỗi từng dòng.
- Trạng thái: rỗng (“Chưa nhập tệp nào”), lỗi tải, batch `failed` có lý do.

### SCR-V2-10 · Danh sách theo dõi (mới)

- Danh sách trái: 0–10 danh sách; nút **Tạo/Sửa/Xoá**; đếm mã `n/100`.
- Bảng phải: mã, sàn, giá đóng cửa, thay đổi %, `as_of`, nguồn giá, chip mô phỏng, nút bỏ mã.
- Trạng thái: 0 danh sách (CTA), danh sách rỗng (“Thêm mã”), 100 mã (khóa thêm), thiếu giá (“—”).

### SCR-V2-11 · Bộ lọc mã (mới)

- Bộ lọc: sàn, loại tài sản, ngành, khoảng giá, biến động N phiên; sắp xếp; phân trang.
- Bảng: mã, tên, sàn, ngành, giá, thay đổi, `as_of`. **Không** cột điểm/khuyến nghị.
- Trạng thái: 0 kết quả (CTA **Xoá bộ lọc**), lỗi tham số (422) chỉ rõ trường, đang tải.

### SCR-V2-12 · So sánh chỉ số (mới)

```
┌ So sánh chỉ số · VN-Index ▾ · Kỳ [1N ▾] · Ngày chốt [__] ┐
│ [biểu đồ chồng chuỗi, gốc 100]                          │
│ β 1,20 · α 0,50% · TE 3,55% · IR 0,14 · Vượt −0,00%     │
│ ⓘ Chỉ số quy đổi theo tỷ giá về VND (nếu khác tiền)     │
│ (thiếu mẫu) “—” + “Cần ≥ 20 phiên; hiện có 12”          │
└─────────────────────────────────────────────────────────┘
```
- Trạng thái: < 20 cặp, phương sai 0, thiếu ngày chung (ghi rõ), lỗi chỉ số, rỗng do chưa giao dịch.
- **Alpha:** API trả `alpha` là chuỗi **tỷ lệ năm** (hoặc `null`); UI **×100 đúng một lần**, làm tròn **2 chữ số
  thập phân** (`ROUND_HALF_UP`), hiển thị kiểu Việt: `0.00504000` → `0,50%`; `0` → `0,00%`. `null` → “—” + nhãn
  theo `alpha_status` (`undefined` / `insufficient_data` / `missing_prices`), không dùng `status`/`reason` tổng.

### SCR-V2-13 · Quy tắc cảnh báo (mới)

- Bảng quy tắc: loại, ngưỡng, kênh (in-app/email/telegram), trạng thái bật/tắt, lần kích hoạt gần nhất.
- Form: loại, ngưỡng, phạm vi (mã/ngành/danh mục), kênh; ghi chú “Bằng ngưỡng không kích hoạt”.
- Trạng thái: chưa có quy tắc, lỗi kênh, quy tắc tạm nghỉ cooldown (không có nút “gửi lại” để tránh lặp).

### SCR-V2-14 · Lịch sử kích hoạt (mới)

- Bảng: thời điểm, quy tắc, giá trị thực tế/ngưỡng, kênh, trạng thái gửi (`in_app`, `email`, `email_failed`).
- Trạng thái: rỗng, lỗi email (ghi rõ đã gửi in-app).

### SCR-V2-15 · Thông báo (mới)

- Chuông trên header: số chưa đọc; panel danh sách; **Đánh dấu đã đọc**.
- Mỗi thông báo: tiêu đề, thời gian, quy tắc, giá trị, liên kết tới danh mục.
- Trạng thái: 0 chưa đọc, rỗng, lỗi tải.

### SCR-V2-16 · Nhóm giao dịch giấy (mới)

- Tab **Nhóm của tôi** / **Tham gia bằng mã**.
- Tạo nhóm: tên, vốn, tiền, ngày bắt đầu/kết thúc → hiện `join_code` (sao chép).
- Tham gia: nhập mã → lấy `join_code` và điều hướng bằng `portfolio_id` từ HTTP 200 của đúng nhóm. Hiện nhãn “Mô phỏng”.
- Trạng thái: chưa tham gia, mã sai, nhóm đóng (409).

### SCR-V2-17 · Đặt lệnh giấy (mới)

- Form: mã, mua/bán, số lượng; dự kiến lô hợp lệ, phí/thuế, **phiên sẽ khớp** (hôm nay hoặc phiên kế tiếp).
- **Cutoff:** hiện `order_date` (ngày địa phương), `order_time` do máy chủ ghi (ISO 8601 có offset), `timezone`, `close_time` của sàn và nhãn `cutoff_rule` (`Trước cutoff`/`Sau cutoff`). XSTC mô phỏng `Asia/Ho_Chi_Minh`, cutoff `14:45`: 14:44 → phiên 03/11 giá 10100; 14:45 và 14:46 → phiên 04/11 giá 10200.
- Danh sách lệnh: `pending` (chờ giá), `filled` (giá khớp, phiên), `rejected` (lý do: lô, thiếu tiền, thiếu giá).
- Trạng thái: sai lô FX-6 B2 trả 201 với `rejected/invalid_lot_size`; 422 thiếu tiền, 409 nhóm đóng, pending quá 3 phiên → rejected/missing_prices.

### SCR-V2-18 · Bảng xếp hạng (mới)

- Bảng: hạng, tên hiển thị, TWR, MDD, số lệnh; `as_of`; ghi chú “Không hiển thị nắm giữ của người khác”.
- Trạng thái: 1 thành viên, nhóm chưa có lệnh, người ngoài 404, đang tải.

### SCR-V2-19 · Báo cáo (mới)

```
┌ Báo cáo · Danh mục báo cáo T19 ─────────────────────────┐
│ Kỳ [Tháng ▾] [2026-10]  Định dạng [PDF ▾]  [x] Kèm tóm tắt AI │
│ [Tạo báo cáo]                                            │
│ ┌ 10:32 10/2026  PDF  đang tạo… (progress)               │
│ │ 10:20 09/2026  XLSX ready  1,2 MB  sha256 3f9a…  [Tải] │
│ └ 09:50 08/2026  PDF  failed  “Thiếu dữ liệu kỳ” [Thử lại]│
│ (kèm AI) “Nội dung do trợ lý AI tạo …” (nguyên văn)       │
└──────────────────────────────────────────────────────────┘
```
- Trạng thái job: `queued/running/ready/failed`; tải lỗi 404/403; SHA-256 hiện cạnh tệp.

### SCR-V2-20 · Thẻ “Tóm tắt AI” (mới, trong Dashboard)

```
┌ Tóm tắt AI ─────────────────── còn 17/20 lượt hôm nay ─┐
│ (chưa bật) “Trợ lý AI đang tắt” [Bật trong Hồ sơ]       │
│ (đang tạo) skeleton + “Đang tạo tóm tắt…”               │
│ ── có kết quả ──                                        │
│ Tiêu đề: “Danh mục tăng nhẹ, tập trung ở AAPL”          │
│ • Câu 1 …                          [dữ kiện ⓘ] [👍][👎]│
│ • Câu 2 …                                               │
│ Dữ liệu còn thiếu: thiếu giá MSFT 15/10                 │
│ “Nội dung do trợ lý AI tạo …” (nguyên văn)              │
│ (lỗi) 429/503/422 — thông báo trung tính + Thử lại      │
└─────────────────────────────────────────────────────────┘
```
- Tooltip dữ kiện: `id`, `value`, `unit`, `source`, `as_of`.
- `cached=true`: ghi chú “Tóm tắt đã có cho dữ liệu này”, không trừ lượt.
- Nhãn **“Dữ liệu mô phỏng”** khi `is_simulated=true`.

### SCR-V2-21 · Tab “Tin tức” (mới)

- Danh sách tin: tiêu đề, tóm tắt, mã, nguồn, ngày, link mở tab mới
  (`target="_blank" rel="noopener noreferrer"`), chip mô phỏng.
- Câu miễn trừ nguyên văn ở chân tab.
- Trạng thái: 0 tin, lỗi tải, tin thiếu ngày/nguồn (hiện “—” + lý do).

## 4. Vị trí câu miễn trừ AI (nguyên văn)

Câu dưới đây dán **nguyên văn** tại từng vị trí, không rút gọn, không đổi dấu câu (`04` mục 3.5):

| Vị trí | Nội dung hiển thị (nguyên văn) |
| --- | --- |
| SCR-V2-07 | Nội dung do trợ lý AI tạo từ số liệu của chính danh mục và tin tức tổng hợp, chỉ nhằm mô tả, không phải khuyến nghị hay tư vấn đầu tư. Số liệu có thể là dữ liệu mô phỏng. Hãy kiểm tra lại trước khi ra quyết định. |
| SCR-V2-19 | Nội dung do trợ lý AI tạo từ số liệu của chính danh mục và tin tức tổng hợp, chỉ nhằm mô tả, không phải khuyến nghị hay tư vấn đầu tư. Số liệu có thể là dữ liệu mô phỏng. Hãy kiểm tra lại trước khi ra quyết định. |
| SCR-V2-20 | Nội dung do trợ lý AI tạo từ số liệu của chính danh mục và tin tức tổng hợp, chỉ nhằm mô tả, không phải khuyến nghị hay tư vấn đầu tư. Số liệu có thể là dữ liệu mô phỏng. Hãy kiểm tra lại trước khi ra quyết định. |
| SCR-V2-21 | Nội dung do trợ lý AI tạo từ số liệu của chính danh mục và tin tức tổng hợp, chỉ nhằm mô tả, không phải khuyến nghị hay tư vấn đầu tư. Số liệu có thể là dữ liệu mô phỏng. Hãy kiểm tra lại trước khi ra quyết định. |

Phần tóm tắt AI trong tệp báo cáo PDF/XLSX (SCR-V2-19) dùng **cùng câu nguyên văn** này ở chân mục tóm tắt.

## 5. Hạn mức AI 20 lượt/người/ngày

| Ngữ cảnh | Hiển thị |
| --- | --- |
| Bình thường | “còn N/20 lượt hôm nay” cạnh nút tạo |
| N = 0 | Ẩn nút tạo; thông báo “Đã dùng đủ 20 lượt hôm nay” (429) |
| `cached=true` | Không trừ lượt; ghi chú đã có kết quả |
| Chưa bật | Không hiện bộ đếm; hiện CTA bật trợ lý |
