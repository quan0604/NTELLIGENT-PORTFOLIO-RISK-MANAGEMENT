# Bằng chứng cục bộ SEC-02

Các tệp ở đây là bằng chứng máy sinh từ lượt triển khai cục bộ xuất phát từ
`793c3c7f09f16ce1a1f24b3a577536cf38cfeab9`. **Không phải nghiệm thu của QA độc lập.**

Lượt **SEC-02-FIX2** (sản phẩm `0d344de14c02a41560ac5fb65bcca7736a7d87fa`) cập nhật các bằng chứng
gitleaks toàn lịch sử, định danh image, SBOM image/provenance và kiểm gói. Các bằng chứng runtime
ingress/CSP/HSTS/audit bên dưới vẫn thu trên `bce2178` (FIX1) và được ghi nhãn SHA; FIX2 không chạy lại
các stack đó và không có thay đổi `backend/app`, `deploy/nginx`, `frontend/src` so với `bce2178`.

| Tệp | Nguồn | Ghi chú |
|---|---|---|
| `gitleaks-ref-set-167.txt` | `git for-each-ref` (`refs/remotes/origin/*` 164 + `refs/tags/*` 2 + `refs/heads/sec/sec-02-integrated` tại `47747eb`) | Danh sách 167 ref tái lập phạm vi quét cục bộ (SHA-256 `5c6686051e0eda87d2ef47b265860a95c5f9825b1b435b44e27257b8ed9f3eb8`); **không** phải kết quả CI chính thức |
| `gitleaks-history-ci.json` | gitleaks v8.28.0, `.gitleaks.toml`, `--log-opts="--all"`, `--redact`, `--exit-code 1`, clone sạch 167 refs (origin 164 + tag 2 + nhánh ứng viên 1) | **FIX2/FIX1:** 39 phát hiện / **19** giá trị duy nhất (đã sửa lỗi `candidate_value` cũ đếm thành 22), đã che; chưa allowlist, cổng đỏ chờ chủ dự án duyệt |
| `gitleaks-history-metadata.md` | `security/gitleaks_history_triage.py` trên báo cáo FIX2 | **FIX2:** phân loại che, refs/scope, đối chiếu env (chỉ tên biến/container), ghi rõ không trùng env không chứng minh an toàn |
| `gitleaks-metadata.md`, `gitleaks-exposure-triage.txt` | Phân loại FIX1 (37 mục theo cây nguồn) | Lịch sử FIX1; đã được `gitleaks-history-*` FIX2 thay thế cho phạm vi chốt |
| `gitleaks-findings.json` | gitleaks v8.28.0, toàn thư mục gồm dependency (FIX1) | 60 mục, đã redacted; lịch sử |
| `gitleaks-findings-scoped.json` | gitleaks với `.gitleaks.toml` (loại thư mục phụ thuộc, FIX1) | 37 mục, lịch sử; FIX2 dùng phạm vi toàn lịch sử 39 mục |
| `sbom-backend-source.cyclonedx.json` | `cyclonedx-py requirements` từ `uv export` | SBOM nguồn, không phải SBOM image |
| `sbom-frontend-source.cyclonedx.json` | `@cyclonedx/cyclonedx-npm` | SBOM nguồn, không phải SBOM image |
| `sbom-backend-image.cyclonedx.json`, `sbom-frontend-image.cyclonedx.json`, `sbom-edge-image.cyclonedx.json` | syft v1.58.0 quét `docker-archive` từ image FIX2 `0d344de`, rồi `sbom_provenance.py bind` | **Không commit trên `sec/sec-02-integrated`** (~200k dòng JSON thô); lấy đầy đủ từ artifact `security-evidence` của CI job `security` (hoặc sinh lại cục bộ). Repo giữ `.provenance.json`, `sbom-verification.txt`, `dinh-danh-image-*.json` và 2 SBOM nguồn. |
| `sbom-{backend,frontend,edge}-image.provenance.json` | `security/sbom_provenance.py bind` | **FIX2:** SHA-256 SBOM, image local ID/revision/layers, `registry_digest: null` / BLOCKED |
| `dinh-danh-image-{backend,frontend,edge}.json` | `security/sbom_provenance.py identity` (`docker image inspect`) | **FIX2:** định danh cục bộ `image_id_kind=local-docker-image-inspect-id`, revision đầy đủ, layers; **không phải registry digest** |
| `dinh-danh-image.txt` | Tổng hợp định danh cục bộ FIX2 | **FIX2:** 3 image tag full SHA `0d344de...`, local image ID, revision; registry digest **BLOCKED** |
| `sbom-verification.txt` | Kết quả `bind`/`verify`/`verify-packages` + 3 kiểm âm | **FIX2:** 3/3 image PASS; backend pypi 61/61, deb 105/105; frontend apk 68/68; edge apk 69/69; kiểm âm (local ID làm registry digest, backend gắn frontend, SBOM sửa) đều exit 1 |
| `sec02-ingress-enforce.txt` | `deploy/qa/sec02_ingress_check.py` trên edge thủ công `https://localhost:19622`, CA thử | 37/37 PASS; HSTS mức thử 300; CSP enforce (FIX1) |
| `sec02-ingress-compose-digest.txt` | cùng script trên stack staging dựng từ image digest | 37/37 PASS (FIX1) |
| `sec02-ingress-bce2178.txt` | cùng script trên `bce2178` (cổng 19632) | 37/37 PASS; tệp cuối của FIX1 |
| `sec02-hsts-runtime.txt` | `deploy/qa/sec02_hsts_check.py` với image edge `bce2178` | 3/3 ca: max-age 0; max-age 300 + host duyệt; max-age 300 + chưa duyệt host (FIX1) |
| `sec02-csp-report-only.json` | `frontend/e2e/sec02-csp-probe.mjs`, `EDGE_CSP_MODE=report` (edge thủ công) | 13 route V3, 0 vi phạm (FIX1) |
| `sec02-csp-enforce.json` | cùng script, `EDGE_CSP_MODE=enforce`, cùng SHA | 13 route V3, 0 vi phạm (FIX1) |
| `sec02-csp-compose-report-only.json` | Report-Only trên stack digest | 13 route, 0 vi phạm (FIX1) |
| `sec02-csp-compose-enforce.json`, `...-final.json` | Enforce trên stack digest (trước và sau lượt Report-Only) | 13 route, 0 vi phạm (FIX1) |
| `sec02-csp-bce2178-report-only.json`, `...-enforce.json` | Report-Only rồi enforce trên `bce2178` | 13 route, 0 vi phạm mỗi chế độ (FIX1) |
| `pip-audit.json` | `uvx pip-audit 2.9.0` (bản FIX1 lịch sử; **chỉ quét 27 gói công cụ `pip-audit`, chưa quét dependency backend**) | **LỊCH SỬ / LỖI PHẠM VI:** thiếu `fastapi`, `sqlalchemy`, `uvicorn`, `psycopg`, `pillow`. Đã sửa ở `SEC-02-ACCEPTANCE-FIX` bằng `uv export --locked --all-groups --no-emit-project` (quét đủ 78/79 gói backend và phát hiện `pillow==13.0.0 GHSA-rr9w-vmjp-9cg9`). |
| `npm-audit.json` | npm audit trên `frontend/package-lock.json` | 0 phát hiện (tệp UTF-8 có BOM do PowerShell; công cụ đọc BOM) |
| `sec02-task4-staging-matrix.md` | Tổng hợp kiểm staging cô lập Task 4 (`1a468a4`) và cổng `BLOCKED` | Ingress 63/63, CSP 13/13, security-v2 20/20, Playwright V3 22/22, restore audit SHA-256 khớp, rollback edge ~15 s |
| `sec02-bao-cao-tong-hop-4-task.md` | Báo cáo tổng hợp closeout 4 task & `SEC-02-ACCEPTANCE-FIX` | Tổng hợp SHA, bằng chứng và cổng còn `BLOCKED` |
| `db-revision.txt` | `alembic_version` trên staging | `0024_twelvedata_fx_source` |
| `audit-export-manifest.json` | manifest của bản xuất audit thử (12 dòng) | Không có nội dung audit thô (FIX1) |
| `audit-export-restore.txt` | So sánh DB gốc và DB phục hồi | 12/12 dòng, cùng SHA-256 bản xuất (FIX1) |
| `audit-permissions.txt` | psql reader trên staging | SELECT audit OK; users và INSERT bị từ chối (FIX1) |
| `log-marker-check.txt` | Dấu thử `SEC02MARKER123` | 0 lần trong log/audit export (FIX1) |

Bản xuất audit thô (JSONL) **không** được commit; chỉ manifest và kết quả đối chiếu. Không có giá trị bí
mật thô nào trong các tệp bằng chứng.
