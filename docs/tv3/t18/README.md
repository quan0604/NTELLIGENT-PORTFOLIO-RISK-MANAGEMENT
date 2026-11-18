# T18-IMP-1 · Dữ liệu và đáp án đối chiếu

**Phần chuẩn bị** khởi tạo trên `main` tại `ce7222266c3ab3e061b16cf0fefff84712a8cf93`. Kết quả analytics engine, API analytics và UI vẫn **CHƯA CHẠY** trên bản tích hợp. Lượt này đã kiểm riêng đường nhập giá CSV và API sổ giao dịch của T11 ghim; bằng chứng nạp ở [live-evidence.json](live-evidence.json). Số liệu analytics dưới đây là đáp án tính độc lập cho TV2 tái hiện sau khi có bản tích hợp.

- [Fixture lịch, danh mục và sổ giao dịch](fixtures/demo.json), [225 giá đầy đủ](fixtures/prices-full.csv), [224 giá có khoảng trống](fixtures/prices-gap.csv), [dòng giá để phục hồi](fixtures/prices-repair.csv).
- [Đáp án JSON](answers.json), [bảng đối chiếu](doi-chieu.md), [script tính độc lập](oracle.py), [kịch bản nguồn giá và đo thời gian](tai-hien.md).

## Đầu vào và các ca

Dữ liệu giả lập USD cho AAPL, GLD và SPY, với `source=fixture` và `is_simulated=true`. Giá đóng cửa sinh theo công thức số nguyên cent trong `demo.json`, với bốn tham số riêng cho mỗi mã và chỉ số phiên bắt đầu từ 0. Giá khớp lệnh trong sổ cũng là dữ liệu giả lập và được khai báo riêng. Lịch cố định có **75 phiên XNYS** từ **03/08 đến 16/11/2026** theo New York, bỏ cuối tuần và ngày Labor Day **07/09**. Phiên 03/08 có giá của cả ba mã và NAV trước giao dịch bằng 0. [Lịch NYSE](https://www.nyse.com/trade/hours-calendars)

Sổ có **12 sự kiện** theo `(date, sequence)` và đủ sáu loại nạp, rút, mua, bán, cổ tức và phí. Cổ tức ngày 05/09 và phí ngày 07/09 giữ ngày gốc trong sổ và cùng vào NAV ngày 08/09. Cả hai là dòng tiền nội bộ, nên dòng vốn ngoài ngày 08/09 bằng 0.

| Mã ca | Dữ liệu giá | Kỳ ALL và ngày chốt | Phiên trong kỳ | Lợi suất TWR hợp lệ | Cặp Pearson |
|---|---|---|---:|---:|---|
| FULL | CSV đầy đủ | 04/08 → 16/11/2026 | 74 | 73 | 74 mỗi ô |
| GAP-CHOT | CSV thiếu AAPL/05/10 | 04/08 → 05/10/2026 | 44 | 42 | 43 nếu có AAPL, 44 với các ô còn lại |
| GAP-SAU | Cùng CSV thiếu | 04/08 → 16/11/2026 | 74 | 71 | 72 nếu có AAPL, 74 với các ô còn lại |
| RESTORE | CSV thiếu, sau đó nhập CSV phục hồi | 04/08 → 16/11/2026 | 74 | 73 | 74 mỗi ô |

Từ lịch phiên, TWR ca đủ có `74 − 1 = 73` lợi suất do phiên cấp vốn đầu chưa có NAV gốc dương. Pearson dùng giá ngày 03/08 làm mẫu số cho phiên 04/08 nên có **74** liên kết. Ngày thiếu là **AAPL/05/10**. Kỳ kết thúc đúng ngày đó mất một liên kết, kỳ kéo dài đến 16/11 mất hai liên kết tại **05/10 và 06/10**. NAV ngày 06/10 xác định trở lại, và lợi suất ngày 07/10 dùng NAV ngày 06/10. Nhập lại **AAPL/05/10 = 120,33 USD** khôi phục cả hai liên kết. Script kiểm các số đếm bằng cách liệt kê liên kết từ lịch rồi đếm độc lập số liên kết chạm mốc thiếu.

## Công thức và mốc kiểm bằng tay

Oracle dùng thư viện chuẩn Python, số hữu tỷ cho tiền, số lượng, giá vốn, chuỗi NAV và các tổng thống kê, cùng `Decimal` 64 chữ số có nghĩa cho phép căn và biểu diễn số. Lợi suất nội bộ ở dạng tỷ lệ. Chuyển trường `unit=percent` sang điểm phần trăm bằng cách nhân 100, sau đó áp dụng `ROUND_HALF_UP` một lần đến hai chữ số cho tiền tổng hợp, phần trăm và tỷ số. Số lượng giữ nguyên độ chính xác đầu vào.

| Chỉ số | Công thức kiểm |
|---|---|
| Tiền mặt, số lượng, giá vốn | Phát lại sự kiện. Mua cộng `số lượng × giá + phí` vào giá vốn và trừ vào tiền. Bán tăng tiền theo `số lượng × giá − phí` và giảm giá vốn theo bình quân gia quyền trước bán. Lãi bán là số thu ròng trừ giá vốn xuất. Cổ tức cộng tiền, phí riêng trừ tiền. |
| NAV và tỷ trọng | `NAV = cash + Σ(q × close)`. Tỷ trọng theo mã hoặc ngành lấy giá trị tương ứng chia NAV. Tiền mặt chia NAV riêng. Giá đóng cửa phải đúng ngày phiên. |
| TWR và MDD | `r = (NAV − vốn ngoài ròng) / NAV phiên liền trước − 1`. TWR là tích `1+r` trừ 1 trên chuỗi liên tục. MDD là giá trị lớn nhất của `1 − chỉ số/đỉnh lũy kế`, tính trên chỉ số TWR từ mốc 100, tính cả mốc khi đếm điểm. |
| Volatility và Sharpe | Từ ít nhất 20 lợi suất ngày hợp lệ, dùng phương sai mẫu với mẫu số `n−1`. Volatility là `s × √252`. Sharpe là `mean(r) × √252 / s`, lãi suất phi rủi ro 0. |
| Pearson | Tính `close_t/close_prev − 1` theo phiên liền nhau và ghép theo cùng ngày. Mỗi ô đếm riêng. Hệ số là tổng tích lệch tâm chia căn tích hai tổng bình phương lệch tâm, trên tập ngày chung của cặp. |

Mốc tiền sau các lệnh mua đầu tiên là `15.000 − 2.582,50 − 4.343,10 − 2.117,90 = 5.956,50 USD`. Tiền tại ngày thiếu giá là **7.581,65 USD**. Tại 16/11, tiền là `7.581,65 + (3 × 190,20 − 0,90) − 2,75 = 8.148,60 USD`. Giá vốn GLD sau bán là `2.117,90 × 9/12 = 1.588,425 USD`, hiển thị **1.588,43 USD**. Vị thế cuối là 30 AAPL, 9 GLD và 14 SPY. Tổng vốn ngoài ròng là **16.200,00 USD**.

| Ca | NAV | TWR | MDD | Volatility | Sharpe | Tỷ trọng lớn nhất / tiền mặt |
|---|---:|---:|---:|---:|---:|---|
| FULL và RESTORE | 17.890,91 USD | 10,73% | 2,39% | 15,37%/năm | 2,37 | SPY 22,60% / 45,55% |
| GAP-CHOT | null | null | null | 15,82%/năm | 2,75 | null / null |
| GAP-SAU | 17.890,91 USD | null | null | 15,50%/năm | 2,62 | SPY 22,60% / 45,55% |

Ở **GAP-CHOT**, số dư tiền, số lượng, giá vốn, lãi đã thực hiện, giá trị và lãi chưa thực hiện của GLD/SPY vẫn xác định. Giá trị và lãi chưa thực hiện của AAPL, các tổng cần đủ giá, NAV và toàn bộ tỷ trọng theo NAV trả `null / missing_prices / missing_prices`. Ở **GAP-SAU**, snapshot định giá và phân bổ cuối kỳ vẫn xác định. Cả hai kỳ đi qua khoảng trống trả TWR `null` dù còn 42 hoặc 71 lợi suất hợp lệ, và MDD `null` với số quan sát `null`. Volatility, Sharpe và các ô Pearson tính được giữ `ok`, với số quan sát tương ứng và chi tiết giá thiếu ở cấp kỳ hoặc cặp. Tỷ trọng từng ngành, hệ số Pearson và từng điểm tái hiện có trong đáp án và bảng đối chiếu.

## Tái tạo và dùng bảng

Chạy từ gốc repository bằng Python 3.12 trở lên.

```powershell
python docs/tv3/t18/oracle.py
# Sau khi chủ động thay đổi đầu vào, sinh lại các tệp rồi chạy kiểm lần nữa.
python docs/tv3/t18/oracle.py --write
python docs/tv3/t18/oracle.py
```

Lệnh mặc định so sánh byte của CSV, đáp án JSON và bảng sinh lại với bản lưu. SHA-256 của gói theo ca được tính trên byte UTF-8/LF của `demo.json`, nối với CSV chính và CSV sửa nếu có, phân cách từng tệp bằng một byte NUL. `answers.json.file_sha256` chứa SHA-256 từng tệp. Cùng gói có thể xuất hiện ở nhiều hàng hoặc nhiều kỳ. RESTORE có gói khác FULL và tập khóa/giá hiệu lực sau nhập giống FULL.

Sao chép bảng sang thư mục bằng chứng tích hợp trước khi điền. Mỗi ô thực tế ghi giá trị, đơn vị, trạng thái, lý do, số quan sát và đường dẫn bằng chứng tương ứng với trường được hiển thị. So số sau chuẩn hóa và làm tròn với **chênh lệch 0**, giữ `null` riêng với số 0. Với UI dùng dấu phẩy thập phân, chuẩn hóa cách trình bày để so sánh. Với trường không được một lớp công bố theo hợp đồng đã ghim, ghi `N/A` và mục hợp đồng làm căn cứ, giữ kết quả lớp có trường đó. Các trạng thái và số quan sát dẫn xuất trong bảng cho điểm định giá là chuẩn đối chiếu T18. Trường snapshot có một quan sát khi tính được, và `null` khi thiếu giá. Chỉ so thuộc tính HTTP thực có trong schema, và đối chiếu thiếu giá qua cặp mã/ngày cùng trạng thái cấp phản hồi.

| Nhóm trường trong bảng | Điểm đọc khi tích hợp |
|---|---|
| Tiền mặt, NAV, `positions_value`, lãi/lỗ, giá vốn và số lượng | Engine T09/T12, API `/holdings`, `/valuation?as_of=…`, thẻ tổng quan và bảng vị thế T16. |
| Tỷ trọng mã/ngành/tiền mặt và vị thế lớn nhất | T12 phân bổ và T15 tập trung, `/allocation?as_of=…`, `/risk?period=ALL&as_of=…`, màn phân bổ và tập trung T16. Dùng mã của vị thế có tỷ trọng lớn nhất ở kết quả engine hoặc bảng phân bổ. |
| Baseline, dòng vốn, NAV ngày, lợi suất ngày, TWR | T12 và `/performance?period=ALL&as_of=…`. So các điểm theo ngày phiên trong biểu đồ T16. |
| MDD, Volatility, Sharpe, Pearson và giá thiếu | T15 và `/risk?period=ALL&as_of=…`. Ô Pearson đọc theo hai mã trong `correlation.symbols`, kiểm cả ô đối xứng từ nửa ma trận lưu trong bảng. Quy đổi `session_date` trong fixture thành `date` trong phản hồi thiếu giá. |

## Nguồn quy ước và đầu vào còn chờ

Đáp án đọc quy ước từ T03 `fce1c149c2f0e8942da269e03a7ec919edaa5990`, Accounting T09 `21705bcbeb48b711b57c89b10cb0d56a7f18d2a6`, T12 `28119caf47e0e7474517ca56d90f03341851cc5a` và T15 `0c6c39a4d785ddad0637006c55bc7eabbc0005d9`. Script tính độc lập với các module đó. Dùng hợp đồng T14-IMP-2 `ddd1b6aa52537968e96223243e9b6ff521599df2` làm tham chiếu ánh xạ. Nếu ứng viên tích hợp chọn kỳ, mẫu số Pearson hoặc cơ chế thiếu giá khác, lưu sai lệch và gửi DO TV3 chốt trước khi sửa oracle.

## Nạp dữ liệu qua T11 đã ghim

Công cụ [live_t11.py](live_t11.py) dùng `run_csv_import`, `XNYSCalendar`, `PriceKey` và `SqlPriceHistoryRepository` trực tiếp từ backend T11 tại `9b8afa14d8bc89b36a949252e50c807e94f9480e`. Lịch lấy nguyên từ 75 phiên trong `demo.json`, miền phủ 03/08–16/11/2026. Mọi dòng giá có `source=fixture`, lượt nhập đặt `is_simulated=true`. CSV FULL và GAP dùng hai cơ sở dữ liệu riêng. API giao dịch dùng cơ sở dữ liệu FULL sau khi nhập giá.

Chạy từ PowerShell với backend T11 đã cài theo lockfile và PostgreSQL 17 riêng tại `127.0.0.1:5433`. Lượt kiểm này dùng container `t05-backend-auth-portfolio-d5c823-postgres-1`, role `iprm`, hai database thử nghiệm `t18_t11_full` và `t18_t11_gap`; mỗi database được tạo sạch và migrate tới `0004`. Đặt `T18_PG_USER`/`T18_PG_PASSWORD` trong môi trường riêng, rồi đặt `DATABASE_URL` tới database đang kiểm. `SECRET_KEY`, `T18_QA_EMAIL` và `T18_QA_PASSWORD` cũng chỉ được đọc từ môi trường. Giá trị bí mật không được ghi vào log hay bằng chứng.

```powershell
Set-Location C:/iprm-t18-loader-9b8afa1/backend
uv sync --locked --group dev
$pgContainer = 't05-backend-auth-portfolio-d5c823-postgres-1'
wsl.exe -d Ubuntu -- docker exec $pgContainer createdb -U $env:T18_PG_USER t18_t11_full
wsl.exe -d Ubuntu -- docker exec $pgContainer createdb -U $env:T18_PG_USER t18_t11_gap
$encodedPgUser = [uri]::EscapeDataString($env:T18_PG_USER)
$encodedPgPassword = [uri]::EscapeDataString($env:T18_PG_PASSWORD)
$env:T18_T11_BACKEND = 'C:/iprm-t18-loader-9b8afa1/backend'
$env:SECRET_KEY = '<khóa riêng cho QA local>'
$env:COOKIE_SECURE = 'false'
$env:ALLOWED_ORIGINS = 'http://127.0.0.1:5173'
$env:T18_QA_EMAIL = '<email QA riêng>'
$env:T18_QA_PASSWORD = '<mật khẩu QA riêng>'
$env:DATABASE_URL = "postgresql+psycopg://${encodedPgUser}:${encodedPgPassword}@127.0.0.1:5433/t18_t11_full"
uv run --locked alembic upgrade head
uv run --locked python C:/iprm-t18-impl2-b8e1ec7/docs/tv3/t18/live_t11.py import --scenario full-first
uv run --locked python C:/iprm-t18-impl2-b8e1ec7/docs/tv3/t18/live_t11.py import --scenario full-repeat
uv run --locked python C:/iprm-t18-impl2-b8e1ec7/docs/tv3/t18/live_t11.py api
$env:DATABASE_URL = "postgresql+psycopg://${encodedPgUser}:${encodedPgPassword}@127.0.0.1:5433/t18_t11_gap"
uv run --locked alembic upgrade head
uv run --locked python C:/iprm-t18-impl2-b8e1ec7/docs/tv3/t18/live_t11.py import --scenario gap-first
uv run --locked python C:/iprm-t18-impl2-b8e1ec7/docs/tv3/t18/live_t11.py import --scenario gap-restore
```

Mode `api` dùng HTTP client của ứng dụng FastAPI T11, tạo hoặc đăng nhập tài khoản QA, tạo danh mục nếu chưa có, gửi 12 sự kiện với khóa idempotency cố định, rồi đọc lại giao dịch và `/holdings`. Sau lượt đầu, nó gửi lại đủ 12 request và xác nhận từng request được replay mà số giao dịch vẫn là 12. Kết quả đã xác minh và các mã phản hồi được ghi trong [live-evidence.json](live-evidence.json). Bí mật không có trong bằng chứng.

### Kết quả lượt T11 đã chạy

Hai database riêng đều chạy PostgreSQL **17.12** và migration **0004**. Backend sử dụng là T11 `9b8afa14d8bc89b36a949252e50c807e94f9480e`; bộ nhập gọi trực tiếp `run_csv_import` với lịch `XNYSCalendar` 75 phiên lấy từ fixture, `source=fixture`, `is_simulated=true`, cùng tập khóa kỳ vọng ba mã × 75 phiên.

| Ca | Database | Thêm | Cập nhật | Giữ nguyên | Từ chối | Thiếu | Trạng thái | Khóa sau nạp |
|---|---|---:|---:|---:|---:|---:|---|---:|
| CSV-01 · FULL | `t18_t11_full` | 225 | 0 | 0 | 0 | 0 | `success` | 225 |
| CSV-02 · Nhập lại FULL | `t18_t11_full` | 0 | 0 | 225 | 0 | 0 | `success` | 225 |
| CSV-03 · GAP | `t18_t11_gap` | 224 | 0 | 0 | 0 | 1: AAPL/2026-10-05 | `partial` | 224 |
| CSV-04 · RESTORE | `t18_t11_gap` | 1 | 0 | 0 | 0 | 0 | `success` | 225 |

Sau restore, toàn bộ tập khóa, giá đóng cửa và metadata khớp CSV FULL; giá AAPL ngày 2026-10-05 là **120.33 USD**, nguồn `fixture`, có cờ giả lập. Tất cả bốn lượt có 0 dòng từ chối. Mỗi kho có một dòng cho mỗi khóa mã–ngày.

API T11 dùng database FULL, tài khoản QA riêng và danh mục `T18 deterministic QA`. Lần gửi đầu ghi đủ **12 giao dịch**; lần gửi lại dùng nguyên 12 khóa idempotency theo sequence và cả 12 phản hồi được đánh dấu replay. Đọc lại `GET /transactions` và `GET /holdings?as_of=2026-11-16` cho sequence 1–12 theo đúng ngày và thứ tự fixture, 12 giao dịch, tiền **8148.60 USD**, số lượng **30 AAPL, 9 GLD, 14 SPY**. Bằng chứng lưu portfolio ID và dữ liệu đọc lại, không lưu thông tin đăng nhập.

### Điểm cấu hình nguồn giá giả lập cần TV2 cung cấp ở T17

Ở T11 ghim, adapter Twelve Data mặc định gọi `https://api.twelvedata.com`; `TWELVE_DATA_API_KEY` chỉ đọc từ môi trường máy chủ. Không có biến cấu hình `base_url` trong `Settings`. Tuy vậy, dependency `provider_hooks()` của route quản trị có thể được thay bằng `ProviderHooks(transport=...)` trong harness tích hợp. Để chạy P-01–P-03 qua stack T17, TV2 cần cung cấp một điểm tiêm test-only cho dependency này (hoặc điểm cấu hình tương đương), transport mô phỏng trả ba body xác định trong [kịch bản nguồn giá](tai-hien.md), khóa API giả trong secret môi trường, và chặn egress tới Twelve Data thật. Transport cần ghi nhận URL/request đã nhận để chứng minh chỉ dùng mock. Nếu T17 không đóng gói harness/điểm tiêm đó, báo DO TV3 và DO TV2 là blocker trước khi chạy ba ca nguồn giá; không thể thay thế bằng việc chỉ đặt `TWELVE_DATA_API_KEY`.

- Chờ Leader ghim SHA/bộ SHA tích hợp chứa T09/T12/T15, T11/T14 và luồng UI T16.
- Chờ bản dựng sạch T17 trên bộ SHA đó, hồ sơ image/migration và cách seed tài sản, lịch XNYS, nguồn giá mô phỏng. T17 `937e499d42a1bf11d5c58ef38ae52784bfee9f48` hiện thiếu ứng viên T11 `9b8afa14`, T15 `0c6c39a` và frontend phân tích tích hợp.
- Chờ DO TV3 giao lượt chạy engine/API/UI, thực thi kịch bản nguồn giá, đo hiệu năng và giao TV2 tái hiện độc lập trong `T18-QAC-1` sau khi có bằng chứng.
