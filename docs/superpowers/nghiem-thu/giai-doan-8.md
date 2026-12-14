# Biên bản nghiệm thu Giai đoạn 8 · Bàn biểu đồ IPRM v3

Ngày kiểm 14/12/2026 · Nhánh `v3/thi-truong` · Kiểm độc lập tại máy

**Đạt kiểm kỹ thuật tại máy trên `499073e`.** G8-01 đã đóng. Playwright v3 đạt 97/97 khi chạy lại toàn bộ. Timeout Ctrl+K ở màn kế thừa còn cần theo dõi. Biên bản ghi kết quả kỹ thuật tại máy. Chủ dự án đã xem bản thử và yêu cầu kiểm tổng, chưa cho phép push hoặc chuyển giai đoạn. Chưa tính kết quả CI của mốc trước cho Giai đoạn 8.

| Mốc | Giá trị |
|---|---|
| Sau Giai đoạn 7 | `5f7c25a6cb30426540ce957bdabdc7eaa68cfb1c` |
| Mốc sản phẩm | `88721d9b52376aadd4d5dc3db82aedd9f8520537` |
| Cha của HEAD | `e0346506e4d3f81266d7a536fbf07a41dc74687c` |
| Cây Git sản phẩm | `7e0aa1a42afcd79ccfcbaf2e533582d31d77f412` |
| Từ Giai đoạn 7 đến mốc sản phẩm | 25 commit, 82 tệp. `git diff --check 5f7c25a HEAD` không báo lỗi. |
| Trạng thái đầu lượt | Index trống. Ngoài index có biên bản Giai đoạn 6 và hai plan ngày 14/12 cho Task 30 và 30–31. Giữ nguyên cả ba, không tính vào cây sản phẩm. |

Căn cứ chính là [plan Giai đoạn 8](../plans/2026-12-12-giai-doan-8-chi-tiet.md), [plan realtime cho Task 27–31](../plans/2026-12-12-ban-bieu-do-realtime.md), [bản minh họa](../thiet-ke/iprm-v3-prototype.html) và [kiểm kê](../thiet-ke/chuan/kiem-ke.json). Các commit viết tắt dưới đây thuộc chuỗi từ mốc Giai đoạn 7 đến HEAD.

## Đối chiếu 12 task

| Task | Commit | Nội dung đã kiểm |
|---|---|---|
| 40 · Bàn trực tiếp | `19ea5be`, `83913fc`, `23328c6`, `3883993`, `6af6ade`, `663851a` | ChartEngine canvas TypeScript, khung giá và thời gian 74/26 px, bề rộng nến mặc định 9 trong khoảng 3–32, đà 0,925, zoom 0,22, giá 0,18. Kiểm phím điều hướng và zoom, ba kiểu biểu đồ, đổi mã nhanh 5 lần, tải lại lịch sử, SSE sai nguồn và phản hồi cũ, thu gọn và trạng thái thiếu dữ liệu. Spark dùng 24 giá đóng cửa 1h cùng nguồn. Hai commit cuối sửa bộ kiểm Uvicorn. |
| 41 · Cảnh báo | `93a5535` | Menu chuột phải 4 mục, Alt+A, gợi ý theo con trỏ hoặc giá cuối × 1,003, CSRF tạo/hủy, đường cảnh báo, polling 10 giây, làm mới khi giá cắt ngưỡng, cách ly phiên, thông báo và nhật ký. Bằng chứng Mailpit riêng ở dưới. |
| 42 · Chỉ báo | `c21e28a` | SMA 20/50/200, EMA 20, Bollinger, VWAP, RSI, MACD, Stochastic, ATR. Mặc định SMA 20/50 và RSI. Tối đa hai khung phụ, lưu lựa chọn theo người dùng. So SMA, EMA, RSI, MACD trên 300 nến với vector backend, kể cả vị trí null, dung sai 1e-6. |
| 43 · Script IPRM | `03f3bd0`, `c775cd8` | Ba mẫu, báo dòng lỗi và hàm không hỗ trợ, giới hạn 300 dòng và 32.768 byte UTF-8, chu kỳ nguyên 2–500, RSI sau khoảng thiếu, thoát ký tự HTML. Test 10 lượt chiến lược trên 1.500 nến yêu cầu mỗi lượt dưới 50 ms. |
| 44 · Lưu script | `7ae5d91`, `0197182`, `00cca1a`, `799c68e` | Tab, Ctrl+Enter, Esc, lỗi dòng, CRUD, CSRF, 20 script, 32.768/32.769 byte, quyền theo tài khoản và xung đột `base_updated_at`. Kiểm chuyển A/B/mẫu, PUT và DELETE đến muộn, thất bại và mở khóa thử lại. Migration `0020_user_scripts`. |
| 45 · Kiểm thử chiến lược | `00d6861`, `c775cd8` | Trạng thái trống, mở mẫu, năm thẻ, đường vốn, lệnh mới trước, dấu vào/ra, giả định và miễn trách. Kiểm giao cắt dựng tay, lệnh mở và trường hợp hệ số lợi nhuận không xác định. |
| 46 · Replay | `aff9165`, `5c2d00c` | Tối thiểu 62 nến, kẹp điểm đầu, tốc độ 1/3/10×, bước, quay lại và thoát. Snapshot tách khỏi live, chỉ báo và chiến lược dùng nến đã phát. Kiểm REST rỗng, phục hồi, SSE mới, nguồn và timer. |
| 27 · Lưu nét và hình học | `ed3467d` | Dùng lại `0018_chart_drawings`. GET/PUT theo tài khoản và mã, CSRF, `base_version`, 409, 1–5 điểm/nét, thời gian UTC mili giây, tối đa 200 nét. Nhận 49.152 byte, từ chối 49.153 byte. |
| 28 · Đường, kênh, Pitchfork | `6ed46fb` | 5 công cụ đường, 2 kênh, 2 Pitchfork. Ngoại suy theo khung, chọn, kéo neo, khóa, ẩn, xóa, Esc và tự lưu sau 800 ms. Kênh hồi quy theo giá đóng cửa trong khoảng neo. |
| 29 · Fibonacci | `609547e` | Thoái lui 7 mức, mở rộng 3 điểm và 9 mức, quạt 3 tỷ lệ. Kiểm số hai chiều, chọn đường mức, kéo, khóa, ẩn, xóa, lưu và tải lại. |
| 30 · Gann, hình học, chú thích | `e034650` | Quạt và hộp Gann, chữ nhật, elip, tam giác, chữ và cờ. Kiểm tỷ lệ, đảo thứ tự neo, ghi chú rỗng và hợp lệ. Cộng với Task 28–29 có 19 công cụ. |
| 31 · Price Action | `88721d9` | FVG theo ba nến và giá đóng cửa lấp vùng, khối lệnh dựa trên thân nến và ATR, thanh khoản theo đỉnh/đáy xoay. Ba công tắc, nhãn trung tính, dữ liệu theo phần Replay đã phát. Test tính toán 1.500 nến dưới 20 ms là phép đo hàm, không phải FPS trình duyệt. |

Các bản sửa chung Task 28–29 gồm `3586eab`, `fcc9433`, `1add6aa`. Bộ kiểm bao phủ GET chậm, PUT tuần tự 0 → 1, đổi mã khi GET còn chờ, GET cũ sau xóa và xung đột khi phiên khác sửa hoặc xóa nét.

## Quyết định và khác biệt

- Theo quyết định U4b, v3 dùng ChartEngine riêng. V2 giữ lightweight-charts. Diff không sửa mã nguồn v2 hoặc CSS prototype.
- Theo Task 42, ưu tiên công thức backend khi khác bản minh họa. EMA khởi tạo bằng SMA, đường tín hiệu MACD bắt đầu từ phần hợp lệ, RSI chuỗi phẳng bằng 50, Stochastic biên độ 0 bằng 50 và làm mượt trên giá trị hợp lệ. VWAP chưa có khối lượng trả null.
- Theo quyết định của Chủ dự án, profit factor lấy tổng tiền lãi chia trị tuyệt đối tổng tiền lỗ của các lệnh đóng, dùng vốn từng lệnh và loại lệnh đang mở. Không có lỗ thì hiển thị “—”. Ví dụ 2.000 / 8.400 hiển thị 0,24.
- Theo phương án 1 đã duyệt cho 28-H, khi có xung đột phiên bản thì lấy bản server mới, cảnh báo thay đổi cục bộ chưa được lưu. Không tự hợp nhất thay đổi đồng thời. Kiểm riêng trên `1add6aa` cho hai tình huống B đổi từ 20 thành 99 và B bị xóa đều không có PUT ghi đè. Lần sửa kế tiếp dùng phiên bản 2.


## Backend và hợp đồng trên mốc sản phẩm 88721d9

| Kiểm tra | Lệnh từ `backend/` | Kết quả |
|---|---|---|
| Lịch sử migration | `uv run --locked --offline alembic heads` | Một head duy nhất `0020_user_scripts` sau `0019_user_prefs`. |
| OpenAPI và mẫu JSON | `uv run --locked --offline python ../docs/hop-dong/kiem_tra_mau.py` | 93 thao tác đã triển khai, 259 ví dụ nhúng và 267 ví dụ trong thư mục mẫu. 57/57 ca tự kiểm đạt, mã thoát 0. |
| Toàn bộ pytest | `uv run --locked --offline pytest -q -r sxfE --tb=short --basetemp $base` | **3.054 đạt, 0 lỗi, 12 bỏ qua, 1 xfail, 20 cảnh báo**, mã thoát 0 trong 2.942,25 giây. |

Hai biến `DATABASE_URL_TEST` và `DATABASE_URL` cùng trỏ PostgreSQL thử `iprm-v3-pgtest` trên loopback cổng 5439, với `SECRET_KEY` tạm và AI stub. Thư mục tạm và log riêng ngoài repo. Các test PostgreSQL về spark, scripts và drawings nằm trong lượt tổng, không thuộc các ca bỏ qua.

- 1 ca `test_assistant_fx8_gap01.py` thiếu biến xuất `IPRM_FX8_GAP01_OUT`.
- 11 ca `test_deploy_config.py` cần `sh` để chạy script, gen-secrets và entrypoint trên Windows.
- Xfail có sẵn `test_tv2_guard_intent_data.py::test_holdout2_recall_dat_nguong` ghi nhận recall advice 68% dưới ngưỡng 85%. Không tính là ca đạt.

## Lịch sử lỗi và chạy lại

Các số dưới đây thuộc các mốc trước, không cộng vào tổng hiện tại.

- **Task 40.** Bản đầu giữ dữ liệu mã cũ, trộn nguồn, bỏ sót thay đổi nến giữa, báo sai trạng thái lỗi và xử lý chưa đúng nến điều chỉnh. Sau các bản sửa, ca đổi mã, kết nối lại, giá đích animation và thu hẹp high/low đều có test hồi quy. Một lần pytest ban đầu bị dừng, mất traceback nên không quy nguyên nhân. Lượt 40-QA ghi 3.045 đạt, 2 lỗi, 12 bỏ qua, 1 xfail (health thiếu cấu hình và timeout Uvicorn). Lượt QA2 ghi 3.046 đạt, 1 timeout, 12 bỏ qua, 1 xfail. Chạy riêng ca timeout đạt. Sau sửa bộ kiểm, từng gặp WinError 10054 trên Windows. Tại `663851a`, agent báo nhóm 4 ca đạt 5 lượt, nhóm tái hiện 263 đạt và tổng 3.049 đạt, 12 bỏ qua, 1 xfail. Lượt tổng hiện tại không tái hiện.
- **Task 41.** Hai lượt QA trước trên stack riêng dùng feed mô phỏng và Mailpit. Lượt QA2 tại `93a5535` quan sát thêm 13,014 giây sau khi kích hoạt, đếm được một toast kích hoạt và một thư. Không dùng số toast còn hiện trên màn hình thay cho số lần tạo.
- **Task 43–46.** Đã sửa RSI trên chuỗi có null, chu kỳ thập phân, chuyển editor khi phản hồi lưu/xóa về muộn và xử lý PUT/DELETE thất bại. Replay từng mất canvas khi REST trả rỗng nhưng timer vẫn chạy. Sau FIX1, kiểm riêng xác nhận giữ canvas, cập nhật giá khi thoát và tự dừng đúng nến cuối.
- **Task 28–29.** Lượt Task 28 từng đạt 23/24 Playwright, lỗi payload ở `v3-script.e2e.ts:44` trong lúc bundle thay đổi. Chưa xác định nguyên nhân. Lượt ổn định ở `609547e` đạt 25/25. Các ca ngoài bộ test đã phát hiện mất nét khi GET/PUT chậm, kênh hồi quy trùng đường, chọn hụt nét, phiên tải bị kẹt, hồi sinh nét và ghi đè bản khác. Các lượt FIX1–3 đã kiểm lại, gồm cả hai thứ tự GET và PUT ở 28-G. Lượt Task 30–31 trước kiểm tổng đạt 33/33 Playwright.


## Frontend và trình duyệt trên mốc sản phẩm 88721d9

Chạy tuần tự trong `frontend/`. Các lệnh build chỉ tạo đầu ra cục bộ.

| Lệnh | Kết quả |
|---|---|
| `npm.cmd test -- --run` | 73 tệp, 641 đạt, 0 lỗi, 0 bỏ qua |
| `npm.cmd run build` với `VITE_UI=v3`, sau đó `npm.cmd run build:v2` | Cả hai đạt |
| `npm.cmd run check:offline` và `npm.cmd run test:e2e:typecheck` | Đạt, 0 URL bị cấm |
| `npm.cmd run test:e2e -- --list` rồi `npm.cmd run test:e2e -- --workers=1` | 11 tệp, 97 ca, **96 đạt, 1 lỗi**, 0 bỏ qua, 4,2 phút |
| `npm.cmd run test:e2e -- v3-ban-bieu-do.e2e.ts:531 --workers=1` | Chạy lại bản gốc trên cùng bundle, 0 đạt, 1 lỗi giống lượt tổng |

Playwright dùng `IPRM_E2E_V3=on`, `IPRM_E2E_V2=off`, `IPRM_E2E_BASE_URL=https://127.0.0.1:19441` và API/SSE mô phỏng. Trong 36 ca chức năng Bàn biểu đồ, 35 đạt, 1 lỗi ở Task 40. Cả 47 ca parity và 14 ca hồ sơ, khung, màn kế thừa đều đạt.

### G8-01 · Task 40 trước khi sửa ở 499073e

Trong [v3-ban-bieu-do.e2e.ts](../../../frontend/e2e/v3-ban-bieu-do.e2e.ts#L567), `page.getByText(/cắt lên/)` khớp ba phần tử gồm chú thích tô màu, ô mã script và gợi ý trong ngăn cảnh báo. Playwright báo lỗi chọn nhiều phần tử trước khi kiểm lịch kinh tế trả 500 và nút thử lại.

**Kiểm chứng độc lập.** Trên bản sao ngoài repo, chỉ thay bộ chọn bằng `page.locator(".al-row").filter({hasText:/XAUUSD.*cắt lên.*3\.500/})`. Ca này đạt 1/1, gồm cả bước thử lại. Kết quả chẩn đoán giữ riêng, không cộng vào lượt tổng. Chưa thấy lỗi sản phẩm trong luồng này. Fixture cũng đang dùng ID chuỗi `"a1"` trong khi `PriceAlertOut.id` là số nguyên. Nên sửa cả hai khi cập nhật bài kiểm. Ca giữ phản hồi tài khoản A đến sau khi đổi sang B tại dòng 459 đã đạt độc lập.

### Đối chiếu giao diện

Đã xem bảng ảnh thu nhỏ của 14 trạng thái Giai đoạn 8 với ảnh chuẩn. Có 11 cặp ảnh tối/sáng gồm Bàn biểu đồ, menu chuột phải, chỉ báo, ba trạng thái Script, hai Replay và ba nhóm công cụ. Ba trạng thái tải, lỗi, rỗng chỉ có ảnh tối trong lượt này. Có ảnh chuẩn sáng riêng cho Bàn biểu đồ, menu chuột phải và chỉ báo.

Bố cục chính, cột phải, menu, vùng soạn và thanh Replay tương ứng mẫu. Khác biệt nhìn thấy gồm hình nến, khối lượng, đường vốn, vị trí menu theo con trỏ, dải thông báo và toast ở góc phải. Mức 3.750 ngoài vùng giá fixture khoảng 3.000–3.060. Đây là kiểm cấu trúc và đối chiếu bằng mắt, chưa đo sai lệch từng pixel.

## Kiểm tích hợp và giới hạn

- Bản xem riêng cổng 19448 vẫn chạy, health trả `ok`. SHA-256 của `entry-Ff9vQEyq.js` trên bản xem và bản build cùng là `262b176707984935ed0797af5a323ac22369fcfad541154a32777795a9bf1111`. Lượt xem trước từng có 502 lúc khởi động rồi phục hồi. Đã kiểm BTCUSDT 5m, bật ba lớp Price Action, zoom, kéo, lưu hộp Gann qua PUT 200 và tải lại còn một nét ở phiên bản 1.
- Lượt tổng dùng môi trường riêng `iprm-g8-qa88721` trên 19451, PostgreSQL 17 tạm `qa88721` lên 0020, 16 mã, 92.320 nến, feed simulated, AI stub và Mailpit riêng 19025. Trình duyệt gọi API thực. Đăng ký 201, đăng nhập thành công, giá BTCUSDT 1m đổi sau 1.355 ms, chuyển mã 5 lần và tải lại vẫn thu gọn Watchlist.
- XAUUSD có 24 điểm spark. Giá trước 3713.71218330, đặt ngưỡng 3715.57 bằng Alt+A, POST 201 có CSRF, nguồn simulated, hướng cross_up. Giá kích hoạt 3717.02874675. Nhật ký trả triggered và sent. Sau 13 giây theo dõi thêm có đúng một toast kích hoạt, một nhãn “Đã gửi email” và một thư đúng người nhận với tiêu đề “XAUUSD đã chạm 3715.57”. Đã dừng và gỡ sáu container cùng mạng QA tạm. Các cổng 19441, 19451, 19025 không còn listener.
- Chưa kiểm giá thị trường live hoặc gửi thư ra ngoài. Không suy rộng kết quả một cảnh báo cho trường hợp nhật ký chậm hay quá tải. Bộ theo dõi chờ tối thiểu 3 lượt và 60 giây, tối đa 200 mục, API nhật ký mặc định 50 dòng.
- [Plan tổng](../plans/2026-12-12-giao-dien-v3.md) có hoàn tác hủy trong 5 giây và bấm nhãn để sửa/hủy. Chưa thấy hai hành vi này trên v3. Task 41 trong plan chi tiết không liệt kê chúng. Ghi nhận để Chủ dự án xác nhận phạm vi. Mục hỏi trợ lý vẫn báo chưa khả dụng.

## Kiểm độc lập sau G8-FIX1 · 14/12/2026

- HEAD kiểm cuối `499073ecc581658d240992e85a7b5a7c309cf5bc`, cha `88721d9b52376aadd4d5dc3db82aedd9f8520537`, cây Git `ac0f87fde4054f91e5d525a2108fb87ff1a8afdf`. Tổng cộng 26 commit, 82 tệp so với mốc Giai đoạn 7. Kiểm khoảng trắng đạt.
- Diff chỉ đổi fixture thành ID số 1 và giới hạn bộ chọn trong hàng cảnh báo XAUUSD cắt lên mức 3.500. Giữ kiểm hiển thị và thử lại lịch kinh tế. Không thay mã sản phẩm. SHA-256 tệp JS chính trùng bản đã kiểm. Kết quả backend, unit, build và tích hợp ở trên thuộc mốc cha.
- Chạy trực tiếp từ frontend với cùng cấu hình fixture cổng 19441, một worker và thời gian chờ gốc. Typecheck E2E đạt cả hai lượt.

| Lệnh | Kết quả độc lập |
|---|---|
| `npm.cmd run test:e2e -- v3-ban-bieu-do.e2e.ts:531 --workers=1` | 1/1 đạt trong 8,3 giây |
| `npm.cmd run test:e2e -- --workers=1` lần 1 | 96 đạt, 1 lỗi, 0 bỏ qua trong 5,1 phút. G8-01 đạt. Ca mở sáu màn kế thừa tại `v3-ke-thua.e2e.ts:170` timeout 45 giây. |
| `npm.cmd run test:e2e -- v3-ke-thua.e2e.ts:170 --workers=1` | 1/1 đạt trong 11 giây |
| `npm.cmd run test:e2e -- --workers=1` lần 2 | **97 đạt, 0 lỗi, 0 bỏ qua** trong 4,4 phút trên cùng SHA và bundle |

Ảnh trạng thái lúc timeout cho thấy bảng lệnh Ctrl+K đang mở. Triệu chứng tương tự Giai đoạn 7, chưa đủ bằng chứng kết luận nguyên nhân. Giữ mục theo dõi riêng dù lượt chạy lại đạt.

## Kết luận · Đạt kiểm kỹ thuật Giai đoạn 8 tại máy

Đóng G8-01. Các giới hạn tích hợp và khác biệt phạm vi nêu trên vẫn được ghi nhận. Chưa triển khai lên website 9443, chưa nâng DB website, giữ nguyên 8443. Chưa push, chưa có CI trên SHA này và chưa chuyển Giai đoạn 9.
