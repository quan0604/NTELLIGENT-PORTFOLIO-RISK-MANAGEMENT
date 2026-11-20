# T19 · Đặc tả yêu cầu, Use Case và sơ đồ

**Mốc nền** `8eee6c142d688fad0991d1be9f4cdbed46e45aee` (main sau khi ghép T13 `d4cefcb494063b396ffb9ed7c529f5a1c1a4df8f`
và T16 `5cfc6691fc280d324b3b63eb6961ee185aa690fe`). Hồ sơ này kế thừa [SRS và Use Case T01](../srs-use-case.md),
[wireframe T01](../wireframe.md) và [hợp đồng OpenAPI](../../hop-dong/openapi.yaml); cập nhật theo sản phẩm đã ghép để
dùng cho báo cáo và bảo vệ.

**Quy ước đánh dấu.** Mọi hình, số liệu hoặc ảnh chưa lấy từ gói nộp cuối đều ghi rõ một trong hai nhãn:
`<chờ gói cuối>` (cần ảnh hoặc số từ ZIP do TV2 bàn giao) và `<chờ T18/T21>` (cần biên bản đối chiếu engine·API·UI
hoặc số đo của TV3). Không có nhãn khác được dùng trong bộ tài liệu T19.

## 1. Mục tiêu, phạm vi và tác nhân

Nhà đầu tư cá nhân khai báo hồ sơ chịu rủi ro, ghi lại giao dịch đã thực hiện và theo dõi kết quả của từng danh mục.
Bản cốt lõi hỗ trợ cổ phiếu Mỹ, ETF, ETF vàng và tiền mặt USD; định giá bằng giá đóng cửa theo phiên XNYS. Sổ giao dịch
chỉ thêm theo quyết định T01-01. Tài khoản quản trị theo dõi tài khoản, nhật ký vận hành và trạng thái đồng bộ giá.

| Tác nhân | Quyền và mục tiêu |
|---|---|
| Khách | Đăng ký hoặc đăng nhập. Đăng ký thành công đưa về màn hình đăng nhập. |
| Người dùng | Quản lý hồ sơ và danh mục của mình; ghi giao dịch; xem nắm giữ, hiệu suất, phân bổ và rủi ro danh mục. |
| Quản trị viên | Vào khu vực quản trị, đọc tài khoản, nhật ký, trạng thái và lượt đồng bộ. Không đọc dữ liệu tài chính của chủ danh mục. |
| Nguồn giá | Cung cấp giá theo mã và phiên khi đồng bộ. Luồng phân tích chỉ đọc giá đã lưu trong PostgreSQL. |

**Ngoài phạm vi.** Giao dịch thật, kết nối môi giới, đa tiền tệ, quyền chọn/phái sinh, tự động gợi ý phân bổ, mobile app
riêng và phân quyền nhiều cấp. Bản demo dùng dữ liệu giá mô phỏng có gắn nhãn nguồn.

## 2. Yêu cầu chức năng và điểm nghiệm thu

| Mã | Yêu cầu và luồng thay thế | Điểm cần kiểm trên gói cuối | Trạng thái bằng chứng |
|---|---|---|---|
| UC-01 | Đăng ký bằng email và mật khẩu hợp lệ. Báo lỗi cạnh trường, báo email trùng. Sau 201 người dùng đăng nhập riêng. | Tạo tài khoản mới; phiên chỉ mở sau đăng nhập; thông báo lỗi đúng trường. | <chờ gói cuối> |
| UC-02 | Đăng nhập, khôi phục phiên khi tải lại, đăng xuất. Phiên hết hạn xóa dữ liệu riêng tư và yêu cầu đăng nhập. Đăng nhập sai bị giới hạn, có thời gian chờ khi khóa. | Phiên hợp lệ tải lại được; phiên thu hồi bị từ chối; 429 có `retry_after_seconds`. | <chờ gói cuối> |
| UC-03 | Xem và lưu sáu trường hồ sơ rủi ro. Hồ sơ chưa thiết lập mở form trống. Phân loại do máy chủ tính, chỉ để tham khảo. | Lưu rồi mở lại; lỗi khi trường ngoài miền. | <chờ gói cuối> |
| UC-04 | Tạo, sửa, liệt kê, mở danh mục USD thuộc tài khoản. Danh mục trống hướng dẫn tạo hoặc thêm giao dịch. | Tài khoản khác nhận 404; trạng thái trống; tên trùng. | <chờ gói cuối> |
| UC-05 | Ghi nạp, rút, mua, bán, phí riêng, cổ tức. Mua/bán theo phiên XNYS. Sổ phát lại theo (ngày, thứ tự), từ chối số dư âm. Cùng khóa và cùng nội dung chỉ ghi một dòng. | Lịch sử, tiền mặt, số cổ phần, giá vốn sau mua/bán; dữ liệu giữ nguyên khi bị từ chối; replay trả 201 + `Idempotent-Replayed`. | <chờ gói cuối> |
| UC-06 | Dashboard: nắm giữ, NAV, lãi/lỗ, TWR, phân bổ; chọn kỳ; hiển thị `as_of`, nguồn giá và lỗi dữ liệu theo phản hồi. | UI khớp API cùng danh mục, ngày, kỳ; tải lại; danh mục trống; thiếu giá. | <chờ gói cuối> |
| UC-07 | Rủi ro danh mục (T13): Volatility, Sharpe, Maximum Drawdown, tập trung vốn theo mã/ngành, heatmap Pearson; thẻ và ô có lý do khi chưa tính được. | UI khớp `getRisk` cùng kỳ và `as_of`; đủ mẫu, lịch sử ngắn, thiếu giá, chỉ tiền mặt, NAV 0, 21 mã; “—” kèm lý do; ngành `unclassified` hiện **Chưa phân loại**. | <chờ gói cuối> · đối chiếu engine: <chờ T18/T21> |
| UC-08 | Quản trị: xem tài khoản, nhật ký vận hành, trạng thái đồng bộ và lượt đồng bộ; API quản trị tách khỏi dữ liệu tài chính của người dùng. | Admin thấy ba nhóm mục; người dùng thường bị chặn; API trả 403; tải lại đường dẫn `/admin`. | <chờ gói cuối> |

## 3. Yêu cầu phi chức năng

| Mã | Yêu cầu | Cách nghiệm thu |
|---|---|---|
| NF-01 | Trang đầu và Dashboard mở trong thời gian chấp nhận được trên máy demo (mục tiêu ≤ 2 s với dữ liệu mẫu). | Số đo P-01 trên gói cuối: <chờ T18/T21>. |
| NF-02 | Truy vấn phân tích trên danh mục mẫu không vượt ngưỡng đặt ra khi chạy tải nhẹ. | Số đo P-02/P-03: <chờ T18/T21>. |
| NF-03 | Mật khẩu băm Argon2id; phiên lưu SHA-256 của mã; cookie `HttpOnly`, `SameSite=Lax`, `Secure` khi chạy HTTPS; ghi có phiên phải có CSRF. | Biên bản kiểm bảo mật của T20-QAC-1: <chờ gói cuối>. |
| NF-04 | Mọi lỗi API có `code`, `message`, `details`, `request_id`; giao diện hiện `request_id` khi cần đối chiếu. | Ca lỗi trong Playwright và ảnh đã che: <chờ gói cuối>. |
| NF-05 | Bản đóng gói chạy HTTPS qua Nginx, chỉ công bố cổng loopback; frontend tĩnh gọi `/api`. | `docker compose` 5/5 dịch vụ healthy: <chờ T18/T21>. |
| NF-06 | Tài liệu và ảnh bằng chứng che cookie, CSRF, mật khẩu và khóa. | Rà ảnh/trace đã khử: <chờ gói cuối>. |

## 4. Quy tắc nghiệp vụ và quy ước số

- **Ngày chốt.** `as_of` tường minh nằm trong phiên XNYS được giữ nguyên, kể cả khi thiếu giá; ngày ngoài phiên lùi về
  phiên trước; bỏ trống thì dùng phiên mới nhất có giá. Ngày chốt của bảng nắm giữ theo ngữ nghĩa riêng của sổ giao dịch.
- **Kỳ tính.** `1M`, `3M`, `6M`, `YTD`, `1Y`, `ALL`; kỳ hiệu lực là `max(đầu kỳ theo lịch, ngày giao dịch đầu)`, và bằng
  `as_of` khi sổ chưa có giao dịch.
- **Hiển thị số.** USD và phần trăm hai chữ số thập phân; API đã quy đổi `unit=percent` sang điểm phần trăm; Sharpe và
  Pearson là tỷ số. Giá trị chưa xác định hiện **—** kèm lý do; số 0 hợp lệ vẫn hiện `0,00`.
- **Rủi ro.** Volatility và Sharpe dùng lợi suất TWR theo phiên, quy đổi 252 phiên, lãi suất phi rủi ro 0; cần tối thiểu
  20 quan sát. MDD lấy từ chuỗi chỉ số TWR. Pearson cần 20 cặp quan sát; phương sai bằng 0 trả `undefined`. Ma trận tối đa
  20 mã; `symbols_total` cho biết tổng số mã đang nắm.
- **Thiếu giá.** Danh sách thiếu giá gộp ba nguồn (định giá, chỉ số, ô tương quan), bỏ trùng, sắp theo ngày rồi mã; UI hiện
  số cặp và từng cặp mã·phiên; ô tương quan hiện **—** kèm “Thiếu mẫu”.
- **Ghi giao dịch.** Mất phản hồi thì hiện thông báo chưa xác nhận, cho tải lại sổ và gửi lại **cùng khóa + cùng nội dung**.
  `shortfall` của `insufficient_cash` tính bằng USD, của `insufficient_quantity` tính bằng số cổ phần.

## 5. Sơ đồ Use Case

```mermaid
flowchart LR
    Guest["Khách"] --- UC01(["UC-01 Đăng ký"])
    Guest --- UC02
    User["Người dùng"] --- UC02(["UC-02 Đăng nhập, đăng xuất"])
    User --- UC03(["UC-03 Cập nhật hồ sơ rủi ro"])
    User --- UC04(["UC-04 Quản lý danh mục"])
    User --- UC05(["UC-05 Ghi giao dịch và xem nắm giữ"])
    User --- UC06(["UC-06 Xem Dashboard"])
    User --- UC07(["UC-07 Xem rủi ro và heatmap"])
    Admin["Quản trị viên"] --- UC02
    Admin --- UC08(["UC-08 Xem khu vực quản trị"])
```

UC-03 đến UC-08 yêu cầu phiên hợp lệ. UC-04 đến UC-07 kiểm tra quyền sở hữu danh mục. UC-08 yêu cầu vai trò quản trị.

### 5.1. Đặc tả UC-05 · Ghi giao dịch

| Mục | Nội dung |
|---|---|
| Tác nhân | Người dùng đã đăng nhập, sở hữu danh mục. |
| Điều kiện trước | Danh mục tồn tại và thuộc người dùng; phiên còn hiệu lực; có CSRF token. |
| Luồng chính | Chọn loại, nhập ngày và dữ liệu → kiểm tra biểu mẫu → gửi kèm khóa gửi lại → API xác thực, kiểm CSRF, phát lại sổ → ghi dòng mới với `sequence` tăng → UI tải lại lịch sử, tiền mặt và nắm giữ. |
| Luồng thay thế | Biểu mẫu sai: lỗi cạnh trường, không gửi. Ngày ngoài phiên: 422 `non_trading_session`. Thiếu tiền/cổ phần: 409 kèm `shortfall`. Phiên hết hạn: 401 và yêu cầu đăng nhập lại. Mất phản hồi: hiện trạng thái chưa xác nhận, cho tải lại và gửi lại cùng yêu cầu. |
| Điều kiện sau | Sổ có thêm tối đa một dòng; `last_sequence` tăng; số dư và nắm giữ khớp phát lại; lỗi ghi nguyên nhân phù hợp. |
| Bằng chứng | Playwright giao dịch và ca gửi lại: <chờ gói cuối>. |

### 5.2. Đặc tả UC-07 · Xem rủi ro và heatmap (T13)

| Mục | Nội dung |
|---|---|
| Tác nhân | Người dùng đã đăng nhập, sở hữu danh mục. |
| Điều kiện trước | Danh mục tồn tại; sổ giao dịch và giá đã có trong kho; phiên còn hiệu lực. |
| Luồng chính | Mở từ **Xem rủi ro** ở chi tiết danh mục hoặc Dashboard → trang `/portfolios/<id>/risk` gọi `getRisk` với kỳ và `as_of` → hiện ba thẻ chỉ số, tập trung vốn, heatmap, danh sách thiếu giá → người dùng đổi kỳ hoặc ngày chốt và xem lại. |
| Luồng thay thế | Chưa có giao dịch: `no_data` + lý do. Lịch sử ngắn: thẻ chỉ số **—** kèm “Chưa đủ 20 quan sát hợp lệ.”. Thiếu giá: **—** kèm lý do và danh sách cặp mã·phiên; ô tương quan “Thiếu mẫu”. Phương sai 0: Sharpe `undefined`, ô “Phương sai 0”. NAV bằng 0: hai bảng tỷ trọng rỗng, tương quan `no_data`. Quá 20 mã: chỉ vẽ 20 mã lớn nhất, ghi *Hiển thị 20 / 21 mã đang nắm giữ*. Lỗi 404/422: thông báo lỗi, không có nút thử lại vô nghĩa. |
| Điều kiện sau | Mọi giá trị trên màn hình khớp phản hồi `getRisk` cùng kỳ và `as_of`; màn hình không gọi API khi chạy chế độ dữ liệu mẫu (chỉ bật bằng `VITE_DASHBOARD_DATA_SOURCE=sample`). |
| Bằng chứng | T16: 8 ca Playwright rủi ro, ảnh đã che và trace khử bí mật — <chờ gói cuối>; đối chiếu engine·API·UI — <chờ T18/T21>. |

### 5.3. Đặc tả UC-08 · Khu vực quản trị

| Mục | Nội dung |
|---|---|
| Tác nhân | Quản trị viên; người dùng thường bị từ chối. |
| Điều kiện trước | Phiên hợp lệ; vai trò `admin`. |
| Luồng chính | Mở `/admin` → tải tài khoản, nhật ký vận hành, trạng thái đồng bộ và lượt đồng bộ → hiện ba vùng có bảng; tải lại trang vẫn ở `/admin`. |
| Luồng thay thế | Vai trò thường: giao diện hiện **Không có quyền truy cập**, API `/admin/users` trả 403. Phiên hết hạn: yêu cầu đăng nhập lại. |
| Điều kiện sau | Dữ liệu tài chính của người dùng không xuất hiện trong khu vực quản trị. |
| Bằng chứng | Playwright quyền truy cập (2 ca) và ảnh đã che: <chờ gói cuối>. |

## 6. Sơ đồ hoạt động

### 6.1. Ghi giao dịch

```mermaid
flowchart TD
    Start(["Mở danh mục và chọn thêm giao dịch"]) --> Form["Chọn loại và nhập dữ liệu"]
    Form --> Valid{"Biểu mẫu hợp lệ?"}
    Valid -->|Chưa| Fields["Hiện lỗi theo trường"] --> Form
    Valid -->|Có| Submit["Gửi yêu cầu kèm khóa gửi lại"]
    Submit --> Session{"Phiên và quyền còn hợp lệ?"}
    Session -->|Phiên hết hạn| Login(["Yêu cầu đăng nhập lại"])
    Session -->|Không sở hữu| Back(["Báo không tìm thấy danh mục"])
    Session -->|Có| Result{"Kết quả ghi?"}
    Result -->|Từ chối theo hợp đồng| Fields
    Result -->|Lưu hoặc replay| Refresh["Tải lại lịch sử và nắm giữ"]
    Result -->|Không nhận được phản hồi| Reload["Tải lại lịch sử để xác nhận"]
    Reload --> Already{"Xác nhận đã ghi?"}
    Already -->|Có| Refresh
    Already -->|Chưa và chọn gửi lại| Retry["Giữ khóa và nội dung yêu cầu"] --> Submit
    Already -->|Người dùng dừng| Stop(["Giữ trạng thái chưa xác nhận"])
    Refresh --> Done(["Xem số dư và số lượng mới"])
```

### 6.2. Xem rủi ro danh mục (T13)

```mermaid
flowchart TD
    A(["Chọn Xem rủi ro ở danh mục hoặc Dashboard"]) --> B{"Chế độ dữ liệu?"}
    B -->|Mặc định: API thật| C["Gọi getRisk với kỳ và as_of"]
    B -->|VITE_DASHBOARD_DATA_SOURCE=sample| S["Đọc bộ ví dụ offline, hiện nhãn Dữ liệu mô phỏng"]
    C --> D{"Phản hồi?"}
    D -->|404 hoặc 422| E["Hiện lỗi API kèm request_id"]
    D -->|200| F["Hiện thẻ Volatility, Sharpe, MDD"]
    F --> G{"Có giá trị?"}
    G -->|Không| H["Hiện — kèm lý do: chưa đủ 20 quan sát, thiếu giá, phương sai 0, chưa có NAV gốc"]
    G -->|Có| I["Hiện số đã làm tròn hai chữ số"]
    I --> J["Tập trung vốn: vị thế lớn nhất, theo mã, theo ngành, tiền mặt"]
    H --> J
    J --> K{"Có vị thế?"}
    K -->|Không| L["Bảng rỗng kèm lý do NAV bằng 0 hoặc chưa có giao dịch"]
    K -->|Có| M["Heatmap Pearson: chú giải −1…1, ô — kèm lý do, giới hạn 20 mã"]
    M --> N{"Thiếu giá?"}
    N -->|Có| O["Danh sách cặp mã và phiên, bấm ô để xem chi tiết"]
    N -->|Không| P(["Đổi kỳ hoặc ngày chốt để xem lại"])
    O --> P
    L --> P
    S --> P
```

## 7. Truy vết yêu cầu → phép kiểm → bằng chứng

| Yêu cầu | Phép kiểm | Nguồn bằng chứng | Trạng thái |
|---|---|---|---|
| UC-01, UC-02 | Playwright đăng ký/đăng nhập/đăng xuất; 429 khi khóa | T16 `access.e2e.ts`, ảnh đã che | <chờ gói cuối> |
| UC-03 | Kiểm API hồ sơ rủi ro và lỗi miền | Bộ kiểm backend | <chờ gói cuối> |
| UC-04 | Tạo/sửa danh mục, 404 quyền sở hữu | Playwright + API | <chờ gói cuối> |
| UC-05 | Ghi/sửa lịch sử, 409, replay | `portfolio.e2e.ts` (4 ca) | <chờ gói cuối> |
| UC-06 | NAV, TWR, phân bổ khớp API cùng `as_of` | `portfolio.e2e.ts` + API | <chờ gói cuối> · <chờ T18/T21> |
| UC-07 | 8 ca rủi ro: đủ mẫu, ≥20 lợi suất, lịch sử ngắn, thiếu giá, NAV 0, 21 mã, lỗi 404 | `risk.e2e.ts` + trình tự API | <chờ gói cuối> · <chờ T18/T21> |
| UC-08 | Admin ba vùng; người dùng thường 403 | `access.e2e.ts` | <chờ gói cuối> |
| NF-01–NF-02 | P-01…P-03, cỡ mẫu, môi trường | T18/T21 | <chờ T18/T21> |
| NF-03–NF-06 | Biên bản bảo mật, ảnh/trace đã khử | T20-QAC-1 | <chờ gói cuối> |

## 8. Liên kết hướng dẫn sử dụng (T16)

Hướng dẫn chạy và thao tác đã chốt ở [Hướng dẫn sử dụng](../huong-dan-su-dung.md), gồm: luồng nhà đầu tư với bảng dữ
liệu mẫu (nạp 1.000,00 USD ngày 13/10/2026; mua 5 AAPL giá 100,00 USD, phí 2,00 USD ngày 14/10/2026; Dashboard chốt
19/10/2026 cho NAV 1.018,00 USD, TWR 1,80%, AAPL 51,08%, tiền mặt 48,92%), mục **Màn hình Rủi ro danh mục (T13)** với
năm ảnh minh họa, luồng quản trị, cách chạy Playwright trên stack HTTPS loopback riêng và quy tắc khử bí mật trong
trace. Ảnh trong hướng dẫn là ảnh của bản tích hợp T16; khi chốt gói cuối, thay bằng ảnh chụp đúng gói: <chờ gói cuối>.

Sơ đồ kỹ thuật dùng cho báo cáo nằm ở [phụ lục sơ đồ](phu-luc-so-do-ky-thuat.md). Khung báo cáo, slide và kịch bản bảo
vệ 12 phút ở [khung báo cáo và slide](khung-bao-cao-va-slide.md) và [kịch bản bảo vệ](kich-ban-bao-ve.md).
