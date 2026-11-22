# Đặc tả nghiệp vụ và thuật toán v2

**Chủ tài liệu:** TV3. **Người duyệt:** TV2.

**Đây là khung đặc tả.** TV3 hoàn thiện trong T24:
- Ghi nguồn quy định cho mọi con số pháp lý (phí, thuế, lô, biên độ).
- Lập fixture tính tay cho mọi mục có đánh dấu **[FX-n]**.

Các con số bên dưới là **giá trị cấu hình mặc định cho demo**. TV3 phải xác minh với quy định hiện hành trước V1.

## 0. Quy ước chung (giữ từ v1)

- **Kiểu số:** dùng Decimal. Số lượng có 6 chữ số thập phân, giá 4, tiền 2. **Riêng tiền VND làm tròn đến đơn vị đồng** (0 chữ số thập phân). Làm tròn ROUND_HALF_UP **một lần, tại biên API**. Mọi phép tính trung gian giữ đủ độ chính xác.
- **Sổ giao dịch:**
  - Chỉ ghi thêm.
  - Sắp theo `trade_date`, rồi theo `sequence`.
  - Gửi lại cùng `Idempotency-Key` trả về cùng ID.
- **`as_of`:** theo quyết định L2. Mở rộng:
  - Ngày phiên được xác định **theo lịch của sàn niêm yết mã**.
  - NAV của danh mục nhiều sàn: xem mục 2.4.
- **TWR:** dòng tiền tính cuối ngày, ghép lãi kép. Giữ trạng thái `no_nav_baseline` và quy tắc khi NAV về 0 (QA-T12-01).

## 1. E1 · Thị trường Việt Nam

### 1.1 Sàn và lịch phiên

- **Sàn:** HOSE, HNX, UPCoM. Múi giờ `Asia/Ho_Chi_Minh`. Tiền niêm yết VND.
- **Lịch phiên:** thứ Hai đến thứ Sáu, trừ ngày nghỉ lễ theo lịch công bố của sở giao dịch.
  - Demo dùng tệp `vn_calendar_demo.json` có nhãn mô phỏng, phủ 2 năm.
  - Có tối thiểu một kỳ nghỉ Tết dài để kiểm các ca lùi phiên.
- **Ngày không phải phiên:**
  - Mua/bán vào ngày không phải phiên trả lỗi `non_trading_session`, như v1.
  - `as_of` rơi vào ngày nghỉ thì lùi về phiên trước, theo L2.

### 1.2 Lô và bước giá

- **Lô chẵn:** HOSE mặc định lô 100. HNX và UPCoM cho phép lô 100.
- **Lô lẻ:** cho phép số lượng 1–99 khi bật cờ `allow_odd_lot` theo sàn. Mặc định **cho phép**, vì người dùng nhập sổ thực tế đã khớp.
- **Bước giá:** **không chặn** khi ghi sổ thật, vì giá đã khớp tại sàn. **Có kiểm** khi đặt lệnh giấy (mục 5).
  - HOSE: 10 / 50 / 100 đồng theo vùng giá.
  - HNX và UPCoM: 100 đồng.
  - Bảng bước giá lưu trong `tick_rules`, có hiệu lực theo ngày.
- **Biên độ giá:** HOSE ±7%, HNX ±10%, UPCoM ±15% so với giá tham chiếu. **Chỉ áp cho lệnh giấy.** Không áp cho sổ thật.

### 1.3 Phí, thuế và giá vốn [FX-1]

- **Phí môi giới:** theo `fee_schedules` của công ty chứng khoán người dùng chọn.
  - Mặc định demo: 0,15% giá trị khớp, cả chiều mua và bán.
  - Nếu có `min_fee`, phí bằng giá trị lớn hơn giữa phí tính theo tỷ lệ và `min_fee`.
- **Thuế khi bán:** mặc định 0,1% giá trị bán. Lưu riêng ở cột `tax`, không gộp vào `fee`.
- **Giá vốn bình quân gia quyền** (giữ như v1):
  - Khi mua: phí mua cộng vào giá vốn.
  - Khi bán: phí bán và thuế bán trừ vào tiền thu về.
  - Lãi đã thực hiện = tiền thu ròng − giá vốn của phần bán.
- **Ví dụ fixture FX-1:**
  - Nạp 100.000.000 VND.
  - Mua 1.000 cổ phiếu giá 25.000 VND: giá trị 25.000.000; phí 0,15% = 37.500; tổng giá vốn 25.037.500; tiền còn 74.962.500.
  - Bán 400 cổ phiếu giá 30.000 VND: giá trị 12.000.000; phí 18.000; thuế 12.000; thu ròng 11.970.000.
  - Giá vốn phần bán = 25.037.500 × 400 / 1.000 = 10.015.000.
  - Lãi đã thực hiện = **1.955.000 VND**. Tiền còn **86.932.500**. Còn 600 cổ phiếu.
- **Ngày thanh toán T+2:** chỉ hiển thị thông tin "ngày tiền/chứng khoán về". Sổ và NAV vẫn tính theo ngày giao dịch, giữ đúng v1.

### 1.4 Sự kiện doanh nghiệp (mức tối thiểu cho v2)

| Sự kiện | Cách xử lý |
|---|---|
| Cổ tức tiền | Ghi giao dịch `dividend` như v1. Tiền ghi theo tiền niêm yết của mã |
| Cổ tức bằng cổ phiếu, thưởng cổ phiếu | Thêm loại giao dịch `stock_dividend`: tăng số lượng, giá vốn tổng giữ nguyên, giá vốn đơn vị giảm **[FX-2]** |
| Chia tách, gộp cổ phiếu | Để v2.x. Đặc tả ghi rõ là ngoài phạm vi |

## 2. E2 · Đa tiền tệ

### 2.1 Khái niệm

- **Tiền niêm yết của mã:** XNYS/XNAS dùng USD, HOSE/HNX/UPCoM dùng VND.
- **Tiền cơ sở của danh mục:** USD hoặc VND. Chọn khi tạo danh mục. **Không đổi được sau khi đã có giao dịch.**
- **Số dư tiền mặt** tách theo từng loại tiền. Ví dụ một danh mục VND có thể có `cash[VND]` và `cash[USD]`.
  - Nạp/rút phải chỉ rõ loại tiền.
  - Mua mã Mỹ trừ vào `cash[USD]`. Nếu `cash[USD]` không đủ thì trả lỗi `insufficient_cash`, kèm `shortfall` tính bằng USD.
- **Chuyển đổi tiền trong danh mục:** thêm loại giao dịch `fx_exchange` (đổi A sang B theo tỷ giá người dùng nhập). Phí, nếu có, ghi theo tiền nguồn.

### 2.2 Tỷ giá

- Bảng `fx_rates (base, quote, rate_date)`. Lấy tỷ giá **cuối ngày**.
- Ngày không có tỷ giá thì dùng tỷ giá gần nhất trước đó, tối đa 5 ngày.
  - Quá 5 ngày: chỉ số của ngày đó nhận trạng thái `missing_fx`, có `reason` và danh sách cặp/ngày bị thiếu. Cách xử lý tương tự `missing_prices`.
- Tỷ giá nghịch đảo được tính từ cặp gốc, không lưu hai chiều. Ví dụ USD/VND = 25.400 thì VND/USD = 1 / 25.400, giữ 12 chữ số khi tính.

### 2.3 NAV và lãi lỗ quy đổi [FX-3]

**NAV theo tiền cơ sở:**
```
NAV_base(t) = Σ_ccy cash[ccy](t) × FX(ccy→base, t) + Σ_asset qty × price(t) × FX(ccy_asset→base, t)
```

**Tách lãi chưa thực hiện của một vị thế** (giá vốn ghi theo tiền niêm yết, kèm tỷ giá bình quân lúc mua):
- Lãi do giá = (giá hiện tại − giá vốn đơn vị) × số lượng × FX hiện tại.
- Lãi do tỷ giá = giá vốn tổng × (FX hiện tại − FX bình quân lúc mua).
- **Tổng hai phần phải bằng** chênh lệch giá trị quy đổi hiện tại so với giá vốn quy đổi, sai số 0 sau khi làm tròn.

**TWR theo tiền cơ sở:** dùng NAV_base. Dòng tiền bên ngoài quy đổi theo tỷ giá **của ngày dòng tiền**.

**Ví dụ fixture FX-3** (danh mục VND):
- Ngày D1: nạp 254.000.000 VND, đổi sang 10.000 USD theo tỷ giá 25.400. Mua 50 cổ phiếu XYZ giá 100 USD, phí 0. Còn 5.000 USD.
- Ngày D2: XYZ = 110 USD, USD/VND = 25.900.
- NAV_base(D2) = (5.000 + 50 × 110) × 25.900 = **271.950.000 VND**.
- Lãi chưa thực hiện của XYZ:
  - Lãi do giá = (110 − 100) × 50 × 25.900 = **12.950.000 VND**.
  - Lãi do tỷ giá = 5.000 × (25.900 − 25.400) = **2.500.000 VND**.
- Phần tiền mặt USD cũng có lãi tỷ giá = 5.000 × 500 = 2.500.000 VND. Phần này được báo riêng ở dòng "tiền mặt ngoại tệ".

### 2.4 Danh mục nhiều sàn và ngày phiên

- **Lịch của NAV danh mục = hợp các ngày phiên** của mọi sàn mà danh mục có vị thế.
- Vào ngày sàn A nghỉ nhưng sàn B có phiên, giá các mã của sàn A lấy giá phiên gần nhất trước đó (**carry-forward**). Ngày đó **không** bị coi là thiếu giá.
  - Chỉ coi là thiếu giá khi chính sàn niêm yết có phiên mà không có giá.
- **Lợi suất ngày** dùng cho Volatility, Sharpe và tương quan tính trên lịch hợp. TV3 phải ghi rõ hệ quả: các ngày có giá carry-forward có thể làm Volatility nhỏ đi.
  - Đề xuất thêm tham số `calendar=union|primary`. Mặc định là `union`.
  - Tham số này cần TV3 chốt ở T24.

## 3. E3 · Nhập sao kê

- **Mẫu ánh xạ** (`import_templates.column_map`): ánh xạ cột của tệp sang các trường `trade_date`, `type`, `symbol`, `exchange`, `quantity`, `price`, `amount`, `fee`, `tax`, `currency`, `note`, `external_id`.
  - Mẫu hệ thống ban đầu: mẫu chuẩn IPRM, cộng 2 mẫu mô phỏng theo định dạng phổ biến của công ty chứng khoán VN. Tên các mẫu là mô phỏng, không dùng thương hiệu thật.
- **Quy trình:**
  1. Tải tệp lên.
  2. Phân tích cú pháp và chuẩn hoá: định dạng ngày, dấu thập phân, khoảng trắng, chữ hoa mã.
  3. Kiểm từng dòng theo **đúng quy tắc của API ghi giao dịch**: mã tồn tại trên sàn, ngày phiên, số dư không âm khi phát lại theo thứ tự.
  4. Xem trước: số dòng hợp lệ, số dòng lỗi kèm lý do và số dòng.
  5. Người dùng xác nhận ghi.
- **Idempotency khi nhập lại:**
  - Khoá mỗi dòng = `external_id` nếu tệp có; nếu không có thì là SHA-256 của các trường đã chuẩn hoá. Khoá này dùng làm `Idempotency-Key`.
  - Nhập lại **cùng tệp** không tạo giao dịch mới; kết quả trả về là "đã có N dòng".
- **Không ghi một phần:** khi xác nhận, hoặc ghi toàn bộ dòng hợp lệ trong một transaction DB, hoặc không ghi dòng nào. Người dùng được chọn "chỉ ghi dòng hợp lệ".
- **Fixture [FX-4]:** tệp 30 dòng gồm:
  - 25 dòng hợp lệ;
  - 1 dòng ngày nghỉ, 1 dòng mã không tồn tại, 1 dòng bán vượt số lượng, 1 dòng số âm, 1 dòng trùng `external_id`.
  - Đáp án: 25 dòng ghi được, 5 dòng lỗi đúng lý do. Nhập lại cho 0 dòng mới.

## 4. E4 · Chỉ số tham chiếu [FX-5]

**Chuỗi chỉ số:** lưu như một `asset` loại `index`, giá là điểm chỉ số. Demo dùng chuỗi mô phỏng có đáp án.

**Lợi suất ngày:** R_p (danh mục, từ TWR ngày) và R_b (chỉ số), **trên cùng tập ngày phiên**. Chỉ lấy ngày mà cả hai có lợi suất hợp lệ.

**Công thức:**

| Chỉ số | Công thức | Điều kiện |
|---|---|---|
| Beta | Cov(R_p, R_b) / Var(R_b). Hiệp phương sai mẫu, n−1 | ≥ 20 cặp. Var(R_b) = 0 → `undefined/zero_variance` |
| Alpha (năm hoá, Jensen, rf = 0%) | (mean(R_p) − β × mean(R_b)) × 252 | Như beta |
| Tracking error (năm hoá) | stdev(R_p − R_b) × √252 | ≥ 20 cặp |
| Information ratio | (mean(R_p − R_b) × 252) / TE | TE = 0 → `undefined/zero_variance` |
| Lợi suất vượt kỳ | TWR_p − TWR_b trong kỳ | Cùng kỳ, cùng `as_of` |

- **Tiền tệ:** so danh mục VND với VN-Index, danh mục USD với S&P 500. Nếu người dùng chọn chỉ số khác tiền cơ sở, chỉ số được quy đổi theo tỷ giá. Ghi chú này phải hiển thị trên UI.
- **Fixture [FX-5]:** 25 phiên, chuỗi danh mục và chỉ số dựng sẵn để có β = 1,20, TE và IR tính tay được. Thêm ca chỉ số phẳng (β undefined) và ca ít hơn 20 cặp.

## 5. E8 · Giao dịch giấy [FX-6]

- **Danh mục giấy:** `portfolios.kind = 'paper'`.
  - Vốn khởi đầu theo nhóm, ví dụ 100.000.000 VND, được ghi là giao dịch `deposit` với `source='paper'`.
  - Danh mục giấy **không** gộp vào tổng tài sản thật của người dùng.
- **Lệnh:**
  - Người dùng đặt lệnh mua/bán theo số lượng vào ngày D.
  - Lệnh **khớp theo giá đóng cửa** của phiên D, nếu lệnh đặt trước giờ đóng cửa của sàn theo múi giờ sàn. Đặt sau giờ đó thì khớp ở phiên kế tiếp.
  - Không có khớp một phần, không có lệnh giới hạn ở v2.
- **Kiểm khi khớp:**
  - đúng lô (mục 1.2);
  - đủ tiền hoặc đủ số lượng (lỗi như v1);
  - giá đóng cửa có sẵn; nếu không thì lệnh `pending` đến khi có giá, quá 3 phiên thì `rejected/missing_prices`.
  - Phí và thuế theo `fee_schedules` mặc định của nhóm.
- **Ghi sổ:** lệnh khớp tạo một giao dịch `buy` hoặc `sell` với `source='paper'`. Lệnh và giao dịch liên kết với nhau qua `transaction_id`.
- **Bảng xếp hạng nhóm:**
  - Xếp theo TWR từ `start_date` đến `as_of`. Hoà thì xếp theo MDD nhỏ hơn, rồi theo thời điểm tham gia.
  - Hiển thị: hạng, tên hiển thị, TWR, MDD, số giao dịch.
  - **Không hiển thị** nắm giữ của người khác.
- **Fixture [FX-6]:** nhóm 3 người, 10 phiên. Mỗi người 3–5 lệnh, có 1 lệnh đặt sau giờ đóng cửa, 1 lệnh sai lô, 1 lệnh thiếu tiền. Đáp án: giá khớp, phí, thuế, TWR từng người và thứ hạng.

## 6. E5 · Cảnh báo [FX-7]

- **Thời điểm đánh giá:** sau khi đồng bộ giá cuối phiên của sàn liên quan. Có lệnh CLI `evaluate-alerts --as-of D` để chạy một lượt.
- **Các loại quy tắc:**

| Loại | Kích hoạt khi | Ghi chú |
|---|---|---|
| `weight_above` | Tỷ trọng của mã (hoặc ngành) > ngưỡng | Dùng tỷ trọng của API phân bổ. **Bằng ngưỡng thì không kích hoạt** |
| `drawdown_below` | Mức sụt giảm từ đỉnh của danh mục ≥ ngưỡng (%) | Tính trên chỉ số TWR như MDD |
| `price_change` | Biến động giá đóng cửa của mã so với phiên trước ≥ ngưỡng tuyệt đối (%) | |
| `missing_price` | Mã đang nắm không có giá ở phiên của sàn | |
| `sync_failed` | Lượt đồng bộ giá gần nhất `failed` hoặc `partial` | Dành cho quản trị viên |

- **Chống gửi lặp:**
  - `dedupe_key = (rule_id, session_date)`.
  - Sau khi gửi, quy tắc tạm nghỉ `cooldown_hours`, mặc định 24.
  - Điều kiện phải về trạng thái bình thường rồi vượt ngưỡng lại thì mới gửi lần mới (**hysteresis**).
- **Fixture [FX-7]:** với mỗi loại quy tắc, dựng ba ca bằng, dưới, trên ngưỡng, thêm một ca lặp lại trong thời gian `cooldown`. Đáp án ghi rõ ca nào kích hoạt.

## 7. E6 · Báo cáo định kỳ

**Nội dung báo cáo:**
1. Thông tin kỳ, ngày chốt, tiền cơ sở.
2. NAV đầu và cuối kỳ. Dòng tiền ròng.
3. TWR của kỳ, so với chỉ số tham chiếu.
4. Phân bổ cuối kỳ theo mã, ngành, sàn, tiền.
5. Rủi ro: Volatility, Sharpe, MDD, beta.
6. Lãi lỗ đã thực hiện trong kỳ.
7. Danh sách giao dịch.
8. Phần trợ lý AI: tóm tắt **chỉ khi người dùng bật**, có câu miễn trừ.

**Quy tắc:**
- Mọi số trong báo cáo lấy **từ cùng service mà API dùng**, cùng `as_of`. Không có đường tính riêng cho báo cáo.
- Báo cáo ghi phiên bản IPRM (VERSION) và SHA-256 của tệp, để đối chiếu sau này.
- **Fixture:** dùng lại FX-1, FX-3, FX-5. Báo cáo tháng phải khớp API ở mọi ô số.

## 8. E7 · Theo dõi và bộ lọc

- **Danh sách theo dõi:** tối đa 10 danh sách, mỗi danh sách tối đa 100 mã.
  - Hiển thị: giá đóng cửa phiên gần nhất, thay đổi so với phiên trước, `as_of`, nguồn giá, nhãn mô phỏng.
- **Bộ lọc mã:**
  - Lọc theo sàn, loại tài sản, ngành, khoảng giá, thay đổi giá trong N phiên.
  - **Không** có tiêu chí kiểu "nên mua" hay điểm khuyến nghị.

## 9. E9 · Dữ kiện cho trợ lý AI

TV3 định nghĩa "gói dữ kiện" (facts pack) ở T34: tập số liệu **đã tính và đã làm tròn** mà trợ lý được phép nhắc tới. Cấu trúc và quy tắc chi tiết ở tệp 04 mục 2.

**Yêu cầu đặc tả:**
- Mỗi số trong gói dữ kiện có `id`, `value`, `unit`, `as_of` và `source` (tên service hoặc API).
- Số nào không xác định được thì ghi `null`, kèm `status` và `reason`. Trợ lý chỉ được nói "chưa đủ dữ liệu".

## 10. Danh mục fixture phải có trước cổng V1

| Mã | Nội dung | Dùng cho |
|---|---|---|
| FX-1 | Mua/bán cổ phiếu VN có phí và thuế | T25, T26, T27 |
| FX-2 | Cổ tức bằng cổ phiếu | T25 |
| FX-3 | Danh mục VND có mã Mỹ; tách lãi do giá và do tỷ giá | T25, T26, T27 |
| FX-4 | Tệp sao kê 30 dòng có 5 lỗi | T28, T29, T30 |
| FX-5 | Danh mục so với chỉ số: β = 1,20, TE, IR; ca phẳng; ca dưới 20 cặp | T28, T29, T30 |
| FX-6 | Lớp học giao dịch giấy 3 người | T31, T32, T33 |
| FX-7 | Cảnh báo: bằng, dưới, trên ngưỡng và ca lặp lại | T31, T32, T33 |
| FX-8 | Gói dữ kiện AI mẫu và 40 ca đánh giá (tệp 04 mục 6) | T34, T35, T36 |
| FX-0 | Hồi quy v1: T03, T18, `demo-flow` 67/67 | Mọi task |
