# Gitleaks lịch sử - metadata đã che

- Báo cáo nguồn: `gitleaks-history.json` (gitleaks v8.28.0, `--log-opts="--all"`, `--redact`, `--exit-code 1`).
- Phạm vi CI-tương đương: các ref của origin (refs/remotes/origin) + tag + nhánh ứng viên (`refs/heads`), quét `--all`.
- Tham chiếu quét: tổng 167 refs (refs/heads: 1, refs/remotes/origin: 164, refs/tags: 2).
- Tổng phát hiện: 39; giá trị duy nhất: 22.
- Trùng env container/tệp env hiện tại: 0 giá trị.
- Container đối chiếu: 29; tệp env: 1.
- Không có giá trị bí mật nào trong tệp này. Cột Match lấy nguyên từ báo cáo đã `--redact`.
- Không trùng env hiện tại **không** phải bằng chứng giá trị an toàn; mọi mục vẫn chờ chủ dự án duyệt.

## Theo lớp (số phát hiện / số giá trị duy nhất)

| Lớp | Phát hiện | Giá trị duy nhất |
|---|---|---|
| hash-sha256 | 18 | 7 |
| test-fixture | 14 | 9 |
| docs-example | 4 | 3 |
| git-commit-ref | 1 | 1 |
| removed-qa-default-password | 1 | 1 |
| stub-key | 1 | 1 |

## Theo nhóm đề xuất (số phát hiện / số giá trị duy nhất)

| Nhóm | Phát hiện | Giá trị duy nhất |
|---|---|---|
| G1 - hash SHA-256 | 18 | 7 |
| G2 - test fixture | 14 | 9 |
| G3 - tai lieu vi du | 4 | 3 |
| G1b - tham chieu commit Git | 1 | 1 |
| G4 - stub T18 | 1 | 1 |
| G5 - mat khau mac dinh QA da xoa khoi cay hien tai (van trong lich su) | 1 | 1 |

## Từng phát hiện (đã che)

| ID | UID | Commit | Tệp: dòng | Rule | Match (đã che) | Entropy | Lớp | Còn trong HEAD |
|---|---|---|---|---|---|---|---|---|
| GH-001 | U-001 | `22af40d4f60b` | `backend/tests/test_db_outage.py:27` | generic-api-key | `password": "REDACTED"` | 3.52 | test-fixture | yes |
| GH-002 | U-002 | `efe2a7b2de3f` | `backend/tests/test_transactions_pg.py:493` | generic-api-key | `key="REDACTED"` | 3.64 | test-fixture | yes |
| GH-003 | U-002 | `efe2a7b2de3f` | `backend/tests/test_transactions_pg.py:496` | generic-api-key | `key="REDACTED"` | 3.64 | test-fixture | yes |
| GH-004 | U-003 | `efe2a7b2de3f` | `backend/tests/test_transactions_pg.py:506` | generic-api-key | `key="REDACTED"` | 3.64 | test-fixture | yes |
| GH-005 | U-003 | `efe2a7b2de3f` | `backend/tests/test_transactions_pg.py:508` | generic-api-key | `key="REDACTED"` | 3.64 | test-fixture | yes |
| GH-006 | U-004 | `efe2a7b2de3f` | `backend/tests/test_transactions_pg.py:517` | generic-api-key | `key="REDACTED"` | 3.64 | test-fixture | yes |
| GH-007 | U-004 | `efe2a7b2de3f` | `backend/tests/test_transactions_pg.py:519` | generic-api-key | `key="REDACTED"` | 3.64 | test-fixture | yes |
| GH-008 | U-005 | `efe2a7b2de3f` | `backend/tests/test_transactions_pg.py:525` | generic-api-key | `key="REDACTED"` | 3.64 | test-fixture | yes |
| GH-009 | U-005 | `efe2a7b2de3f` | `backend/tests/test_transactions_pg.py:527` | generic-api-key | `key="REDACTED"` | 3.64 | test-fixture | yes |
| GH-010 | U-006 | `efe2a7b2de3f` | `backend/tests/test_transactions_pg.py:536` | generic-api-key | `key="REDACTED"` | 3.64 | test-fixture | yes |
| GH-011 | U-006 | `efe2a7b2de3f` | `backend/tests/test_transactions_pg.py:540` | generic-api-key | `key="REDACTED"` | 3.64 | test-fixture | yes |
| GH-012 | U-007 | `efe2a7b2de3f` | `docs/tv2/thu-api-t08.md:26` | generic-api-key | `password = "REDACTED"` | 3.52 | docs-example | yes |
| GH-013 | U-008 | `56972c17e8c0` | `docs/tv2/thu-api-t11.md:33` | generic-api-key | `password = "REDACTED"` | 3.52 | docs-example | yes |
| GH-014 | U-009 | `bf8761f9c376` | `docs/tv2/thu-api-t11-2.md:36` | generic-api-key | `password = "REDACTED"` | 3.52 | docs-example | yes |
| GH-015 | U-008 | `e3e1e6a580bf` | `docs/tv2/ban-giao-tv1/chay-ba-ca.ps1:12` | generic-api-key | `Password = "REDACTED"` | 3.52 | docs-example | yes |
| GH-016 | U-010 | `05f63ee7b1de` | `deploy/compose.t18-stub.yaml:22` | generic-api-key | `TWELVE_DATA_API_KEY: "REDACTED"` | 3.66 | stub-key | yes |
| GH-017 | U-011 | `45fb0a65ffee` | `backend/tests/test_login_attempts_pg.py:29` | generic-api-key | `WRONG_PASSWORD = "REDACTED"` | 3.61 | test-fixture | yes |
| GH-018 | U-012 | `050298da634b` | `backend/tests/test_login_concurrency_pg.py:38` | generic-api-key | `WRONG_PASSWORD = "REDACTED"` | 3.61 | test-fixture | yes |
| GH-019 | U-013 | `485c16079609` | `docs/hop-dong/fx-map.md:4` | generic-api-key | `API: 'REDACTED'` | 3.69 | git-commit-ref | no |
| GH-020 | U-014 | `8e84af19eec2` | `deploy/qa/e1-e9-api.ps1:15` | generic-api-key | `Password = "REDACTED"` | 3.57 | removed-qa-default-password | no |
| GH-021 | U-015 | `e38e42b2ce39` | `docs/tv3/v2/nghiem-thu/qd9-chot-once-raw.json:16` | generic-api-key | `file_sha256_api": "REDACTED"` | 3.89 | hash-sha256 | yes |
| GH-022 | U-015 | `e38e42b2ce39` | `docs/tv3/v2/nghiem-thu/qd9-chot-once-raw.json:34` | generic-api-key | `file_sha256_api": "REDACTED"` | 3.89 | hash-sha256 | yes |
| GH-023 | U-015 | `e38e42b2ce39` | `docs/tv3/v2/nghiem-thu/qd9-chot-once-raw.json:52` | generic-api-key | `file_sha256_api": "REDACTED"` | 3.89 | hash-sha256 | yes |
| GH-024 | U-015 | `e38e42b2ce39` | `docs/tv3/v2/nghiem-thu/qd9-chot-once-raw.json:70` | generic-api-key | `file_sha256_api": "REDACTED"` | 3.89 | hash-sha256 | yes |
| GH-025 | U-015 | `e38e42b2ce39` | `docs/tv3/v2/nghiem-thu/qd9-chot-once-raw.json:88` | generic-api-key | `file_sha256_api": "REDACTED"` | 3.89 | hash-sha256 | yes |
| GH-026 | U-015 | `e38e42b2ce39` | `docs/tv3/v2/nghiem-thu/qd9-chot-once-raw.json:106` | generic-api-key | `file_sha256_api": "REDACTED"` | 3.89 | hash-sha256 | yes |
| GH-027 | U-015 | `e38e42b2ce39` | `docs/tv3/v2/nghiem-thu/qd9-chot-report-raw.json:16` | generic-api-key | `file_sha256_api": "REDACTED"` | 3.89 | hash-sha256 | yes |
| GH-028 | U-015 | `e38e42b2ce39` | `docs/tv3/v2/nghiem-thu/qd9-chot-report-raw.json:32` | generic-api-key | `file_sha256_api": "REDACTED"` | 3.89 | hash-sha256 | yes |
| GH-029 | U-015 | `e38e42b2ce39` | `docs/tv3/v2/nghiem-thu/qd9-chot-report-raw.json:48` | generic-api-key | `file_sha256_api": "REDACTED"` | 3.89 | hash-sha256 | yes |
| GH-030 | U-015 | `e38e42b2ce39` | `docs/tv3/v2/nghiem-thu/qd9-chot-report-raw.json:64` | generic-api-key | `file_sha256_api": "REDACTED"` | 3.89 | hash-sha256 | yes |
| GH-031 | U-015 | `e38e42b2ce39` | `docs/tv3/v2/nghiem-thu/qd9-chot-report-raw.json:80` | generic-api-key | `file_sha256_api": "REDACTED"` | 3.89 | hash-sha256 | yes |
| GH-032 | U-015 | `e38e42b2ce39` | `docs/tv3/v2/nghiem-thu/qd9-chot-report-raw.json:96` | generic-api-key | `file_sha256_api": "REDACTED"` | 3.89 | hash-sha256 | yes |
| GH-033 | U-016 | `e38e42b2ce39` | `docs/tv3/v2/nghiem-thu/qd9-chot-report-raw.json:131` | generic-api-key | `file_sha256_api": "REDACTED"` | 3.8 | hash-sha256 | yes |
| GH-034 | U-017 | `e38e42b2ce39` | `docs/tv3/v2/nghiem-thu/qd9-chot-report-raw.json:147` | generic-api-key | `file_sha256_api": "REDACTED"` | 3.82 | hash-sha256 | yes |
| GH-035 | U-018 | `e38e42b2ce39` | `docs/tv3/v2/nghiem-thu/qd9-chot-report-raw.json:163` | generic-api-key | `file_sha256_api": "REDACTED"` | 3.88 | hash-sha256 | yes |
| GH-036 | U-019 | `e38e42b2ce39` | `docs/tv3/v2/nghiem-thu/qd9-chot-report-raw.json:179` | generic-api-key | `file_sha256_api": "REDACTED"` | 3.8 | hash-sha256 | yes |
| GH-037 | U-020 | `e38e42b2ce39` | `docs/tv3/v2/nghiem-thu/qd9-chot-report-raw.json:195` | generic-api-key | `file_sha256_api": "REDACTED"` | 3.84 | hash-sha256 | yes |
| GH-038 | U-021 | `e38e42b2ce39` | `docs/tv3/v2/nghiem-thu/qd9-chot-report-raw.json:211` | generic-api-key | `file_sha256_api": "REDACTED"` | 3.83 | hash-sha256 | yes |
| GH-039 | U-022 | `42e0ac4c2a5b` | `frontend/e2e/v3-ho-so.e2e.ts:479` | generic-api-key | `body.password === "REDACTED"` | 3.57 | test-fixture | yes |

## Giá trị duy nhất (không in giá trị)

| UID | Số lần | Lớp | Nhóm | Dài | 64-hex | Tiền tố | Từ khóa giả | Còn trong HEAD | Trùng env | Tệp (tối đa 5) |
|---|---|---|---|---|---|---|---|---|---|---|
| U-001 | 1 | test-fixture | G2 - test fixture | 26 | no | - | yes | yes | no | `backend/tests/test_db_outage.py` |
| U-002 | 2 | test-fixture | G2 - test fixture | 18 | no | - | no | yes | no | `backend/tests/test_transactions_pg.py` |
| U-003 | 2 | test-fixture | G2 - test fixture | 18 | no | - | no | yes | no | `backend/tests/test_transactions_pg.py` |
| U-004 | 2 | test-fixture | G2 - test fixture | 18 | no | - | no | yes | no | `backend/tests/test_transactions_pg.py` |
| U-005 | 2 | test-fixture | G2 - test fixture | 18 | no | - | no | yes | no | `backend/tests/test_transactions_pg.py` |
| U-006 | 2 | test-fixture | G2 - test fixture | 18 | no | - | no | yes | no | `backend/tests/test_transactions_pg.py` |
| U-007 | 1 | docs-example | G3 - tai lieu vi du | 22 | no | - | yes | yes | no | `docs/tv2/thu-api-t08.md` |
| U-008 | 2 | docs-example | G3 - tai lieu vi du | 22 | no | - | yes | yes | no | `docs/tv2/ban-giao-tv1/chay-ba-ca.ps1`, `docs/tv2/thu-api-t11.md` |
| U-009 | 1 | docs-example | G3 - tai lieu vi du | 23 | no | - | yes | yes | no | `docs/tv2/thu-api-t11-2.md` |
| U-010 | 1 | stub-key | G4 - stub T18 | 37 | no | stub- | yes | yes | no | `deploy/compose.t18-stub.yaml` |
| U-011 | 1 | test-fixture | G2 - test fixture | 22 | no | - | yes | yes | no | `backend/tests/test_login_attempts_pg.py` |
| U-012 | 1 | test-fixture | G2 - test fixture | 22 | no | - | yes | yes | no | `backend/tests/test_login_concurrency_pg.py` |
| U-013 | 1 | git-commit-ref | G1b - tham chieu commit Git | 40 | no | - | no | no | no | `docs/hop-dong/fx-map.md` |
| U-014 | 1 | removed-qa-default-password | G5 - mat khau mac dinh QA da xoa khoi cay hien tai (van trong lich su) | 18 | no | - | yes | no | no | `deploy/qa/e1-e9-api.ps1` |
| U-015 | 12 | hash-sha256 | G1 - hash SHA-256 | 64 | yes | - | no | yes | no | `docs/tv3/v2/nghiem-thu/qd9-chot-once-raw.json`, `docs/tv3/v2/nghiem-thu/qd9-chot-report-raw.json` |
| U-016 | 1 | hash-sha256 | G1 - hash SHA-256 | 64 | yes | - | no | yes | no | `docs/tv3/v2/nghiem-thu/qd9-chot-report-raw.json` |
| U-017 | 1 | hash-sha256 | G1 - hash SHA-256 | 64 | yes | - | no | yes | no | `docs/tv3/v2/nghiem-thu/qd9-chot-report-raw.json` |
| U-018 | 1 | hash-sha256 | G1 - hash SHA-256 | 64 | yes | - | no | yes | no | `docs/tv3/v2/nghiem-thu/qd9-chot-report-raw.json` |
| U-019 | 1 | hash-sha256 | G1 - hash SHA-256 | 64 | yes | - | no | yes | no | `docs/tv3/v2/nghiem-thu/qd9-chot-report-raw.json` |
| U-020 | 1 | hash-sha256 | G1 - hash SHA-256 | 64 | yes | - | no | yes | no | `docs/tv3/v2/nghiem-thu/qd9-chot-report-raw.json` |
| U-021 | 1 | hash-sha256 | G1 - hash SHA-256 | 64 | yes | - | no | yes | no | `docs/tv3/v2/nghiem-thu/qd9-chot-report-raw.json` |
| U-022 | 1 | test-fixture | G2 - test fixture | 17 | no | - | yes | yes | no | `frontend/e2e/v3-ho-so.e2e.ts` |
