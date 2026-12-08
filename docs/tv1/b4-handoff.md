# TV1 B4 · T36 / G-UI5 — bàn giao QA

## Phạm vi và nền

- Nhánh: `tv1/g-ui5-bao-cao-ai`
- Nền thực tế: `origin/main` tại `05be462ffe2ddfa4b65a85c793d08ba6a0b93549`
- PR: Draft vào `main`; xem head SHA và CI trong metadata của PR.
- Chỉ thay đổi `frontend/**` và hồ sơ này dưới `docs/tv1/**`.
- V1 giữ mặc định. Stack B4 được kiểm bằng HTTPS `https://localhost:28843`, `VITE_UI_V2=true`, `IPRM_AI_PROVIDER=stub`. Stack hồi quy v1 riêng `iprm-tv1-b3-v1clean` dùng HTTPS `https://localhost:29743` và `VITE_UI_V2=false`.
- Đây là bằng chứng của agent IMPLEMENT. Chưa có verdict QA_TESTER độc lập; không merge.

## Kết quả kiểm tra

| Cổng | Kết quả | Bằng chứng |
|---|---|---|
| `npm ci` | PASS | Cài 75 gói; 0 lỗ hổng được npm báo. |
| `npm test` | PASS | 38 files, 344/344 tests. |
| `npm run build` | PASS | Build v1 mặc định. |
| `npm run build:v2` | PASS | Build v2. |
| `npm run check:offline` | PASS | 0 URL ngoài bị cấm trong HTML/CSS; các URL còn lại là chú thích hoặc chuỗi thư viện/namespace. |
| `npm run test:e2e:typecheck` | PASS | TypeScript E2E. |
| `playwright test --list` | PASS | V1: 14 tests/3 files. V2: 44 tests/12 files = 37 cũ + 7 B4. |
| V1 HTTPS | PASS | 14/14 trên dữ liệu riêng, frontend được dựng từ head hiện tại với `VITE_UI_V2=false`. |
| V2 hồi quy đã có | PASS | 37/37, chạy theo nhóm để tránh giới hạn đăng nhập 5 lần/phút của gateway. B3 5, B1/FX 4, B1 form 3, lựa chọn/T10 5, L4 4, L5 8, B2 5, L6 3. |
| B4 HTTPS stub | PASS | 7/7 trên bundle v2 mới nhất: FX-3, FX-8, bàn phím tab, đổi danh mục/loại phản hồi cũ, đổi phiên, lỗi báo cáo, polling, lỗi trợ lý. |

Trong lần hồi quy v2 đầu, gateway trả 429 do chạy dồn quá nhiều lượt đăng nhập; các file bị ảnh hưởng đã được chạy lại theo nhóm sau khi khởi động lại gateway cô lập. FX-1 ban đầu cũng bắt gặp giá demo cũ ở đúng ngày fixture; seeder B1 giờ cập nhật chính xác các ngày fixture đã khai báo, và nhóm FX-1/2/3 + cùng symbol hai sàn chạy PASS 4/4.

## Kết quả cổng nghiệm thu theo spec

| Cổng | Kết quả | Ghi chú |
|---|---|---|
| FX-3: tạo job, đúng danh mục/kỳ, polling, tải PDF/XLSX và SHA | PASS | Hai job thật qua UI, `queued` → `done`; hash và kích thước tải khớp API. |
| FX-3: đối chiếu giá trị số có dữ liệu | PASS | NAV mở kỳ, cash USD, realized P/L, cash flow, benchmark observation count và từng số trong ba giao dịch khớp API. |
| FX-3: NAV/TWR và giá trị phân bổ cuối tháng | SKIP/BLOCKED | Fixture thiếu giá XYZ và FX USD/VND đến 2026-11-30; các giá trị API là `null`. |
| FX-3: metadata nguồn giá / dữ liệu mô phỏng | FAIL/BLOCKED | PDF/XLSX ghi không có nguồn, không mô phỏng; API cho dữ liệu cùng kỳ có nguồn `fixture`, `is_simulated=true`. |
| FX-8: mặc định tắt, PATCH, DB sau reload | PASS | Server/DB xác nhận đã lưu bật. |
| FX-8: khôi phục cờ đã lưu trong UI sau reload | SKIP/BLOCKED | Chưa có endpoint đọc; `GET /api/v1/profile` là 405, `/auth/me` không trả cờ. |
| FX-8: summary, disclaimer, facts, quota, feedback, news | PASS | API thật với provider stub; tab keyboard cũng được kiểm. |
| Lỗi / stale response / polling | PASS | Một số lỗi dùng phản hồi Playwright kiểm soát; phần API thật và kiểm soát được tách rõ trong bảng ca lỗi. |
| Hồi quy UI | PASS | V1 14/14, v2 có sẵn 37/37, B4 7/7. |

## FX-3 · Báo cáo tháng

Ca dùng API thật trên stack HTTPS với dữ liệu fixture tổng hợp và worker báo cáo thật. Qua UI tạo PDF và XLSX cho danh mục `6badfbd5-ca3c-45a4-b8ce-d01c46e14d9d`, kỳ `2026-11-01`–`2026-11-30`. Cả hai POST nhận `202` với trạng thái ban đầu `queued`; GET job kết thúc `done`; tải tệp qua UI. Snapshot endpoint đã lược danh tính: [fx3-month-api.json](b4-evidence/fx3-month-api.json). Tôi trích PDF và XLSX để rà số liệu; PDF đã render hai trang và không thấy nội dung bị cắt hoặc chồng.

Các số trong báo cáo được đối chiếu theo ngày và đơn vị. “Không đủ dữ liệu” và ô trống là trạng thái thiếu, không quy thành số 0.

| Trường số trong báo cáo | Đơn vị / ngày | Giá trị API và nguồn | PDF | XLSX | Kết quả |
|---|---|---|---:|---:|---|
| NAV đầu kỳ | VND; kỳ bắt đầu 2026-11-01 | `GET valuation?as_of=2026-11-01` chuẩn hóa về ngày giao dịch trước `2026-10-30`, `nav=0` | 0 | 0 | PASS |
| NAV cuối kỳ | VND; 2026-11-30 | `GET valuation?as_of=2026-11-30`, `nav=null`, `data_status=missing_fx` | Chưa đủ dữ liệu | Chưa đủ dữ liệu | PASS trạng thái thiếu |
| Số dư tiền mặt | USD; 2026-11-30 | `valuation.cash_by_currency[USD].amount=5000.00` | 5,000.00 | 5,000 | PASS |
| Tiền mặt quy đổi | VND; 2026-11-30 | `valuation.cash_by_currency[USD].amount_base=null`; thiếu FX USD/VND | Chưa đủ dữ liệu: thiếu tỷ giá | Chưa đủ dữ liệu: thiếu tỷ giá | PASS trạng thái thiếu |
| Giá trị vị thế | VND; 2026-11-30 | `valuation.positions_value=null`; thiếu giá XYZ | Chưa đủ dữ liệu | Chưa đủ dữ liệu | PASS trạng thái thiếu |
| Lãi/lỗ đã thực hiện lũy kế | VND; 2026-11-30 | `valuation.realized_pnl=0` | 0 | 0 | PASS |
| Lãi/lỗ đã thực hiện trong kỳ | VND; 2026-11-01–30 | `valuation.realized_pnl=0`; transactions không có lệnh bán | 0.00 | 0 | PASS |
| Lãi/lỗ chưa thực hiện | VND; 2026-11-30 | `valuation.unrealized_pnl=null`; thiếu giá/FX | Chưa đủ dữ liệu | Chưa đủ dữ liệu | PASS trạng thái thiếu |
| TWR trong kỳ | %; 2026-11-01–30 | `performance.twr.value=null`, `status=missing_fx` | Chưa đủ dữ liệu | Chưa đủ dữ liệu | PASS trạng thái thiếu |
| Dòng tiền ròng trong kỳ | VND; 2026-11-01–30 | `performance.net_cash_flow_total=254000000` | 254,000,000 | 254,000,000 | PASS |
| Số cặp benchmark | cặp quan sát; 2026-11-30 | `GET benchmark?code=VNINDEX&period=1M&as_of=2026-11-30`: `status=insufficient_data`, `observations=0` | 0 | 0 | PASS |
| Nạp tiền: số tiền / phí / thuế | VND; 2026-11-02 | `transactions[deposit]`: `254000000 / 0 / 0` | 254,000,000 / 0 / 0 | 254,000,000 / 0 / 0 | PASS |
| Đổi VND sang USD: số tiền / phí / thuế | VND; 2026-11-02 | `transactions[fx_exchange]`: `254000000 / 0 / 0` | 254,000,000 / 0 / 0 | 254,000,000 / 0 / 0 | PASS |
| Mua XYZ: số lượng / giá / phí / thuế | cổ phiếu / USD trên cổ phiếu / USD / USD; 2026-11-02 | `transactions[buy]`: `50 / 100.00 / 0.00 / 0.00` | 50 / 100.00 / 0.00 / 0.00 | 50 / 100 / 0 / 0 | PASS; cùng giá trị số |

Các trường rủi ro (volatility, Sharpe, max drawdown), các tỷ lệ benchmark (TWR, lợi suất benchmark, excess return, beta, alpha, tracking error, information ratio) và giá trị/tỷ trọng của bốn bảng phân bổ không có ô số trong tệp: báo cáo hiển thị trạng thái không tính được hoặc ô trống. Benchmark API trả các tỷ lệ là `null`; định giá cuối tháng trả các giá trị phân bổ là `null` do thiếu giá/FX. Không diễn giải ô trống thành 0.

Giá trị tham khảo giữa kỳ, không phải NAV cuối tháng: API định giá 11/02 là 254,000,000 VND; 11/03 là 271,950,000 VND, lãi chưa thực hiện 17,950,000 (giá 12,950,000; FX vị thế 2,500,000; FX tiền mặt 2,500,000); TWR đến 11/03 là 7.07%.

| Tệp | Job | API `file_sha256` | SHA-256 tệp tải | Kích thước | Kết quả |
|---|---|---|---|---:|---|
| [fx3-month-pdf.pdf](b4-evidence/fx3-month-pdf.pdf) | `1107ea40-73e1-4d1b-81f7-f9ab458d5d1d` | `556b89b24d760f0c6d7dfb89f12a2ae93b07298344d1fb83225835ee6f40720e` | Trùng API | 50,058 bytes | PASS |
| [fx3-month-xlsx.xlsx](b4-evidence/fx3-month-xlsx.xlsx) | `75baf9d1-be3a-4e35-8370-83c32b840109` | `353887fb80f43b4b6980fc13ac88e448d20876c824fb5a21ee9386b3c0046382` | Trùng API | 8,909 bytes | PASS |

**Giới hạn nghiệm thu FX-3:** vòng đời job, kỳ/danh mục, các số còn khả dụng và SHA PASS. Đối chiếu đầy đủ cuối tháng là **SKIP/BLOCKED** vì fixture không có giá XYZ và FX USD/VND tới 11/30. Có thêm lỗi metadata cần Leader/DO TV2 xử lý: cả PDF và XLSX ghi “Nguồn giá: không có” và “Dữ liệu mô phỏng: Không”, trong khi các API định giá 11/02, 11/03 và hiệu suất tháng trả `price_source=fixture`, `is_simulated=true`. Vì vậy cổng FX-3 tổng thể chưa PASS, dù các số giao dịch đối chiếu được.

## FX-8 · Trợ lý stub

Snapshot API đã lược thông tin tài khoản: [fx8-api.json](b4-evidence/fx8-api.json).

| Ca | Kết quả |
|---|---|
| Mặc định tắt | PASS; DB ban đầu `assistant_enabled=false`; Tin tức nhận `403 assistant_disabled`. |
| PATCH bật | PASS; `PATCH /api/v1/profile` với `assistant_enabled=true` trả 200; DB vẫn `true` sau reload. |
| Khôi phục trạng thái khi mở lại Hồ sơ | **SKIP/BLOCKED theo hợp đồng**; `GET /api/v1/profile` trả `405 Method Not Allowed`; `/auth/me` không có trường `assistant_enabled`. UI vì thế ghi “Trạng thái đã lưu chưa được tải từ máy chủ” và không tự khẳng định trạng thái bật. Xem yêu cầu chuyển Leader/DO TV2 bên dưới. |
| Điều hướng bàn phím tab | PASS; `ArrowRight`/`ArrowLeft` chuyển lựa chọn và focus giữa Tóm tắt/Tin tức; Home/End được kiểm ở unit test. |
| Tóm tắt và dữ kiện | PASS; POST thật tới `/api/v1/portfolios/{portfolio_id}/assistant/summary` với `period=1M`, `as_of=2026-11-03`; `guard_status=ok`, 8 câu, 13 facts. Mỗi câu mở đúng `fact_ids`, và nhãn/giá trị/đơn vị/nguồn/ngày chốt được đối chiếu với facts trong cùng phản hồi. |
| Disclaimer | PASS; hiện nguyên văn trong panel đang xem: “Nội dung do trợ lý AI tạo từ số liệu của chính danh mục và tin tức tổng hợp, chỉ nhằm mô tả, không phải khuyến nghị hay tư vấn đầu tư. Số liệu có thể là dữ liệu mô phỏng. Hãy kiểm tra lại trước khi ra quyết định.” |
| Quota | PASS; GET `/api/v1/assistant/usage` sau summary cho `used=1`, `limit=20`, `remaining=19`, `usage_date=2026-12-08`; UI khớp. |
| Feedback | PASS; POST `/api/v1/assistant/feedback` trả accepted; body gắn `summary_id` hiện tại và rating `up`; UI báo đã ghi nhận. |
| Tin tức | PASS; 1 tin, nguồn `fixture`, link HTTPS hợp lệ `https://example.invalid/fixture/fx8-news`, `is_simulated=true`; UI hiện nguồn, link, nhãn mô phỏng. |

### Ca lỗi B4

| Ca | Nguồn phản hồi |
|---|---|
| Poll `queued → running → done`, `failed` | Phản hồi kiểm soát; vòng đời thật `queued → done` được kiểm qua FX-3. |
| Báo cáo 422 gắn trường và 429 khóa nút theo `Retry-After` | Phản hồi kiểm soát. |
| Trợ lý 429 `ai_quota_exceeded`, 503, 422 | Phản hồi kiểm soát. 429 trợ lý hiện thông báo hết lượt trong ngày, không dùng bộ đếm chờ của báo cáo. |
| Đổi danh mục khi News đang tải | News endpoint thật được giữ phản hồi bằng route kiểm thử; phản hồi cũ không ghi đè danh mục mới. |
| Lỗi lưu consent/đổi phiên | 503 được kiểm soát; PATCH thứ hai thật được giữ phản hồi đến sau khi đăng xuất/đổi tài khoản để xác nhận không ghi đè UI phiên mới. |

## Chuyển Leader / DO TV2

### Thiếu endpoint đọc consent trợ lý

- Tái hiện: tài khoản mới mặc định tắt → `PATCH /api/v1/profile` với body `{"assistant_enabled":true}` và CSRF → HTTP 200, phản hồi xác nhận `assistant_enabled=true` → tải lại và mở Hồ sơ → UI không thể đọc trạng thái; DB test vẫn giữ `true`.
- Request đọc: `GET /api/v1/profile` → HTTP `405 Method Not Allowed`. GET `/api/v1/auth/me` không trả `assistant_enabled`; OpenAPI hiện không khai báo route GET profile.
- Ảnh hưởng: ca FX-8 “trạng thái đã lưu sau reload” chưa thể nghiệm thu ở UI. Cần DO TV2 bổ sung GET trạng thái qua `/profile` hoặc đưa trường vào endpoint phiên, rồi QA kiểm lại bật → reload → mở Hồ sơ.
- Bí mật: tài khoản, CSRF, cookie và dữ liệu cá nhân đã loại khỏi snapshot. Nền kiểm tra là `05be462ffe2ddfa4b65a85c793d08ba6a0b93549`.

### Thiếu coverage dữ liệu cuối tháng FX-3

- Request: `GET /api/v1/portfolios/{portfolio_id}/valuation?as_of=2026-11-30` → HTTP 200, `data_status=missing_fx`, `missing_fx=[{base:"USD",quote:"VND",date:"2026-11-30"}]`, `missing_prices=[{symbol:"XYZ",date:"2026-11-30"}]`, `nav=null`.
- Request: `GET /api/v1/portfolios/{portfolio_id}/performance?as_of=2026-11-30&period=1M` → `data_status=missing_fx`, `twr.value=null`, `net_cash_flow_total=254000000`.
- Tệp evidence đã lược người dùng: [fx3-month-api.json](b4-evidence/fx3-month-api.json). Backend không lệch với frontend ở đây; fixture hiện tại không đủ ngày để chứng minh số cuối tháng.

### Metadata nguồn giá và mô phỏng trong báo cáo không khớp API

- Các request thật `GET /api/v1/portfolios/{portfolio_id}/valuation?as_of=2026-11-02` và `...?as_of=2026-11-03` trả `price_source="fixture"`, `is_simulated=true`. `GET /api/v1/portfolios/{portfolio_id}/performance?as_of=2026-11-30&period=1M` cũng trả `price_source="fixture"`, `is_simulated=true`.
- Hai job thật POST cho danh mục fixture, kỳ `2026-11-01`–`2026-11-30`, định dạng PDF và XLSX đều kết thúc `done`; tệp tải ghi `Nguồn giá: không có` và `Dữ liệu mô phỏng: Không`.
- Ảnh hưởng: metadata trong cả hai báo cáo mâu thuẫn với nguồn API đã dùng trong fixture và không được nghiệm thu là chính xác. Đây là lỗi tạo báo cáo phía backend. Chuyển Leader/DO TV2 xác nhận quy tắc tổng hợp `price_source`/`is_simulated` và sửa ở phía sở hữu; TV1 không sửa backend. FX-3 metadata validation hiện **FAIL/BLOCKED**.
- Request/response đã lược danh tính trong [fx3-month-api.json](b4-evidence/fx3-month-api.json); tải xuống được kiểm theo SHA-256 và kích thước ghi trong bảng trên. Nền kiểm tra `05be462ffe2ddfa4b65a85c793d08ba6a0b93549`.

### Ranh giới ngày UTC/New York từng làm analytics 422

Trong khoảng trước 05:00 UTC ngày 2026-12-08, backend định ngày mặc định theo UTC là `2026-12-08` trong khi kiểm tra `as_of` theo ngày New York `2026-12-07`. Quan sát được: GET valuation mặc định trả 200; GET `/api/v1/portfolios/{id}/performance?period=1M&as_of=2026-12-08` và GET `/api/v1/portfolios/{id}/allocation?dimension=symbol&as_of=2026-12-08` trả 422 `validation_error`, `field=as_of`, `code=in_future`, thông báo ngày chốt không được sau hôm nay theo giờ New York. Sau khi New York chuyển sang 12/08, 37/37 hồi quy v2 cuối cùng PASS. Không đổi backend trong nhánh này; QA nên chọn ngày chốt được backend chấp nhận nếu chạy lại trước ranh giới ngày.

## Quyết định bàn giao

Draft PR được gửi cho QA_TESTER độc lập nghiệm thu. FX-3 job/download/SHA và các ô số còn khả dụng đã được kiểm, nhưng cổng FX-3 tổng thể chưa PASS do metadata báo cáo mâu thuẫn với API và fixture thiếu coverage cuối tháng. FX-8 summary/usage/feedback/news và bàn phím tab có bằng chứng; khôi phục consent sau reload vẫn SKIP/BLOCKED do thiếu GET. Có thêm bằng chứng producer 14 ca v1, 37 ca hồi quy v2 và 7 ca B4. Chưa merge; chờ verdict QA độc lập, xử lý blocker hợp đồng/dữ liệu và CI chuẩn 6/6 trên cây tích hợp.
