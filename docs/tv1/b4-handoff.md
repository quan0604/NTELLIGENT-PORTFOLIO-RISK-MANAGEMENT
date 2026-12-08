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
| `playwright test --list` | PASS | V1: 14 tests/3 files. V2: 45 tests/12 files = 37 cũ + 8 B4. |
| V1 HTTPS | PASS, prior head | 14/14 trên dữ liệu riêng; lần cuối chạy ở `47a790dfff59c426e887fc568230a258592a2d16`, với `VITE_UI_V2=false`. |
| V2 hồi quy đã có | PASS, prior head | 37/37, chạy theo nhóm ở `47a790dfff59c426e887fc568230a258592a2d16`; cần chạy lại trên head sau khi đồng bộ TV2. |
| B4 HTTPS stub | PARTIAL PASS | Ở head có thay đổi fixture: FX-3 đủ dữ liệu 1/1 và FX-3 thiếu dữ liệu gốc 1/1. B4 còn lại 6 ca và hồi quy toàn bộ sẽ chạy lại sau khi TV2 vào `main`. |
| CI PR #85 | Theo dõi trên PR | Ghi SHA head và liên kết CI của head mới trong phần mô tả Draft PR sau khi push. |

Sau delta fixture, đã chạy lại `npm ci`, `npm test`, build v1/v2, offline check và E2E typecheck; hai ca FX-3 (đủ dữ liệu và thiếu dữ liệu gốc) cũng PASS trên stack HTTPS. Hồi quy v1 14/14 và v2 cũ 37/37 hiện có bằng chứng ở head trước `47a790dfff59c426e887fc568230a258592a2d16`; cần chạy lại trên head cuối sau khi TV2 vào `main`. Delta này chỉ thêm fixture/ca E2E và hồ sơ evidence, không đổi mã ứng dụng.

Trong lần hồi quy v2 đầu, gateway trả 429 do chạy dồn quá nhiều lượt đăng nhập; các file bị ảnh hưởng đã được chạy lại theo nhóm sau khi khởi động lại gateway cô lập. FX-1 ban đầu cũng bắt gặp giá demo cũ ở đúng ngày fixture; seeder B1 giờ cập nhật chính xác các ngày fixture đã khai báo, và nhóm FX-1/2/3 + cùng symbol hai sàn chạy PASS 4/4.

## Kết quả cổng nghiệm thu theo spec

| Cổng | Kết quả | Ghi chú |
|---|---|---|
| FX-3: tạo job, đúng danh mục/kỳ, tải PDF/XLSX và SHA | PASS | Ca gốc thiếu dữ liệu và ca fixture đủ dữ liệu đều tạo qua UI, `queued` → `done`; SHA/kích thước khớp API. |
| FX-3: xử lý thiếu dữ liệu | PASS | Ca gốc giữ nguyên: không đủ FX/giá ở 30/11; API và PDF/XLSX hiện đúng trạng thái thiếu, không đổi thành 0. |
| FX-3: NAV/TWR/phân bổ và ô số cuối tháng có dữ liệu | PASS | Fixture riêng 20 phiên; đối chiếu đủ 30 ô số PDF/XLSX với valuation, performance, risk, benchmark, allocation và transaction API. |
| FX-3: metadata nguồn giá / dữ liệu mô phỏng | BLOCKED | Báo cáo ca gốc ghi `không có`/`Không` dù dữ liệu API cùng kỳ đã dùng fixture. Ca full-coverage mới đúng `fixture`/`Có`; quy tắc tổng hợp vẫn cần Leader/DO TV2 chốt. |
| FX-8: mặc định tắt, PATCH, DB sau reload | PASS | Server/DB xác nhận đã lưu bật. |
| FX-8: khôi phục cờ đã lưu trong UI sau reload | BLOCKED | Chưa có endpoint đọc; `GET /api/v1/profile` là 405, `/auth/me` không trả cờ. |
| FX-8: summary, disclaimer, facts, quota, feedback, news | PASS | API thật với provider stub; tab keyboard cũng được kiểm. |
| Lỗi / stale response / polling | PASS | Một số lỗi dùng phản hồi Playwright kiểm soát; phần API thật và kiểm soát được tách rõ trong bảng ca lỗi. |
| Hồi quy UI | PENDING | V1 14/14 và v2 cũ 37/37 đã pass trên head trước delta; chạy lại toàn bộ trên head đã đồng bộ TV2. |

## FX-3 · Báo cáo tháng

### Ca FX-3 gốc · thiếu dữ liệu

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

Trong ca thiếu dữ liệu gốc, risk/allocation và các tỷ lệ benchmark không có giá trị số để so; trạng thái thiếu được giữ nguyên. Ca full-coverage có bảng đối chiếu riêng bên trên. Không diễn giải ô trống thành 0.

Giá trị tham khảo giữa kỳ, không phải NAV cuối tháng: API định giá 11/02 là 254,000,000 VND; 11/03 là 271,950,000 VND, lãi chưa thực hiện 17,950,000 (giá 12,950,000; FX vị thế 2,500,000; FX tiền mặt 2,500,000); TWR đến 11/03 là 7.07%.

| Tệp | Job | API `file_sha256` | SHA-256 tệp tải | Kích thước | Kết quả |
|---|---|---|---|---:|---|
| [fx3-month-pdf.pdf](b4-evidence/fx3-month-pdf.pdf) | `1107ea40-73e1-4d1b-81f7-f9ab458d5d1d` | `556b89b24d760f0c6d7dfb89f12a2ae93b07298344d1fb83225835ee6f40720e` | Trùng API | 50,058 bytes | PASS |
| [fx3-month-xlsx.xlsx](b4-evidence/fx3-month-xlsx.xlsx) | `75baf9d1-be3a-4e35-8370-83c32b840109` | `353887fb80f43b4b6980fc13ac88e448d20876c824fb5a21ee9386b3c0046382` | Trùng API | 8,909 bytes | PASS |

Ca gốc xử lý thiếu dữ liệu đúng; fixture riêng full-coverage đã bổ sung đối chiếu NAV/TWR/phân bổ cuối tháng PASS. Metadata trong báo cáo ca gốc vẫn **BLOCKED** vì PDF/XLSX ghi “Nguồn giá: không có” và “Dữ liệu mô phỏng: Không” trong khi hiệu suất API trả `fixture`/`true`; ca full-coverage có metadata khớp API. Cổng FX-3 tổng thể còn BLOCKED theo quy tắc metadata cần Leader/DO TV2 chốt.

### Ca FX-3 full-coverage · fixture riêng

Seeder [provision-b4-fx3-full.py](../../frontend/e2e/provision-b4-fx3-full.py) dùng `XYZ/XNAS`, giữ nguyên asset/giá `XYZ/XNYS` của ca gốc và B1. Vì bảng tỷ giá là dùng chung trong DB, ca chỉ chạy trên stack B4 HTTPS riêng; Playwright cấu hình `workers=1`. Seeder từ chối ghi đè giá XYZ/XNAS đã có trong các ngày fixture và từ chối các tỷ giá xung đột. Có đủ 20 phiên XNYS tháng 11: 02–06, 09–13, 16–20, 23–25, 27 và 30/11; 26/11 là Thanksgiving. Giá: 02/11=100 USD; 03–10/11=110 USD; 11–30/11=120 USD. USD/VND: 02/11=25.400 (dòng B1 giữ nguyên); 03/11=25.900 (dòng B1 giữ nguyên); 04–30/11 ở các phiên giao dịch=25.900. Tất cả dòng fixture có `is_simulated=true`. Ba giao dịch 02/11: nạp 254.000.000 VND; đổi 254.000.000 VND sang 10.000 USD ở 25.400; mua 50 XYZ ở 100 USD.

Ca mới chạy qua UI và worker thật: POST PDF/XLSX trả `202`, trạng thái ban đầu `queued`, sau worker là `done`; tải hai tệp từ UI. Đối chiếu toàn bộ 30 ô số trong XLSX/PDF với API cùng danh mục, kỳ và ngày chốt, gồm NAV, TWR, cash, P/L, risk, benchmark observations, cả bốn chiều phân bổ và giao dịch. Snapshot API, bảng chi tiết, PDF, XLSX, job IDs và SHA nằm trong [fx3-full-month-reconciliation.md](b4-evidence/fx3-full-month-reconciliation.md), [fx3-full-month-api.json](b4-evidence/fx3-full-month-api.json), [fx3-full-month-pdf.pdf](b4-evidence/fx3-full-month-pdf.pdf) và [fx3-full-month-xlsx.xlsx](b4-evidence/fx3-full-month-xlsx.xlsx).

Kiểm tra sau cleanup xác nhận ca cũ vẫn thiếu FX: USD/VND còn đúng hai dòng 02/11=25.400 và 03/11=25.900; `XYZ/XNYS` giữ 8 giá; không còn giá test `XYZ/XNAS`. Ca FX-3 gốc chạy lại trên stack HTTPS **PASS 1/1**.

## FX-8 · Trợ lý stub

Snapshot API đã lược thông tin tài khoản: [fx8-api.json](b4-evidence/fx8-api.json).

| Ca | Kết quả |
|---|---|
| Mặc định tắt | PASS; DB ban đầu `assistant_enabled=false`; Tin tức nhận `403 assistant_disabled`. |
| PATCH bật | PASS; `PATCH /api/v1/profile` với `assistant_enabled=true` trả 200; DB vẫn `true` sau reload. |
| Khôi phục trạng thái khi mở lại Hồ sơ | **BLOCKED theo hợp đồng**; `GET /api/v1/profile` trả `405 Method Not Allowed`; `/auth/me` không có trường `assistant_enabled`. UI vì thế ghi “Trạng thái đã lưu chưa được tải từ máy chủ” và không tự khẳng định trạng thái bật. Xem yêu cầu chuyển Leader/DO TV2 bên dưới. |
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

### Ca dữ liệu thiếu FX-3 gốc (PASS)

- Request: `GET /api/v1/portfolios/{portfolio_id}/valuation?as_of=2026-11-30` → HTTP 200, `data_status=missing_fx`, `missing_fx=[{base:"USD",quote:"VND",date:"2026-11-30"}]`, `missing_prices=[{symbol:"XYZ",date:"2026-11-30"}]`, `nav=null`.
- Request: `GET /api/v1/portfolios/{portfolio_id}/performance?as_of=2026-11-30&period=1M` → `data_status=missing_fx`, `twr.value=null`, `net_cash_flow_total=254000000`.
- Đây là ca kiểm tra trạng thái thiếu dữ liệu, không còn là blocker coverage: fixture full-coverage riêng đã chứng minh các số cuối tháng khi có đủ dữ liệu. Tệp API đã lược thông tin cá nhân: [fx3-month-api.json](b4-evidence/fx3-month-api.json).

### Metadata nguồn giá và mô phỏng trong báo cáo không khớp API

- Các request thật `GET /api/v1/portfolios/{portfolio_id}/valuation?as_of=2026-11-02` và `...?as_of=2026-11-03` trả `price_source="fixture"`, `is_simulated=true`. `GET /api/v1/portfolios/{portfolio_id}/performance?as_of=2026-11-30&period=1M` cũng trả `price_source="fixture"`, `is_simulated=true`.
- Hai job của ca thiếu dữ liệu gốc, định dạng PDF và XLSX, kết thúc `done`; tệp ghi `Nguồn giá: không có` và `Dữ liệu mô phỏng: Không`. Snapshot cùng kỳ còn cho thấy performance có `price_source="fixture"`, `is_simulated=true`. Báo cáo full-coverage mới hiển thị `fixture`/`Có` đúng API.
- Ảnh hưởng: metadata khi dữ liệu đầu kỳ/cuối kỳ không đồng nhất vẫn chưa được nghiệm thu; quy tắc tổng hợp `price_source`/`is_simulated` cần Leader/DO TV2 chốt. TV1 không sửa backend. Đây là blocker metadata duy nhất của FX-3: **BLOCKED**.
- Request/response đã lược danh tính trong [fx3-month-api.json](b4-evidence/fx3-month-api.json); tải xuống được kiểm theo SHA-256 và kích thước ghi trong bảng trên. Nền kiểm tra `05be462ffe2ddfa4b65a85c793d08ba6a0b93549`.

### Ranh giới ngày UTC/New York từng làm analytics 422

Trong khoảng trước 05:00 UTC ngày 2026-12-08, backend định ngày mặc định theo UTC là `2026-12-08` trong khi kiểm tra `as_of` theo ngày New York `2026-12-07`. Quan sát được: GET valuation mặc định trả 200; GET `/api/v1/portfolios/{id}/performance?period=1M&as_of=2026-12-08` và GET `/api/v1/portfolios/{id}/allocation?dimension=symbol&as_of=2026-12-08` trả 422 `validation_error`, `field=as_of`, `code=in_future`, thông báo ngày chốt không được sau hôm nay theo giờ New York. Sau khi New York chuyển sang 12/08, 37/37 hồi quy v2 cuối cùng PASS. Không đổi backend trong nhánh này; QA nên chọn ngày chốt được backend chấp nhận nếu chạy lại trước ranh giới ngày.

## Quyết định bàn giao

Draft PR #85 vẫn ở trạng thái Draft. FX-3 ca thiếu dữ liệu và ca đủ dữ liệu đều có bằng chứng; 30 ô số PDF/XLSX của ca đủ dữ liệu đã khớp API và SHA. Còn đúng hai mục BLOCKED: metadata nguồn giá/mô phỏng ở ca thiếu dữ liệu và đọc lại consent trợ lý đã lưu sau reload. Sau khi TV2 đưa endpoint đọc trạng thái vào `main`, đồng bộ PR #85, kiểm A bật → reload → tắt → reload rồi đổi sang B; tái tạo báo cáo; chạy FX-8 stub, đủ 8 ca B4 và toàn bộ hồi quy trên head cuối. Khi đó mới bàn giao QA_TESTER độc lập. Chưa merge.
