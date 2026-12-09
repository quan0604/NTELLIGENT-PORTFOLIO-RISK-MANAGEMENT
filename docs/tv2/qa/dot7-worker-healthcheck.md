# DOT7 · Worker uvicorn bị giết khi tải nặng (healthcheck của supervisor)

Trạng thái: **đo xong, đã sửa** (timeout healthcheck 30 giây). Tái hiện bằng ứng dụng giả lập; chưa đo trên stack backend thật có tải.

## 1. Vấn đề

QA độc lập T36 (B4) ghi 2 lỗi 502 trên 320 yêu cầu khi chạy 8 luồng song song vào `risk`, `valuation`,
`audit-logs`. Nginx edge báo `upstream prematurely closed connection`, và log backend có dòng
`Child process [N] died` trùng thời điểm. Không có OOM (`oom_kill=0`), không traceback.

## 2. Giả thuyết

`backend/Dockerfile` chạy `uvicorn ... --workers ${WEB_CONCURRENCY:-2}`. Supervisor đa tiến trình của
uvicorn gửi ping cho từng worker. Thread trả ping (`always_pong`, thread daemon trong worker) không
trả lời trong `timeout_worker_healthcheck` (mặc định **5 giây**) thì supervisor gọi `process.kill()`
(SIGKILL) rồi ghi `Child process [N] died`. Khi worker đang chạy một phép tính giữ GIL lâu, thread
ping không được cấp GIL và worker bị coi là treo. Các request đang chạy trên worker đó đứt kết nối,
edge trả 502.

Nguồn đã đọc: `uvicorn/supervisors/multiprocess.py` (`keep_subprocess_alive`, `_healthcheck`,
`always_pong`) của uvicorn 0.54.0 khóa trong `backend/uv.lock`. Cờ `--timeout-worker-healthcheck`
có trong bản này, mặc định 5.

## 3. Môi trường đo

- Máy: Windows 11, 16 GiB RAM. Lúc bắt đầu còn khoảng 630 MiB trống do nhiều stack QA đang chạy
  (không đụng tới các container đó).
- Python 3.12.13 (uv 0.11.13), uvicorn 0.54.0, FastAPI 0.163.1 (môi trường `backend/.venv`, `uv sync --locked --group dev`).
- Container PostgreSQL riêng `iprm-w12-pg17` (postgres:17, cổng 127.0.0.1:55690) được dựng theo yêu cầu.
  Ứng dụng đo không dùng DB nên không cần migrate; container đã được dọn sau khi đo.
- Ứng dụng đo: [deploy/qa/w12_healthcheck_repro_app.py](../../../deploy/qa/w12_healthcheck_repro_app.py).
  Dùng ứng dụng giả lập vì máy chỉ còn ~1,5 GB RAM trống, không đủ để dựng stack đầy đủ có dữ liệu
  danh mục. Đây là hạn chế, xem mục 6.

## 4. Lệnh và kết quả

Tải: 4 yêu cầu `GET /chog` song song (mỗi yêu cầu giữ GIL khoảng 8 giây trong C), sau 7 giây khởi động.

Lượt A, mặc định (`--workers 2`, timeout 5 giây):

```
uvicorn w12_healthcheck_repro_app:app --app-dir deploy/qa --workers 2
```

| Yêu cầu | HTTP | Thời gian (s) |
|---|---|---|
| 1 | 200 | 8,53 |
| 2 | 000 (kết nối bị đóng) | 5,29 |
| 3 | 000 (kết nối bị đóng) | 5,21 |
| 4 | 000 (kết nối bị đóng) | 5,11 |

Log (đã lược dòng không liên quan, không có đường dẫn cá nhân):

```
INFO:     Started parent process [...]
INFO:     Started server process [...]
INFO:     Started server process [...]
INFO:     Waiting for child process [32608]
INFO:     Child process [32608] died
INFO:     Started server process [38344]
INFO:     Application startup complete.
INFO:     127.0.0.1:... - "GET /chog HTTP/1.1" 200 OK
```

Lượt B, cùng tải, `--timeout-worker-healthcheck 60`:

```
uvicorn w12_healthcheck_repro_app:app --app-dir deploy/qa --workers 2 --timeout-worker-healthcheck 60
```

| Yêu cầu | HTTP | Thời gian (s) |
|---|---|---|
| 1 | 200 | 8,73 |
| 2 | 200 | 16,60 |
| 3 | 200 | 24,12 |
| 4 | 200 | 24,05 |

Log: không có dòng `Child process ... died`. Bốn yêu cầu đều 200.

Đối chứng với tải Python thuần (`GET /hog`, 8 yêu cầu × 20 giây, mặc định 5 giây): 8 yêu cầu đều 200
trong khoảng 20,6–20,9 giây, không có dòng `died`. Vòng lặp Python có nhả GIL định kỳ nên thread ping
vẫn chạy. Vì vậy mấu chốt là **một đoạn tính toán giữ GIL liên tục trên 5 giây**, không phải tải CPU nói chung.

### Lượt C, sau sửa: `--timeout-worker-healthcheck 30`

Cùng tải như lượt A (4 yêu cầu `GET /chog`):

| Yêu cầu | HTTP | Thời gian (s) |
|---|---|---|
| 1 | 200 | 18,48 |
| 2 | 200 | 18,39 |
| 3 | 200 | 18,32 |
| 4 | 200 | 18,26 |

Log: 0 dòng `died`. Thời gian 18 giây vì mỗi worker xử lý tuần tự hai yêu cầu.

### Kiểm tra backend thật sau sửa

`uvicorn app.main:app --workers 2 --proxy-headers --forwarded-allow-ips 127.0.0.1 --timeout-worker-healthcheck 30`
với `DATABASE_URL` trỏ tới `iprm-w12-pg17`: khởi động được (hai `Application startup complete`),
`GET /api/v1/health` trả `200 {"status":"ok"}`. Chưa chạy tải lên backend thật.

### Kiểm tra tĩnh

`backend/tests/test_deploy_config.py`: 49 test passed (gồm kiểm cờ trong CMD, biến compose, mục `.env.example`).

## 5. Endpoint GET /portfolios/{id}/reports/{job_id}

Chưa đo: cần dữ liệu báo cáo thật trên stack đầy đủ, mà máy không đủ RAM để chạy. Không có kết luận về
việc treo 45 giây ở ca FX-3.

## 6. Kết luận và hạn chế

- **Đã chứng minh** cơ chế trong uvicorn 0.54.0: một worker có đoạn giữ GIL trên 5 giây bị supervisor
  giết và log `Child process [N] died`; request đang chạy trên worker đó đứt kết nối (client thấy 000,
  edge thấy 502). Với timeout 60 giây, cùng tải không còn bị giết.
- **Chưa chứng minh** cho backend thật: chưa chạy stack thật với dữ liệu danh mục, chưa xác định đoạn
  nào trong `risk`/`valuation`/`audit-logs` giữ GIL lâu như vậy. Các handler của backend là sync (không
  có `async def` trong `app/api`), nên chúng chạy trong threadpool; nguyên nhân thật trên máy QA có thể
  là giữ GIL trong C (pandas/Decimal/json lớn) hoặc tranh chấp tài nguyên ở cấp container. Cần đo trên
  stack thật có tải tương đương để khẳng định.
- **Sửa đã áp dụng**: `UVICORN_TIMEOUT_WORKER_HEALTHCHECK` mặc định 30 (Dockerfile, compose, `.env.example`).
  Với tải giữ GIL khoảng 8 giây thì 30 giây đủ; đoạn giữ GIL trên 30 giây vẫn bị giết.
- Cần đo lại trên QA: tải `risk`/`valuation`/`audit-logs` trên stack thật, rồi tìm `Child process ... died` trong log backend và 502 ở edge.
- Đánh đổi: worker treo thật được phát hiện chậm hơn (tối đa khoảng 30 giây thay vì 5 giây).
- Chưa làm: tái hiện trên stack backend thật; đo endpoint `GET /portfolios/{id}/reports/{job_id}` (ca FX-3 treo 45 giây). Chưa rõ nguyên nhân, không được chứng minh ở đây.
