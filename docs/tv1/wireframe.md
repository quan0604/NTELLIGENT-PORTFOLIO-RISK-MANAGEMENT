# T01 — Wireframe luồng cốt lõi

TV3 có thể đi qua các màn hình dưới đây theo [Use Case và kịch bản bàn giao T01](srs-use-case.md). Trường và mã lỗi đã rà theo bản nháp T02 trên nhánh `tv2/t02-kien-truc-api`; phản hồi nghiệp vụ vẫn là thiết kế, chưa chạy thật. Các điểm cần TV2/TV3 xác nhận nằm trong SRS.

## WF-01 Đăng nhập

~~~text
┌─ Intelligent Portfolio & Risk Management ────────────────┐
│ Đăng nhập                                                │
│ [Thông báo phiên hoặc lỗi xác thực nếu có]               │
│ Email        [                                         ] │
│               ↳ Lỗi định dạng email                      │
│ Mật khẩu     [                                         ] │
│               ↳ Lỗi bắt buộc                             │
│ [Đăng nhập]                           [Tạo tài khoản]    │
└──────────────────────────────────────────────────────────┘
~~~

- **Đang gửi** · Nút hiển thị **Đang đăng nhập…** và khóa gửi lặp.
- **Sai thông tin** · “Email hoặc mật khẩu không đúng.” Nếu bị giới hạn đăng nhập, hiển thị chỉ dẫn thử lại theo phản hồi API.
- **Hết phiên** · “Phiên đã hết hạn. Đăng nhập lại để tiếp tục.” Xóa dữ liệu riêng tư đang hiển thị. Khi quay lại thao tác ghi, tải trạng thái hiện tại và yêu cầu xác nhận lại.
- **Đăng ký** · Email, Mật khẩu (tối thiểu 10 ký tự), Xác nhận mật khẩu; `display_name` tùy chọn. Xác nhận mật khẩu chỉ kiểm tra ở giao diện. Thành công trả `201`, không tạo phiên; hiện “Tạo tài khoản thành công” rồi mở màn hình đăng nhập. Email trùng hiển thị phản hồi `409 email_already_registered`.
- **Phiên** · Đăng nhập trả cookie phiên và `csrf_token`; giao diện giữ token trong bộ nhớ. Khi tải lại trang, gọi `/api/v1/auth/me` để xác nhận phiên/lấy token. Khi hết phiên, xóa nội dung riêng tư trước khi mở form này.
- **Hồ sơ rủi ro** · Dùng cùng vị trí lỗi và nút **Lưu hồ sơ**, với sáu trường trong [UC-03](srs-use-case.md#uc-03-xem-và-lưu-hồ-sơ-rủi-ro). `risk_category` do API tính, chỉ đọc. `404 risk_profile_not_set` mở form trống, không hiện banner lỗi.

## WF-02 Danh mục

~~~text
┌─ Danh mục ─────────────────── [Hồ sơ rủi ro] [Đăng xuất] ─┐
│ [Tạo danh mục]  Danh sách [Danh mục demo · USD ▾]         │
│ Danh mục demo · 3 giao dịch              [Sửa thông tin]  │
│ [Nắm giữ] [Sổ giao dịch] [Dashboard]   [Thêm giao dịch]   │
│ Tiền mặt (USD)   [giá trị]     Ngày chốt giá [ngày phiên] │
│ Mã | SL (cổ phần) | Giá vốn (USD) | Giá đóng cửa (USD/cp) │
│    | Giá trị (USD) | Lãi/lỗ chưa thực hiện (USD)          │
│ [Trạng thái giá theo mã nếu có]                           │
└───────────────────────────────────────────────────────────┘
~~~

- **Đang tải** · Hiển thị “Đang tải danh mục…” hoặc “Đang tải nắm giữ…” ở phần liên quan.
- **Chưa có danh mục** · “Bạn chưa có danh mục.” Hiển thị **Tạo danh mục**. Form gồm tên, mô tả tùy chọn (tối đa 500 ký tự) và USD cố định. Tên trùng trong cùng tài khoản báo lỗi cạnh trường.
- **Danh mục trống** · “Danh mục chưa có giao dịch.” Hiển thị **Thêm giao dịch** để bắt đầu, kèm lựa chọn **Nạp tiền** trong form.
- **Chỉ có tiền mặt** · Hiển thị số dư và “Chưa có tài sản nắm giữ”. Sổ giao dịch vẫn liệt kê dòng tiền đã ghi.
- **Thiếu giá một mã** · Giữ số lượng và giá vốn hợp lệ. Các cột phụ thuộc vào giá đóng cửa hiển thị **—** ở dòng bị ảnh hưởng, kèm lý do và ngày phiên.
- **Sổ giao dịch** · Cột ngày giao dịch, thứ tự ghi khi trùng ngày, loại, mã khi áp dụng, số lượng, đơn giá, phí và số tiền. Giá dùng USD/cổ phần; phí và số tiền dùng USD. Sổ hiển thị theo thứ tự ngày rồi `sequence` tăng dần.
- **Không vào được danh mục** · “Không thể mở danh mục này.” Hiển thị **Về danh sách danh mục**. Lỗi tải tạm thời có **Thử lại**.

## WF-03 Form giao dịch

Form này thực hiện luồng ghi giao dịch tại [UC-05](srs-use-case.md#uc-05-ghi-giao-dịch-và-xem-nắm-giữ). Sổ giao dịch của bản cốt lõi chỉ thêm: giao dịch đã lưu thành công được giữ nguyên; giao diện không có thao tác sửa, xóa, đảo hoặc điều chỉnh. Quyết định này đã được Decision Owner chốt trong [SRS](srs-use-case.md).

~~~text
┌─ Danh mục demo › Thêm giao dịch (USD) ────────────────┐
│ [Thông báo lưu, lỗi chung hoặc kết quả chưa xác nhận] │
│ Loại [Nạp | Rút | Mua | Bán | Phí | Cổ tức ▾]         │
│ Ngày giao dịch [YYYY-MM-DD]                            │
│ Mã tài sản [Tìm mã ▾] (khi loại cần mã)               │
│ Số lượng [         ] cổ phần (mua/bán)                 │
│ Đơn giá [         ] USD/cổ phần (mua/bán)              │
│ Phí [0.00] USD (mua/bán)                                │
│ Số tiền [         ] USD (nạp/rút/phí/cổ tức)            │
│ [Thông báo lỗi hoặc kết quả lưu chưa rõ]               │
│ [Hủy]                                  [Lưu giao dịch] │
└───────────────────────────────────────────────────────┘
~~~

| Loại | Trường ngoài loại và ngày | Phản hồi lỗi cần thể hiện |
| --- | --- | --- |
| Mua / bán | `symbol`, `quantity`, `price`; `fee` tùy chọn, mặc định `0.00` | Mã ngoài danh sách, số lượng hoặc giá sai, phí âm, bán quá lượng (`insufficient_quantity`), tiền mặt không đủ (`insufficient_cash`). |
| Nạp / rút / phí | `amount` (USD) | Số tiền không hợp lệ; rút hoặc phí làm số dư âm thì API từ chối. |
| Cổ tức tiền mặt | `amount` (USD), `symbol` tùy chọn | Số tiền không hợp lệ hoặc ngày bị từ chối. |

Chỉ hiện các trường hợp lệ theo loại đã chọn: API type là `deposit`, `withdrawal`, `buy`, `sell`, `fee` hoặc `dividend`. Không gửi trường bị cấm theo loại; `sequence` do API cấp, không phải ô nhập. Trong lúc lưu, hiện **Đang lưu…** và khóa nút. Lỗi trường dùng phản hồi `422`; lỗi số dư/lượng dùng `409` với ngày đầu tiên bị ảnh hưởng. Ví dụ: “Số lượng nắm giữ không đủ để bán. Chỉ còn 3 DEMO vào ngày 2026-10-15.” Sau khi lưu thành công, mở sổ và cập nhật nắm giữ; bản ghi không sửa/xóa được trong phạm vi cốt lõi. Nếu mất kết nối, hiển thị “Chưa xác nhận được kết quả. Tải lại sổ giao dịch trước khi gửi lại.” TV2 cần chốt cơ chế chống gửi trùng; câu hỏi về ngày XNYS, dòng tiền ngoài phiên, kỳ và trạng thái thiếu dữ liệu nằm trong [phần phối hợp SRS](srs-use-case.md#các-câu-hỏi-cần-chốt-trước-khi-nối-api).

## WF-04 Dashboard

~~~text
┌─ Dashboard ─────── Danh mục [Danh mục demo ▾] ───────────┐
│ Kỳ [1M | 3M | 6M | YTD | 1Y | ALL]                       │
│ Khoảng [period.start → period.end]                       │
│ Chốt phiên [as_of · YYYY-MM-DD · XNYS]  Giá [nguồn]     │
│ [Thông báo trạng thái dữ liệu nếu có]                    │
│ [NAV USD] [Tiền mặt USD] [Giá trị vị thế USD]             │
│ [Lãi đã thực hiện lũy kế USD] [Lãi chưa thực hiện USD]   │
│ [Dòng tiền nạp/rút theo kỳ]                               │
│ TWR [%, kỳ + ngày chốt] [biểu đồ]      [Bảng dữ liệu]     │
│ Phân bổ [Mã | Loại | Ngành] [giá trị USD] [tỷ trọng %]   │
│ Rủi ro [kỳ + số quan sát + trạng thái theo chỉ số]        │
│ [Volatility %/năm] [Sharpe ratio] [MDD % độ sâu dương]   │
│ [Tỷ trọng mã lớn nhất %] [Tiền mặt %]                    │
│ Heatmap Pearson [-1 … +1] [số cặp và lý do nếu thiếu]     │
└──────────────────────────────────────────────────────────┘
~~~

| Trạng thái | Ví dụ hiển thị và hành động |
| --- | --- |
| Đang tải | “Đang tải Dashboard…”. Giữ bộ chọn kỳ, hiển thị chỗ chờ ở thẻ và biểu đồ. Áp dụng lại khi tải kỳ mới. |
| Chưa có giao dịch | `data_status=no_data`, `reason=no_transactions`: “Danh mục chưa có giao dịch.” Hiển thị **Thêm giao dịch**. |
| Thiếu giá | `data_status=missing_prices`: “Thiếu giá đóng cửa DEMO cho phiên 2026-10-15.” Giữ tiền mặt, số lượng, giá vốn và số liệu khác API xác nhận hợp lệ. Giá trị cần giá hiện **—**; danh sách ghi mã/ngày, điểm biểu đồ hiện khoảng trống. |
| Chưa đủ dữ liệu | `status=insufficient_data`, `reason=insufficient_observations`: “Chưa đủ dữ liệu tính Volatility. Có 12/20 lợi suất hợp lệ.” Dùng `observations` trả về; NAV và chỉ số hợp lệ khác vẫn hiển thị. |
| Chưa xác định | `status=undefined`, `reason=zero_variance`: hiển thị **—** và giải thích. Volatility 0% hợp lệ vẫn là **0,00%**; Sharpe với phương sai bằng 0 chưa xác định. |
| Giá trị hợp lệ bằng 0 | `value="0.00"`, `unit=percent`, `status=ok`, `reason=null`: hiển thị **0,00%**, không đổi thành dấu gạch. |
| Lỗi kết nối hoặc lỗi API | “Không tải được dữ liệu. Thử lại.” Có nút **Thử lại** cho phần lỗi và giữ lựa chọn danh mục/kỳ. Ghi `request_id` trong chi tiết hỗ trợ nếu API trả. |
| Hết phiên | Khi nhận `401 session_expired`, xóa dữ liệu riêng tư và quay về WF-01. Sau đăng nhập, tải lại dữ liệu trước khi tiếp tục. |

### Trường hiển thị để TV2 xác nhận trong OpenAPI

| Vị trí | Trường hoặc dữ liệu đề nghị | Đơn vị, kỳ và ngày |
| --- | --- | --- |
| Ngữ cảnh | Mỗi phản hồi có `portfolio_id`, `currency`, `as_of`, `data_status`, `price_source`; phản hồi kỳ có `period {type,start,end}`; phản hồi định giá có `missing_prices[{symbol,date}]`. Các trạng thái hợp đồng gồm `ok`, `missing_prices`, `insufficient_data`, `undefined`, `no_data`. | Tiền tệ USD; ngày phiên `YYYY-MM-DD` theo XNYS. Hiện riêng ngày chốt, khoảng kỳ và nguồn giá. `fixture` hiển thị **Dữ liệu mô phỏng**. |
| NAV, tiền mặt, nắm giữ và lãi/lỗ | `Valuation.nav`, `cash`, `positions_value`, `realized_pnl`, `unrealized_pnl`, `positions[{symbol,quantity,price,price_date,market_value,cost_basis,unrealized_pnl}]`. | NAV, tiền mặt, giá trị vị thế, giá vốn và lãi/lỗ dùng USD. Lãi đã thực hiện là lũy kế từ sổ đến ngày chốt; lãi chưa thực hiện và giá trị vị thế là tại ngày chốt. Giá USD/cổ phần; số lượng theo cổ phần. |
| Hiệu suất | `Performance.twr` có `value,unit,status,reason,observations`; `series[{date,nav,net_cash_flow,daily_return}]`; `missing_prices`. | TWR `unit=percent` là điểm phần trăm. Chuỗi theo ngày phiên, nguồn và khoảng kỳ hiển thị cạnh biểu đồ. |
| Phân bổ | `Allocation.dimension` (`symbol`, `asset_type`, `sector`), `items[{key,label,value,weight}]`, `cash{value,weight}`, `nav`, trạng thái và giá thiếu. | `value` USD; `weight.unit=percent` là % NAV tại ngày chốt. TV3 xác nhận nhãn ngành chưa xác định và NAV ≤ 0. |
| Rủi ro và tập trung | `metrics.volatility/sharpe/max_drawdown`, `concentration.largest_position/cash_weight`; `correlation{symbols,status,reason,matrix}`. `Metric` có `value,unit,status,reason,observations`. | Volatility %/năm (252 phiên); Sharpe tỷ số; MDD % dạng độ sâu dương; tập trung % NAV. Pearson là tỷ số −1…+1. Hiển thị kỳ và ngày chốt. |
| Tương quan · cần xác nhận | OpenAPI T02 hiện có `status/reason` chung cho ma trận nhưng chưa có `observations/reason` theo từng cặp mã. | TV2/TV3 xác nhận có bổ sung số cặp và lý do theo từng cặp hay không. Nếu chưa, giao diện hiển thị trạng thái chung và ghi rõ giới hạn dữ liệu. |

Tiền, số lượng, giá trị phần trăm và tỷ số API dùng chuỗi thập phân. `unit=percent` là điểm phần trăm (`"25.00"` → `25,00%`); `unit=ratio` giữ nguyên tỷ số (`"1.00"` → `1,00`). Hiển thị **—** cho `null` kèm lý do. Maximum Drawdown theo đề xuất T03 là độ sâu dương: `"25.00"` hiển thị `25,00%`. Làm tròn trình bày hai chữ số, không nhân đôi phần trăm.

Theo kế hoạch tổng, Volatility và Sharpe năm hóa theo 252 phiên, cần ít nhất 20 lợi suất ngày hợp lệ. Tương quan cần ít nhất 20 cặp lợi suất cùng phiên. UI hiển thị số `observations` API trả về; yêu cầu TV2/TV3 chốt cách cung cấp số mẫu theo từng cặp tương quan.

### Ví dụ mô phỏng

Trong [JSON Dashboard mẫu](../hop-dong/dashboard-mau.json), `demo-001` có `currency = USD`, `as_of = 2026-10-15`, `data_status = ok`, `price_source = fixture` và `missing_prices = []`. Giao diện mô phỏng hiện **Nguồn giá mô phỏng** và chốt phiên **2026-10-15**.

| Thẻ | Trường trong mẫu | Hiển thị |
| --- | --- | --- |
| NAV | `nav` | 1.097,00 USD |
| Tiền mặt | `cash` | 737,00 USD |
| Lãi đã thực hiện lũy kế | `realized_pnl` | +38,20 USD |
| Lãi chưa thực hiện tại ngày chốt | `unrealized_pnl` | +58,80 USD |

Mẫu cung cấp bốn giá trị tóm tắt, không có chuỗi TWR, phân bổ hoặc chỉ số rủi ro. Không suy ra các kết quả đó từ mẫu; chỉ hiển thị chúng khi nhận được phản hồi API tương ứng.

Ví dụ UI-only theo schema Valuation của bản nháp T02 khi thiếu giá cùng phiên. Tiền mặt, số lượng và giá vốn vẫn xác định được từ sổ giao dịch. Giá trị vị thế, NAV và lãi lỗ chưa thực hiện cần giá đóng cửa nên là `null`; `missing_prices` nêu mã và ngày phiên.

~~~json
{
  "portfolio_id": "demo-001",
  "currency": "USD",
  "as_of": "2026-10-15",
  "data_status": "missing_prices",
  "price_source": "fixture",
  "nav": null,
  "cash": "737.00",
  "positions_value": null,
  "realized_pnl": "38.20",
  "unrealized_pnl": null,
  "positions": [
    {
      "symbol": "DEMO",
      "quantity": "3",
      "price": null,
      "price_date": null,
      "market_value": null,
      "cost_basis": "301.20",
      "unrealized_pnl": null
    }
  ],
  "missing_prices": [{"symbol": "DEMO", "date": "2026-10-15"}]
}
~~~

### Phản hồi lỗi và cách giao diện ánh xạ

| Trường hợp | Phản hồi T02 | Giao diện |
| --- | --- | --- |
| Bất kỳ lỗi API | Envelope `{error:{code,message,details,request_id}}`; từng chi tiết có `field`, `code`, `message`. `retry_after_seconds` chỉ có khi bị giới hạn đăng nhập. | Ánh xạ `code` sang nội dung rõ ràng; lỗi trường đặt cạnh trường, lỗi chung ở đầu form. Đưa `request_id` vào chi tiết hỗ trợ, không thay thông báo chính. |
| Đăng nhập sai / bị giới hạn / hết phiên | `401 invalid_credentials`; `429 too_many_attempts` cùng `retry_after_seconds`; `401 session_expired`. | Dùng thông báo chung cho thông tin sai, hiển thị thời gian chờ, hoặc xóa dữ liệu riêng tư và quay về WF-01. |
| Thiếu quyền hoặc danh mục không truy cập được | `403 forbidden` hoặc `404 not_found` theo phản hồi T02. | Thông báo chung “Không thể mở danh mục này.”, không làm lộ tài khoản khác; về danh sách danh mục. |
| Dữ liệu nhập sai | `422 validation_error`, chi tiết gắn `field` và mã riêng như `required`, `invalid_format`, `out_of_range`. | Hiển thị lỗi cạnh trường, đưa tiêu điểm đến lỗi đầu tiên và giữ lại giá trị người dùng có thể sửa. |
| Số dư hoặc số lượng không đủ | `409 insufficient_cash` / `insufficient_quantity`; `details[0]` có trường và ngày đầu tiên lịch sử bị âm. | Báo nguyên nhân ở form, giữ dữ liệu đã nhập; sổ và số dư đã xác nhận không đổi. |
| Email hoặc tên danh mục đã dùng | `409 email_already_registered` / `portfolio_name_taken`. | Hiển thị cạnh email hoặc tên; không xóa các trường khác. |
| Thiếu giá hoặc chỉ số thiếu mẫu | Phản hồi phân tích thành công có giá trị `null`, `data_status/status`, `reason`, `observations` và `missing_prices`; không phải lỗi form. | Hiển thị **—** kèm lý do, số mẫu và mã/ngày bị ảnh hưởng; giữ các giá trị độc lập đã tính được. |

TV3 rà ví dụ bằng [ca kế toán mô phỏng](../../backend/tests/fixtures/accounting_basic.json). Sau bán, còn 3 cổ phần với giá đóng cửa 120,00 USD/cổ phần nên giá trị vị thế là 360,00 USD. Giá vốn còn 301,20 USD. Cộng tiền mặt 737,00 USD ra NAV 1.097,00 USD, và 360,00 trừ 301,20 ra lãi chưa thực hiện 58,80 USD. Rà thêm ca giá đứng yên với NAV đầu kỳ dương và có dòng vốn, ca drawdown 100 → 120 → 90 có độ sâu dương 25%, ca thiếu phiên và ca chưa đủ cặp lợi suất. Các điểm cần TV2 và TV3 chốt nằm trong [SRS](srs-use-case.md#các-câu-hỏi-cần-chốt-trước-khi-nối-api).
