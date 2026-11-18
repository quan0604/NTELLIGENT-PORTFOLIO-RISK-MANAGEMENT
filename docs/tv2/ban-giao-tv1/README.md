# Gói bàn giao T11 cho TV1 · Định giá, hiệu suất, phân bổ

| Thông tin | Nội dung |
|---|---|
| Mã task | T11 (API định giá, TWR, phân bổ) · TV2 |
| Người kiểm tra | TV1 |
| Nhánh | `tv2/t11-api-phan-tich` |
| SHA đã kiểm | `71194b3` (commit cuối của mã và gói; các commit sau chỉ đổi `docs/`) |
| Phạm vi | Ba kịch bản đầu, dựng từ bản sao sạch, chạy bằng một lệnh PowerShell |
| Chưa làm | Kịch bản thứ tư (không có trong gói này, xem mục 2) |

Gói này để TV1 tự dựng lại môi trường từ bản sao sạch và chạy lại kết quả. Mọi giá trong gói là **giá mô phỏng** (`source = fixture`, `is_simulated = true`). Không gọi mạng và không gọi nhà cung cấp giá thật.

## 1. Cấu trúc

| Đường dẫn | Nội dung |
|---|---|
| `chay-ba-ca.ps1` | Nạp mã, nạp giá, tạo danh mục, gửi giao dịch, gọi API và so với kỳ vọng |
| `du-lieu/gia-ban-giao.csv` | Giá mô phỏng cho AAPL, MSFT, GLD (100) và SPY (200), 13/10 đến 19/10/2026. Thiếu SPY ngày 14/10 có chủ đích |
| `du-lieu/kich-ban-N-giao-dich.json` | Giao dịch của kịch bản N, đúng thân `POST .../transactions` |
| `ky-vong/kich-ban-N.json` | Kết quả kỳ vọng, kèm ghi chú cách tính bằng số thập phân |

Mã dùng chung lấy từ `backend/tests/data/asset_catalog_t08.json`, cùng tệp mà [huong-dan-chay-dev.md](../huong-dan-chay-dev.md) dùng.

## 2. Phạm vi và lý do bỏ kịch bản thứ tư

Ba kịch bản gồm: (1) giá phẳng với nạp và rút giữa kỳ, TWR bằng 0; (2) chỉ có một lần nạp, TWR không tính được; (3) giữ SPY và thiếu giá một phiên, TWR và chuỗi bị gián đoạn.

Kịch bản thứ tư đã được bỏ theo quyết định của chủ dự án. Lý do: lịch phiên và danh mục giá mô phỏng chỉ phủ 13/10 đến 19/10/2026, mà dữ liệu nằm trong `app/market_data/data/` và phạm vi bàn giao T11 không gồm dữ liệu đó. Vì vậy gói này không kiểm được các trường hợp cần khoảng thời gian dài hơn.

## 3. Điều kiện

- Windows với PowerShell 5.1 hoặc PowerShell 7.
- Git, [uv](https://docs.astral.sh/uv/), Python 3.12 trở lên (uv tự cài nếu cần).
- Docker Desktop (hoặc Docker Engine) để chạy PostgreSQL 17 bằng `compose.dev.yaml`.
- Cổng 5432 có thể đã bị dịch vụ khác dùng. Gói này dùng cổng 5435 cho PostgreSQL trong bản sao sạch.

## 4. Dựng từ bản sao sạch

Chạy từ một thư mục trống. Mỗi lệnh là một khối riêng. Lệnh clone dùng URL GitHub, nên nhánh phải đã được đẩy lên `origin`.

```bash
git clone --branch tv2/t11-api-phan-tich --single-branch https://github.com/quan0604/NTELLIGENT-PORTFOLIO-RISK-MANAGEMENT.git iprm-ban-giao-tv1
```

```bash
cd iprm-ban-giao-tv1
git rev-parse HEAD
```

Kết quả là `71194b3` hoặc một commit sau nó. Chạy `git diff --stat 71194b3 HEAD`: nếu có tệp ngoài `docs/`, dừng và báo người bàn giao.

Tạo tệp cấu hình. Thay `SECRET_KEY` bằng một chuỗi dài, không dùng chuỗi mẫu:

```powershell
cd backend
Copy-Item .env.example .env
$key = uv run --locked python -c "import secrets; print(secrets.token_urlsafe(48))"
(Get-Content .env) -replace '^SECRET_KEY=.*', "SECRET_KEY=$key" | Set-Content .env -Encoding ascii
cd ..
```

Chạy PostgreSQL trên cổng 5435. Nếu thư mục này chưa từng chạy compose, Docker tạo volume mới và cơ sở dữ liệu trống. Nếu volume đã có dữ liệu, nó được giữ nguyên:

```powershell
$env:IPRM_PG_PORT = "5435"
docker compose -f compose.dev.yaml up -d
docker compose -f compose.dev.yaml ps
```

Sửa `backend/.env`, dòng `DATABASE_URL`, cho đúng cổng 5435:

```
DATABASE_URL=postgresql+psycopg://iprm:iprm_dev_password@127.0.0.1:5435/iprm
```

Cài môi trường và chạy migration đến phiên bản mới nhất. Đặt `PYTHONUTF8` trước mọi lệnh `app.cli`, nếu không console Windows có thể dừng với `UnicodeEncodeError` sau khi đã ghi dữ liệu:

```powershell
cd backend
$env:PYTHONUTF8 = "1"
uv sync --locked
uv run --locked alembic upgrade head
uv run --locked alembic current
```

Lệnh `alembic current` phải in phiên bản `0004` (head).

Khởi động máy chủ ở một cửa sổ PowerShell khác và giữ nó chạy:

```powershell
cd backend
uv run --locked uvicorn app.main:app --host 127.0.0.1 --port 8000
```

Kiểm tra:

```powershell
Invoke-RestMethod http://127.0.0.1:8000/api/v1/health
```

Kết quả đúng là `status : ok`.

Tạo quản trị viên (không bắt buộc cho ba kịch bản, có trong quy trình chuẩn). Lệnh sẽ hỏi mật khẩu, không có mật khẩu mặc định:

```powershell
cd backend
uv run --locked python -m app.cli create-admin --email quan.tri@example.com
```

## 5. Chạy ba kịch bản

Từ thư mục gốc của bản sao:

```powershell
powershell -ExecutionPolicy Bypass -File .\docs\tv2\ban-giao-tv1\chay-ba-ca.ps1
```

Script làm theo thứ tự:

1. Nạp danh mục mã (`seed-assets`, kết quả đúng là thoát 0).
2. Nạp giá mô phỏng (`import-prices --simulated`). Kết quả đúng là thoát **1**, kèm dòng `SPY 2026-10-14`. Đây là khoảng trống có chủ đích, không phải lỗi.
3. Đăng ký (nếu chưa có) và đăng nhập.
4. Với mỗi kịch bản: tạo danh mục, gửi giao dịch (mỗi giao dịch một `Idempotency-Key` riêng cho lần chạy này), rồi so từng trường kỳ vọng với phản hồi.

Mỗi lần chạy tạo danh mục mới, nên chạy lại được. Khi chạy lại, giá không bị nạp trùng.

Kết quả đúng: mọi dòng là `PASS`, dòng cuối là `Tong: N kiem tra, 0 FAIL`, mã thoát 0. Nếu có `FAIL`, dòng đó ghi trường, giá trị nhận được và giá trị kỳ vọng.

## 6. Kỳ vọng chính

| Kịch bản | Kiểm tra | Kết quả đúng |
|---|---|---|
| 1 | Định giá 19/10 | NAV `1050.00`, tiền mặt `550.00`, vị thế `500.00`, nguồn giá `fixture` |
| 1 | Hiệu suất ALL | TWR `0.00`, `observations = 4`, dòng tiền ròng `1050.00` |
| 2 | Định giá 13/10 | NAV `1000.00`, không có vị thế, không dùng giá |
| 2 | Hiệu suất ALL | TWR `null`, `no_data` / `no_nav_baseline`, `observations = 0` |
| 3 | Định giá 14/10 | `missing_prices`, NAV `null`, tiền mặt `600.00`, liệt kê (SPY, 14/10) |
| 3 | Định giá 19/10 | NAV `1000.00` sau khi giá trở lại |
| 3 | Hiệu suất ALL | TWR `null`, `missing_prices`, chuỗi có NAV `null` ngày 14/10 |

Cách tính đầy đủ nằm trong trường `ghi_chu` của từng tệp `ky-vong/`.

## 7. Ghi chú

- Giá trong gói là giá mô phỏng và chỉ đúng trong khoảng 13/10 đến 19/10/2026.
- Phản hồi tiếng Việt: PowerShell 5.1 đọc `application/json` không có charset theo Latin-1. Script chỉ so số và mã ASCII, không so nhãn tiếng Việt.
- Danh mục tạo ra có tên gắn thẻ thời gian, nên không cần xóa dữ liệu giữa các lần chạy.
- Script đặt `PYTHONUTF8` cho các lệnh `app.cli` của nó. Lệnh `seed-assets` không có biến này sẽ ghi dữ liệu rồi thoát 1 khi in tên tiếng Việt. Lỗi này nằm ở phần in của `app/cli.py`, không sửa trong gói này.

## 8. Đã kiểm chứng

Lần dựng thử ngày 18/11/2026 trên Windows 11, PowerShell 5.1, uv 0.11.13, PostgreSQL 17 (`postgres:17`) qua `compose.dev.yaml` cổng 5435:

- Bản sao sạch từ `tv2/t11-api-phan-tich` tại `e3e1e6a`, tạo bằng đường dẫn cục bộ vì nhánh chưa đẩy. Volume mới. Migration từ `0001` lên `0004`, `alembic current` in `0004 (head)`.
- `seed-assets`: thoát 0, 6 mã, khi có `PYTHONUTF8=1`.
- `import-prices --simulated`: `status=partial inserted=19 missing=1`, thoát 1, dòng `thiếu: SPY 2026-10-14`. Đúng như thiết kế gói.
- `chay-ba-ca.ps1`: 23 kiểm tra, 0 FAIL, thoát 0. Thử độ nhạy: đổi một giá trị kỳ vọng (NAV kịch bản 3 ngày 19/10 thành `1001.00`), script báo đúng 1 FAIL và thoát 1. Trả lại giá trị, chạy lại được 23 PASS.
- Dựng lại lần hai từ `71194b3` (bản sao mới, volume mới, cổng 5436): các bước mục 4 chạy đúng bằng PowerShell, trừ `docker compose` được chạy qua WSL vì Docker không có trên PATH của PowerShell máy này. Migration `0004 (head)`, `seed-assets` thoát 0, `import-prices` lần đầu `inserted=19 missing=1` thoát 1, chạy lại `inserted=0 unchanged=19`. `chay-ba-ca.ps1`: 23 kiểm tra, 0 FAIL.
- Chưa thử: `git clone` từ URL GitHub, vì nhánh chưa được đẩy tại thời điểm dựng. Sau khi đẩy, bước này cần được thử một lần nữa.
- Bộ kiểm tại `71194b3`: không DB, 467 passed và 478 skipped; có PostgreSQL 17 (`DATABASE_URL_TEST`), 945 passed, 0 lỗi. `kiem_tra_mau.py` khớp hợp đồng và JSON mẫu.
- Lỗi đã biết: `app/cli.py` in tiếng Việt sẽ lỗi trên console cp1258 nếu thiếu `PYTHONUTF8`. Ghi nhận cho TV2, không sửa trong gói này.
