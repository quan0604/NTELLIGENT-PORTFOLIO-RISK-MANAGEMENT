# QĐ-9 v2 · chốt: đối chiếu số HTTP với engine và báo cáo với worker thường trực

**Nhánh:** `tv2/v2-qd9-chot` từ `origin/main` 266874d. **Ngưỡng QĐ-9:** trung vị ≤ 20,0 s.
**Dữ liệu:** mô phỏng (`source=fixture`, `is_simulated=true`). Không có dữ liệu thật.
**Không sửa mã ứng dụng.** Chỉ thêm ba script đo và các tệp thô trong `docs/tv3/v2/`.
**Tệp thô và SHA-256 (nội dung LF):** `qd9-chot-v2-raw.sha256` cùng thư mục.

## 1. Kết luận

| Tầng | Kết quả | Trạng thái |
|---|---|---|
| Engine v2 (sổ hai tiền, hai sàn) | 2,572 s trung vị (số hồ sơ `qd9-engine-v2.md`, **không đo lại** trong lượt này) | Đạt ngưỡng 20 s |
| HTTP một lượt trọn (7 GET) | 10,008 s trung vị (số hồ sơ `qd9-http-v2.md`, **không đo lại**) | Đạt ngưỡng 20 s |
| Đối chiếu NAV / TWR / MDD HTTP với engine trên cùng dữ liệu DB | NAV khớp đến từng VND. TWR và MDD khớp ở 2 chữ số thập phân của phần trăm (1,83 % và 3,26 %), đúng độ chính xác API trả ra | **Điểm mở 1 đóng** |
| Báo cáo PDF toàn lịch sử, worker thường trực | **14,029 s** trung vị (1 làm nóng + 5 lượt) | Đạt ngưỡng 20 s, nhưng **đo trong điều kiện bận** (RAM trống < 1 GB, xem mục 5) |
| Báo cáo XLSX toàn lịch sử, worker thường trực | **14,119 s** trung vị (1 làm nóng + 5 lượt) | Đạt ngưỡng 20 s, **đo trong điều kiện bận** |
| Đối chứng cùng phiên: `app.worker --once`, PDF | 23,354 s trung vị (1 làm nóng + 5 lượt) | Chậm hơn worker thường trực khoảng 9,3 s |

**Kết luận QĐ-9 v2:** cả ba tầng đạt ngưỡng 20 s trên dữ liệu mô phỏng. Điểm mở 1 (đối chiếu số) đã đóng. Điểm mở 2 (thời gian báo cáo) đã có số đo và giải thích, nhưng số báo cáo là số đo trong điều kiện bận. Cần đo lại khi RAM trống ≥ 1 GB trước khi ghi nhận là chốt sạch. Không cần sửa mã để đạt được ngưỡng.

**Đính chính hồ sơ cũ (mục 3.4):** hồ sơ `qd9-http-v2.md` ghi đồng hồ server 6,7 s là thời gian sinh báo cáo và khoảng 10,8 s là khởi động worker. Đảo lại: 6,7 s là khoảng từ lúc tạo yêu cầu đến lúc worker bắt đầu xử lý (khởi động tiến trình). Phần còn lại là thời gian sinh báo cáo.

## 2. Điểm mở 1: đối chiếu NAV, TWR, MDD

**Cách làm.**
- Nạp DB thử bằng `qd9_http_seed.py` (500 giao dịch, 2.520 dòng giá, 353 dòng tỷ giá, 1 biểu phí XSTC, 1.260 phiên mỗi sàn). 8 lệnh mua UMOCK rơi vào ngày nghỉ XNYS được dời sang phiên XNYS kế tiếp, như hồ sơ cũ.
- HTTP: `valuation`, `performance?period=ALL`, `risk?period=ALL`, cùng `as_of=2025-10-31`, danh mục `a3ee57eb-…` (đường v2, `uses_v2_read = true`).
- Engine độc lập: `app.analytics.multicurrency.Book` dựng lại từ các dòng giao dịch, giá, tỷ giá và biểu phí đọc trực tiếp từ DB, qua `docs/tv3/v2/qd9_chot_doi_chieu.py`. Không dùng checkpoint của `qd9_multicurrency.py` để so, vì checkpoint đó dùng lịch ngày thường và không có lệnh dời.
- Tập ngày: 1.260 ngày = hợp của phiên XSTC (1.260) và XNYS (1.214 phiên), cùng tập ngày HTTP dùng cho chuỗi NAV.

| Chỉ số | HTTP | Engine trên DB | Lệch |
|---|---:|---:|---:|
| NAV cuối (VND) | 3.564.026.833 | 3.564.026.833,0000 | **0 VND** |
| NAV đầu (VND, 2021-01-04) | — (baseline `3499996550`) | 3.499.996.550,0000 | khớp |
| TWR | **1,83 %** | 1,829438 % (0,018294384604464824) | khớp ở 2 dp |
| MDD (chuỗi NAV) | **3,26 %** | 3,259185 % (0,032591850577346942) | khớp ở 2 dp |
| MDD (chuỗi lợi suất ngày, như `analytics_v2._max_drawdown`) | — | 3,259185 % | khớp |

**Khớp đến bao nhiêu chữ số.** NAV khớp đến VND (10 chữ số). TWR và MDD được API trả ở 2 chữ số thập phân của phần trăm, nên chỉ khẳng định khớp ở đó (sai khác < 0,005 điểm phần trăm). Không khẳng định khớp sâu hơn vì API không trả số đầy đủ.

**Kiểm khung chạy.** Engine trên bộ dựng checkpoint (không đọc DB) cho NAV `3564026833`, TWR `0.018294384604464824401041195`, MDD `0.03259185057734694209926605630`, đúng từng chữ số với checkpoint `qd9-engine-v2-raw.json`.

**Lệch và nguyên nhân (không có lệch trên 3 chỉ số, phân tích từng yếu tố):**
- **Lịch.** Hợp XSTC ∪ XNYS bằng tập ngày thường (1.260 ngày), nên lịch không tạo khác biệt ở đây. Lịch XNYS chỉ bỏ 46 ngày nghỉ, và các ngày đó đều đã có trong XSTC.
- **Dời lệnh.** 8 lệnh bị dời một hoặc vài phiên (seq 110, 120, 236, 278, 360, 406, 446, 456). So chuỗi NAV từng ngày của sổ DB (đã dời) với checkpoint trên cùng lịch ngày thường: **0 trên 1.260 ngày khác nhau**. Lý do: giá mua bằng đúng giá đóng cửa của ngày gốc trong dữ liệu mô phỏng, và ngày gốc là ngày nghỉ XNYS nên giá đó cũng là giá định giá của ngày gốc. Đây là đặc thù của dữ liệu mô phỏng, không phải bằng chứng cho dữ liệu thật: với giá thật thay đổi trong khoảng dời, NAV các ngày trong khoảng đó sẽ lệch.
- **Phí.** Phí mua UMOCK bằng 0 (không có biểu phí XNYS trong fixture, cả engine lẫn HTTP). Phí VMOCK khớp đến VND ở NAV cuối, nên tổng phí khớp. Tổng phí lưu trong DB là 862.367 VND.

## 3. Điểm mở 2: thời gian báo cáo với worker thường trực

### 3.1 Worker trong mã nguồn
`backend/app/worker.py` không có `--once` chạy `build_scheduler()`: một `BlockingScheduler` chỉ có tác vụ `sample` mỗi 5 phút. Tác vụ này không xử lý `build-reports`. Vì vậy trong app **không có chế độ thường trực nào xử lý báo cáo**; nếu chỉ chạy `python -m app.worker` thì báo cáo sẽ nằm ở `queued`.

**Cách đo.** `docs/tv3/v2/qd9_chot_worker.py` giữ một tiến trình sống và gọi đúng hàm `run_b4_job(job="build-reports")` của app khi có báo cáo queued, kiểm mỗi 0,1 s. Không sửa mã app. Mỗi lượt ghi một dòng vào `qd9-chot-worker-batches.jsonl`.

### 3.2 Phương pháp
- `docs/tv3/v2/qd9_chot_report_bench.py`: đo từ `POST /portfolios/{id}/reports` đến khi `GET` trạng thái trả `done`, poll mỗi 0,25 s. Tải tệp (`GET …/file`) nằm ngoài cửa sổ đo; băm SHA-256 tệp tải về và so với `file_sha256` của API.
- Mỗi định dạng: 1 lượt làm nóng (không tính) + 5 lượt đo. Tổng 12 báo cáo, tuần tự, dưới giới hạn 20 báo cáo/10 phút. Không có lượt nào bị 429.
- Khoảng tuần tự: PDF xong mới đến XLSX; không chạy song song.

### 3.3 Kết quả

**Worker thường trực (chính)**

| Lượt | PDF: client (s) | PDF: worker trong tiến trình (s) | XLSX: client (s) | XLSX: worker trong tiến trình (s) |
|---|---:|---:|---:|---:|
| Làm nóng | 20,377 | 20,071 | 14,204 | 14,018 |
| 1 | 14,029 | 13,765 | 14,023 | 13,704 |
| 2 | 13,222 | 13,036 | 13,360 | 13,192 |
| 3 | 13,918 | 13,682 | 14,119 | 14,021 |
| 4 | 16,172 | 16,037 | 14,806 | 14,620 |
| 5 | 14,596 | 14,240 | 14,512 | 14,365 |
| **Trung vị (5 lượt đo)** | **14,029** | **13,765** | **14,119** | **14,021** |

- Độ trễ giữa đồng hồ client và worker: ~0,26 s (PDF) và ~0,10 s (XLSX). Nằm trong chu kỳ poll 0,25 s.
- Đồng hồ server `finished_at − created_at`: 0,070 s (PDF) và 0,040 s (XLSX) trung vị. Số này **không** đo thời gian sinh báo cáo. `finished_at` được gán bằng `now` truyền vào `run_job` là thời điểm đầu lô (`reports.py` dòng 600 và 678), nên số này chỉ là độ trễ nhận việc.
- Tệp: PDF 85.651 byte, SHA-256 giống nhau ở cả 6 lượt. XLSX 25.855–25.861 byte, SHA-256 khác nhau giữa các lượt (6 giá trị khác), nhưng API `file_sha256` khớp tệp tải về ở mỗi lượt. Nguyên nhân khác biệt nội dung XLSX chưa kiểm (có thể do dấu thời gian trong gói tệp).

**Đối chứng cùng phiên: `app.worker --once` (PDF, 1 làm nóng + 5 lượt)**

| Lượt | Wall client (s) | Wall tiến trình worker (s) | Đồng hồ server (s) |
|---|---:|---:|---:|
| Làm nóng | 23,956 | 23,918 | 8,473 |
| 1 | 22,486 | 22,455 | 8,172 |
| 2 | 23,354 | 23,299 | 8,283 |
| 3 | 22,081 | 22,030 | 7,646 |
| 4 | 25,361 | 25,325 | 8,293 |
| 5 | 23,656 | 23,592 | 8,708 |
| **Trung vị** | **23,354** | | **8,283** |

Khởi động `--once` với hàng đợi rỗng (không có việc): 10,166 / 8,087 / 8,448 s, trung vị **8,448 s** (`qd9-chot-startup-raw.json`).

**Phân rã cùng phiên.** `--once` 23,35 s ≈ khởi động ~8,3 s (đồng hồ server, khớp với đo khởi động 8,4 s) + sinh báo cáo ~15 s. Worker thường trực 14,03 s ≈ sinh báo cáo ~13,8 s (đo trong tiến trình) + độ trễ poll. Tiết kiệm do không khởi động lại tiến trình: **~9,3 s** trên cùng phiên, cùng điều kiện bận.

### 3.4 So với hồ sơ cũ (`--once`, 17,68 s PDF và 17,38 s XLSX)
- Số cũ đo khi RAM trống 1,1–1,6 GB. Số hôm nay đo khi RAM trống 0,3–0,8 GB. **Không so trực tiếp được** các số tuyệt đối.
- Theo phân rã trên, khởi động `--once` khoảng 8 s (không phải 10,8 s như hồ sơ cũ suy luận). Phần sinh báo cáo hôm nay khoảng 15 s, lớn hơn ~10,8 s suy ra từ hồ sơ cũ. Mức chênh này có thể do RAM bận hơn hôm nay, nhưng chưa kiểm được. Cần đo lại khi máy rảnh để xác nhận.
- Các số cũ `--once` vẫn đúng về tổng wall. Chỉ cách diễn giải phân rã là sai (xem mục 1).

## 4. Trạng thái máy

Đo bằng `snapshot()` của `qd9_http_bench.py` (RAM trống, CPU trung bình 3 s, 6 tiến trình chiếm RAM nhiều nhất). Chạy tuần tự, không song song.

| Thời điểm | RAM trống (GB) | CPU trung bình (%) | Bận? |
|---|---:|---:|---|
| Trước chuỗi PDF (resident) | 0,44 | 10,3 | Có (RAM < 1 GB) |
| Sau chuỗi PDF (resident) | 0,32 | 11,8 | Có (RAM < 1 GB) |
| Trước chuỗi XLSX (resident) | 0,32 | 9,8 | Có (RAM < 1 GB) |
| Sau chuỗi XLSX (resident) | 0,46 | 9,5 | Có (RAM < 1 GB) |
| Trước chuỗi PDF (`--once`) | 0,75 | 11,7 | Có (RAM < 1 GB) |
| Sau chuỗi PDF (`--once`) | 0,84 | 8,9 | Có (RAM < 1 GB) |

Đầu phiên RAM trống là 1,49 GB. Trong suốt đo, RAM chỉ còn 0,3–0,8 GB do các tiến trình đang chạy: WSL VM (`vmmemWSL`, ~1,5 GB), phiên Claude khác, Defender, cùng PostgreSQL 17 và uvicorn của lượt này. CPU không lúc nào vượt 50 %. Theo quy tắc của tác vụ, **toàn bộ số báo cáo đo trong điều kiện bận**. Không dừng container của người khác để giải phóng RAM (không chạm container không thuộc lượt này).

## 5. Điều kiện đo và hạn chế còn lại

1. **Điều kiện bận** (mục 4): RAM trống dưới 1 GB suốt đo. Số báo cáo là số đo trong điều kiện này. Chưa có số đo trên máy rảnh.
2. **Worker thường trực là harness.** Chế độ `python -m app.worker` không `--once` không xử lý `build-reports` (mục 3.1). Harness giữ tiến trình sống và gọi đúng hàm của app; đường đi sản phẩm (queue, ghi tệp, job_runs) là của app. Chưa có chế độ worker thường trực trong sản phẩm. Đây là phát hiện cần đưa vào backlog, không sửa ở lượt này.
3. **Độ phân giải đo.** Poll 0,25 s làm mỗi số đo cộng tối đa một chu kỳ. Phân tán lượt PDF 13,2–16,2 s, nên trung vị có sai số vài trăm ms.
4. **Số lượng.** Chỉ 5 lượt đo mỗi định dạng, một người dùng, tuần tự. `--once` chỉ đo PDF (XLSX `--once` sẽ vượt 20 báo cáo/10 phút nếu chạy thêm trong cùng cửa sổ).
5. **Engine và HTTP không đo lại** trong lượt này. Các số 2,572 s và 10,008 s là từ hồ sơ trước (`qd9-engine-v2.md`, `qd9-http-v2.md`).
6. **Chưa nginx, chưa TLS.** uvicorn 1 worker, `COOKIE_SECURE=false`, chạy HTTP cục bộ `127.0.0.1`.
7. **Container PostgreSQL 17 không giới hạn tài nguyên** (khác cấu hình compose). Không chạy `docker compose`.
8. **Chưa bản dựng T38/ZIP.** Chạy từ nhánh `tv2/v2-qd9-chot` (từ `origin/main` 266874d) với Python của `backend/.venv`.
9. **Dữ liệu mô phỏng.** Tỷ giá và giá là fixture; biểu phí chỉ có XSTC.
10. **TWR và MDD của API** có 2 chữ số thập phân của phần trăm. Không đối chiếu được sâu hơn ở tầng HTTP.
11. **Chưa kiểm nguyên nhân** khác biệt nội dung XLSX giữa các lượt.

## 6. Tệp và SHA-256

Scripts (thêm trong lượt này):
- `docs/tv3/v2/qd9_chot_doi_chieu.py`: engine độc lập trên DB, so với HTTP, kiểm khung bằng checkpoint.
- `docs/tv3/v2/qd9_chot_worker.py`: worker thường trực (harness).
- `docs/tv3/v2/qd9_chot_report_bench.py`: đo báo cáo, `--worker resident` (chính) hoặc `--worker once` (đối chứng).

Tệp thô (cùng thư mục `nghiem-thu/`), SHA-256 nằm trong `qd9-chot-v2-raw.sha256`:
- `qd9-chot-doi-chieu-raw.json`: NAV, TWR, MDD của ba lượt tính và so với HTTP; danh sách 8 lệnh dời; tóm tắt lệch NAV từng ngày (0 trên 1.260 ngày).
- `qd9-chot-http-raw.json`: phản hồi HTTP `valuation`, `performance?period=ALL`, `risk?period=ALL` với `as_of=2025-10-31`.
- `qd9-chot-report-raw.json`: báo cáo worker thường trực (từng lượt, SHA-256 tệp, trạng thái máy).
- `qd9-chot-once-raw.json`: báo cáo `--once`, PDF cùng phiên (đối chứng).
- `qd9-chot-startup-raw.json`: khởi động `--once` với hàng đợi rỗng.
- `qd9-chot-worker-batches.jsonl`: nhật ký từng lô của worker thường trực.

Lệnh chạy (biến môi trường như `DATABASE_URL`, `SECRET_KEY`, `IPRM_REPORT_DIR`, `QD9_HTTP_PASSWORD` đặt trong môi trường của phiên, không ghi vào Git):

```powershell
cd backend
uv sync --locked
uv run alembic upgrade head
$env:PYTHONPATH = "."
uv run --locked python ../docs/tv3/v2/qd9_http_seed.py
uv run --no-sync uvicorn app.main:app --host 127.0.0.1 --port 18811 --workers 1
$env:PYTHONPATH = "."
uv run --no-sync python ../docs/tv3/v2/qd9_chot_doi_chieu.py --portfolio-id <uuid> --out ../docs/tv3/v2/nghiem-thu/qd9-chot-doi-chieu-raw.json
uv run --no-sync python ../docs/tv3/v2/qd9_chot_worker.py --log <tệp.jsonl> --stop-file <tệp> --max-seconds 1800
uv run --no-sync --with httpx python ../docs/tv3/v2/qd9_chot_report_bench.py --portfolio-id <uuid> --period-start 2021-01-04 --period-end 2025-10-31 --out ../docs/tv3/v2/nghiem-thu/qd9-chot-report-raw.json
```

## 7. Dọn dẹp

- Container `iprm-qd9chot-pg17` (cổng 55820) được xóa khi xong. Container của người khác (`iprm-v2s0-pg17`, `iprm-v2s1a-pg17`, `iprm-uidemo-pg`, `iprm-v2b5-pg`) không bị chạm.
- uvicorn (cổng 18811) và worker thường trực đã dừng.
- Tệp môi trường và mật khẩu tạm nằm trong thư mục scratchpad, ngoài repo, đã xóa. Không có khóa, mật khẩu, cookie, email hay đường dẫn cá nhân trong tệp thô.
