# Đặc tả nghiệp vụ và thuật toán v2

**Chủ tài liệu:** TV3. **Người duyệt:** TV2.

**Đây là khung đặc tả.** TV3 hoàn thiện trong T24:
- Ghi nguồn quy định cho mọi con số pháp lý (phí, thuế, lô, biên độ).
- Lập fixture tính tay cho mọi mục có đánh dấu **[FX-n]**.

Các con số bên dưới là **giá trị cấu hình mặc định cho demo**. TV3 phải xác minh với quy định hiện hành trước V1.

## Nguồn chính thức và quyết định T24

### Nguồn tham chiếu

| Nội dung | Nguồn chính thức | Điều khoản / mốc hiệu lực | Cách dùng trong IPRM |
|---|---|---|---|
| Thuế chuyển nhượng chứng khoán | Luật số `109/2025/QH15`; Nghị định `253/2026/NĐ-CP` | **Điều 54 Nghị định 253/2026/NĐ-CP**: thuế suất **0,1% mỗi lần chuyển nhượng**, hiệu lực **01/07/2026**. Thu nhập từ đầu tư vốn/cổ tức cổ phiếu theo **Điều 52** cùng nghị định; IPRM không hạch toán thuế cổ tức cổ phiếu vào NAV FX-2. | `sell_tax_rate=0.001`, áp trên gross bán; làm tròn VND 0 chữ số tại biên API. |
| Phí môi giới | Biểu phí của công ty chứng khoán người dùng chọn; **không có mức phí luật định thống nhất** | Hiệu lực theo biểu phí từng công ty và `effective_from` trong `fee_schedules` | Demo `0.15%` mỗi chiều, `min_fee=0`; cấu hình theo `broker_code`, không hard-code. |
| Lô, bước giá, biên độ | **QĐ 22/QĐ-HĐTV ngày 16/03/2026** cho HOSE và HNX: **Điều 29–31** và phụ lục kèm Quy chế; **QĐ 23/QĐ-HĐTV ngày 18/03/2026** cho UPCoM: **Điều 17–19** | QĐ 22 có hiệu lực **16/03/2026**, thay QĐ 22/QĐ-HĐTV ngày 18/4/2025; QĐ 23 có hiệu lực **18/03/2026**. Nguồn: [TVPL – QĐ 22/2026](https://thuvienphapluat.vn/van-ban/Chung-khoan/Quyet-dinh-22-QD-HDTV-2026-Quy-che-Niem-yet-va-giao-dich-chung-khoan-niem-yet-699119.aspx), [TVPL – QĐ 23/2026](https://thuvienphapluat.vn/van-ban/Chung-khoan/Quyet-dinh-23-QD-HDTV-2026-Quy-che-Dang-ky-va-quan-ly-giao-dich-chung-khoan-chua-niem-yet-699113.aspx); truy cập 23/11/2026 | Lưu `lot_size`, `tick_rules`, `price_band` theo `exchange` + `effective_from`; đối chiếu đúng điều và phụ lục của từng sàn. |
| Mã MIC | ISO 10383 MIC, danh sách công bố **09/11/2026**, ngày áp dụng điều chỉnh **23/11/2026** (`https://www.iso20022.org/market-identifier-codes`) | XSTC = HOSE; HSTC = HNX; XHNX = UPCoM (segment của HSTC) | `exchanges.mic`: `XSTC`, `HSTC`; UPCoM dùng `exchange_mic=HSTC`, `board=XHNX`/`market_code=UPCOM`. |
| Lịch giao dịch | Lịch công bố của HOSE/HNX và lịch XNYS cho thị trường Mỹ | Theo năm; kiểm tra trước mỗi kỳ | `calendar=union` mặc định; `calendar=primary` dùng cho một sàn hoặc nhiều sàn, bắt buộc `primary_exchange`; xem §2.4. |

### Quyết định T24 (khóa để dựng fixture/API)

| Mã | Quyết định | Ghi chú |
|---|---|---|
| D-T24-01 | **HOSE = XSTC**, **HNX = HSTC**, **UPCoM = XHNX** (không dùng mã tự tạo `UPCOM` làm MIC) | UPCoM là thị trường/segment của HNX; lưu `exchange_mic=HSTC`, `board=XHNX`. |
| D-T24-02 | **`calendar=union` là mặc định.** `calendar=primary` dùng được cho một sàn hoặc nhiều sàn nhưng **bắt buộc `primary_exchange`**; chưa có vị trí mà thiếu `primary_exchange` trả `422 primary_exchange_required`. | Union: hợp các phiên; sàn nghỉ nhưng sàn khác mở thì carry-forward close gần nhất. Primary: chỉ phiên của sàn chính; mã sàn khác carry-forward; chỉ missing khi sàn của mã có phiên mà thiếu giá. Response ghi `calendar`, `primary_exchange`. |
| D-T24-03 | Tỷ giá dùng bản ghi **cuối ngày, tại hoặc trước ngày cần**; tuổi tối đa **5 ngày lịch**. Ngày thứ 5 còn hợp lệ; ngày thứ 6 trả `missing_fx`. | Không lưu hai chiều; tỷ giá nghịch đảo tính từ cặp gốc. `missing_fx` xử lý như `missing_prices`, có cặp/ngày. |
| D-T24-04 | `stock_dividend` tăng số lượng, **tổng giá vốn không đổi**, giá vốn đơn vị giảm; không có dòng tiền, không tính thuế, không làm đổi TWR. | Ghi nhận theo ngày giao dịch không hưởng quyền (ex-date). Chia tách/gộp vẫn ngoài phạm vi v2. |
| D-T24-05 | Tiền **VND hiển thị 0 chữ số thập phân**; USD 2; số lượng 6; giá 4; phần trăm/tỷ số 2. Engine giữ Decimal đầy đủ, chỉ làm tròn `ROUND_HALF_UP` một lần tại biên API. | Đồng bộ với khung `01`/`03`; ví dụ API trong T23 dùng đúng 0 chữ số cho VND. Nếu TV2 đổi, phải mở CA và cập nhật toàn bộ fixture/answers. |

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
- **Lô lẻ:** chỉ áp cho **sổ giao dịch thật**, cho phép số lượng 1–99 khi bật cờ `allow_odd_lot` theo sàn. Mặc định **cho phép**, vì người dùng nhập sổ thực tế đã khớp. Lệnh giấy **không** dùng cờ này; xem quy tắc lô lệnh giấy tại mục 5.
- **Bước giá:** **không chặn** khi ghi sổ thật, vì giá đã khớp tại sàn. **Có kiểm** khi đặt lệnh giấy (mục 5).
  - HOSE: 10 / 50 / 100 đồng theo vùng giá.
  - HNX và UPCoM: 100 đồng.
  - Bảng bước giá lưu trong `tick_rules`, có hiệu lực theo ngày.
- **Biên độ giá:** HOSE ±7%, HNX ±10%, UPCoM ±15% so với giá tham chiếu. **Chỉ áp cho lệnh giấy.** Không áp cho sổ thật.

| Sàn | MIC | Board | Lô chẵn | Bước giá | Biên độ | Nguồn |
|---|---|---|---:|---|---:|---|
| HOSE | `XSTC` | HOSE | 100 | 10 / 50 / 100 VND theo vùng giá | ±7% | QĐ **22/QĐ-HĐTV** 16/03/2026, hiệu lực 16/03/2026: Điều 29 (lô 100), Điều 30 (bước giá), Điều 31 (±7%), phụ lục HOSE |
| HNX | `HSTC` | HNX | 100 | 100 VND | ±10% | QĐ **22/QĐ-HĐTV** 16/03/2026, hiệu lực 16/03/2026: Điều 29 (lô 100), Điều 30 (bước giá), Điều 31 (±10%), phụ lục HNX |
| UPCoM | `HSTC` | `XHNX` | 100 | 100 VND | ±15% | QĐ **23/QĐ-HĐTV** 18/03/2026, hiệu lực 18/03/2026: Điều 17 (lô 100), Điều 18 (bước giá), Điều 19 (±15%), phụ lục UPCoM |

UPCoM không có MIC riêng: ISO 10383 ghi `XHNX` là segment “HANOI STOCK EXCHANGE (UNLISTED PUBLIC COMPANY TRADING PLATFORM)” thuộc operating MIC `HSTC`. Vì vậy API dùng `exchange_mic=HSTC` + `board=XHNX`; không dùng `UPCOM` như một MIC.

**Nguồn quy chế:** QĐ **22/QĐ-HĐTV ngày 16/03/2026** áp dụng cho HOSE và HNX; lô, bước giá, biên độ đối chiếu **Điều 29–31** và phụ lục tương ứng của từng sàn. QĐ **23/QĐ-HĐTV ngày 18/03/2026** áp dụng cho UPCoM; đối chiếu **Điều 17–19** và phụ lục UPCoM. Hai quyết định lần lượt có hiệu lực **16/03/2026** và **18/03/2026**; nguồn tra cứu [TVPL QĐ 22/2026](https://thuvienphapluat.vn/van-ban/Chung-khoan/Quyet-dinh-22-QD-HDTV-2026-Quy-che-Niem-yet-va-giao-dich-chung-khoan-niem-yet-699119.aspx) và [TVPL QĐ 23/2026](https://thuvienphapluat.vn/van-ban/Chung-khoan/Quyet-dinh-23-QD-HDTV-2026-Quy-che-Dang-ky-va-quan-ly-giao-dich-chung-khoan-chua-niem-yet-699113.aspx), truy cập 23/11/2026. Bản đối chiếu điều khoản và phụ lục để TV2 kiểm nằm tại [hồ sơ 16](../docs/tv3/v2/ho-so-16-nguon-quy-che.md). Khi văn bản thay đổi, cập nhật `lot_size`, `tick_rules`, `price_band` theo `effective_from`.

### 1.3 Phí, thuế và giá vốn [FX-1]

- **Phí môi giới:** theo `fee_schedules` của công ty chứng khoán người dùng chọn.
  - Mặc định demo: 0,15% giá trị khớp, cả chiều mua và bán.
  - Nếu có `min_fee`, phí bằng giá trị lớn hơn giữa phí tính theo tỷ lệ và `min_fee`.
- **Thuế khi bán:** **0,1% giá trị bán** theo **Điều 54 Nghị định 253/2026/NĐ-CP**, hiệu lực **01/07/2026**, trên cơ sở **Luật số 109/2025/QH15**. Đây là thuế chuyển nhượng, không phải thuế cổ tức; lưu riêng ở cột `tax`, không gộp vào `fee`.
- **Phí môi giới:** theo `fee_schedules` của công ty chứng khoán người dùng chọn; **không có mức phí luật định thống nhất**. Demo dùng 0,15% mỗi chiều, `min_fee=0`; mọi thay đổi phải qua `effective_from`.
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
  - Giá vốn bình quân = `25.037.500 / 1.000 = 25.037,5000` sau mua; sau bán `15.022.500 / 600 = 25.037,5000`. Đây là giá trị `ABC.average_cost` trong §12, không làm tròn lại thành số nguyên.
- **Ngày thanh toán T+2:** chỉ hiển thị thông tin "ngày tiền/chứng khoán về". Sổ và NAV vẫn tính theo ngày giao dịch, giữ đúng v1.

### 1.4 Sự kiện doanh nghiệp (mức tối thiểu cho v2)

| Sự kiện | Cách xử lý |
|---|---|
| Cổ tức tiền | Ghi giao dịch `dividend` như v1. Tiền ghi theo tiền niêm yết của mã |
| Cổ tức bằng cổ phiếu, thưởng cổ phiếu | Thêm loại giao dịch `stock_dividend`: tăng số lượng, **tổng giá vốn giữ nguyên**, giá vốn đơn vị giảm **[FX-2]**. Ghi theo ex-date; không có dòng tiền, không làm đổi TWR. |

**Kế toán và thuế FX-2:** `stock_dividend` chỉ cập nhật quantity/basis; không ghi `tax`, không trừ cash, không làm đổi realized. Nghĩa vụ thuế TNCN đối với thu nhập từ đầu tư vốn/cổ tức cổ phiếu (nếu có) theo **Điều 52 Nghị định 253/2026/NĐ-CP** là nghĩa vụ thuế riêng, **không hạch toán vào NAV** của fixture; khi bán cổ phiếu nhận từ cổ tức, thuế chuyển nhượng **0,1%** theo **Điều 54** áp trên gross bán. Việc khấu trừ/thuế bổ sung ngoài sổ nằm ở báo cáo thuế, không thay đổi công thức kế toán FX-2.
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
- Ngày không có tỷ giá thì dùng tỷ giá gần nhất trước đó, tối đa **5 ngày lịch**. Ngày thứ 5 vẫn hợp lệ; ngày thứ 6 trả `missing_fx`.
  - `missing_fx`: chỉ số/NAV của ngày đó nhận trạng thái `missing_fx`, có `reason` và danh sách cặp/ngày bị thiếu. Cách xử lý tương tự `missing_prices`.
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

- **Lịch của NAV danh mục = hợp các ngày phiên** của mọi sàn mà danh mục có vị thế khi `calendar=union` (mặc định).
- Vào ngày sàn A nghỉ nhưng sàn B có phiên, giá các mã của sàn A lấy giá phiên gần nhất trước đó (**carry-forward**). Ngày đó **không** bị coi là thiếu giá.
  - Chỉ coi là thiếu giá khi chính sàn niêm yết có phiên mà không có giá.
- **Lợi suất ngày** dùng cho Volatility, Sharpe và tương quan tính trên lịch đã chọn. Hệ quả phải ghi rõ: các ngày carry-forward có thể làm Volatility nhỏ đi.
- **`calendar=union|primary`:** mặc định `union`. `primary` bắt buộc `primary_exchange`: một sàn hợp lệ; nhiều sàn hợp lệ với mã sàn khác carry-forward; chưa có vị trí mà thiếu `primary_exchange` trả `422 primary_exchange_required`. Response ghi `calendar` và `primary_exchange`.
- **Phân biệt sàn nghỉ và thiếu giá khi `calendar=primary`:** ngày định giá lấy theo lịch của sàn chính. Với mã thuộc sàn khác, nếu sàn đó **nghỉ** trong ngày định giá thì dùng close gần nhất trước đó (**carry-forward**, không phải `missing_prices`); nếu sàn đó **mở** mà không có close thì trả `missing_prices` cho đúng mã/ngày, **không** carry-forward. Fixture FX-3 dùng `exchange_sessions` và `prices` để oracle phân biệt hai trường hợp này.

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
- **Trạng thái cấp response (LĐ-V2-06):** `status` khác `ok` chỉ khi không tính được phép phân tích (dưới 20 cặp → `insufficient_data/insufficient_observations`). Ca chỉ số phẳng đủ 25 quan sát vẫn tính được nên response là `ok`, `reason` null; các chỉ số không xác định mang trạng thái riêng (`beta`, `alpha`, `information_ratio` → `undefined/zero_variance`). Không dùng `partial`.
- **Fixture [FX-5]:** 25 phiên, chuỗi danh mục và chỉ số dựng sẵn để có β = 1,20, TE và IR tính tay được. Thêm ca chỉ số phẳng (β undefined) và ca ít hơn 20 cặp.

## 5. E8 · Giao dịch giấy [FX-6]

- **Danh mục giấy:** `portfolios.kind = 'paper'`.
  - Vốn khởi đầu theo nhóm, ví dụ 100.000.000 VND, được ghi là giao dịch `deposit` với `source='paper'`.
  - Danh mục giấy **không** gộp vào tổng tài sản thật của người dùng.
- **Lệnh:**
  - Người dùng đặt lệnh mua/bán theo số lượng vào ngày D.
  - Lệnh **khớp theo giá đóng cửa** của phiên D nếu đặt **trước cutoff**; đặt **bằng hoặc sau cutoff** thì khớp ở phiên giao dịch kế tiếp theo lịch fixture. Cutoff của XSTC trong FX-6 là `14:45`, múi giờ `Asia/Ho_Chi_Minh`. Đây là **mốc mô phỏng** theo thời điểm xác định giá đóng cửa tại phụ lục HOSE của QĐ 22/QĐ-HĐTV ngày 16/03/2026, không phải giờ giao dịch thật. Oracle đọc `timezone` và `close_time` từ fixture, không hard-code `15:00`.
  - Ba ca biên độc lập với bảng xếp hạng: `14:44` khớp close phiên hiện tại; `14:45` và `14:46` khớp close phiên kế tiếp. Ca biên không cộng vào NAV/TWR/MDD hay thứ hạng.
  - Không có khớp một phần, không có lệnh giới hạn ở v2.
- **Kiểm khi khớp:**
  - **đúng lô lệnh giấy:** dùng `lot_size` của sàn (HOSE/HNX/UPCoM = 100). `quantity` phải là số dương và là bội số của `lot_size`; **không** áp `allow_odd_lot` của sổ thật, **không** làm tròn lên/xuống. Ví dụ `150` bị `rejected/invalid_lot_size`, không khớp 100 hay 200.
  - đủ tiền hoặc đủ số lượng (lỗi như v1);
  - giá đóng cửa có sẵn; nếu không thì lệnh `pending` đến khi có giá, quá 3 phiên thì `rejected/missing_prices`.
  - Phí và thuế theo `fee_schedules` mặc định của nhóm.
- **Ghi sổ:** lệnh khớp tạo một giao dịch `buy` hoặc `sell` với `source='paper'`. Lệnh và giao dịch liên kết với nhau qua `transaction_id`.
- **Bảng xếp hạng nhóm:**
  - Xếp theo TWR từ `start_date` đến `as_of`. Hoà thì xếp theo MDD nhỏ hơn, rồi theo thời điểm tham gia.
  - Hiển thị: hạng, tên hiển thị, TWR, MDD, số giao dịch.
  - TWR và MDD trong `answers_v2.json` lưu dạng **tỷ lệ** (decimal, ví dụ `0.00121595`); API/UI hiển thị **phần trăm** 2 chữ số (`0.12%`). Không nhân 100 lần thứ hai.
  - **Không hiển thị** nắm giữ của người khác.
- **Fixture [FX-6]:** nhóm 3 người, 10 phiên. Mỗi người 3–5 lệnh, có 1 lệnh đặt sau cutoff, 1 lệnh sai lô, 1 lệnh thiếu tiền. Đáp án: giá khớp, phí, thuế, TWR/MDD dạng tỷ lệ, TWR/MDD hiển thị percent, số lệnh khớp **A/B/C = 3/3/4** và thứ hạng **B → C → A**. Ca sai lô là B2 mua **150** cổ phiếu ngày `2026-11-04`, bị `invalid_lot_size` vì `150 % 100 = 50`. Ba ca biên `14:44/14:45/14:46` ngày `2026-11-03` trả lần lượt `11/03@10100`, `11/04@10200`, `11/04@10200`, tách khỏi bảng xếp hạng.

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

## 11. Bộ fixture, lời giải tay và oracle v2

Thư mục: `docs/tv3/v2/fixtures/`. Input và lời giải tách khỏi engine; `answers_v2.json` là nguồn số duy nhất cho T23.

| Tệp | Nội dung |
|---|---|
| `fx1_fees_tax.json` | FX-1 phí, thuế, giá vốn, realized |
| `fx2_stock_dividend.json` | FX-2 cổ tức cổ phiếu |
| `fx3_nav_fx.json` | FX-3 NAV VND, lãi giá/lãi tỷ giá, missing_fx quá 5 ngày |
| `fx4_import.json`, `fx4_import.csv` | FX-4 30 dòng, 25 hợp lệ, 5 lỗi |
| `fx5_benchmark.json` | FX-5 beta 1,20; TE/IR; ca phẳng; ca 19 cặp |
| `fx6_paper.json` | FX-6 3 người, 10 phiên, lệnh sau giờ, sai lô, thiếu tiền |
| `fx7_alerts.json` | FX-7 bằng/dưới/trên ngưỡng và cooldown |
| `answers_v2.json` | Đáp án máy đọc, kèm SHA-256 input |
| `../docs/tv3/v2/hand-calculations.md` | Lời giải từng bước, viết trước khi chạy oracle |

```powershell
python docs/tv3/v2/oracle.py
# PASS FX-1 ... FX-7, PASS file hashes
python docs/tv3/v2/oracle.py --write   # chỉ dùng sau khi rà tay
python docs/tv3/t18/oracle.py          # oracle v1 giữ nguyên
```

## 12. Bảng ví dụ API cho T23

Các số dưới đây lấy từ `answers_v2.json`; T23 phải dùng đúng dấu thập phân/đơn vị, không tự làm tròn lại.

| Ca | Endpoint/khối | Trường | Giá trị |
|---|---|---|---|
| FX-1 | `/holdings` | `cash[VND]`, `ABC.quantity`, `ABC.average_cost`, `ABC.cost_basis` | `86932500`, `600.000000`, `25037.5000`, `15022500` |
| FX-1 | `/performance` hoặc realized | `realized_pnl`, `fee_total`, `tax_total` | `1955000`, `55500`, `12000` |
| FX-1 | `/valuation` | `nav`, `positions_value`, `unrealized_pnl` | `104932500`, `18000000`, `2977500` |
| FX-2 | `/holdings` | `XYZ.quantity`, `XYZ.average_cost`, `XYZ.cost_basis` | `1000.000000`, `16024.0000`, `16024000` |
| FX-2 | `/valuation` | `cash[VND]`, `nav`, `realized_pnl` | `35456250`, `57456250`, `1480250` |
| FX-3 | `/valuation?as_of=2026-11-03` | `nav`, `unrealized_price_gain_base`, `unrealized_fx_gain_base` | `271950000`, `12950000`, `2500000` |
| FX-3 | `/valuation?as_of=2026-11-11` | `nav`, `data_status`, `data_reason`, `missing_fx` | `null`, `missing_fx`, `missing_fx`, `[{USD,VND,2026-11-11}]` |
| FX-3 | `/performance?period=ALL&as_of=2026-11-03` | `twr.value` | `7.07` (`unit=percent`) |
| FX-4 | `POST /imports` preview | `rows_total`, `rows_ok`, `rows_error`, `errors[].code` | `30`, `25`, `5`, `non_trading_session/unknown_symbol/insufficient_quantity/invalid_quantity/duplicate_external_id` |
| FX-4 | commit/reimport | `created`, `reimport_new`, `final_cash` | `25`, `0`, `500068580` |
| FX-5 | `/benchmark?code=VNINDEX` | `beta`, `alpha`, `tracking_error`, `information_ratio`, `excess_return` | `1.2000`, `0.00504000`, `0.03549648`, `0.14198591`, `-0.00003996` |
| FX-5 | ca phẳng | `beta`, `tracking_error`, `information_ratio` | beta `null/undefined/zero_variance`; tracking_error `0.00000000/ok`; information_ratio `null/undefined/zero_variance` |
| FX-5 | ca 19 cặp | `status`, `reason`, `observations` | `insufficient_data`, `insufficient_observations`, `19` |
| FX-6 | `/paper-groups/{id}/leaderboard` | hạng; số lệnh khớp; TWR/MDD dạng tỷ lệ; TWR/MDD hiển thị percent | hạng B, C, A; số lệnh khớp A/B/C `3/3/4`; TWR `0.00121595/0.00071480/0.00065811`; MDD `0.00003030/0.00001530/0.00001589`; hiển thị TWR `0.12/0.07/0.07`, MDD `0.00/0.00/0.00` (`unit=percent`) |
| FX-6 | `/paper-orders` | A1/A3/A4 fill; A2 reject; B2 reject | `10000`, `10400`, `10600`; `insufficient_cash`; `invalid_lot_size` (150 cổ phiếu, không làm tròn lô) |
| FX-6 | `/paper-orders` ca biên cutoff | `timezone`, `close_time`, `fill_session`, `fill_price` | `Asia/Ho_Chi_Minh`, `14:45`; `14:44→11/03@10100`; `14:45→11/04@10200`; `14:46→11/04@10200` |
| FX-7 | `/alert-rules/{id}/events` | ca bật | W-OVER, DD-EQ, DD-OVER, P-EQ, P-OVER, M-YES, S-PART, S-FAIL; W-OVER lặp 03/11 bị cooldown; W-OVER 04/11 bật lại |

**Quy ước đơn vị của bảng:** `quantity` là chuỗi 6 chữ số thập phân; giá 4; VND 0; TWR/MDD trong `answers_v2.json` là **tỷ lệ** (decimal), còn trường `*_display`/`unit=percent` là phần trăm 2 chữ số. Không nhân 100 lần thứ hai.

**Mapping cutoff FX-6 cho TV1/TV2:** XSTC dùng `timezone=Asia/Ho_Chi_Minh`, `close_time=14:45` (mốc mô phỏng theo phụ lục HOSE của QĐ 22/2026). So sánh giờ địa phương dạng `HH:MM`: `< 14:45` khớp close phiên hiện tại; `>= 14:45` khớp close phiên kế tiếp. Ba ca biên `14:44/14:45/14:46` ngày `2026-11-03` trả `11/03@10100`, `11/04@10200`, `11/04@10200`; không cộng vào NAV/TWR/MDD hay hạng A/B/C.

**Tuổi tỷ giá:** hai ca `fx_staleness` của FX-3 kiểm tra `USD/VND` có bản ghi gần nhất `2026-11-03` = `25900`: ngày `2026-11-08` là **5 ngày lịch**, còn hợp lệ (`status=ok`, `usd_vnd=25900.0000`); ngày `2026-11-09` là **6 ngày lịch**, trả `missing_fx` với cặp `USD/VND/2026-11-09`. Đây là ca kiểm tra tuổi tỷ giá, không phải valuation đầy đủ vì FX-3 chỉ có close XYZ ở `2026-11-02`, `2026-11-03`, `2026-11-11`.

## 13. CA trước V1

| Mã | Nội dung | Bên cần chốt |
|---|---|---|
| CA-T24-01 | T23 chưa có SHA đóng băng; mapping working xác nhận VND 0 chữ số và `cash_by_currency`; còn chờ TV2 chốt tên `unrealized_fx_gain_base`/`cash_fx_gain_base` và `null/status/reason` | TV2 |
| CA-T24-02 | Rà QĐ 22/QĐ-HĐTV 16/03/2026 (HOSE/HNX, Điều 29–31 và phụ lục) và QĐ 23/QĐ-HĐTV 18/03/2026 (UPCoM, Điều 17–19 và phụ lục) tại ngày dựng gói; nếu đổi, cập nhật `tick_rules` + fixture | TV3 + TV2 |
| CA-T24-03 | **Đã đóng 23/11/2026:** `demo-flow` **67/67 PASS**, exit 0, trên stack `t24imp4` dựng từ `bf582943e9a00b044effbe19e0ca005d52ed5e15` (tree `c8408fe8d3e06b4b69fa99c97c6d274423f27124`), URL `https://localhost:19444`; log SHA-256 `76b3469dbefff83cccb065330affd434710be4b15cad2ad6566145d0a1745851`. Commit bàn giao sau đó chỉ đổi tài liệu/manifest | TV3/CI |
| CA-T24-04 | T24-QAC-1 độc lập trên SHA đóng băng | TV2 |
