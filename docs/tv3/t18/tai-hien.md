# T18 · Kế hoạch tái hiện nguồn giá và đo thời gian

**Trạng thái lượt chuẩn bị** · Chưa dựng và chưa đo bản tích hợp. Dùng tài khoản, danh mục, volume dữ liệu và nguồn giá mô phỏng riêng của T18 ở lượt thực thi. CSV-01–04 và API sổ T11 đã chạy riêng; bằng chứng ở [README](README.md) và [live-evidence.json](live-evidence.json). Các ca P-01–P-03 và endpoint analytics vẫn chưa chạy vì đang chờ stack T17 tích hợp cùng điểm tiêm transport mock như nêu bên dưới.

## Chuẩn bị bản tích hợp

1. Ghi SHA tích hợp do Leader ghim và đối chiếu các SHA thành phần T09, T12, T15, T11/T14, UI T16, T17. Ghi phiên bản migration, digest image, OS/WSL, Docker/Compose, CPU/RAM cấp cho container, PostgreSQL, trình duyệt và chế độ cache.
2. Từ thư mục `deploy/` của đúng SHA, dùng project Compose T18 riêng và volume mới theo [hướng dẫn tại SHA T17 tham chiếu](https://github.com/quan0604/NTELLIGENT-PORTFOLIO-RISK-MANAGEMENT/blob/937e499d42a1bf11d5c58ef38ae52784bfee9f48/docs/tv2/trien-khai.md). Dựng với `build --no-cache` rồi `up -d`. Lưu `docker compose ps -a`, log migrate/healthcheck và bằng chứng HTTP qua edge. Tại T17 tham chiếu, URL edge là `https://localhost:8443`. Xác minh cổng và chứng chỉ của bản tích hợp trước khi gọi API.
3. Chạy [oracle](oracle.py) để kiểm SHA fixture. Nạp catalog gồm AAPL/GLD/SPY và lịch trong [demo.json](fixtures/demo.json). Dùng tài khoản thử nghiệm đã có quyền tạo danh mục. Gửi lần lượt 12 giao dịch theo thứ tự fixture vào `POST /api/v1/portfolios/{id}/transactions`, chuyển `date` thành `trade_date` nếu schema đã ghim dùng tên đó. Xác minh số lượng, thứ tự ổn định trong từng ngày và ngày gốc của phí/cổ tức ngoài phiên. Khóa thời điểm kiểm chứng hoặc chạy khi `as_of` đã qua theo New York.
4. Lưu khóa nhận diện ca, SHA fixture, SHA tích hợp, DB/schema thử nghiệm, ID danh mục và ID mỗi lượt đồng bộ. Ghi HTTP status, request ID, thời gian, số hàng, `missing` và trạng thái trước/sau. Che cookie, token CSRF và khóa cấu hình trong bằng chứng. Lệnh CLI nhập CSV và điểm chuyển transport được lấy từ bản tích hợp đã ghim. Nếu bản dựng chưa cung cấp một trong hai, ghi blocker và gửi DO TV3 kèm thao tác đang thiếu.

## Nhập CSV, khoảng trống và phục hồi

CSV có cột `symbol,session_date,close,source`. Nhập với `is_simulated=true` và tập khóa kỳ vọng là 3 mã × 75 phiên của fixture. TV2 ghi riêng số insert/update/unchanged/reject và tổng số khóa `(mã, ngày)` tồn tại trong kho. Với API lịch sử lượt đồng bộ, `records_upserted` là insert + update. Dùng kho trống riêng cho nhóm ca có khoảng trống để kiểm đường đi thiếu giá.

| Ca | Thao tác | Cần quan sát | Thực tế |
|---|---|---|---|
| CSV-01 | Nạp [CSV đầy đủ](fixtures/prices-full.csv) lần 1 vào kho trống. | 225 insert, 0 update/reject, 225 khóa, không thiếu; lượt thành công. Xác nhận nguồn fixture và cờ giả lập. | **ĐẠT** · 225 thêm, 0 giữ nguyên/cập nhật/từ chối/thiếu; 225 khóa, `success`, mọi hàng `fixture` và simulated. |
| CSV-02 | Nạp cùng tệp lần 2 vào chính kho CSV-01. | 0 insert/update/reject, 225 unchanged, tổng vẫn 225. Giá và metadata nguồn giữ nguyên. So tập khóa và giá trước/sau. | **ĐẠT** · 0 thêm/cập nhật, 225 giữ nguyên, 0 từ chối/thiếu; tập khóa và giá giữ nguyên, `success`. |
| CSV-03 | Kho trống khác. Nạp [CSV thiếu](fixtures/prices-gap.csv) với cùng tập khóa kỳ vọng. | 224 insert, 0 reject, đúng `AAPL/2026-10-05` thiếu. Nếu lưu lượt theo T11, kỳ vọng `partial`. Lấy kết quả GAP-CHOT và GAP-SAU trong [bảng](doi-chieu.md). | **ĐẠT** · 224 thêm, 0 cập nhật/giữ nguyên/từ chối; thiếu đúng AAPL/2026-10-05, `partial`, 224 khóa. |
| CSV-04 | Trên kho CSV-03, nạp [CSV phục hồi](fixtures/prices-repair.csv), scope yêu cầu AAPL/05-10. | 1 insert, 0 update/reject, tổng 225 và không còn thiếu trong scope đầy đủ. So tất cả khóa/giá với CSV-01. Đọc lại RESTORE sau khi tầng cache đã phản ánh lần nhập. | **ĐẠT** · 1 thêm, 0 cập nhật/giữ nguyên/từ chối/thiếu; 225 khóa, `success`; khớp FULL, AAPL 05/10 = 120.33 USD. |

Với CSV-03, lấy thêm các điểm `series` ngày 05, 06 và 07/10. Ngày 05 thiếu NAV, ngày 06 có NAV nhưng chưa có lợi suất, và ngày 07 có cả hai. Ở ngày chốt 16/11, so riêng snapshot định giá/phân bổ với các chỉ số theo kỳ. Khoảng thiếu trong lịch sử vẫn làm TWR/MDD null dù snapshot ngày chốt tính được.

## Lỗi của nguồn giá mô phỏng

Dùng một kho thử nghiệm khác với nhánh CSV. Trong T11 ghim, adapter có thể nhận transport giả qua `ProviderHooks(transport=...)`; route `/admin/price-sync` lấy hook từ dependency `provider_hooks()`, nên harness FastAPI có thể ghi đè dependency này. Ngược lại, `Settings` chỉ đọc `TWELVE_DATA_API_KEY` từ môi trường và `TwelveDataSettings` mặc định base URL `https://api.twelvedata.com`; không có biến môi trường để đổi base URL. Trước khi chạy stack T17, TV2 cần cung cấp điểm tiêm test-only cho `provider_hooks` (hoặc điểm tương đương), transport mô phỏng nội bộ trả các body xác định dưới đây, khóa API giả trong secret môi trường máy chủ và chặn egress tới nhà cung cấp thật. Ghi endpoint/transport mock, cờ bật nguồn giả, map mã/ngày, cách trả HTTP lỗi/Retry-After, và log request chứng minh không gọi ra Twelve Data thật. Nếu T17 chưa có điểm tiêm/harness, đánh dấu `BLOCKED` cho DO TV3 và DO TV2; chỉ đặt `TWELVE_DATA_API_KEY` không thể chuyển endpoint sang mock. Với T11, gửi phiên quản trị và CSRF, gọi `POST /api/v1/admin/price-sync`, chờ lượt kết thúc qua `GET /api/v1/admin/price-sync-runs`. Ghi cả `GET /api/v1/prices/status` theo thời điểm thực tế của stack. Trạng thái độ mới toàn cục phụ thuộc ngày phiên kỳ vọng của hệ thống, còn khoảng thử dưới đây cố định.

```json
{"symbols":["AAPL"],"start":"2026-10-02","end":"2026-10-06"}
```

Nguồn mô phỏng được chọn phải kiểm mã và khoảng yêu cầu. Chuẩn bị ba phản hồi nối tiếp cho ba lần chạy, với HTTP 200 và các body sau. Nhãn nguồn ở ca provider theo adapter T12 có thể là `twelvedata`. Ghi rõ transport là mô phỏng trong bằng chứng, và dùng các ca CSV để đối chiếu metadata `fixture`.

**P-01 · Thiếu một phiên**

```json
{"status":"ok","meta":{"symbol":"AAPL"},"values":[{"datetime":"2026-10-02","close":"128.91"},{"datetime":"2026-10-06","close":"123.33"}]}
```

Chạy vào kho trống cho phạm vi AAPL 02–06/10. Kỳ vọng hai khóa được ghi, 0 reject, chỉ thiếu AAPL ngày 05/10 và lượt `partial`. Lưu tập khóa, giá và metadata của hai dòng trước lượt lỗi.

**P-02 · Phản hồi lỗi nhà cung cấp**

```json
{"status":"error","code":400,"message":"T18 simulated provider error"}
```

Chạy lại cùng yêu cầu. Kỳ vọng lượt `failed`, `records_upserted=0`, lý do lỗi được ghi, và dữ liệu cũ của 02/10, 06/10 vẫn đọc được với cùng khóa và giá. Adapter có thể báo cả ba phiên là thiếu *trong phản hồi lần lỗi*. Đối chiếu riêng danh sách đó với trạng thái kho *sau lần lỗi*, trong đó chỉ 05/10 thiếu giá. Nếu lỗi do thiếu cấu hình khiến request bị chặn trước khi có lượt chạy, ghi riêng HTTP 503 `price_provider_not_configured`. Ca đó chưa xác minh lỗi từ nguồn.

**P-03 · Chạy lại sau phục hồi**

```json
{"status":"ok","meta":{"symbol":"AAPL"},"values":[{"datetime":"2026-10-02","close":"128.91"},{"datetime":"2026-10-05","close":"120.33"},{"datetime":"2026-10-06","close":"123.33"}]}
```

Chạy lại cùng phạm vi. Kỳ vọng lượt `success`, không còn thiếu, tổng tăng từ 2 lên 3 khóa và 05/10 có giá 120,33 USD. Hai ngày cũ có cùng giá và mỗi ngày vẫn có một khóa. Với cùng nguồn và metadata, kỳ vọng 1 insert, 2 unchanged. Nếu tầng tích hợp tính việc làm mới metadata là update, ghi rõ số update và so lại giá gốc. Nếu tiếp tục đối chiếu số phân tích trong kho provider, nạp 222 giá từ CSV đầy đủ ở ngoài ba khóa AAPL đang thử, rồi đối chiếu các giá trị số với FULL. Ghi riêng metadata nguồn của kho provider. Bằng chứng P-01–P-03 tại lượt chuẩn bị **CHƯA CHẠY**; phụ thuộc bản tích hợp T17 có điểm tiêm transport mock và quyết định giao lượt của DO TV3.

## Mức tải và cách đo

Dùng cùng bản dựng sạch, cùng tài khoản thử nghiệm, cùng edge, một yêu cầu tại một thời điểm và cùng kiểu kỳ `ALL`. Bắt đầu với ca FULL để xác nhận số liệu trước khi đo tập lớn.

| Mã tải | Số mã đang giữ | Số sự kiện | Số phiên được nạp | Mục tiêu |
|---|---:|---:|---:|---|
| L0 | 3 | 12 | 75, gồm phiên mốc trước kỳ | Ca demo thật của phiếu, 74 phiên trong kỳ |
| L1 | 10 | 100 | 252 trong kỳ + 1 mốc | Mức nhỏ |
| L2 | 20 | 100 | 252 trong kỳ + 1 mốc | Tăng số mã với sổ và kỳ cố định |
| L3 | 20 | 500 | 252 trong kỳ + 1 mốc | Tăng số sự kiện với số mã và kỳ cố định |
| L4 | 20 | 500 | 1.260 trong kỳ + 1 mốc | Tăng số phiên với số mã và sổ cố định |
| L5 | 3 | 500 | 1.260 trong kỳ + 1 mốc | Đối chứng số mã cho mốc tham chiếu T12-R1 |

Tạo L1–L5 từ **252 hoặc 1.260 phiên XNYS cuối của lịch đã ghim đến 16/11/2026**, thêm một phiên liền trước làm mốc. Lưu danh sách phiên và SHA-256 dữ liệu sinh trước khi đo. Nếu lịch tích hợp thiếu coverage, dừng ca tải tương ứng và ghi thiếu phiên. Dùng mã thử hợp lệ được seed qua catalog tích hợp và đánh số `j` từ 0 theo mã tăng dần. Giá USD tính theo cent bằng `10000 + 23*j + i + (40+j)*(((i*(j+3))%17)-8)` với `i=0` ở phiên mốc. Cả ba chiều tải phải khớp số đếm đã khai báo trước khi đo.

Sự kiện đầu nạp 10.000.000 USD tại phiên đầu kỳ. Tiếp theo mua 2 đơn vị của từng mã cùng ngày. Với `R = tổng sự kiện − 1 − số mã`, phân bổ đúng R lệnh đơn vị lên các phiên trong kỳ, với lệnh thứ `k=0..R−1` ở chỉ số phiên `floor(k × (N−1) / max(1,R−1))`. Dùng mã thứ `k mod số mã`, bán ở vòng chẵn, mua ở vòng lẻ, giá giao dịch bằng close cùng phiên và phí 0. `sequence` tăng liên tục. Mỗi mã còn ít nhất một đơn vị. Lưu fixture tải, số phiên, số hàng giá, số sự kiện và số mã nắm giữ từ bản thực thi.

### Thu và tổng hợp số đo

- **API** · Gọi `GET /api/v1/portfolios/{id}/valuation?as_of=2026-11-16`, `/performance?period=ALL&as_of=2026-11-16`, `/allocation?as_of=2026-11-16` và `/risk?period=ALL&as_of=2026-11-16`. Đo từ lúc gửi tới lúc nhận hết body bằng đồng hồ đơn điệu. Ghi riêng theo endpoint và ca tải cùng HTTP status, kích thước body, request ID và tham số. Nếu có log thời gian server, lưu tách với số đo qua edge.
- **Engine** · Trên cùng bộ dữ liệu, nếu bộ tích hợp có cách gọi engine trực tiếp, đo từ trước lời gọi đến lúc có kết quả. Nạp fixture trước lượt đo và ghi ranh giới nạp dữ liệu. Đo T12 performance riêng để so với tham chiếu T12-R1. Chỉ so trực tiếp khi khối lượng và ranh giới đo tương đương.
- **UI T16** · Dùng cùng phiên bản trình duyệt và cấu hình mạng, mở danh mục rồi đổi kỳ ở luồng đã ghim. Đo từ thao tác tới khi chỉ số, phân bổ và biểu đồ hoàn tất tải và vẽ. Lưu dấu thời gian, trace/HAR đã loại thông tin xác thực, màn hình giá trị và bộ SHA.
- **Số lượt** · Với mỗi ca tải và mỗi endpoint/luồng, ghi 3 lượt lạnh, mỗi lượt bắt đầu từ một lần khởi động lại dịch vụ cần đo hoặc ngữ cảnh trình duyệt mới. Ghi trạng thái DB/cache thực tế. Đo ổn định với 3 lượt làm nóng rồi **20 lượt lấy mẫu**, tuần tự và cùng cấu hình. Giữ riêng tập lạnh và tập ổn định.
- **Tổng hợp** · Lưu từng mẫu theo ms, báo median, p95 theo hạng `ceil(0.95*n)`, min/max và số lỗi theo từng nhóm. Nếu lỗi, ghi timeout/mã lỗi và tổng số lượt thử cùng số mẫu thành công. Ghi tải nền, tài nguyên container, trạng thái cache và ranh giới đo để TV2 tái hiện.

Mốc T12-R1 **500 giao dịch × 1.260 phiên ≈ 19 giây** là tham chiếu để đo lại. Mọi đề xuất ngưỡng cần đi kèm số đo, mô tả tải và bằng chứng của bản tích hợp. Lượt này toàn bộ số đo và ngưỡng ở trạng thái **CHƯA CHẠY**.
