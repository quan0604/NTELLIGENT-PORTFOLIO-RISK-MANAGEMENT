# T19 · Đặc tả yêu cầu, Use Case và sơ đồ

**Đầu vào T19.** [Ứng viên G5 iprm-submission-71b66e0.zip](https://chatgpt.com/library?file_id=libfile_6ee07820881081918b7dc020e61a25d2&account_id=personal), `VERSION` commit `71b66e0f3cfff3e1599c7bd8665b5d219cc9d377`, SHA-256 `f835362e48e55fbd076a330325ffe58a779fe8a0331619c725e2377779eae3bd`. Manifest 355/355 tệp và 2/2 checksum khớp.
**Ứng viên G5.** Leader chấp nhận build sạch: exit 0 sau 88 giây, 5/5 dịch vụ healthy, migrate exit 0 tại `0005_login_attempts`. TV1 xác nhận HTTPS 200 trên máy dựng. **T19-QAC-1** chờ seed và diễn tập đủ ba vai.

**Bằng chứng thực nghiệm.** Gói G4 do Leader xác nhận: `iprm-submission-8eee6c1.zip` (341 tệp) — SHA-256
`f73f1aefc0c4752457db8308de9d00e10d7024d5e9ba4734b80602ecda0a77ed`, manifest `6cb52dde…a36e0b`,
`VERSION` commit `8eee6c142d688fad0991d1be9f4cdbed46e45aee`, cây `d12c39ab…a93a`.
**T21 nguồn** `326265dac9c0e3f7a8587090cb8570a950cbce6c`. **T21-QAC-1 PASS kỹ thuật có ghi chú** trên SHA phát hành này theo [verdict DO TV2](https://chatgpt.com/library?file_id=libfile_b2a81574aa888191a950db23c9119dd3&account_id=personal). Lượt QA độc lập vòng 2 đạt tại `c53b20fda39c3604eff403772ff39a0bacc26f8b`.
**T18** `tv3/t18-doi-chieu @ 804181421ff6d20d90cb88f35bedc5c3f9e61309` (đối chiếu bốn lớp, đã nghiệm thu).
Tài liệu này thay các nhãn chờ của bản nháp `4c58306`; mọi số liệu đều kèm nguồn, `as_of` và kỳ tính.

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

**Ngoài phạm vi.** Giao dịch thật, kết nối môi giới, đa tiền tệ, quyền chọn/phái sinh, tự động gợi ý phân bổ, ứng dụng di
động riêng và phân quyền nhiều cấp. Bản demo dùng dữ liệu giá mô phỏng có gắn nhãn nguồn và cờ `is_simulated`.

## 2. Yêu cầu chức năng và bằng chứng nghiệm thu

| Mã | Yêu cầu và luồng thay thế | Điểm kiểm trên gói G4 | Bằng chứng |
|---|---|---|---|
| UC-01 | Đăng ký bằng email và mật khẩu hợp lệ; báo lỗi cạnh trường, báo email trùng; sau 201 đăng nhập riêng. | Tạo tài khoản mới, phiên chỉ mở sau đăng nhập, thông báo lỗi đúng trường | Playwright `access.e2e.ts` 2/2; ảnh `g4-admin-chan-da-che.png` |
| UC-02 | Đăng nhập, khôi phục phiên khi tải lại, đăng xuất; phiên hết hạn xóa dữ liệu riêng tư; đăng nhập sai bị giới hạn kèm thời gian chờ | Phiên hợp lệ tải lại được; đăng xuất trả 401 ở `/auth/me`; 429 có `retry_after_seconds` | T16 14/14 trên G4 (hai lượt); biên bản T20-QAC-1 |
| UC-03 | Xem và lưu sáu trường hồ sơ rủi ro; hồ sơ chưa thiết lập mở form trống; phân loại do máy chủ tính, chỉ tham khảo | Lưu rồi mở lại; thông báo khi trường ngoài miền | API `/profile/risk` trên G4; test backend |
| UC-04 | Tạo, sửa, liệt kê, mở danh mục USD thuộc tài khoản; trạng thái trống hướng dẫn thao tác | Tài khoản khác nhận 404; tên trùng; tải lại | Playwright `portfolio.e2e.ts` 4/4 |
| UC-05 | Ghi nạp, rút, mua, bán, phí, cổ tức; mua/bán theo phiên XNYS; phát lại sổ, từ chối số dư âm; gửi lại cùng khóa chỉ ghi một dòng | Lịch sử, tiền mặt, số cổ phần, giá vốn; 409 `shortfall`; replay `Idempotent-Replayed: true` | Playwright ca gửi lại; T18 TX-01 12 giao dịch + replay cùng ID |
| UC-06 | Dashboard: nắm giữ, NAV, lãi/lỗ, TWR, phân bổ; chọn kỳ; hiện `as_of`, nguồn giá và lỗi dữ liệu | UI khớp API cùng danh mục, `as_of`, kỳ; tải lại | **G4 19/10**: UI NAV **1.018,00 USD**, TWR **+1,80%**, AAPL **51,08%**, tiền mặt **48,92%** = API `1018.00 / 1.80 / 51.08 / 48.92`; **15/10**: `1003.00 / 0.30 / 50.35 / 49.65` |
| UC-07 | Rủi ro danh mục: Volatility, Sharpe, MDD, tập trung vốn theo mã/ngành, heatmap Pearson; “—” kèm lý do | UI khớp `getRisk` cùng kỳ, `as_of`; đủ mẫu, lịch sử ngắn, thiếu giá, NAV 0, 21 mã | **G4**: Risk 15/10 (kỳ ALL 13–19/10) MDD **0,50%**, Volatility/Sharpe **—** (2 quan sát); Risk 21 mã: *Hiển thị 20 / 21 mã*, ngành **Chưa phân loại** 4,76%. **T18 IMP** 104/104 phép; **QA S2** 219/219 engine, 219/219 API, 63/63 ô UI; **QA S3** 11/11 engine, 11/11 API, 18/18 ô Risk UI (GAP-CHOT `as_of=2026-10-05`) |
| UC-08 | Quản trị: tài khoản, nhật ký vận hành, trạng thái đồng bộ; API quản trị tách dữ liệu tài chính | Admin thấy ba vùng; người dùng thường bị chặn; tải lại `/admin` | Ảnh `g4-admin-da-che.png` (30 sự kiện, 2 tài khoản, trạng thái đồng bộ), `g4-admin-chan-da-che.png` |

## 3. Yêu cầu phi chức năng và số đo

| Mã | Yêu cầu | Số đo trên G4 | Nguồn |
|---|---|---|---|
| NF-01 | Trang đầu và Dashboard mở trong thời gian chấp nhận được trên máy demo | Đo qua HTTP trên stack QA (xem NF-02) | T18/T20 |
| NF-02 | Truy vấn phân tích trên danh mục mẫu (500 giao dịch × 1.260 phiên, 3 mã) không vượt ngưỡng QĐ-9/T12-R1 | **IMP:** engine trung vị **7,158995 s**, HTTP **18,586347 s**. **QA độc lập:** engine **6,346352 s** (ngưỡng ≤ 20 s), HTTP **17,319476 s** | T18-IMP-5 lượt 2, T18-QAC-1 mục 12 |
| NF-03 | Argon2id, phiên lưu SHA-256, cookie `HttpOnly`/`SameSite=Lax`, CSRF cho yêu cầu ghi | `kiem-tra-bao-mat.ps1` 34/34, exit 0; thiếu CSRF trả 403 `csrf_failed` | T20-QAC-1 |
| NF-04 | Lỗi API có `code`, `message`, `details`, `request_id` | Ca lỗi Playwright và ảnh đã che | T16 |
| NF-05 | Bản đóng gói 5/5 dịch vụ healthy qua HTTPS loopback | 5/5 healthy ở cả hai lượt T16 và lượt chụp ảnh T19 | T16, T19 |
| NF-06 | Bằng chứng che cookie, CSRF, mật khẩu, khóa | `sanitize-traces.ps1` (đã sửa hồi quy `303e48d`) + quét 0 phát hiện | T16-IMP-3/4 |

## 4. Quy tắc nghiệp vụ và quy ước số (đồng bộ T21)

- **Ngày chốt `as_of`.** Ngày tường minh nằm trong phiên XNYS được giữ nguyên, kể cả khi thiếu giá; ngày ngoài phiên lùi
  về phiên trước; bỏ trống dùng phiên mới nhất có giá. Ngày chốt của bảng nắm giữ theo ngữ nghĩa riêng của sổ giao dịch.
- **Kỳ hiệu lực.** `1M`, `3M`, `6M`, `YTD`, `1Y`, `ALL`; `period.start = max(đầu kỳ theo lịch, ngày giao dịch đầu)`,
  `period.end = as_of`; sổ chưa có giao dịch thì `start = end = as_of` (T21 mục 7).
- **Làm tròn.** API trả chuỗi đã làm tròn một lần (ROUND_HALF_UP) tới hai chữ số; phần trăm nhân 100 trước khi làm tròn;
  Sharpe và Pearson là tỷ số. UI hiển thị dấu phẩy thập phân, hậu tố `%` cho đơn vị phần trăm, **—** khi chưa xác định.
- **Công thức (T21 mục 3–6).** TWR nối tiếp lợi suất từng phiên có dòng tiền cuối ngày; Volatility = độ lệch chuẩn mẫu ×
  √252; Sharpe = trung bình/độ lệch chuẩn × √252 với lãi suất phi rủi ro 0; MDD lấy từ chuỗi chỉ số TWR (đỉnh lũy kế);
  Pearson theo cặp lợi suất đồng thời, tối thiểu 20 cặp.
- **Trạng thái và lý do.** `data_status`: `ok`, `missing_prices`, `no_data`; `reason`: `insufficient_observations`,
  `zero_variance`, `missing_prices`, `no_nav_baseline`, `no_positions`, `no_transactions`.
- **Thiếu giá.** Hợp ba nguồn (định giá, chỉ số, ô tương quan), bỏ trùng, sắp theo ngày rồi mã; UI nêu số cặp và từng cặp
  mã·phiên; ô tương quan hiện **—** kèm “Thiếu mẫu”. Kết quả không dùng giá sau `as_of` (T21 mục 7, ví dụ chọn 05/10).
- **Ghi giao dịch.** Mất phản hồi thì hiện trạng thái chưa xác nhận, cho tải lại sổ và gửi lại **cùng khóa + cùng nội dung**;
  `shortfall` của `insufficient_cash` tính bằng USD, của `insufficient_quantity` bằng số cổ phần.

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
| Điều kiện trước | Danh mục tồn tại và thuộc người dùng; phiên hiệu lực; có CSRF token. |
| Luồng chính | Chọn loại, nhập ngày và dữ liệu → kiểm tra biểu mẫu → gửi kèm khóa gửi lại → API xác thực, kiểm CSRF, phát lại sổ → ghi dòng mới với `sequence` tăng → UI tải lại lịch sử, tiền mặt, nắm giữ. |
| Luồng thay thế | Biểu mẫu sai: lỗi cạnh trường, không gửi. Ngày ngoài phiên: 422 `non_trading_session`. Thiếu tiền/cổ phần: 409 kèm `shortfall`. Phiên hết hạn: 401 và yêu cầu đăng nhập lại. Mất phản hồi: hiện trạng thái chưa xác nhận, cho tải lại và gửi lại cùng yêu cầu. |
| Điều kiện sau | Sổ thêm tối đa một dòng; `last_sequence` tăng; số dư và nắm giữ khớp phát lại. |
| Bằng chứng | Playwright 4/4 trên G4; T18 TX-01 (12 giao dịch, 12 replay cùng ID, cash 8.148,60). |

### 5.2. Đặc tả UC-07 · Xem rủi ro và heatmap

| Mục | Nội dung |
|---|---|
| Tác nhân | Người dùng đã đăng nhập, sở hữu danh mục. |
| Điều kiện trước | Danh mục tồn tại; sổ giao dịch và giá đã có trong kho; phiên hiệu lực. |
| Luồng chính | Mở từ **Xem rủi ro** ở chi tiết danh mục hoặc Dashboard → `/portfolios/<id>/risk` gọi `getRisk` với kỳ và `as_of` → hiện ba thẻ chỉ số, tập trung vốn, heatmap, danh sách thiếu giá → đổi kỳ hoặc ngày chốt rồi xem lại. |
| Luồng thay thế | Chưa có giao dịch: `no_data` + lý do. Lịch sử ngắn: **—** kèm “Chưa đủ 20 quan sát hợp lệ.”. Thiếu giá: **—** kèm lý do và danh sách cặp; ô tương quan “Thiếu mẫu”. Phương sai 0: Sharpe `undefined`. NAV bằng 0: hai bảng rỗng, tương quan `no_data`. Quá 20 mã: chỉ vẽ 20 mã và ghi *Hiển thị 20 / 21 mã đang nắm giữ*. |
| Điều kiện sau | Mọi giá trị trên màn hình khớp `getRisk` cùng kỳ và `as_of`; chế độ mẫu chỉ bật khi build với `VITE_DASHBOARD_DATA_SOURCE=sample`. |
| Bằng chứng | **G4**: Risk 15/10 và Risk 21 mã (ảnh `g4-risk-1510.png`, `g4-risk-21-ma.png`). **T18 IMP**: 104/104 phép (26/ca × 4 ca), 76/76 check engine/API. **QA S2**: 219/219 engine, 219/219 API, 63/63 ô UI + 15/15 trở lại FULL. **QA S3**: GAP-CHOT `risk?period=ALL&as_of=2026-10-05` HTTP 200, 11/11 engine, 11/11 API, 18/18 ô Risk UI. |

### 5.3. Đặc tả UC-08 · Khu vực quản trị

| Mục | Nội dung |
|---|---|
| Tác nhân | Quản trị viên; người dùng thường bị từ chối. |
| Điều kiện trước | Phiên hợp lệ; vai trò `admin`. |
| Luồng chính | Mở `/admin` → tải tài khoản, nhật ký vận hành, trạng thái đồng bộ và lượt đồng bộ → hiện ba vùng có bảng; tải lại vẫn ở `/admin`. |
| Luồng thay thế | Vai trò thường: giao diện hiện **Không có quyền truy cập**, API `/admin/users` trả 403. Phiên hết hạn: yêu cầu đăng nhập lại. |
| Điều kiện sau | Dữ liệu tài chính của người dùng không xuất hiện trong khu vực quản trị. |
| Bằng chứng | Ảnh `g4-admin-da-che.png` (2 tài khoản, 30 sự kiện, trạng thái đồng bộ `success`), `g4-admin-chan-da-che.png`; Playwright 2/2. |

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

### 6.2. Xem rủi ro danh mục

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
    N -->|Có| O["Danh sách cặp mã và phiên; bấm ô để xem chi tiết"]
    N -->|Không| P(["Đổi kỳ hoặc ngày chốt để xem lại"])
    O --> P
    L --> P
    S --> P
```

## 7. Truy vết yêu cầu → phép kiểm → bằng chứng

| Yêu cầu | Phép kiểm | Nguồn bằng chứng | Kết quả |
|---|---|---|---|
| UC-01, UC-02 | Playwright đăng ký/đăng nhập/đăng xuất; 401 sau đăng xuất | `access.e2e.ts` trên G4 | PASS 2/2 |
| UC-03 | API hồ sơ rủi ro, lỗi miền | Backend pytest + API G4 | PASS |
| UC-04 | Tạo/sửa danh mục, 404 quyền sở hữu | `portfolio.e2e.ts` | PASS 4/4 |
| UC-05 | Ghi, từ chối, replay | `portfolio.e2e.ts`; T18 TX-01 | PASS |
| UC-06 | Dashboard NAV/TWR/phân bổ khớp API cùng `as_of` | Ảnh + `ui-api.json` G4 | PASS |
| UC-07 | 8 ca rủi ro; bốn lớp T18; QA S2/S3 | `risk.e2e.ts`; T18 IMP + QA | PASS |
| UC-08 | Admin ba vùng; 403 với người thường | `access.e2e.ts`; ảnh G4 | PASS |
| NF-01–NF-02 | QĐ-9/T12-R1 (engine và HTTP đo riêng) | T18 IMP 7,158995 s / 18,586347 s; QA 6,346352 s / 17,319476 s | PASS |
| NF-03–NF-06 | Biên bản bảo mật, ảnh/trace đã khử | T20-QAC-1 34/34; quét 0 phát hiện | PASS |

## 8. Liên kết hướng dẫn và nguồn

Hướng dẫn chạy và thao tác: [Hướng dẫn sử dụng](../huong-dan-su-dung.md) — bảng dữ liệu mẫu (nạp 1.000,00 USD ngày
13/10/2026; mua 5 AAPL giá 100,00 USD, phí 2,00 USD ngày 14/10/2026), mục **Màn hình Rủi ro danh mục** với ảnh, cách
chạy Playwright trên stack HTTPS loopback và quy tắc khử bí mật. Ảnh trong tài liệu T19 chụp từ gói G4 ở hai mức
`1360×1000`: Dashboard chốt 19/10 (`g4-dashboard-1910.png`), Risk chốt 15/10 (`g4-risk-1510.png`), Risk 21 mã
(`g4-risk-21-ma.png`), quản trị (`g4-admin-da-che.png`) và chặn quản trị (`g4-admin-chan-da-che.png`).

Sơ đồ kỹ thuật ở [phụ lục sơ đồ](phu-luc-so-do-ky-thuat.md). Báo cáo, slide và kịch bản ở
[khung báo cáo và slide](khung-bao-cao-va-slide.md), [kịch bản bảo vệ](kich-ban-bao-ve.md).
