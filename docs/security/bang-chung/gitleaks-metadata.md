# Phân loại phát hiện gitleaks (giá trị đã che)

Tổng: 37 mục. Nguồn: `gitleaks-findings-scoped.json`. Không có giá trị bí mật nào trong tệp này;
cột Match lấy nguyên từ báo cáo gitleaks đã chạy với `--redact`.

## Tổng hợp

| Lớp đề xuất | Số mục |
|---|---|
| hash-SHA-256 (không phải bí mật; chờ xác nhận) | 18 |
| test-fixture (giá trị thử; đề xuất allowlist theo tệp) | 14 |
| tài-liệu-ví-dụ (đề xuất allowlist theo tệp) | 4 |
| stub-key trong compose thử (cần chủ dự án xác nhận) | 1 |

## Từng mục

| ID | Tệp: dòng | Rule | Match (đã che) | Entropy | Lớp đề xuất |
|---|---|---|---|---|---|
| GL-01 | `backend/tests/test_db_outage.py:27` | generic-api-key | `password": "REDACTED"` | 3.52 | test-fixture (giá trị thử; đề xuất allowlist theo tệp) |
| GL-02 | `backend/tests/test_login_attempts_pg.py:29` | generic-api-key | `WRONG_PASSWORD = "REDACTED"` | 3.61 | test-fixture (giá trị thử; đề xuất allowlist theo tệp) |
| GL-03 | `backend/tests/test_login_concurrency_pg.py:51` | generic-api-key | `WRONG_PASSWORD = "REDACTED"` | 3.61 | test-fixture (giá trị thử; đề xuất allowlist theo tệp) |
| GL-04 | `backend/tests/test_transactions_pg.py:502` | generic-api-key | `key="REDACTED"` | 3.64 | test-fixture (giá trị thử; đề xuất allowlist theo tệp) |
| GL-05 | `backend/tests/test_transactions_pg.py:505` | generic-api-key | `key="REDACTED"` | 3.64 | test-fixture (giá trị thử; đề xuất allowlist theo tệp) |
| GL-06 | `backend/tests/test_transactions_pg.py:515` | generic-api-key | `key="REDACTED"` | 3.64 | test-fixture (giá trị thử; đề xuất allowlist theo tệp) |
| GL-07 | `backend/tests/test_transactions_pg.py:517` | generic-api-key | `key="REDACTED"` | 3.64 | test-fixture (giá trị thử; đề xuất allowlist theo tệp) |
| GL-08 | `backend/tests/test_transactions_pg.py:526` | generic-api-key | `key="REDACTED"` | 3.64 | test-fixture (giá trị thử; đề xuất allowlist theo tệp) |
| GL-09 | `backend/tests/test_transactions_pg.py:528` | generic-api-key | `key="REDACTED"` | 3.64 | test-fixture (giá trị thử; đề xuất allowlist theo tệp) |
| GL-10 | `backend/tests/test_transactions_pg.py:534` | generic-api-key | `key="REDACTED"` | 3.64 | test-fixture (giá trị thử; đề xuất allowlist theo tệp) |
| GL-11 | `backend/tests/test_transactions_pg.py:536` | generic-api-key | `key="REDACTED"` | 3.64 | test-fixture (giá trị thử; đề xuất allowlist theo tệp) |
| GL-12 | `backend/tests/test_transactions_pg.py:545` | generic-api-key | `key="REDACTED"` | 3.64 | test-fixture (giá trị thử; đề xuất allowlist theo tệp) |
| GL-13 | `backend/tests/test_transactions_pg.py:549` | generic-api-key | `key="REDACTED"` | 3.64 | test-fixture (giá trị thử; đề xuất allowlist theo tệp) |
| GL-14 | `deploy/compose.t18-stub.yaml:22` | generic-api-key | `TWELVE_DATA_API_KEY: "REDACTED"` | 3.66 | stub-key trong compose thử (cần chủ dự án xác nhận) |
| GL-15 | `docs/tv2/ban-giao-tv1/chay-ba-ca.ps1:12` | generic-api-key | `Password = "REDACTED"` | 3.52 | tài-liệu-ví-dụ (đề xuất allowlist theo tệp) |
| GL-16 | `docs/tv2/thu-api-t08.md:26` | generic-api-key | `password = "REDACTED"` | 3.52 | tài-liệu-ví-dụ (đề xuất allowlist theo tệp) |
| GL-17 | `docs/tv2/thu-api-t11-2.md:36` | generic-api-key | `password = "REDACTED"` | 3.52 | tài-liệu-ví-dụ (đề xuất allowlist theo tệp) |
| GL-18 | `docs/tv2/thu-api-t11.md:33` | generic-api-key | `password = "REDACTED"` | 3.52 | tài-liệu-ví-dụ (đề xuất allowlist theo tệp) |
| GL-19 | `docs/tv3/v2/nghiem-thu/qd9-chot-once-raw.json:16` | generic-api-key | `file_sha256_api": "REDACTED"` | 3.89 | hash-SHA-256 (không phải bí mật; chờ xác nhận) |
| GL-20 | `docs/tv3/v2/nghiem-thu/qd9-chot-once-raw.json:34` | generic-api-key | `file_sha256_api": "REDACTED"` | 3.89 | hash-SHA-256 (không phải bí mật; chờ xác nhận) |
| GL-21 | `docs/tv3/v2/nghiem-thu/qd9-chot-once-raw.json:52` | generic-api-key | `file_sha256_api": "REDACTED"` | 3.89 | hash-SHA-256 (không phải bí mật; chờ xác nhận) |
| GL-22 | `docs/tv3/v2/nghiem-thu/qd9-chot-once-raw.json:70` | generic-api-key | `file_sha256_api": "REDACTED"` | 3.89 | hash-SHA-256 (không phải bí mật; chờ xác nhận) |
| GL-23 | `docs/tv3/v2/nghiem-thu/qd9-chot-once-raw.json:88` | generic-api-key | `file_sha256_api": "REDACTED"` | 3.89 | hash-SHA-256 (không phải bí mật; chờ xác nhận) |
| GL-24 | `docs/tv3/v2/nghiem-thu/qd9-chot-once-raw.json:106` | generic-api-key | `file_sha256_api": "REDACTED"` | 3.89 | hash-SHA-256 (không phải bí mật; chờ xác nhận) |
| GL-25 | `docs/tv3/v2/nghiem-thu/qd9-chot-report-raw.json:16` | generic-api-key | `file_sha256_api": "REDACTED"` | 3.89 | hash-SHA-256 (không phải bí mật; chờ xác nhận) |
| GL-26 | `docs/tv3/v2/nghiem-thu/qd9-chot-report-raw.json:32` | generic-api-key | `file_sha256_api": "REDACTED"` | 3.89 | hash-SHA-256 (không phải bí mật; chờ xác nhận) |
| GL-27 | `docs/tv3/v2/nghiem-thu/qd9-chot-report-raw.json:48` | generic-api-key | `file_sha256_api": "REDACTED"` | 3.89 | hash-SHA-256 (không phải bí mật; chờ xác nhận) |
| GL-28 | `docs/tv3/v2/nghiem-thu/qd9-chot-report-raw.json:64` | generic-api-key | `file_sha256_api": "REDACTED"` | 3.89 | hash-SHA-256 (không phải bí mật; chờ xác nhận) |
| GL-29 | `docs/tv3/v2/nghiem-thu/qd9-chot-report-raw.json:80` | generic-api-key | `file_sha256_api": "REDACTED"` | 3.89 | hash-SHA-256 (không phải bí mật; chờ xác nhận) |
| GL-30 | `docs/tv3/v2/nghiem-thu/qd9-chot-report-raw.json:96` | generic-api-key | `file_sha256_api": "REDACTED"` | 3.89 | hash-SHA-256 (không phải bí mật; chờ xác nhận) |
| GL-31 | `docs/tv3/v2/nghiem-thu/qd9-chot-report-raw.json:131` | generic-api-key | `file_sha256_api": "REDACTED"` | 3.8 | hash-SHA-256 (không phải bí mật; chờ xác nhận) |
| GL-32 | `docs/tv3/v2/nghiem-thu/qd9-chot-report-raw.json:147` | generic-api-key | `file_sha256_api": "REDACTED"` | 3.82 | hash-SHA-256 (không phải bí mật; chờ xác nhận) |
| GL-33 | `docs/tv3/v2/nghiem-thu/qd9-chot-report-raw.json:163` | generic-api-key | `file_sha256_api": "REDACTED"` | 3.88 | hash-SHA-256 (không phải bí mật; chờ xác nhận) |
| GL-34 | `docs/tv3/v2/nghiem-thu/qd9-chot-report-raw.json:179` | generic-api-key | `file_sha256_api": "REDACTED"` | 3.8 | hash-SHA-256 (không phải bí mật; chờ xác nhận) |
| GL-35 | `docs/tv3/v2/nghiem-thu/qd9-chot-report-raw.json:195` | generic-api-key | `file_sha256_api": "REDACTED"` | 3.84 | hash-SHA-256 (không phải bí mật; chờ xác nhận) |
| GL-36 | `docs/tv3/v2/nghiem-thu/qd9-chot-report-raw.json:211` | generic-api-key | `file_sha256_api": "REDACTED"` | 3.83 | hash-SHA-256 (không phải bí mật; chờ xác nhận) |
| GL-37 | `frontend/e2e/v3-ho-so.e2e.ts:688` | generic-api-key | `body.password === "REDACTED"` | 3.57 | test-fixture (giá trị thử; đề xuất allowlist theo tệp) |
