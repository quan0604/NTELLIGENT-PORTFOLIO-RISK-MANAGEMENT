# T01 — Đặc tả yêu cầu giao diện và Use Case

**Task:** T01 · **Phụ trách:** TV1 · **Người kiểm tra:** TV3 (`QA_TESTER`) · **Trạng thái:** **Chờ kiểm tra** · **Ngày tự kiểm tra:** 2026-11-16.

TV1 bàn giao bản đầu vào cuối tuần 2. TV3 kiểm tra bằng cách đi qua luồng demo và đối chiếu các trạng thái, đơn vị, kỳ tính và ngày chốt trong [wireframe](wireframe.md). Các trường API trong bản này đã được rà theo bản nháp T02 trên nhánh `tv2/t02-kien-truc-api`; endpoint nghiệp vụ vẫn ở trạng thái thiết kế (`planned`), chưa phải API chạy thật.

## Phạm vi và mốc bàn giao

Nhà đầu tư cá nhân tạo tài khoản, lưu hồ sơ rủi ro, quản lý nhiều danh mục của mình, ghi giao dịch đã thực hiện và xem phân tích. Phạm vi bản cốt lõi gồm cổ phiếu Mỹ, ETF, ETF vàng và tiền mặt USD, định giá theo giá đóng cửa từng phiên XNYS. Hồ sơ rủi ro do người dùng khai báo. Chỉ số rủi ro trên Dashboard lấy từ kết quả phân tích danh mục.

| Mốc | Phần TV1 nhận và kiểm tra |
| --- | --- |
| Tuần 2 · T01 | TV1, TV2 và TV3 rà wireframe, phản hồi mẫu của T02 và quy ước tính của T03. TV3 kiểm tra T01. |
| Tuần 4 · T04 | Dùng T01 và OpenAPI T02 để dựng màn hình. Nghiệm thu với API tài khoản, hồ sơ và danh mục T05. |
| Tuần 6 · T07 | Dùng màn hình T04 và API giao dịch T08, sau khi TV2 tích hợp engine từ TV3. |
| Tuần 8 · T10 | Dùng luồng T07 và API T11 để đối chiếu NAV, TWR và phân bổ với số liệu TV3 bàn giao. |
| Tuần 10 · T13 | Dùng Dashboard T10 và API T14 để đối chiếu chỉ số rủi ro và heatmap. |
| Tuần 12 · T16 | Kiểm tra bản cốt lõi trên trình duyệt sau khi có T07, T10 và T13. |
| Tuần 14 · T19 | Chốt hồ sơ và demo sau T16, T18, T20 và T21. |

[Kế hoạch tổng](../../Ke_hoach_phan_cong/00_Ke_hoach_tong.md) · [Kế hoạch TV1](../../Ke_hoach_phan_cong/01_TV1_Giao_dien.md#t01) · [Hợp đồng bàn giao](../hop-dong/README.md)

## Yêu cầu chung

- Các màn hình hồ sơ, danh mục, giao dịch và phân tích yêu cầu phiên hợp lệ. Backend kiểm tra quyền sở hữu khi đọc và ghi dữ liệu danh mục. Sau khi đăng xuất hoặc hết phiên, giao diện xóa dữ liệu riêng tư đang hiển thị và đưa người dùng về đăng nhập. Sau đăng nhập lại, có thể mở lại đích nội bộ sau khi kiểm tra quyền trên phiên mới.
- Giao diện báo lỗi cạnh trường và đưa tiêu điểm đến lỗi đầu tiên khi gửi form thất bại. Lỗi cấp màn hình hoặc lỗi mạng có thông báo và hành động phù hợp. Trong khi gửi, khóa nút lưu để tránh gửi lặp. Nếu kết nối đứt khi gửi giao dịch, báo chưa xác nhận kết quả và cho tải lại lịch sử trước khi người dùng quyết định gửi lại.
- Gửi giá trị tiền và số lượng theo hợp đồng chuỗi thập phân. Hiển thị USD cho tiền, cổ phần cho số lượng và USD/cổ phần cho đơn giá. `unit: percent` của T02 là điểm phần trăm: giá trị API `"9.70"` hiển thị `9,70%`, không nhân thêm 100; `unit: ratio` hiển thị như tỷ số. Làm tròn đến hai chữ số chỉ ở lớp trình bày, không làm tròn trước khi tính.
- Hiển thị ngày giao dịch đã nhập và ngày phiên định giá theo ngữ nghĩa riêng. Dashboard ghi ngày chốt phiên XNYS, nguồn giá, kỳ kết quả và đơn vị. Phân biệt số 0 hợp lệ, giá trị chưa tính được, không có giao dịch và lỗi tải dữ liệu.

## UC-01 Đăng ký

**Điều kiện bắt đầu** · Khách mở màn hình đăng ký.

1. Người dùng nhập email, mật khẩu và xác nhận mật khẩu. `display_name` là tùy chọn; nếu bỏ qua, API dùng phần trước dấu `@` của email.
2. Giao diện kiểm tra trường bắt buộc, định dạng email, mật khẩu tối thiểu 10 ký tự và sự trùng khớp của hai mật khẩu. Mật khẩu xác nhận chỉ dùng để kiểm tra ở giao diện, không gửi trong yêu cầu.
3. API tạo tài khoản với phản hồi `201` nhưng **không tạo phiên**. Giao diện báo đã tạo tài khoản và mở màn hình đăng nhập.

**Kết quả kỳ vọng** · Tài khoản được tạo và có thể dùng để đăng nhập.

**Luồng lỗi** · Lỗi `422 validation_error` hiển thị cạnh trường theo `error.details[].field` và `message`; email trùng trả `409 email_already_registered` theo hợp đồng T02. Lỗi mạng sau khi gửi không xác nhận được tài khoản đã tạo hay chưa; báo trạng thái chưa rõ, không lặp gửi liên tục và cho người dùng thử đăng nhập. Xóa giá trị mật khẩu khi rời màn hình.

## UC-02 Đăng nhập và đăng xuất

**Điều kiện bắt đầu** · Người dùng có tài khoản và đang ở màn hình đăng nhập.

1. Người dùng nhập email, mật khẩu và chọn **Đăng nhập**.
2. API trả cookie phiên HttpOnly cùng `csrf_token` và `session_expires_at`. Giao diện giữ CSRF token trong bộ nhớ, mở danh sách danh mục hoặc đích nội bộ sau khi xác nhận quyền truy cập. Khi tải lại trang, gọi `/api/v1/auth/me` để xác nhận phiên và lấy lại token.
3. Khi người dùng chọn **Đăng xuất**, gửi yêu cầu kết thúc phiên có CSRF. Sau phản hồi `204` hoặc khi phiên đã hết hiệu lực, xóa dữ liệu riêng tư đang hiển thị và trở về đăng nhập.

**Kết quả kỳ vọng** · Trong phiên hợp lệ, người dùng chỉ thấy dữ liệu của mình. Phiên đã kết thúc không thể mở lại màn hình riêng tư từ lịch sử trình duyệt.

**Luồng lỗi** · `invalid_credentials` dùng thông báo chung “Email hoặc mật khẩu không đúng.” `too_many_attempts` hiển thị thời gian chờ từ `retry_after_seconds`. Khi nhận `401 session_expired`, xóa dữ liệu riêng tư, chuyển về đăng nhập và yêu cầu xác nhận lại thao tác ghi sau khi tải lại trạng thái. `403 csrf_failed` yêu cầu làm mới phiên/token trước khi tiếp tục. Nếu đăng xuất gặp lỗi kết nối, báo chưa xác nhận kết thúc phiên và cho thử lại.

## UC-03 Xem và lưu hồ sơ rủi ro

**Điều kiện bắt đầu** · Người dùng đã đăng nhập và mở **Hồ sơ rủi ro**.

1. Giao diện tải hồ sơ hiện có. Phản hồi `404 risk_profile_not_set` có nghĩa là người dùng chưa khai báo; hiển thị form trống bình thường, không báo lỗi tải.
2. Người dùng khai báo sáu trường: mục tiêu (`goal`: `capital_preservation`, `income`, `balanced_growth`, `growth`), thời hạn (`horizon_years`: số nguyên 1–50), chịu biến động (`volatility_tolerance`: `low/medium/high`), tổn thất tối đa (`loss_tolerance_pct`: chuỗi thập phân 0–100 điểm phần trăm), nhu cầu thanh khoản (`liquidity_need`: `low/medium/high`) và phong cách (`investment_style`: `passive/mixed/active`). `risk_category` do máy chủ tính, chỉ đọc và chỉ để tham khảo.
3. Người dùng chọn **Lưu hồ sơ**. Giao diện hiển thị dữ liệu đã lưu theo phản hồi API.

**Kết quả kỳ vọng** · Hồ sơ gắn với tài khoản hiện tại và mở lại được sau khi tải lại trang.

**Luồng lỗi** · Báo cạnh trường nếu thiếu hoặc ngoài miền giá trị; giữ lại giá trị đã nhập để sửa. Phản hồi `404 risk_profile_not_set` chỉ dùng cho trạng thái ban đầu. Lỗi mạng hoặc lỗi máy chủ có nút **Thử lại**. Khi hết phiên trong lúc lưu, áp dụng UC-02.

## UC-04 Quản lý danh mục

**Điều kiện bắt đầu** · Người dùng đã đăng nhập.

1. Mở **Danh mục** và tải danh sách thuộc tài khoản. Nếu chưa có danh mục, hiển thị **Tạo danh mục**.
2. Nhập tên danh mục và mô tả tùy chọn. API T02 giới hạn mô tả tối đa 500 ký tự, không cho trùng tên trong cùng tài khoản (không phân biệt hoa thường); đồng tiền cơ sở là USD.
3. Sau khi lưu, mở chi tiết danh mục vừa tạo. Từ chi tiết có thể sửa thông tin, mở sổ giao dịch, bảng nắm giữ và Dashboard.

**Kết quả kỳ vọng** · Danh mục tạo hoặc sửa xuất hiện đúng sau khi tải lại. Danh mục mới có trạng thái **Chưa có giao dịch** cùng nút **Thêm giao dịch**.

**Luồng lỗi** · Tên trống hoặc vi phạm ràng buộc có lỗi cạnh trường; tên trùng trả mã `portfolio_name_taken`. Danh mục không truy cập được dùng thông báo chung, không làm lộ dữ liệu người khác, và đường dẫn về danh sách. Lỗi tải danh sách có nút **Thử lại**.

## UC-05 Ghi giao dịch và xem nắm giữ

**Điều kiện bắt đầu** · Người dùng có phiên hợp lệ, đang mở danh mục thuộc quyền sở hữu và chọn **Thêm giao dịch** trong [WF-03](wireframe.md#wf-03-form-giao-dịch).

1. Chọn loại giao dịch và ngày `YYYY-MM-DD`. Với mua hoặc bán, chọn mã từ danh mục tài sản, nhập số lượng, đơn giá và phí (mặc định `0.00`). Nạp, rút, phí riêng cần số tiền; cổ tức tiền mặt cần số tiền và có thể kèm mã. Ghi chú là tùy chọn.
2. Giao diện kiểm tra trường bắt buộc, định dạng số, số lượng và đơn giá dương, số tiền dương và phí mua/bán từ 0 trở lên. API sắp theo ngày giao dịch và thứ tự ghi, phát lại toàn bộ lịch sử rồi từ chối nếu số dư tiền hoặc số lượng âm ở bất kỳ mốc nào.
3. Sau khi API xác nhận, tải lại lịch sử, số dư tiền mặt và bảng nắm giữ. Dashboard cập nhật theo dữ liệu API của danh mục.

**Kết quả kỳ vọng** · Lịch sử ghi thêm giao dịch mới; số dư, số lượng, giá vốn cùng lãi lỗ đã thực hiện phản ánh kết quả kế toán API. Sổ giao dịch của bản cốt lõi chỉ thêm: giao dịch đã ghi thành công được giữ nguyên, không sửa, xóa, đảo hoặc điều chỉnh qua giao diện. Bảng nắm giữ hiển thị được các cột kế toán hợp lệ khi giá đóng cửa bị thiếu.

**Luồng lỗi** · `422 validation_error` hiển thị lỗi theo trường. `409 insufficient_cash` hoặc `409 insufficient_quantity` hiển thị `error.message` và chi tiết `error.details[]`, gồm trường và ngày đầu tiên gây thiếu; giữ form để người dùng sửa trước khi lưu thành công. Giao dịch bị từ chối không đổi sổ và số dư. Nếu mất kết nối sau khi gửi, báo chưa biết kết quả và yêu cầu làm mới sổ trước khi gửi lại; TV2 cần chốt cách chống gửi trùng cho POST. Nếu giao dịch sai đã được ghi thành công, bản cốt lõi không cung cấp thao tác sửa, xóa, đảo hoặc điều chỉnh. Hết phiên xử lý theo UC-02.

## UC-06 Xem Dashboard

**Điều kiện bắt đầu** · Người dùng có phiên hợp lệ và chọn Dashboard của danh mục thuộc quyền sở hữu. Danh mục có thể chưa có giao dịch.

1. Giao diện hiển thị trạng thái tải, tên danh mục và bộ chọn kỳ `1M`, `3M`, `6M`, `YTD`, `1Y`, `ALL` theo bản nháp T02. Ghi ngày bắt đầu/kết thúc mà API trả trong `period`.
2. Khi API trả kết quả, hiển thị NAV, tiền mặt, giá trị vị thế, lãi/lỗ đã và chưa thực hiện, TWR và phân bổ theo mã, loại tài sản, ngành và tiền mặt. Lãi đã thực hiện trong mẫu là số lũy kế từ sổ đến ngày chốt; lãi chưa thực hiện là giá trị tại ngày chốt. Nạp/rút ròng hiển thị theo chuỗi dòng tiền API hoặc trường tổng hợp được TV2 chốt.
3. Hiển thị Volatility, Sharpe Ratio, Maximum Drawdown, tỷ trọng tập trung và heatmap tương quan. Mỗi nhóm giữ metadata riêng: `as_of`, `period` nếu có, `price_source`, `data_status`, `missing_prices`; từng `Metric` có `unit`, `status`, `reason`, `observations`. Khi đổi danh mục hoặc kỳ, chỉ hiển thị kết quả khớp lựa chọn đang mở.

**Kết quả kỳ vọng** · TV3 đối chiếu được giá trị thẻ, bảng, biểu đồ và tooltip với phản hồi API theo cùng danh mục, ngày chốt và kỳ. Bảng dữ liệu hoặc nhãn hỗ trợ đọc giá trị biểu đồ bằng bàn phím.

**Luồng lỗi và dữ liệu giới hạn** · Danh mục chưa có giao dịch dùng `no_data / no_transactions` và hướng người dùng thêm giao dịch đầu tiên. Giá thiếu hiển thị mã và ngày phiên bị ảnh hưởng. Chỉ số chưa đủ mẫu dùng `insufficient_data / insufficient_observations`; chỉ số chưa xác định dùng `undefined` kèm lý do, ví dụ `zero_variance`. `null` hiển thị **—** cùng lý do; giá trị hợp lệ `0` hiển thị `0,00%`. Kết quả hợp lệ ở các phần còn lại tiếp tục hiển thị. Lỗi mạng/API có **Thử lại**. Hết phiên hoặc mất quyền áp dụng UC-02 và UC-04.

## Các câu hỏi cần chốt trước khi nối API

| Người phụ trách | Câu hỏi |
| --- | --- |
| TV2 · T02/T05 | Xác nhận trước T04 các trường và ràng buộc đăng ký, hồ sơ, danh mục trong bản nháp: đăng ký `201` không mở phiên, hồ sơ chưa có là `404 risk_profile_not_set`, danh mục dùng USD, tên trùng là `409 portfolio_name_taken`. Báo nếu hợp đồng thay đổi. |
| TV2 · T02/T08 | Xác nhận kiểu và độ chính xác từng loại giao dịch, định dạng/ngày được phép, `sequence`, và envelope lỗi `{error: {code, message, details[], request_id}}` (có `retry_after_seconds` khi khóa đăng nhập). `details[]` có `field`, `code`, `message`; mã nghiệp vụ thiếu tiền/số lượng cho biết ngày đầu tiên bị ảnh hưởng. Giao dịch mua/bán có bắt buộc rơi vào phiên XNYS không? Với nạp/rút ngoài phiên, ngày giao dịch gốc có được giữ trong sổ trong khi phiên hiệu lực định giá chuyển sang phiên kế tiếp không? Cần khóa chống gửi trùng nào khi kết quả POST chưa rõ? |
| TV2 · T02/T08/T11/T14 | Xác nhận ánh xạ metadata theo từng phản hồi Valuation, Performance, Allocation và Risk; `Period.type` (`1M`, `3M`, `6M`, `YTD`, `1Y`, `ALL`), `start/end`, `as_of`, `price_source`, `data_status`, `missing_prices`. Dòng tiền ròng hiện có theo từng điểm chuỗi; có cần trường tổng theo kỳ hay UI tự cộng? Khi NAV về 0 rồi danh mục được nạp vốn lại, API trả trạng thái và chuỗi TWR/MDD thế nào? Correlation hiện chỉ có `status/reason` chung và matrix; có bổ sung số quan sát/lý do theo từng cặp không? |
| TV3 · T03 | Xác nhận đơn vị phần trăm là điểm phần trăm (`"9.70"` → `9,70%`), Sharpe/Pearson là tỷ số, Maximum Drawdown là độ sâu dương, độ chính xác hiển thị hai chữ số. Rà số mẫu và trạng thái để UI phân biệt `0` hợp lệ với `null`. |
| TV3 · T03/T12 | Xác nhận nguồn/lịch phiên XNYS và cách ánh xạ nạp/rút vào phiên kế tiếp khi ngày giao dịch không phải phiên. Chốt `period.start/end` có bao gồm hai biên không, phiên liền trước `period.start` có chỉ làm mốc đầu kỳ không, và cách nối lại TWR/MDD nếu NAV chạm 0 rồi có nạp vốn mới. |
| TV3 · T03/T12/T14 | Xác nhận ảnh hưởng của thiếu giá lên NAV, chuỗi lợi suất, TWR/MDD và trạng thái khi giá xuất hiện lại. Chốt ngưỡng, số quan sát hợp lệ và lý do theo từng cặp tương quan, kể cả phương sai bằng 0. Xác nhận lãi đã thực hiện là lũy kế từ sổ, còn lãi chưa thực hiện và NAV là tại ngày chốt. Tái tính ca mô phỏng: sau bán còn 3 DEMO, tiền mặt 737,00 USD, lãi đã thực hiện +38,20 USD, lãi chưa thực hiện +58,80 USD, NAV 1.097,00 USD tại 2026-10-15; phân bổ DEMO 32,82% và tiền mặt 67,18%. Đối chiếu TWR 0,00% ở ca giá đứng yên có NAV đầu kỳ và MDD 25,00%. |

## Quyết định phạm vi đã chốt · T01-01

| Quyết định của Decision Owner | Hành vi trong bản cốt lõi |
| --- | --- |
| Giữ sổ giao dịch chỉ thêm. Giao dịch đã ghi thành công được giữ nguyên. Sửa, xóa, đảo hoặc điều chỉnh giao dịch nhập nhầm được xem xét sau bản cốt lõi. | WF-03 chỉ cho ghi giao dịch mới. Không hiển thị thao tác sửa, xóa, đảo hoặc điều chỉnh trên form hay sổ. Lỗi nhập liệu có thể sửa trước khi lưu thành công; bản ghi đã lưu không thay đổi trong phạm vi cốt lõi. |

## Kịch bản bàn giao cho TV3 (`QA_TESTER`)

1. Đi từ đăng ký → đăng nhập → lưu hồ sơ → tạo danh mục. Rà đăng ký mở màn hình đăng nhập nhưng không tạo phiên, form hồ sơ mới khi gặp `risk_profile_not_set`, và danh sách/trạng thái danh mục trống. Thử mở danh mục bằng tài khoản khác; giao diện không lộ dữ liệu.
2. Trong danh mục vừa tạo, nạp 1.000 USD ngày 2026-10-13; mua 5 DEMO ngày 2026-10-14 giá 100 USD với phí 2 USD; bán 2 DEMO ngày 2026-10-15 giá 120 USD với phí 1 USD. Sau mua, đối chiếu 498,00 USD tiền mặt, 5 cổ phần và 502,00 USD giá vốn. Sau bán, đối chiếu 3 cổ phần, 737,00 USD tiền mặt, +38,20 USD lãi đã thực hiện và 301,20 USD giá vốn còn lại. Thử bán 4 cổ phần: API phải từ chối với `insufficient_quantity`, lịch sử và số dư đã xác nhận không đổi.
3. Mở Dashboard tại 2026-10-15. Đối chiếu 1.097,00 USD NAV, 58,80 USD lãi chưa thực hiện, nguồn `fixture` (hiển thị **Dữ liệu mô phỏng**), `data_status=ok` và `missing_prices=[]`. Rà riêng trạng thái thiếu giá DEMO, lịch sử ngắn (`observations`), lỗi tải và hết phiên.
4. Dùng ca TWR giá đứng yên có NAV đầu kỳ dương để xác nhận `value="0.00"`, `unit=percent`, `status=ok` hiển thị **0,00%**. `dashboard-mau.json` chỉ chứa bốn giá trị tóm tắt nên không dùng nó để suy ra TWR hoặc chỉ số rủi ro. Rà MDD 25,00% ở chuỗi 100 → 120 → 90.

## Tự kiểm tra của TV1 trước bàn giao

TV1 đã đi lần lượt từ UC-01 đến UC-06 và so từng bước với wireframe cùng dữ liệu mẫu. Đây là kiểm tra tài liệu và tính tay, chưa phải kết quả chạy demo trên trình duyệt với API.

| Bước | Kết quả kỳ vọng | Tự kiểm tra |
| --- | --- | --- |
| Đăng ký → đăng nhập | Tạo tài khoản trả `201`, không tạo phiên; sau thành công mở màn hình đăng nhập. Đăng nhập nhận cookie phiên và CSRF token. | UC-01, UC-02 và WF-01 mô tả trạng thái cùng lỗi của hai bước. |
| Lưu hồ sơ rủi ro | Sáu trường đã lưu hiển thị lại sau khi tải trang; hồ sơ chưa có thì mở form trống. | UC-03 nêu các trường, giới hạn, trạng thái ban đầu (`404 risk_profile_not_set`) và kết quả lưu. |
| Tạo danh mục USD | Mô tả là tùy chọn; danh mục mới có `transaction_count=0` thì hiện **Chưa có giao dịch** và **Thêm giao dịch**. | UC-04, WF-02 có tên, mô tả tùy chọn, USD, trạng thái trống và lỗi. |
| Nạp tiền → mua | Sau khi nạp 1.000 USD rồi mua 5 × 100 USD với phí 2 USD: còn 498 USD tiền mặt, 5 cổ phần và 502 USD giá vốn. | UC-05 và WF-03 nêu trường, đơn vị và dữ liệu cập nhật sau khi lưu; phép tính đã đối chiếu với fixture. |
| Bán | Sau khi bán 2 × 120 USD với phí 1 USD: còn 3 cổ phần, 737 USD tiền mặt, +38,20 USD lãi đã thực hiện và 301,20 USD giá vốn. | Đã tính tay và đối chiếu với `accounting_basic.json`, `dashboard-mau.json`; giao dịch bị từ chối không đổi sổ. |
| T01-01 · Sổ chỉ thêm | Giao dịch đã lưu thành công không sửa, xóa, đảo hoặc điều chỉnh trong bản cốt lõi; lỗi nhập được sửa trước khi lưu. | UC-05, quyết định phạm vi và WF-03 thống nhất; liên kết UC-05 ↔ WF-03 đã rà. TV2 còn câu hỏi về chống gửi trùng, không còn yêu cầu API sửa sai. |
| Xem Dashboard | NAV 1.097,00 USD, tiền mặt 737,00 USD, lãi đã thực hiện lũy kế +38,20 USD, lãi chưa thực hiện +58,80 USD tại 2026-10-15; nguồn `fixture`. | Wireframe nêu `as_of`, `period`, `price_source`, đơn vị, trạng thái, giá thiếu và giới hạn của dữ liệu mẫu. |
| Dữ liệu chưa đủ | `0%` hợp lệ hiển thị `0,00%`; `null` hiển thị **—** kèm lý do; giá thiếu có mã và ngày; hết phiên thì xóa dữ liệu riêng tư trên màn hình. | WF-01/WF-04 có ví dụ trạng thái và hành vi tương ứng. |

**Trạng thái:** **Chờ kiểm tra** · TV3 tiếp tục kiểm tra T01 ở vai trò `QA_TESTER`, đi qua các bước trên bằng demo và đối chiếu với phép tính T03.

[Dữ liệu kế toán mô phỏng](../../backend/tests/fixtures/accounting_basic.json) · [Wireframe và dữ liệu hiển thị](wireframe.md)
