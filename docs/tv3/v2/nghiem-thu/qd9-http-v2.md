# QĐ-9 v2 · đo HTTP và sinh báo cáo (tầng API)

**Nhánh:** `tv2/v2-qd9-http` từ `origin/main` 478c7b9. **Ngưỡng QĐ-9:** trung vị ≤ 20,0 s.
**Dữ liệu:** mô phỏng (`source=fixture`, `is_simulated=true`). **Không** dùng dữ liệu thật.
**Bảng số thô:** `qd9-http-v2-raw.json` (cùng thư mục). SHA-256 trên nội dung LF:
`806deaee03b8436a9a3346fdaf6bcdab3cca646a9e6c9f81c28e51bd3b20c34d`.

## 1. Kết luận

| Hạng mục | Trung vị | Ghi chú |
|---|---:|---|
| **Một lượt trọn** (7 GET, tuần tự) | **10,008272 s** | 5 lượt: 10,366 / 11,423 / 10,008 / 9,397 / 9,321 s. **Đạt ngưỡng 20,0 s.** |
| Tổng các endpoint (cộng trung vị) | 9,781261 s | Chênh ~0,23 s là thời gian nhận/đọc thân yêu cầu cộng dồn. |
| Báo cáo PDF, toàn lịch sử | 17,681536 s | Từ POST đến có tệp (ranh giới bên dưới). **Vượt 15 s, gần 20 s.** |
| Báo cáo XLSX, toàn lịch sử | 17,375502 s | Cùng ranh giới. **Vượt 15 s, gần 20 s.** |

Theo quy tắc của tác vụ: tổng lượt **không** vượt 20,0 s và **không** trên 15 s, nên không cần profile cho phần endpoint. Hai dòng báo cáo **trên 15 s** được nêu rõ ở mục 5; chưa tối ưu, chưa sửa mã.

## 2. Ranh giới đo

**So với v1** (`docs/tv3/t21-thuat-toan.md` mục 10.2 và 12): v1 đo **một endpoint** `GET /portfolios/{id}/performance` qua edge nginx, 500 giao dịch, 3 mã, 1.260 phiên XNYS. Số v1 **18,586347 s** là trung vị của endpoint đó. Số v2 ở đây **khác về phạm vi**, nên không so sánh trực tiếp (xem mục 6).

**Đo ở đây:**
- Client là Python `httpx` gọi HTTP thật tới `uvicorn` cục bộ (`127.0.0.1:18811`, một worker). Không có nginx, không TLS.
- Thời gian đo từ trước yêu cầu đầu đến khi đọc xong thân yêu cầu cuối. Không tính khởi động tiến trình, không tính dựng dữ liệu.
- **Lượt trọn** = tuần tự: `valuation`, `performance?period=ALL`, `risk?period=ALL`, `allocation?dimension=symbol|exchange|currency`, `benchmark?period=ALL`; tất cả với `as_of=2025-10-31` tường minh.
- Lượt làm nóng không tính; sau đó 5 lượt đo.
- **Báo cáo:** `POST /portfolios/{id}/reports` (format `pdf` và `xlsx`, `period_kind=custom`, từ `2021-01-04` đến `2025-10-31`) → worker `python -m app.worker --once --job build-reports` (tiến trình con, đo wall) → `GET` trạng thái → `GET .../file`. Làm nóng 1 + 5 lượt mỗi định dạng.
- **Thời gian từ yêu cầu đến tệp** = POST + wall của worker + GET trạng thái. Đồng hồ server (`finished_at − created_at`) được ghi kèm, không dùng làm số chính.

## 3. Cỡ tải và cấu hình

- Danh mục: `b38033dd-098d-47b8-ada5-52cc492c5018`, base **VND**, đường v2 (`uses_v2_read = true`, kiểm trong seed và qua HTTP).
- Tải: 2 mã VMOCK (XSTC/VND) và UMOCK (XNYS/USD), 1.260 phiên giá mỗi mã, tỷ giá USD/VND mỗi 5 ngày (353 dòng), 500 giao dịch (nạp VND, nạp USD, 498 mua). Cùng sinh bởi `qd9_multicurrency.build_workload(1260, 500)`.
- Chỉ số so sánh (mô phỏng): `VNINDEX`, `VN30`, `SPX` (1.097 dòng giá, do `seed_demo_benchmarks` và `seed_benchmark_prices` của app).
- Khác biệt có chủ đích với engine-level (xem mục 6 hạn chế):
  - 8 lệnh mua UMOCK rơi vào ngày nghỉ XNYS được dời sang phiên XNYS kế tiếp, giữ nguyên giá.
  - Phí mua VMOCK được tính lúc ghi theo `fees_vn` (vì `_event_of` đọc phí đã lưu).
- Stack: PostgreSQL 17 trong container `iprm-qd9http-pg17` (cổng 55810, **không giới hạn CPU/RAM**), `alembic upgrade head` tới `0010_price_rules`. Python 3.13.1 (uv). Không dùng `docker compose`.

**Lệnh chạy** (mật khẩu, email thử và SECRET_KEY đọc từ tệp môi trường ngoài repo, không ghi vào Git):

```powershell
cd backend
uv sync --locked
uv run alembic upgrade head
uv run python ../docs/tv3/v2/qd9_http_seed.py
uv run uvicorn app.main:app --host 127.0.0.1 --port 18811 --workers 1
# bên ngoài, tuần tự:
$env:PYTHONPATH = "."
python ../docs/tv3/v2/qd9_http_bench.py --portfolio-id b38033dd-098d-47b8-ada5-52cc492c5018 --period-start 2021-01-04 --period-end 2025-10-31 --out ../docs/tv3/v2/nghiem-thu/qd9-http-v2-raw.json
```

Biến môi trường của server: `COOKIE_SECURE=false` (chỉ cho HTTP cục bộ), `IPRM_REPORT_DIR` trỏ tới thư mục ngoài repo.

## 4. Từng lượt và trung vị

### 4.1 Endpoint (`endpoints`, 1 làm nóng không tính, 5 lượt đo)

| Endpoint | Lượt 1 | Lượt 2 | Lượt 3 | Lượt 4 | Lượt 5 | **Trung vị** | HTTP | Byte |
|---|---:|---:|---:|---:|---:|---:|---|---:|
| valuation | 0,052310 | 0,073135 | 0,049014 | 0,054744 | 0,053847 | **0,053847** | 200 | 1.131 |
| performance (ALL) | 2,984449 | 4,100143 | 3,272500 | 3,174746 | 3,063089 | **3,174746** | 200 | 105.240 |
| risk (ALL) | 3,144768 | 3,644911 | 3,285986 | 3,148129 | 2,890823 | **3,148129** | 200 | 2.821 |
| allocation symbol | 0,197835 | 0,058478 | 0,054644 | 0,050972 | 0,169697 | **0,058478** | 200 | 575 |
| allocation exchange | 0,158765 | 0,055578 | 0,053996 | 0,047056 | 0,047200 | **0,053996** | 200 | 573 |
| allocation currency | 0,057695 | 0,062659 | 0,056059 | 0,044406 | 0,046134 | **0,056059** | 200 | 569 |
| benchmark (ALL) | 3,769938 | 3,427758 | 3,236006 | 2,876825 | 3,049908 | **3,236006** | 200 | 18.896 |
| **Tổng lượt** | 10,365829 | 11,422728 | 10,008272 | 9,396938 | 9,320759 | **10,008272** | | |

Chậm nhất: `performance` (trung vị 3,175 s, 105 KB), `benchmark` (3,236 s), `risk` (3,148 s). Ba endpoint này chiếm ~9,6 s trong 9,78 s.

### 4.2 Báo cáo toàn lịch sử (`reports`)

| Định dạng | Trung vị từ yêu cầu đến tệp | POST (trung vị) | Worker wall (trung vị) | Server finished − created (trung vị) | Tải (trung vị) | Kích thước | Trạng thái |
|---|---:|---:|---:|---:|---:|---:|---|
| PDF | **17,681536 s** | 0,011093 s | 17,646519 s | 6,813975 s | 0,009577 s | 85.651 byte (ổn định 6/6 lượt) | `done`, GET file 200, 6/6 lượt |
| XLSX | **17,375502 s** | 0,011136 s | 17,329128 s | 6,621756 s | 0,009264 s | 25.856 byte (25.855 ở làm nóng) | `done`, GET file 200, 6/6 lượt |

Lượt PDF đo (5 lượt không tính làm nóng): 17,879 / 17,677 / 17,979 / 17,682 / 17,117 s; lượt XLSX: 17,253 / 17,750 / 17,533 / 17,340 / 17,375 s.

## 5. Điều cần chú ý

- **Báo cáo trên 15 s (PDF 17,68 s; XLSX 17,38 s), gần ngưỡng 20 s.** Đây là số đo riêng, không phải "lượt trọn". Khoảng ~6,8 s theo đồng hồ server nằm trong worker; khoảng ~10,8 s còn lại (17,65 − 6,81) nằm ngoài dấu thời gian của job (khởi động tiến trình Python và nạp module, quét hàng đợi). Chưa xác định nguyên nhân cụ thể. **Đề xuất (chưa làm):** chạy `cProfile` trên `python -m app.worker --once --job build-reports` và đo riêng nạp module, dựng sổ, `render`. Không sửa mã trong đợt này.
- Mỗi định dạng có tệp báo cáo đã kiểm: API trả `file_sha256` khớp DB ở mỗi lượt (`all_ok = true`). Số SHA theo từng lượt không được lưu trong JSON thô; XLSX có chênh 1 byte giữa lượt làm nóng và các lượt đo (có thể do dấu thời gian trong tệp).
- **Lỗi đã sửa trong quá trình đo:** lượt báo cáo đầu tiên (`run1`) không có `IPRM_REPORT_DIR` trong môi trường của worker, nên tệp ghi vào thư mục mặc định `C:\data\reports` và API trả 404. Số liệu đó đã loại; lượt đo báo cáo hợp lệ là `run2`, chạy sau khi hết cửa sổ giới hạn 20 báo cáo/10 phút. Thư mục `C:\data\reports` do lượt lỗi tạo ra đã xóa khi dọn dẹp.

## 6. So sánh và hạn chế

**So với v1 (18,586 s):** không so sánh trực tiếp được. v1 đo **một** endpoint `/performance` qua edge nginx, trên cấu hình có giới hạn CPU/RAM của container (backend 1,5 CPU/1 GiB, PostgreSQL 0,5 CPU/256 MiB); bộ dữ liệu khác (3 mã USD, `PERFA/PERFB/PERFC`). Số ở đây đo **không edge**, **không giới hạn** tài nguyên container, nhiều endpoint hơn, dữ liệu đa tiền. Chỉ có thể nói: endpoint `/performance` v2 trên máy này cho **3,17 s**, còn v1 đo **18,59 s**; hai con số không cùng điều kiện nên không kết luận v2 nhanh hơn v1 bao nhiêu.

**So với engine v2 (2,572191 s, `qd9-engine-v2.md`):** `/performance` v2 cao hơn engine khoảng **0,6 s** (3,17 s so với 2,57 s), phần chênh là nạp dữ liệu, serial JSON và HTTP. Tuy nhiên engine dùng lịch trùng ngày (weekday) cho cả hai sàn, còn HTTP dùng lịch XNYS thật và đã dời 8 lệnh; **chưa đối chiếu giá trị NAV/TWR HTTP với checkpoint engine** nên chưa khẳng định cùng kết quả.

**Hạn chế (bắt buộc đọc):**
1. Máy phát triển, không phải môi trường chấm. RAM trống chỉ 1,1–1,6 GB trong suốt đo (ngưỡng bận là 1 GB); CPU trung bình 2–10 %. Không đạt trạng thái "bận", nhưng sát ngưỡng RAM.
2. Chưa chạy trên bản dựng T38/ZIP; chạy từ nhánh `tv2/v2-qd9-http` (từ `origin/main` 478c7b9) với uvicorn 1 worker, chế độ phát triển.
3. Không qua nginx/edge TLS; cookie không Secure (`COOKIE_SECURE=false`) vì chạy HTTP cục bộ.
4. Container PostgreSQL không có giới hạn CPU/RAM (khác cấu hình chuẩn của v1 và của compose).
5. Dữ liệu hoàn toàn mô phỏng; 8 lệnh mua UMOCK được dời ngày do lịch XNYS thật.
6. Chưa đối chiếu NAV/TWR HTTP với checkpoint engine (mục 6 đoạn trên).
7. Chỉ một danh mục, một người dùng, tuần tự; không phải benchmark tải song song.
8. Thời gian báo cáo gồm cả khởi động worker; số đo server riêng trong bảng để so sánh.

## 7. Trạng thái máy

| Thời điểm | RAM trống (GB) | CPU trung bình 3 s (%) | Bận? |
|---|---:|---:|---|
| Trước chuỗi endpoint | 1,31 | 3,8 | Không |
| Sau endpoint, trước báo cáo (run1) | 1,10 | 9,6 | Không |
| Sau chuỗi endpoint (run1) | 1,21 | 9,9 | Không |
| Trước báo cáo (run2) | 1,63 | 2,4 | Không |
| Sau báo cáo (run2) | 1,42 | 1,7 | Không |

Tiến trình khác đang chạy trên máy (không dừng, không chạm): `iprm-v2s0-pg17`, `iprm-v2s1a-pg17`, `iprm-uidemo-pg`, `iprm-v2b5-pg`.
