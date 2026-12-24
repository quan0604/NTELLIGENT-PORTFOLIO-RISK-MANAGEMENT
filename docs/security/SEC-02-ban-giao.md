# SEC-02 - Bàn giao triển khai bảo mật

> **Cập nhật 2026-12-23 (ứng viên `07fa52b0aaa50bd72d6d99f9bafb61460ae9dbab`):** lượt xử lý Grype/image
> mới có báo cáo riêng tại [SEC-02-xu-ly-scan-07fa52b.md](SEC-02-xu-ly-scan-07fa52b.md). Trạng thái vẫn
> **CHƯA NGHIỆM THU / BLOCKED**; không merge, không ký nghiệm thu, không tự duyệt ngoại lệ OS.

> **Lưu ý trạng thái hiện tại (2026-12-22):** Tài liệu bên dưới là hồ sơ bàn giao lịch sử của các lượt `bce2178` (FIX1) và `0d344de` (FIX2). Trạng thái mới nhất của đợt closeout SEC-02 (gồm quyết định G5/ngoại lệ `EX-G1..EX-G5`, Retention, khảo sát import `30r/m burst=30`, ma trận staging Task 4, sửa lỗi phạm vi `pip-audit` & phát hiện `pillow==13.0.0 GHSA-rr9w-vmjp-9cg9`) xem tại [sec02-bao-cao-tong-hop-4-task.md](bang-chung/sec02-bao-cao-tong-hop-4-task.md) và [sec02-task4-staging-matrix.md](bang-chung/sec02-task4-staging-matrix.md).

Trạng thái: **TRIỂN KHAI XONG MỘT PHẦN, CHƯA NGHIỆM THU.** Không mục nào dưới đây được tự ký.
QA độc lập phải kiểm lại trên đúng SHA và đích staging được duyệt.

> **SEC-02-FIX2 (mục 14, sản phẩm `0d344de14c02a41560ac5fb65bcca7736a7d87fa`) đã sửa các phát hiện còn
> lại của FIX1** (chặn mật khẩu QA rỗng trước HTTP, secret scan toàn lịch sử CI-tương đương, gắn/kiểm SBOM
> theo định danh image cục bộ thay cho hash tar `docker save`). SEC-02 vẫn **BLOCKED**, không tự nghiệm thu:
> CI run/registry digest/secret scan allowlist/QA FIX2 độc lập đều chưa có. Các số liệu FIX1 (37 phát hiện,
> SBOM theo tar) dưới đây là lịch sử.

## 1. Checkpoint, nhánh và SHA

| Mục | Giá trị |
|---|---|
| Nhánh nguồn | `v3/thi-truong` |
| Full SHA nguồn (local, `origin`, worktree đều khớp) | `793c3c7f09f16ce1a1f24b3a577536cf38cfeab9` |
| Nhánh triển khai | `sec/sec-02` (worktree riêng `brave-tiger`) |
| SHA sản phẩm ứng viên | `bce2178fe35c34094e05db4e85697c1460f751c6` (commit mã nguồn cuối sau QA C8; đóng băng) |
| SHA hồ sơ | Commit tài liệu/bằng chứng sau SHA sản phẩm; khác SHA sản phẩm |
| DB revision | `0024_twelvedata_fx_source` (head hiện tại; **không cần migration** cho SEC-02) |
| CI đúng SHA | **CHƯA CÓ / BLOCKED** - chưa push, `gh auth status` báo token keyring không hợp lệ và GitHub API không phân giải được lúc kiểm; cần chủ dự án duyệt push |

Lệnh kiểm checkpoint đã chạy:

```powershell
git fetch origin v3/thi-truong
git rev-parse refs/remotes/origin/v3/thi-truong   # 793c3c7f09f16ce1a1f24b3a577536cf38cfeab9
git worktree list                                 # worktree brave-tiger đứng đúng 793c3c7
```

## 2. Tóm tắt kết quả

| Yêu cầu | Trạng thái | Bằng chứng | Ghi chú |
|---|---|---|---|
| Rà Nginx/Compose hợp nhất | **PASS (cục bộ)** | `deploy/nginx/default.conf.template`, `docker compose ... config` exit 0 | Không sửa các stack 8443/9443/19472/19543 |
| TLS bằng hostname + chuỗi tin cậy | **PASS trên staging cô lập** | `bang-chung/sec02-ingress-enforce.txt`, `sec02-ingress-compose-digest.txt`, `sec02-ingress-bce2178.txt` | CA thử cục bộ, hostname `localhost`; **chưa kiểm CA công khai** |
| CSP từ tài nguyên V3 thực tế | **PASS** | `bang-chung/sec02-csp-report-only.json`, `sec02-csp-enforce.json`, `sec02-csp-bce2178-*.json` | 13 route V3, 0 vi phạm ở cả Report-Only và enforce; Report-Only + enforce trên `e3c718d`, lặp lại trên `bce2178` |
| Header trang/API/lỗi | **PASS** | `sec02-ingress-bce2178.txt` (37/37) | Gồm lỗi ingress 404, lỗi backend 422, 413, 429 |
| HSTS theo hostname/mức | **PASS (mức thử)** | `sec02-ingress-bce2178.txt`, `sec02-hsts-runtime.txt` | `max-age=300` chỉ cho `localhost`; hostname khác không nhận. Đã kiểm runtime: max-age 0, dương + host duyệt, dương + chưa duyệt host. **Chưa duyệt HSTS tên miền thật** |
| CORS allowlist | **PASS** | `sec02-ingress-bce2178.txt` | Origin lạ 403; Origin allowlist không bị 403 |
| Giới hạn request theo nhóm endpoint | **PASS** | `sec02-ingress-bce2178.txt` | Login 429 JSON, 413 JSON; nhóm auth/imports/API/SSE khai trong template |
| Danh mục bí mật + runbook | **XONG HỒ SƠ** | [bi-mat-va-du-lieu.md](bi-mat-va-du-lieu.md) | Diễn tập xoay/thu hồi bằng credential thử: xem mục 4 |
| Allowlist trường log + correlation ID | **PASS** | mục 4.3 | Dấu thử không có trong log edge/backend/frontend/audit export |
| Danh mục dữ liệu, retention, truy cập/xóa | **XONG HỒ SƠ, RETENTION CHỜ DUYỆT** | [bi-mat-va-du-lieu.md](bi-mat-va-du-lieu.md) | Quyết định retention do chủ dự án chọn |
| Audit event + tách quyền | **PASS (staging sao lưu/phục hồi, trên `e3c718d`)** | [audit-va-phan-quyen.md](audit-va-phan-quyen.md) | Reader chỉ SELECT; export 12 dòng; phục hồi khớp SHA-256. Không chạy lại trên `bce2178` vì `backend/app` không đổi giữa hai SHA |
| Dependency scan | **PASS** | `bang-chung/pip-audit.json`, `npm-audit.json` | 0 phát hiện cả hai |
| Secret scan | **FAIL MỞ / CHỜ DUYỆT** | `bang-chung/gitleaks-history-ci.json`, `gitleaks-history-metadata.md` | **FIX2** toàn lịch sử CI-tương đương: 39 phát hiện / 22 giá trị (có 2 mục history-only), đã che; đề xuất ngoại lệ ở [ngoai-le-de-xuat.md](ngoai-le-de-xuat.md), chưa duyệt. FIX1 cũ 37 mục theo cây nguồn là lịch sử |
| SBOM | **PASS cục bộ (nguồn + image, FIX2)** | `sbom-*-source.cyclonedx.json`, `sbom-{backend,frontend,edge}-image.cyclonedx.json`, `.provenance.json`, `sbom-verification.txt` | **FIX2:** syft v1.58.0 + bind/verify/verify-packages theo định danh image cục bộ, không dùng hash tar; artifact CI vẫn **BLOCKED** |
| Định danh image theo SHA | **PASS (cục bộ, FIX2)** | mục 8 (FIX1 lịch sử), mục 14 (FIX2); `dinh-danh-image-*.json` | 3 image FIX2 build từ `0d344de`, revision label đúng, local image ID rõ ràng; **registry digest BLOCKED** |
| Hồi quy V1/V2/V3 | **MỘT PHẦN, không gộp lượt** | mục 9 | Frontend 679/679; full backend suite chỉ chạy trên `e3c718d`; trên `bce2178` đã chạy bộ liên quan |
| SEC-03 backlog | **XONG HỒ SƠ** | [backlog-sec-03.md](backlog-sec-03.md) | Passkey/recovery/xác nhận thao tác nhạy cảm không triển khai |

## 3. Ingress, TLS, CSP, HSTS

### 3.1 Thay đổi cấu hình

- `deploy/nginx/default.conf.template`:
  - `log_format sec02_allow` chỉ ghi IP, phương thức, `$uri` (không query), mã trạng thái, `request_id`,
    thời gian; `access_log` đặt ở cấp server để thay hẳn mặc định combined của image nginx.
  - HSTS đọc từ map `$host` (`hsts-map.inc`), chỉ hostname đã duyệt trong `EDGE_HSTS_HOSTS` mới nhận header.
  - CSP do `46-csp.sh` sinh (`EDGE_CSP_MODE=off|report|enforce`).
  - Giới hạn: login 5r/m (giữ cũ), nhóm ghi xác thực 10r/m, imports 6r/m, API chung 120r/m burst 60,
    SSE tối đa 10 kết nối/IP. 429 nhóm chung trả JSON `rate_limited`; login giữ `too_many_attempts`.
  - Lặp lại header bảo mật ở mọi khối lỗi/SSE có `add_header` riêng (413, 429, 413 import).
  - `proxy_hide_header X-Powered-By/Server`; X-Forwarded-* và X-Request-Id luôn do biên ghi.
- `deploy/nginx/45-hsts.sh`: sinh `hsts-map.inc` + `hsts.inc`; từ chối hostname lạ, chỉ bật khi
  `EDGE_HSTS_MAX_AGE>0` **và** `EDGE_HSTS_HOSTS` có hostname.
- `deploy/nginx/46-csp.sh`: chính sách mặc định từ tài nguyên V3 thực tế:
  `default-src 'self'; script-src 'self'; style-src 'self' 'unsafe-inline'; img-src 'self' data:; font-src 'self' data:; connect-src 'self'; media-src 'none'; object-src 'none'; base-uri 'none'; form-action 'self'; frame-ancestors 'none'; worker-src 'none'; manifest-src 'self'`.
  Lý do: bundle V3 chỉ nạp JS/CSS/font/WOFF2 tự phục vụ, favicon `data:`, không có script inline,
  không có font/ảnh ngoài, API và SSE cùng origin; React dùng style prop nên cần `'unsafe-inline'` cho style.
  Đã kiểm bundle build từ SHA này: 0 lần `eval(`, 0 lần `new Function(`.
- `deploy/compose.v3.staging.yaml`: thêm `EDGE_HSTS_HOSTS`, `EDGE_HSTS_INCLUDE_SUBDOMAINS`,
  `EDGE_CSP_MODE` (mặc định `enforce`), `EDGE_CSP_POLICY`; chạy thêm `46-csp.sh`.

### 3.2 Bằng chứng TLS và header

Lệnh (staging cô lập cổng 19622, CA thử cục bộ):

```powershell
backend\.venv\Scripts\python.exe deploy\qa\sec02_ingress_check.py `
  --base-url https://localhost:19622 --ca-file <thư-mục-tls>\ca.pem
```

Kết quả: **37/37 PASS**, gồm:
- TLS đúng hostname `localhost` + chuỗi tin cậy tới CA thử: chấp nhận.
- Sai hostname `wrong-host.invalid`: từ chối (verify code 62).
- Không có CA: từ chối (verify code 20).
- Header trang, API, lỗi ingress 404, lỗi backend 422, 413 và 429: đủ nosniff/X-Frame-Options/
  Referrer-Policy/Permissions-Policy/CSP.
- HSTS chỉ gửi cho `localhost` (`max-age=300`), không gửi cho host chưa duyệt.
- CORS: Origin lạ 403; Origin allowlist không 403.
- Correlation ID do biên ghi đè, không phản chiếu giá trị client.
- 413 JSON `payload_too_large`; 429 JSON có `Retry-After`.

### 3.3 CSP Report-Only rồi enforce

- Chế độ Report-Only, 13 route V3 (`dang-nhap`, `tong-quan`, `bieu-do`, `phan-tich`, `danh-muc`,
  `giao-dich`, `rui-ro`, `canh-bao`, `bao-cao`, `ho-so`, `nhom-giay`, `lenh-giay`, `quan-tri`) sau khi
  đăng nhập: **0 vi phạm**, 0 lỗi console.
- Chuyển `EDGE_CSP_MODE=enforce` trên cùng SHA, cùng bộ route: **0 vi phạm**, 13/13 route render.
- Chưa kiểm các luồng cần thao tác sâu (tải báo cáo, mở hộp thoại, biểu đồ nến, in PDF) dưới CSP enforce;
  đây là điều kiện mở lại cho QA E2E.

### 3.4 Giới hạn chưa kiểm

- **TLS CA công khai / tên miền staging thật: CHƯA KIỂM.** Chỉ kiểm CA thử cục bộ.
- **HSTS tên miền thật và mức max-age dài: CHƯA DUYỆT.** Mức thử `max-age=300`, không includeSubDomains,
  không preload.
- CSP Report-Only hiện không có `report-uri`; vi phạm được thu qua sự kiện `securitypolicyviolation`
  trong Chromium của Playwright, không qua endpoint thu báo cáo phía server.

## 4. Bí mật và dữ liệu

### 4.1 Danh mục, quyền tối thiểu, runbook

Xem [bi-mat-va-du-lieu.md](bi-mat-va-du-lieu.md). Tóm tắt:
- Không có secret literal mới trong Compose/tài liệu; chỉ tên biến và giá trị rỗng mặc định.
- Bí mật runtime chỉ vào container qua biến môi trường/tệp env ngoài Git hoặc volume TLS; không vào image.
- Reader audit là credential riêng, không dùng chung với ứng dụng.

### 4.2 Diễn tập cấp/xoay/thu hồi

Diễn tập trên staging cô lập bằng credential thử, không dùng bí mật thật:
- Tạo role đọc `iprm_audit_reader` với mật khẩu thử; cấp quyền SELECT, thu hồi mọi quyền ghi
  (`deploy/sql/audit-roles.sql`).
- Đổi mật khẩu admin qua luồng reset; toàn bộ phiên cũ bị thu hồi (`auth.sessions_revoked` count=3).
- Thu hồi phiên đơn lẻ qua API (`auth.session_revoked`), đăng xuất (`auth.logout`).
- Dọn phiên hết hạn bằng maintenance (`ops.sessions_purged`).
- Không xoay được các khóa nhà cung cấp thật (Twelve Data, FRED, SMTP, Google) vì không có credential
  thật; quy trình xoay đã ghi trong runbook.

### 4.3 Allowlist log và dấu thử

- Edge: `sec02_allow` (`$uri` không query, không Referer/User-Agent/cookie).
- Backend: `AccessLogQueryFilter` bỏ query của mọi access log Uvicorn; lỗi ứng dụng chỉ ghi
  `request_id`, loại lỗi, phương thức, đường dẫn (không query/thân).
- Frontend tĩnh: `access_log off`.
- Dấu thử `SEC02MARKER123` gửi trong query và mật khẩu sai:
  - edge log: **0** lần, dòng log chỉ có `GET /api/v1/health`;
  - backend log: **0** lần, dòng log chỉ có `GET /api/v1/health`;
  - frontend log: **0** lần;
  - audit export: **0** lần.
- CI artifact: **CHƯA KIỂM** vì chưa có CI run (BLOCKED). Điều kiện mở lại: push được SHA và tải artifact
  `security-evidence` sau khi workflow chạy.

## 5. Audit và phân quyền

Xem [audit-va-phan-quyen.md](audit-va-phan-quyen.md). Bằng chứng chính:
- Audit event mới/chốt: `auth.sessions_revoked`, `ops.sessions_purged`, `ops.login_attempts_purged`;
  các sự kiện cũ được bổ sung `credential`/`result`.
- Reader audit: SELECT `audit_logs` OK; SELECT `users` **bị từ chối**; INSERT audit **bị từ chối**
  (`cannot execute INSERT in a read-only transaction`).
- Xuất bằng DSN riêng trên stack staging theo image digest: 12 dòng, manifest SHA-256
  `0588852dd9726f9f94f5e4373e1a004027c53dbc5e006f1556d37e9e7e512e47`.
- Xuất bằng chính DSN ứng dụng bị từ chối (exit 2).
- Phục hồi: dump staging vào DB sao, 12/12 dòng, md5 khớp, bản xuất từ DB phục hồi có **cùng SHA-256**.

## 6. Chuỗi cung ứng và CI

Xem [chuoi-cung-ung.md](chuoi-cung-ung.md). CI có thêm job `security` với `permissions: contents: read`,
chạy: kiểm ngoại lệ, gitleaks, pip-audit, npm audit, SBOM nguồn và 3 SBOM image, build image theo SHA và ghi
định danh. Ngoại lệ nằm ở `security/exceptions.json`; hiện **rỗng** (không có ngoại lệ nào được duyệt).

Kết quả cục bộ:
- `pip-audit`: 0 phát hiện (`bang-chung/pip-audit.json`).
- `npm audit`: 0 phát hiện (`bang-chung/npm-audit.json`).
- **FIX2 thay thế phạm vi secret scan FIX1:** gitleaks v8.28.0 toàn lịch sử CI-tương đương (167 refs,
  `--log-opts="--all"`, `--redact`, `--exit-code 1`) có **39 phát hiện / 22 giá trị** (18 hash SHA-256,
  14 test fixture, 4 ví dụ tài liệu, 1 stub T18, 1 git commit ref history-only, 1 mật khẩu QA mặc định cũ
  history-only), đã che ở `bang-chung/gitleaks-history-ci.json`, `gitleaks-history-metadata.md`. Bản FIX1
  37 mục theo cây nguồn chỉ còn lịch sử. Chưa allowlist vì cần chủ dự án duyệt từng nhóm
  ([ngoai-le-de-xuat.md](ngoai-le-de-xuat.md)); `security/exceptions.json` rỗng.

## 7. Cấu hình staging đã che

| Biến | Giá trị trong lượt kiểm |
|---|---|
| Project/network | `iprm-sec02-stg`, network `iprm-sec02-stg_iprm_*` (10.207.17.0/24 API, 10.207.18.0/24 data, 10.207.19.0/24 web) |
| Stack | 8 service healthy (`postgres`, `migrate` exit 0, `backend`, `worker`, `maintenance`, `feed`, `frontend`, `edge`) |
| Cổng HTTPS loopback | `19622` (không đụng 8443, 9443, 19472, 19543) |
| `EDGE_HSTS_MAX_AGE` | `300` |
| `EDGE_HSTS_HOSTS` | `localhost` |
| `EDGE_HSTS_INCLUDE_SUBDOMAINS` / `EDGE_HSTS_PRELOAD` | `false` / `false` |
| `EDGE_CSP_MODE` | `enforce` (đã thu Report-Only trước đó) |
| `IPRM_FEED_MODE` | `simulated` |
| `IPRM_EURUSD_LIVE` | `false` (mặc định EURUSD) |
| `IPRM_USD_CALENDAR_LIVE` | `false` (lịch USD mô phỏng) |
| `IPRM_SMTP_*`, `IPRM_*_API_KEY`, `ANTHROPIC_API_KEY` | `***` (rỗng trong lượt này) |
| `SECRET_KEY`, `POSTGRES_PASSWORD`, mật khẩu reader | `***` (thử, không commit) |
| DB | PostgreSQL 17 của stack `iprm-sec02-stg` (thêm container thử cho pytest), revision `0024_twelvedata_fx_source` |
| TLS | CA thử cục bộ, CN `localhost`, SAN `DNS:localhost, IP:127.0.0.1`, hiệu lực 30 ngày; khóa **không** commit |

Các stack đang chạy trên `8443`, `9443`, `19472` và staging FX/USD `19543` chỉ được quan sát, không thay đổi.

## 8. Định danh image (FIX1 - lịch sử; FIX2 ở mục 14)

| Image | Định danh (RepoDigest cục bộ FIX1) | Revision label |
|---|---|---|
| `iprm-sec02-backend:bce2178` | `sha256:7f7c8fda6f06fd2f7ad3dc35657cde977d9f7084f3cfa214cb7fb5c9dd4156c4` | `bce2178...` |
| `iprm-sec02-frontend:bce2178` | `sha256:1b60788ea851bcaef06c14f5113c88f212c76383f57b124dcc4b3004598573e4` | `bce2178...` |
| `iprm-sec02-edge:bce2178` | `sha256:b124d7666e9e8d15930679b646030b2421279ac2dbaf3107074ff1507fd65b07` | `bce2178...` |
| `postgres@sha256:223efeb...` | `sha256:223efeb196329b55b3b9a13db144956411dbc18e727e59f681c3e0aede6475cf` | image chính thức |

Stack staging được chạy bằng chính các tham chiếu `@sha256` ở trên (không dùng tag `latest`).
Đây là digest của image store cục bộ (containerd), **không phải digest trên registry từ xa**.
Cách gọi `RepoDigest` của FIX1 là không chính xác theo quy trình FIX2: định danh cục bộ phải gọi là
local image ID lấy từ `docker image inspect .Id`, không phải registry digest (xem mục 14).
Chưa có **registry digest** vì không push lên registry (cần chủ dự án duyệt).
Điều kiện mở lại: push image lên registry nội bộ và ghi registry digest thật từ registry.

## 9. Ma trận kiểm và hồi quy

| Hạng mục | Kết quả | Bằng chứng |
|---|---|---|
| Frontend unit `npm test` | **PASS 679/679** (78 tệp) | log phiên làm việc |
| Frontend build V3 | **PASS** | `frontend/dist` build từ SHA |
| E2E typecheck | **PASS** | `tsc -p tsconfig.e2e.json` |
| Backend full `pytest` | **CHỈ TRÊN `e3c718d`, không tính cho `bce2178`:** 3304 passed, 12 skipped, 1 xfailed, 5 failed; cả 5 đã chạy lại PASS | log phiên làm việc |
| Ghi chú 5 lỗi của lượt full suite cũ | 2 do cấu hình Nginx/kiểm thử cũ (đã sửa template + test); 3 do lượt chạy thiếu `DATABASE_URL` (CI có đặt), chạy lại với `DATABASE_URL` PASS | Không gộp lượt này vào kết quả `bce2178` |
| Trên `bce2178` - `test_deploy_config.py` (Windows) | **125 passed, 11 skipped**; C8 skip vì không có `sh` | lệnh pytest ngày 22/12/2026 |
| Trên `bce2178` - C8 trên Linux `sh` (WSL Ubuntu, `--noconftest`) | **1 passed** (`test_hsts_switch_writes_header_only_when_positive`) | log phiên làm việc |
| Trên `bce2178` - HSTS runtime (image edge cuối) | **PASS 3/3 ca** | `bang-chung/sec02-hsts-runtime.txt` |
| Nginx config | **PASS** (`nginx -t`) trên image edge `bce2178` | log container HSTS |
| Compose config | **PASS** (exit 0) | lệnh `docker compose ... config --quiet` |
| Stack staging theo image digest | **PASS** 8 service healthy, `migrate` exit 0, DB `0024_twelvedata_fx_source` | `docker compose ... ps`; mục 7-8 |
| Ingress SEC-02 trên `bce2178` | **PASS 37/37** | `bang-chung/sec02-ingress-bce2178.txt` |
| CSP Report-Only + enforce trên `bce2178` | **PASS** 13 route, 0 vi phạm ở cả hai chế độ | `bang-chung/sec02-csp-bce2178-*.json` |
| Bộ công cụ ngoại lệ/scan | **PASS** 5/5 kịch bản | `deploy/qa/sec02-tools-check.ps1` |
| Playwright E2E đầy đủ V1/V2/V3 | **CHƯA CHẠY** | Cần stack do CI dựng, seed dữ liệu và bộ E2E đầy đủ |
| DB sạch + nâng cấp DB cũ | **PASS (gián tiếp)** | Job `v3-migrations` của CI hiện có từ `0017` lên `0024`; SEC-02 không thêm migration. Chưa có run CI cho SHA này |

Không đánh đồng "backend full suite xanh" với "nghiệm thu E2E".

## 10. Phần chưa thực hiện / BLOCKED và điều kiện mở lại

| Mục | Trạng thái | Điều kiện mở lại |
|---|---|---|
| CI link đúng SHA | **BLOCKED** (FIX2 `0d344de` chưa có run) | Chủ dự án duyệt push; đăng nhập lại `gh`; push nhánh `sec/sec-02-fix2`; ghi URL run |
| Registry digest từng image | **BLOCKED** (FIX2 vẫn `null`) | Có registry đích + quyền push; push và ghi registry digest thật (không dùng local image ID) |
| SBOM image | **PASS cục bộ FIX2** (syft v1.58.0, 3 image `0d344de`, bind/verify/verify-packages); artifact CI **BLOCKED** | CI job `security` chạy được để đưa SBOM/provenance vào artifact |
| Secret scan xanh | **CHỜ DUYỆT** | Chủ dự án duyệt [ngoại lệ đề xuất](ngoai-le-de-xuat.md) cho 39 mục / 22 giá trị (gồm 2 history-only) hoặc sửa nguồn; `exceptions.json` hiện rỗng |
| TLS CA công khai / tên miền thật | **CHƯA KIỂM** | Chủ dự án cấp đích staging thật + DNS/TLS |
| HSTS tên miền thật | **CHƯA DUYỆT** | Chủ dự án duyệt hostname và max-age |
| CSP enforce toàn bộ E2E | **CHƯA KIỂM** | Chạy Playwright V3 đầy đủ trên stack dựng từ SHA dưới CSP enforce |
| Dấu thử trong CI artifact | **CHƯA KIỂM** | Có CI run và artifact `security-evidence` |
| Diễn tập rollback staging đầy đủ | **CHƯA LÀM** | QA chạy [rollback-runbook.md](rollback-runbook.md) trên đích được duyệt và đo thời gian; phục hồi audit DB sao đã kiểm |
| Retention dữ liệu | **CHỜ CHỦ DỰ ÁN** | Chủ dự án chọn thời hạn cho từng nhóm trong bảng retention |
| SEC-03 (passkey/recovery/xác nhận thao tác nhạy cảm) | **BACKLOG** | Xem [backlog-sec-03.md](backlog-sec-03.md) |

## 11. Rollback

Xem [rollback-runbook.md](rollback-runbook.md). Tóm tắt: SEC-02 không có migration DB nên rollback là
hoàn nguyên cấu hình ingress (`EDGE_CSP_MODE=off|report`, `EDGE_HSTS_MAX_AGE=0`) và image edge/backend trước
đó; giữ dữ liệu audit đã ghi (không xóa). Kiểm lại `/api/v1/health`, header và đăng nhập sau rollback.

## 12. Kết luận

- SEC-02 đã triển khai được phần ingress/TLS/CSP, log/correlation, audit/export và CI mô tả.
- **Chưa nghiệm thu:** thiếu CI run đúng SHA, registry digest, TLS CA công khai, duyệt HSTS/retention và
  allowlist secret scan; Playwright E2E đầy đủ chưa chạy.
- Mọi tuyên bố PASS ở trên chỉ là kết quả cục bộ trên staging cô lập, không thay thế QA độc lập.

## 13. Lượt xử lý QA C8 (22/12/2026)

### 13.1 Hợp đồng HSTS và C8

Hợp đồng đúng:
- `EDGE_HSTS_MAX_AGE=0`: không gửi HSTS cho bất kỳ hostname nào.
- `EDGE_HSTS_MAX_AGE>0` **và** hostname nằm trong `EDGE_HSTS_HOSTS`: gửi `Strict-Transport-Security: max-age=<n>`.
- `EDGE_HSTS_MAX_AGE>0` nhưng chưa duyệt hostname: **không** gửi HSTS.
- Hostname không được duyệt: không gửi, kể cả khi host khác đang bật.
- `EDGE_HSTS_INCLUDE_SUBDOMAINS=true`/`EDGE_HSTS_PRELOAD=true` mới thêm chỉ thị tương ứng.

`hsts.inc` luôn chứa `add_header ... $hsts_value always;`; Nginx bỏ header có giá trị rỗng. Vì vậy việc bật/tắt
thuộc map trong `hsts-map.inc`, không phải sự hiện diện của directive. Test cũ kiểm literal trong `hsts.inc`
nên mâu thuẫn với SEC-02; đã sửa test `test_hsts_switch_writes_header_only_when_positive` để kiểm map,
`default ""`, hostname đã duyệt, trường hợp chưa duyệt host, `includeSubDomains` và hostname không hợp lệ.

### 13.2 Bộ kiểm đã chạy trên `bce2178`

- `backend/tests/test_deploy_config.py` (Windows): **125 passed, 11 skipped**; C8 skip vì thiếu `sh`.
- C8 riêng trên Linux `sh` (WSL Ubuntu, `--noconftest`): **1 passed**.
- `deploy/qa/sec02_hsts_check.py` với image `iprm-sec02-edge@sha256:b124d766...`: **3/3 PASS**
  (max-age 0; max-age 300 + host duyệt; max-age 300 + chưa duyệt host), host khác luôn không nhận header.
  Bằng chứng: `bang-chung/sec02-hsts-runtime.txt`.
- `deploy/qa/sec02_ingress_check.py` trên stack staging dựng bằng digest: **37/37 PASS**
  (`bang-chung/sec02-ingress-bce2178.txt`).
- CSP Report-Only rồi enforce: **13 route, 0 vi phạm** mỗi chế độ
  (`bang-chung/sec02-csp-bce2178-report-only.json`, `...-enforce.json`).
- Không chạy lại full backend suite trên `bce2178`; kết quả full suite chỉ thuộc `e3c718d` và được ghi riêng ở mục 9.

### 13.3 Phân loại gitleaks

Xem [chuoi-cung-ung.md](chuoi-cung-ung.md) và [ngoai-le-de-xuat.md](ngoai-le-de-xuat.md). Sau khi bỏ mật
khẩu mặc định ở `deploy/qa/e1-e9-api.ps1` (dùng `$env:QA_PASSWORD`), còn 37 mục:
18 hash SHA-256, 14 test fixture, 4 ví dụ tài liệu, 1 stub T18. Không mục nào trùng env container/tệp env;
không phát hiện khóa nhà cung cấp thật. Các ngoại lệ **chưa được duyệt**.

### 13.4 Khác biệt từ `e3c718d` (diff)

- Diff tổng `git diff --stat e3c718d bce2178`: gồm commit hồ sơ `f2243d0` (tài liệu/bằng chứng) và commit sửa
  `bce2178`.
- Diff riêng của lượt sửa so với hồ sơ trước (`git diff --stat f2243d0 bce2178`): 5 tệp mã nguồn/công cụ:
  - `backend/tests/test_deploy_config.py`
  - `deploy/qa/e1-e9-api.ps1`
  - `deploy/qa/sec02_hsts_check.py` (mới)
  - `security/gitleaks_metadata.py` (mới)
  - `security/exposure_triage.py` (mới)

`git diff --name-only e3c718d bce2178 -- backend/app deploy/nginx frontend/src` trả **0 tệp**: không có thay đổi
runtime ứng dụng/ingress. Vì vậy bằng chứng audit/export ở mục 5 (thu trên `e3c718d`) vẫn áp dụng cho phần mã
không đổi, và được ghi nhãn SHA rõ ràng; nó không được tính là chạy lại trên `bce2178`.

### 13.5 Đóng băng

- SHA sản phẩm: `bce2178fe35c34094e05db4e85697c1460f751c6`.
- SHA hồ sơ: commit chứa mục này (khác SHA sản phẩm, cùng nhánh `sec/sec-02`).
- DB revision: `0024_twelvedata_fx_source`.
- Image digest: mục 8.
- CI link/registry digest: **BLOCKED** (mục 10), cần chủ dự án duyệt push/registry. SBOM image đã có cục bộ.

## 14. SEC-02-FIX2 (22/12/2026) - sửa các phát hiện còn lại của FIX1

### 14.1 Checkpoint, SHA và quan hệ hồ sơ

| Mục | Giá trị |
|---|---|
| Nhánh nguồn | `v3/thi-truong` = `793c3c7f09f16ce1a1f24b3a577536cf38cfeab9` |
| Nhánh FIX2 | `sec/sec-02-fix2` (worktree riêng `sec02-fix2`; không sửa `brave-tiger`/`sec/sec-02`, không chạm `C:/iprm-w/v3`) |
| SHA sản phẩm FIX1 (đối chiếu) | `bce2178fe35c34094e05db4e85697c1460f751c6` |
| SHA hồ sơ FIX1 (đối chiếu/base) | `07f2e9549eda8489037ee29da19af90ad0440790` |
| **SHA sản phẩm FIX2 (đóng băng)** | **`0d344de14c02a41560ac5fb65bcca7736a7d87fa`** - commit mã nguồn cuối, cha là `07f2e954...` |
| SHA hồ sơ FIX2 | Commit kế tiếp (con của `0d344de...`) chứa tài liệu/bằng chứng FIX2; khác SHA sản phẩm, cùng nhánh `sec/sec-02-fix2`. Kiểm `git merge-base --is-ancestor 0d344de... <dossier>` = 0. SHA đầy đủ không thể tự nhúng vào chính nó, được chốt trong biên nhận bàn giao/`git rev-parse` sau commit |
| DB revision | `0024_twelvedata_fx_source` (không thêm migration ở FIX2) |
| CI đúng SHA | **BLOCKED** - chưa push, `gh` chưa xác thực được; chưa có URL run/artifact CI |
| Registry digest | **BLOCKED** - chưa có registry đích/quyền push; giữ `registry_digest: null` |

### 14.2 Sửa mật khẩu QA trước HTTP (`deploy/qa/e1-e9-api.ps1`)

- Thêm chặn trước mọi HTTP request: nếu `QA_PASSWORD`/`-Password` thiếu, rỗng hoặc chỉ khoảng trắng thì
  `throw` với thông báo rõ và **không gửi request nào**; không in mật khẩu. Giữ nguyên BOM UTF-8
  (`EF BB BF`) của script Windows PowerShell 5.1.
- Test mới `backend/tests/test_e1_e9_api_ps1.py` gồm 6 ca: kiểm BOM; mật khẩu hợp lệ được gửi và không bị
  in ra; thiếu (`None`), rỗng (`""`), toàn khoảng trắng (`"   "`), whitespace (`" \t \r\n "`) đều thất bại
  trước HTTP (0 request tới stub, exit khác 0).
- Kết quả trên đúng sản phẩm `0d344de...` (worktree sạch `product-clean`, dùng venv có sẵn ngoài worktree
  `brave-tiger/backend/.venv`, Python 3.12.13, pytest 9.2.0):
  - `pytest -q --basetemp <temp> tests/test_e1_e9_api_ps1.py tests/test_deploy_config.py`:
    **131 passed, 11 skipped in 38.12s** (exit 0).
  - `pytest -v tests/test_e1_e9_api_ps1.py`: **6 passed in 5.06s** (exit 0), đủ 6 tên ca nêu trên.
  - Giới hạn: Windows không có `sh` nên 11 ca skip như FIX1; chưa chạy lại full backend suite/Playwright.

### 14.3 Secret scan toàn bộ lịch sử (CI-equivalent) và miễn trừ đề xuất

- Tool/cờ: gitleaks **v8.28.0** (`ghcr.io/gitleaks/gitleaks:v8.28.0`), `.gitleaks.toml` của repo,
  `detect --source=/repo --config=/repo/.gitleaks.toml --log-opts="--all" --redact --exit-code 1
  --no-banner --report-format json --report-path /repo/gitleaks-history.json`. Không allowlist mã
  nguồn/tài liệu.
- Phạm vi: clone sạch với refs CI-tương đương = `origin` 164 ref + tag 2 + nhánh ứng viên 1 = **167 refs**,
  `--all`. Bản quét toàn bộ ref cục bộ rộng hơn (162 phát hiện) do nhánh chưa push
  `tv1/t37-playwright-v2` có bản sao vendored; không dùng số 162 làm phạm vi CI.
- Kết quả: **39 phát hiện / 22 giá trị duy nhất**, tất cả đã che. Phân loại:
  - **18** hash SHA-256 (`file_sha256_api`, 7 giá trị) - G1;
  - **14** test fixture backend/E2E (9 giá trị) - G2;
  - **4** ví dụ tài liệu `docs/tv2` (3 giá trị) - G3;
  - **1** stub T18 (`stub-`) - G4;
  - **1** git commit ref trong `docs/hop-dong/fx-map.md`, **history-only/đã xóa khỏi HEAD** - G1b;
  - **1** mật khẩu QA mặc định cũ trong `deploy/qa/e1-e9-api.ps1`, **history-only/không còn ở HEAD** - G5;
    không được coi là an toàn, nếu từng dùng/chia sẻ phải xoay/thu hồi.
- Không có tiền tố khóa nhà cung cấp thật; 0 mục trùng env container/tệp env hiện tại (chỉ ghi tên biến/
  container, không ghi giá trị). **Không trùng env hiện tại không chứng minh giá trị an toàn.**
- Bằng chứng che: `bang-chung/gitleaks-history-ci.json`, `bang-chung/gitleaks-history-metadata.md`
  (sinh bởi `security/gitleaks_history_triage.py`; header không nhúng head SHA/commit count để không tự
  mâu thuẫn khi commit hồ sơ). Không có giá trị bí mật thô trong bằng chứng/tài liệu.
- Đề xuất ngoại lệ G1/G1b/G2/G3/G4/G5 (lý do, người duyệt/người phụ trách, hết hạn đề xuất 2027-06-30,
  không tự duyệt, không ghi giá trị) ở [ngoai-le-de-xuat.md](ngoai-le-de-xuat.md).
  `security/exceptions.json` vẫn rỗng `{"schema_version":1,"exceptions":[]}`; `.gitleaks.toml` không có
  allowlist nguồn. Cổng secret scan vẫn **ĐỎ CÓ CHỦ Ý / CHỜ CHỦ DỰ ÁN DUYỆT**, không phải PASS.

### 14.4 SBOM, định danh image và provenance (sửa lỗi hash tar FIX1)

- Nguyên nhân FIX1: `metadata.component.version` của SBOM là SHA-256 tệp tar `docker save`; xuất lại
  cùng image cho hash tar khác (`d992d1...` cũ so với `053dcd...`), nên không phải định danh ổn định.
- Cách sửa: `security/sbom_provenance.py` (`identity`, `bind`, `verify`, `verify-packages`) +
  `.github/workflows/ci.yml` dùng `anchore/syft:v1.58.0` quét `docker-archive`, sau đó **bind SBOM vào
  định danh image cục bộ** lấy từ `docker image inspect .Id` (kind `local-docker-image-inspect-id`) +
  tag + revision đầy đủ + `rootfs_layers` + arch/os/created + SHA-256 SBOM. Không dùng hash tar làm định
  danh; không suy registry digest từ `RepoDigests`; từ chối nếu `--registry-digest` trùng image ID cục bộ.
  Provenance ghi `registry_digest: null`, trạng thái `BLOCKED` vì chưa có registry/quyền push.
- Đã build lại 3 image từ đúng sản phẩm `0d344de14c02a41560ac5fb65bcca7736a7d87fa` (tag full SHA) và
  kiểm lại toàn bộ trên máy này:

| Image | Local image ID (inspect .Id; KHÔNG phải registry digest) | Revision | SBOM SHA-256 |
|---|---|---|---|
| `iprm-sec02-backend:0d344de14c02a41560ac5fb65bcca7736a7d87fa` | `sha256:e7155756d64b091e0bedf681ded318061730e0de5a3f6fb6a55e950269d86050` | `0d344de14c02a41560ac5fb65bcca7736a7d87fa` | `32d9f192777146c300dbf78fb2295dd820634e4b767886a607afbb154bb2b4cd` |
| `iprm-sec02-frontend:0d344de14c02a41560ac5fb65bcca7736a7d87fa` | `sha256:2da623ec67ecafd9c0f7b5e03f874f68a714a6d124cfa7318de604c84bf8caaa` | `0d344de14c02a41560ac5fb65bcca7736a7d87fa` | `f1e9dd86a86b956756957f8c00a6b607e12032a6ebf87854035941164c5a9485` |
| `iprm-sec02-edge:0d344de14c02a41560ac5fb65bcca7736a7d87fa` | `sha256:36f2cd610c153eb6b8a81c7296daf89ef5ddf0164b538ec0fd5312d5f2fabc28` | `0d344de14c02a41560ac5fb65bcca7736a7d87fa` | `f0e9a1c54e23e728fffafb866605f8ce5e194d8cf2cb4d5866cfc758800e62be` |

- Kết quả `bang-chung/sbom-verification.txt`: `bind` + `verify` **PASS** 3/3 image; `verify-packages`
  backend pypi **61/61** (hợp nhất venv/base python) + deb **105/105**, frontend apk **68/68**, edge apk
  **69/69**, không thiếu/thừa/lệch. Kiểm âm đều exit 1: (1) đưa local image ID làm `--registry-digest` bị
  từ chối và không ghi provenance; (2) SBOM/provenance backend kiểm với image frontend FAIL; (3) SBOM bị
  sửa `metadata.component.version` FAIL (lệch SHA-256 và version).
- Bằng chứng: `bang-chung/dinh-danh-image-{backend,frontend,edge}.json`, `dinh-danh-image.txt`,
  `sbom-{backend,frontend,edge}-image.cyclonedx.json`, `.provenance.json`, `sbom-verification.txt`.
  Artifact CI và registry digest vẫn **BLOCKED**; đây là bằng chứng cục bộ, chưa phải artifact CI/registry.
- FIX1 image `bce2178` và các bằng chứng runtime ingress/CSP/HSTS/audit cũ vẫn giữ nguyên nhãn SHA lịch sử;
  FIX2 không chạy lại các stack đó và không xóa staging/volume QA.

### 14.5 Diff từ FIX1 và kiểm khác biệt runtime

`git diff --stat 07f2e9549eda8489037ee29da19af90ad0440790 0d344de14c02a41560ac5fb65bcca7736a7d87fa`:

```text
 .github/workflows/ci.yml            |  70 ++++--
 backend/tests/test_e1_e9_api_ps1.py | 171 +++++++++++++
 deploy/qa/e1-e9-api.ps1             |   3 +
 security/gitleaks_history_triage.py | 381 ++++++++++++++++++++++++++++
 security/sbom_provenance.py         | 482 ++++++++++++++++++++++++++++++++++++
 5 files changed, 1083 insertions(+), 24 deletions(-)
```

`git diff --name-only bce2178fe35c34094e05db4e85697c1460f751c6 0d344de14c02a41560ac5fb65bcca7736a7d87fa -- backend/app deploy/nginx frontend/src` trả **0 tệp**: không thay đổi mã runtime ứng dụng/ingress so với FIX1; các bằng chứng runtime cũ vẫn chỉ có giá trị cho phần mã không đổi và được ghi nhãn SHA, không tính là chạy lại trên FIX2.

### 14.6 Kiểm tra khác trên đúng sản phẩm FIX2

- `deploy/qa/sec02-tools-check.ps1` qua Windows PowerShell 5.1: **5/5 PASS** (exit 0).
- `python security/check_exceptions.py`: **0 ngoại lệ, hợp lệ** (exit 0).
- `python -m py_compile security/sbom_provenance.py security/gitleaks_history_triage.py
  security/check_exceptions.py security/audit_gate.py`: **exit 0**.
- BOM `deploy/qa/e1-e9-api.ps1`: bytes đầu **`EF BB BF`**.
- Giới hạn kiểm: venv pytest là venv có sẵn ngoài worktree (`brave-tiger/backend/.venv`), lock dependency
  không đổi; 11 ca skip do Windows thiếu `sh`; chưa chạy full backend suite, Playwright E2E, mandatory
  staging, CA công khai/TLS thật, HSTS tên miền thật, rollback staging hay retention ở FIX2. SEC-03 vẫn
  backlog. Không có báo cáo QA FIX1 độc lập nào trong workspace; dùng phát hiện trong giao việc và
  script/log QA FIX1 có trong temp; **không thay thế QA độc lập**.

### 14.7 Trạng thái và điều kiện mở lại (FIX2)

| Mục | Trạng thái | Điều kiện mở lại |
|---|---|---|
| CI run/link đúng SHA FIX2 | **BLOCKED** | Chủ dự án duyệt push + đăng nhập lại `gh`; push `sec/sec-02-fix2`; ghi URL run và tải artifact `security-evidence` |
| Registry digest | **BLOCKED** | Registry đích + quyền push; ghi digest thật từ registry, không dùng local image ID |
| Secret scan xanh | **ĐỎ CÓ CHỦ Ý / CHỜ DUYỆT** | Chủ dự án duyệt [ngoại lệ](ngoai-le-de-xuat.md) 39 mục / 22 giá trị theo nhóm hoặc sửa nguồn; cập nhật `exceptions.json` + allowlist có hạn rồi quét lại |
| QA FIX2 độc lập / staging bắt buộc / rollback | **CHƯA CÓ** | QA xác nhận đúng SHA sản phẩm/hồ sơ, retest trên staging cô lập không chạm cổng 8443/9443/19472/19543 và không xóa staging/volume QA FIX1 |
| TLS CA công khai/HSTS thật/E2E đầy đủ/retention/SEC-03 | **CHƯA LÀM / CHỜ DUYỆT** | Như mục 10; không tự ký nghiệm thu SEC-02 |

**Kết luận FIX2:** đã sửa phạm vi FIX1 được giao và có bằng chứng cục bộ trên đúng sản phẩm
`0d344de14c02a41560ac5fb65bcca7736a7d87fa`, nhưng **SEC-02 vẫn BLOCKED**, chưa được nghiệm thu; không có
tự phê duyệt ngoại lệ hay tự ký QA.

## 15. Lượt tích hợp `sec/sec-02-integrated` (22/12/2026)

### 15.1 Nhánh, SHA và phạm vi tích hợp

| Mục | Giá trị |
|---|---|
| Base `v3/thi-truong` | `793c3c7f09f16ce1a1f24b3a577536cf38cfeab9` (gồm Twelve Data FX + FRED API lịch USD, head `0024_twelvedata_fx_source`) |
| Nguồn kế thừa | `sec/sec-02-fix2` (`0d344de14c02a41560ac5fb65bcca7736a7d87fa` / hồ sơ `9c76e14`) |
| Nhánh / worktree tích hợp | `sec/sec-02-integrated` tại `C:\iprm-w\sec02-integrated` (không sửa `c:\iprm-w\v3`, `brave-tiger`, hay `sec02-fix2`) |
| Commit nền tích hợp | `8f29a60` (85 tệp; loại 3 tệp `docs/security/bang-chung/sbom-{backend,edge,frontend}-image.cyclonedx.json` ~200k dòng JSON thô) |
| Commit đồng bộ header Nginx | `f266157` (lặp đủ `Permissions-Policy`, `Cross-Origin-Opener-Policy`, `Cross-Origin-Resource-Policy` trên 5 khối override + mở rộng `sec02_ingress_check.py`) |
| Commit preflight edge | `8a6e73f` (kiểm `EDGE_CSP_MODE`, `EDGE_CSP_POLICY`, `EDGE_HSTS_MAX_AGE`/`EDGE_HSTS_HOSTS` fail-closed, không echo giá trị nhạy cảm) |
| Commit vệ sinh realtime/tài liệu | `a56c512` (sửa comment OANDA cũ trong `compose.v3.staging.yaml`, chuẩn hóa tên DB revision về `0024_twelvedata_fx_source`, ghi chú 3 SBOM image loại trừ) |
| Commit vá sau review độc lập | `4f61fef` (siết `EDGE_CSP_MODE` khớp chặt `off`/`report`/`enforce` chữ thường không khoảng trắng như `46-csp.sh`) |
| SHA sản phẩm tích hợp (trước commit hồ sơ này) | `4f61fef80e6ffa8d96697bf18b6f0356154679d5` |
| DB revision | `0024_twelvedata_fx_source` (không thêm migration mới) |

Rà soát thêm sau merge realtime: toàn bộ 7 điểm `logger.warning` trong `backend/app/feed/runner.py` chỉ ghi tên lớp lỗi (`exc.__class__.__name__`), số đếm hoặc mốc thời gian ISO — không ghi URL, `apikey`, hay header `Authorization`.

### 15.2 Kết quả kiểm chứng trên `4f61fef`

| Kiểm tra | Kết quả | Ghi chú |
|---|---|---|
| `pytest` backend mục tiêu (`test_deploy_config.py`, `test_e1_e9_api_ps1.py`, `test_request_id.py`, `test_v3_google_oauth.py`) | **183 passed, 11 skipped** (exit 0, `--basetemp` sạch) | 11 ca skip do Windows thiếu `sh` (chạy lại sau vá `4f61fef`) |
| `security/check_exceptions.py` | **PASS** (0 ngoại lệ, hợp lệ) | exit 0 (trên `a56c512`, `security/` không đổi ở `4f61fef`) |
| `py_compile` 6 script `security/*.py` + `deploy/qa/sec02_ingress_check.py` | **PASS** | exit 0 (trên `a56c512`, các tệp này không đổi ở `4f61fef`) |
| `deploy/qa/sec02-tools-check.ps1` (Windows PowerShell 5.1) | **5/5 PASS** | exit 0 (trên `a56c512`, không đổi ở `4f61fef`) |
| `nginx -t` (`nginx:1.27-alpine`, `20-envsubst`, `45-hsts.sh`, `46-csp.sh`, `EDGE_HSTS_MAX_AGE=300`, `EDGE_HSTS_HOSTS=localhost`, `EDGE_CSP_MODE=enforce`) | **PASS** (`syntax is ok`, `test is successful`) | Container tạm `--rm`, không đụng cổng `8443`/`9443`/`19472`/`19543` (`deploy/nginx/` không đổi ở `4f61fef`) |
| `test_audit_export_pg.py`, `test_v3_password_reset_pg.py` | **SKIP / CHƯA CHẠY LẠI** | Không cấu hình DB PostgreSQL cô lập trong phiên này; bằng chứng PG cũ thuộc `e3c718d` (mục 5) |
| Frontend `npm test` / build V3 | **CHƯA CHẠY LẠI** | Không có diff ở `frontend/src`, `package.json`, `package-lock.json` so với `793c3c7` (kết quả cũ thuộc FIX1) |
| Runtime `sec02_ingress_check.py` / Playwright V3 E2E đầy đủ dưới CSP enforce (gồm tải `blob:`) | **CHƯA KIỂM** | Chưa dựng full stack từ SHA tích hợp |

### 15.3 Cổng vẫn BLOCKED / CHỜ CHỦ DỰ ÁN

- **CI link đúng SHA tích hợp:** BLOCKED (chưa push remote / chưa xác thực `gh`).
- **Registry digest:** BLOCKED (chưa có registry đích / quyền push).
- **Secret scan xanh:** ĐỎ CÓ CHỦ Ý / CHỜ DUYỆT (39 phát hiện / 22 giá trị, gồm 2 mục history-only ở [ngoai-le-de-xuat.md](ngoai-le-de-xuat.md); `security/exceptions.json` vẫn rỗng).
- **TLS CA công khai / HSTS tên miền thật / Retention dữ liệu / Rollback staging / QA độc lập:** CHƯA LÀM / CHỜ DUYỆT.
- **SEC-03:** giữ backlog ([backlog-sec-03.md](backlog-sec-03.md)).

**Kết luận:** nhánh `sec/sec-02-integrated` sẵn sàng cho review độc lập và bước tích hợp vào `v3/thi-truong` sau khi bạn duyệt; **SEC-02 chưa tự ký nghiệm thu**.

## 16. SEC-02-INTEGRATED-FIX1 (22/12/2026) — đóng băng ứng viên mới cho QA độc lập

### 16.1 Checkpoint, SHA và diff

| Mục | Giá trị |
|---|---|
| Nhánh / worktree | `sec/sec-02-integrated` (`C:\iprm-w\sec02-integrated`) |
| Base `v3/thi-truong` (local + origin) | `793c3c7f09f16ce1a1f24b3a577536cf38cfeab9` |
| SHA sản phẩm đầu vào | `4f61fef80e6ffa8d96697bf18b6f0356154679d5` |
| SHA hồ sơ đầu vào | `8e51d05e5a92698f57105a6742a276e00fcee6f0` |
| **SHA sản phẩm FIX1 (đóng băng)** | **`47747eb84edac893442363a2e0ee221086aafe39`** (7 tệp thay đổi, `+124/-19` so với `8e51d05`) |
| SHA hồ sơ FIX1 | Commit kế tiếp (con của `47747eb...`) chứa mục này và bằng chứng cập nhật |
| DB revision | `0024_twelvedata_fx_source` (không có migration mới) |

### 16.2 Bốn phát hiện đã sửa

1. **Đồng bộ hợp đồng preflight và runtime HSTS (`deploy/staging_preflight.py`, `deploy/nginx/45-hsts.sh`):**
   - Bỏ `.strip()` khỏi `EDGE_HSTS_MAX_AGE` trong `staging_preflight.py`: `" 300 "` bị preflight từ chối đúng như runtime `45-hsts.sh` tắt HSTS.
   - Thêm `_is_valid_hsts_host()` khớp đúng quy tắc của `45-hsts.sh`: khi `max-age > 0`, mọi mục khác rỗng trong `EDGE_HSTS_HOSTS` phải hợp lệ (chặn `";;;"`, `"*"`, `.foo`, `bad host!`) mà không echo lại giá trị gốc.
   - `45-hsts.sh` đếm số hostname hợp lệ thực sự được nhận (`accepted_count`); khi `max-age > 0` mà `accepted_count == 0`, in cảnh báo rõ là tắt HSTS và không in chuỗi host lỗi.
   - Không tự bật `includeSubDomains` hoặc `preload`.
2. **Sửa số liệu và phạm vi secret scan (`security/gitleaks_history_triage.py`, `docs/security/ngoai-le-de-xuat.md`):**
   - Nguyên nhân **22 vs 19**: `candidate_value()` cũ chọn chuỗi có ngoặc kép **dài nhất** trên cùng dòng nên ở 3 dòng (`GH-001`, `GH-012`, `GH-014`) đã lấy nhầm chuỗi khác (email/nhãn) thay vì đúng giá trị mật khẩu `5e60eb95` dùng chung.
   - Thêm `extract_finding_value()` trích đúng giá trị theo mẫu `Match` đã che (`...REDACTED...`) và `StartColumn`. Phân loại lại trên báo cáo 167 refs cho đúng **39 phát hiện / 19 giá trị duy nhất** (ghi rõ `U-001` dùng chung giữa G2 và G3).
   - Không gọi tập quét cục bộ (39 mục / 167 refs hay 162 mục) là kết quả CI chính thức khi chưa có CI run.
   - **Mật khẩu QA mặc định cũ (G5, history-only):** đã bỏ khỏi `HEAD` và chặn thiếu/rỗng trước HTTP; không trùng env hiện tại **không** chứng minh an toàn. Trạng thái xoay/thu hồi: **BLOCKED / CHỜ CHỦ DỰ ÁN** xác nhận chưa từng dùng/chia sẻ trên tài khoản thật hoặc xoay mọi tài khoản liên quan.
   - Không tự phê duyệt ngoại lệ; `security/exceptions.json` vẫn rỗng.
3. **Lưu bằng chứng CI khi security gate đỏ (`.github/workflows/ci.yml`):**
   - Ghi danh sách ref thực tế được quét vào `gitleaks-ref-set.txt` trước khi chạy `gitleaks`.
   - Nếu `gitleaks-history.json` thiếu hoặc rỗng, ghi thông báo lỗi vào `gitleaks-history-metadata.md` và **vẫn exit khác 0** (không biến thiếu báo cáo thành PASS).
   - Đặt `if: always()` (với `if-no-files-found: warn`) cho bước `Lưu bằng chứng bảo mật` để vẫn tải artifact `security-evidence` khi gate đỏ; job `security` vẫn FAIL và `goi-nop` vẫn bị chặn.
4. **SBOM/provenance byte-identical qua checkout sạch (`security/sbom_provenance.py`, `.gitattributes`):**
   - Nguyên nhân lệch hash sau Git checkout sạch trên Windows: `Path.write_text()` mặc định ghi CRLF (`\r\n`) khi `newline=None`.
   - Đã thêm `newline="\n"` cho cả `_write_json()` và `command_bind()` trong `security/sbom_provenance.py`, và khóa `*.cyclonedx.json text eol=lf` + `*.provenance.json text eol=lf` trong `.gitattributes`.
   - Đã build mới 3 image từ đúng `47747eb84edac893442363a2e0ee221086aafe39`, quét SBOM bằng `anchore/syft:v1.58.0`, kiểm `LF_CHECK has_cr=False`, `bind`/`verify`/`verify-packages` PASS 3/3, và 3 ca kiểm âm đều exit 1.

### 16.3 Định danh image và SBOM/provenance mới (`47747eb84edac893442363a2e0ee221086aafe39`)

| Image | Local image ID (`inspect .Id`; **KHÔNG** phải registry digest) | Revision | SBOM SHA-256 (LF) | Verify gói |
|---|---|---|---|---|
| `iprm-sec02-backend:47747eb84edac893442363a2e0ee221086aafe39` | `sha256:f865a8d1a3616c7225ff304233805b54b0d271374c731a6f1accef6a61398d14` | `47747eb...` | `9bc0a8ab528691223829646b3127cfb27cff415841ff3c0cfded0f411717d99d` | pypi 61/61, deb 105/105 PASS |
| `iprm-sec02-frontend:47747eb84edac893442363a2e0ee221086aafe39` | `sha256:176c9db3a592364ff758a0637ad0975a77fcc23e4b779b22128b0dd562532c66` | `47747eb...` | `8cfca07d9e8d4c2638feffe7814b839ef893f82f7888b9f2468bca0941153ac9` | apk 68/68 PASS |
| `iprm-sec02-edge:47747eb84edac893442363a2e0ee221086aafe39` | `sha256:108246893800627b04739b1cde478b88b86b1051e085d8f8d7af54c30f1c2092` | `47747eb...` | `ca693e50bc30f0c565e510d094835e0afc524264890ee5dc0ee31d6408c78f35` | apk 69/69 PASS |

3 tệp SBOM JSON thô lưu ngoài Git tại artifact cục bộ:
`C:\Users\Thanh Thuy Tran\.gemini\antigravity\brain\4b7b7fe5-f57f-4bb8-92be-3efa78cae1fb\scratch\sbom-47747eb\sbom-{backend,frontend,edge}-image.cyclonedx.json`.
Bằng chứng provenance và kiểm chứng đã cập nhật trong `docs/security/bang-chung/` (`dinh-danh-image-*.json`, `dinh-danh-image.txt`, `sbom-*-image.provenance.json`, `sbom-verification.txt`, `sec02-hsts-runtime.txt`, `gitleaks-history-metadata.md`). **Registry digest: `BLOCKED`** (chưa có registry đích / quyền push).

### 16.4 Kết quả kiểm chứng trên `47747eb`

| Hạng mục | Kết quả | Ghi chú |
|---|---|---|
| `pytest` backend mục tiêu (`test_deploy_config.py`, `test_e1_e9_api_ps1.py`, `test_request_id.py`, `test_v3_google_oauth.py`) | **189 passed, 11 skipped** (exit 0) | 11 ca skip trên Windows thiếu `sh` |
| WSL Ubuntu `sh` (`45-hsts.sh` + C8 + mô phỏng CI gitleaks step) | **PASS toàn bộ** | Gồm `0`, `" 300 "`, `";;;"`, `300+localhost`, và 4 ca mô phỏng CI (`0+yes→0`, `1+yes→1`, `0+no→2`, `2+no→2`) |
| `deploy/qa/sec02_hsts_check.py` runtime trên `iprm-sec02-edge:47747eb` (cổng tạm `19644`) | **4/4 PASS** | `off_zero`, `whitespace_max_age_off`, `invalid_hosts_semicolons_off`, `approved_localhost_300` (`bang-chung/sec02-hsts-runtime.txt`) |
| SBOM `bind` / `verify` / `verify-packages` / `LF_CHECK` | **PASS 3/3 image** | `has_cr=False` cả 3 tệp |
| Kiểm âm SBOM (`local ID as registry`, `wrong image`, `tampered SBOM`) | **PASS (exit 1 cả 3)** | `bang-chung/sbom-verification.txt` |

### 16.5 Cổng còn thiếu / BLOCKED (chưa nghiệm thu)

- **CI link đúng SHA `47747eb` & artifact CI thật:** **BLOCKED** (chưa push remote / chưa được giao quyền push).
- **Registry digest từng image:** **BLOCKED** (chưa có registry đích / quyền push; không dùng local image ID thay thế).
- **Duyệt ngoại lệ `gitleaks` (39 phát hiện / 19 giá trị duy nhất) và xác nhận xoay/thu hồi G5 QA password cũ:** **CHỜ CHỦ DỰ ÁN**.
- **PostgreSQL tests (`test_audit_export_pg.py`, `test_v3_password_reset_pg.py`):** **CHƯA CHẠY** trong phiên này (không có DB PG cô lập).
- **Ingress runtime full stack (`sec02_ingress_check.py` trên stack dựng từ `47747eb`):** **CHƯA CHẠY**.
- **Playwright V1/V2/V3 đầy đủ dưới CSP enforce (gồm tải tệp `blob:`):** **CHƯA CHẠY**.
- **TLS CA công khai / HSTS hostname tên miền thật / Google F11 thật / Retention / Rollback image nền / QA FIX1 độc lập:** **CHƯA LÀM / CHỜ DUYỆT**.
- **SEC-03:** vẫn giữ trong backlog ([backlog-sec-03.md](backlog-sec-03.md)).

**Kết luận FIX1:** đã sửa đủ 4 phát hiện được giao và đóng băng sản phẩm **`47747eb84edac893442363a2e0ee221086aafe39`** để QA TESTER độc lập kiểm lại. **SEC-02 vẫn BLOCKED**, không tự ký nghiệm thu.

## 17. Chuẩn bị đóng cổng sau QA `47747eb` (22/12/2026)

### 17.1 Đối chiếu SHA và typo DB revision

- **SHA sản phẩm đã QA (không đổi mã nguồn):** `47747eb84edac893442363a2e0ee221086aafe39`
- **SHA hồ sơ đầu vào:** `9871c43553dcb021086b40bdc6e3f9b3df88a019`
- **SHA hồ sơ mới:** commit tài liệu kế tiếp (chỉ cập nhật hồ sơ/ref set; **không** được coi là CI của SHA sản phẩm).
- **DB revision:** đã rà `docs/` và `deploy/` — mọi tham chiếu revision đều là **`0024_twelvedata_fx_source`**.

### 17.2 Kết quả secret scan theo ref set có thể kiểm lại & G5

- Danh sách ref chuẩn hóa **167 refs** (`refs/remotes/origin/*`: 164 + `refs/tags/*`: 2 + `refs/heads/sec/sec-02-integrated` tại `47747eb`): [bang-chung/gitleaks-ref-set-167.txt](bang-chung/gitleaks-ref-set-167.txt)
- SHA-256 `gitleaks-ref-set-167.txt`: `5c6686051e0eda87d2ef47b265860a95c5f9825b1b435b44e27257b8ed9f3eb8`
- Báo cáo đã che: `bang-chung/gitleaks-history-ci.json`; phân loại đã che: `bang-chung/gitleaks-history-metadata.md` (**39 phát hiện / 19 giá trị duy nhất**, **không** phải kết quả CI chính thức vì chưa có CI run trên `47747eb`).
- **Tình trạng G5 (mật khẩu QA mặc định cũ, history-only):**
  - Đã xóa khỏi `HEAD` và chặn thiếu/rỗng/khoảng trắng trước HTTP trong `deploy/qa/e1-e9-api.ps1`.
  - **Không xác minh được** giá trị cũ đã từng được dùng/chia sẻ trên tài khoản ngoài môi trường cục bộ hay chưa → **BLOCKED / CHỜ CHỦ DỰ ÁN** xác nhận hoặc xoay/thu hồi mọi tài khoản liên quan.
- **Đề xuất ngoại lệ (CHƯA TỰ DUYỆT; `security/exceptions.json` vẫn rỗng):** chi tiết đầy đủ phạm vi, lý do, người phụ trách, người duyệt và hạn (`2027-06-30`) ở [ngoai-le-de-xuat.md](ngoai-le-de-xuat.md) (6 nhóm: G1 18/7, G1b 1/1, G2 14/9, G3 4/1 dùng chung `U-001` với G2, G4 1/1, G5 1/1 → tổng 39/19 duy nhất).

### 17.3 Tình trạng CI và Registry (BLOCKED)

| Hạng mục | Trạng thái | Hiện trạng xác minh được | Điều kiện / quyền còn thiếu |
|---|---|---|---|
| **CI đúng SHA `47747eb`** | **BLOCKED** | `gh auth status` đã đăng nhập `quan0604` (scopes `gist`, `read:org`, `repo`, `workflow`); remote `origin` = `https://github.com/quan0604/NTELLIGENT-PORTFOLIO-RISK-MANAGEMENT.git` | Chưa có lệnh/phê duyệt **push** nhánh `sec/sec-02-integrated` lên remote để chạy CI (lượt này cấm push) |
| **Registry digest + SBOM/provenance gắn digest** | **BLOCKED** | `~/.docker/config.json` chưa có registry auth (`auths` rỗng); 3 image cục bộ đã build từ `47747eb` (`f865a8d1...`, `176c9db3...`, `10824689...`, **không** phải registry digest) | Thiếu (1) URL registry đích được duyệt, (2) credential đăng nhập có quyền push, (3) phê duyệt push image |

### 17.4 Chuẩn bị staging riêng theo digest cho các ca còn mở

Không chạm stack `8443`, `9443`, `19472`, `19543`; giữ `IPRM_FEED_MODE=simulated`, `IPRM_EURUSD_LIVE=false`, `IPRM_USD_CALENDAR_LIVE=false`.

| Ca còn mở | Yêu cầu chuẩn bị staging riêng | Trạng thái |
|---|---|---|
| **TLS / HSTS hostname được duyệt** | Cấp tên miền + chứng chỉ CA tin cậy (volume bind read-only); cấu hình `EDGE_HSTS_HOSTS` đúng hostname, `EDGE_HSTS_MAX_AGE` đã duyệt (không tự bật `includeSubDomains`/`preload`); chạy `deploy/staging_preflight.py` và `deploy/qa/sec02_hsts_check.py` | **CHƯA KIỂM (chờ domain/CA + duyệt)** |
| **Google F11 thật** | Cấp `IPRM_STAGING_GOOGLE_CLIENT_ID` và `IPRM_STAGING_GOOGLE_CLIENT_SECRET` (cùng cặp) với redirect URI khớp `https://<host>/api/v1/auth/google/callback`; chạy luồng đăng nhập/liên kết Google thật | **CHƯA KIỂM (chờ OAuth staging)** |
| **Playwright V1/V2/V3 dưới CSP enforce** | Dựng stack riêng theo digest với `EDGE_CSP_MODE=enforce`; chạy đầy đủ E2E gồm biểu đồ, hộp thoại, OAuth/reset, tải báo cáo (`blob:`) và kiểm 0 vi phạm CSP | **CHƯA CHẠY** |
| **Dấu thử trong artifact CI** | Gửi dấu thử không nhạy cảm vào query/payload thử khi chạy CI/staging, kiểm 0 lần xuất hiện trong artifact `security-evidence` | **BLOCKED (chờ CI run `47747eb`)** |
| **Rollback image nền** | Chạy diễn tập theo [rollback-runbook.md](rollback-runbook.md) từ image nền trước SEC-02 (chuyển `EDGE_CSP_MODE=off|report`, `EDGE_HSTS_MAX_AGE=0`), đo thời gian và xác nhận `/api/v1/health`, header, đăng nhập, `audit_logs` nguyên vẹn | **CHƯA DIỄN TẬP** |

### 17.5 Quyết định retention đang chờ chủ dự án

Tham chiếu bảng chi tiết tại [bi-mat-va-du-lieu.md](bi-mat-va-du-lieu.md) mục 2.1:

| Nhóm dữ liệu | Đề xuất kỹ thuật | Quyết định chủ dự án |
|---|---|---|
| `audit_logs` | 365 ngày cho sự kiện thường; giữ lâu hơn cho sự kiện xác thực/credential | **CHỜ CHỦ DỰ ÁN** |
| Báo cáo đã tạo (`report_jobs`, `iprm_reports`) | 90 ngày hoặc theo nhu cầu người dùng | **CHỜ CHỦ DỰ ÁN** |
| Bản sao lưu (`deploy/backups/*.dump`, tar báo cáo) | 30 ngày luân phiên | **CHỜ CHỦ DỰ ÁN** |
| Tệp nhập sao kê tạm | Xóa ngay sau commit | **CHỜ CHỦ DỰ ÁN** |
| Dữ liệu thị trường (`candles`, `live_quotes`, `economic_events`) | Giữ theo nhu cầu tính toán lịch sử | **CHỜ CHỦ DỰ ÁN** |

## 18. Điều tra & sửa FAIL từ CI run `50972460502` (PR #99) — 22/12/2026

### 18.1 Checkpoint và đối chiếu SHA

- **PR nháp:** `https://github.com/quan0604/NTELLIGENT-PORTFOLIO-RISK-MANAGEMENT/pull/99` (`sec/sec-02-ci-47747eb` → `v3/thi-truong`)
- **CI run:** `https://github.com/quan0604/NTELLIGENT-PORTFOLIO-RISK-MANAGEMENT/actions/runs/50972460502`
- **SHA checkout của PR run:** `refs/pull/99/merge` = `545520f416be81b8a250ae61a4b74d50ecf9433c` (**merge preview**, khác SHA sản phẩm `47747eb84edac893442363a2e0ee221086aafe39`)
- **SHA sản phẩm mới (đóng băng sau sửa):** **`661e03113908fdd7b7886a616bf9a236e84fe5aa`** (diff từ `47747eb`: 3 tệp `.github/workflows/ci.yml`, `backend/tests/test_deploy_config.py`, `deploy/nginx/default.conf.template`, `+31/-2`)
- **DB revision:** `0024_twelvedata_fx_source` (không có migration mới)

### 18.2 Trạng thái cuối các job của run `50972460502`

| Job | Kết quả | Chi tiết |
|---|---|---|
| `Backend, hợp đồng và FX-0 tĩnh` | **SUCCESS** | `3350 passed, 1 skipped, 1 xfailed, 21 warnings in 1580.56s (0:26:20)`; FX-1..7 `22 passed`; FX-8 `307 passed`; worker smoke & `job_runs` PASS |
| `Frontend` | **SUCCESS** | Unit + build v1/v2 + offline + e2e typecheck PASS |
| `Windows PowerShell 5.1` | **SUCCESS** | Cú pháp + BOM `.ps1` PASS |
| `Migration V3 trên PostgreSQL 17` | **SUCCESS** | Sạch + nâng `0017` → `0024` PASS |
| `Playwright v3 và Docker smoke` | **SUCCESS** | **Không** thay thế hồi quy V1/V2/V3 đầy đủ |
| `FX-0 · demo-flow 67/67` | **SUCCESS** | Đạt sau khi `Backend` hoàn tất |
| `Demo v2 · E1–E9` | **FAILURE** | 19/20 ca `security-v2` đạt; **chỉ S20 `import-rate-21` FAIL** (`first20=[202, 429] 21st=429 code=rate_limited retry_header=5`) |
| `Bảo mật chuỗi cung ứng` | **FAILURE** | `gitleaks` exit 1 (**48 phát hiện / 20 giá trị** trên 42 refs); artifact `security-evidence` tải lên thành công (SHA-256 zip `7d513ba4...`); **steps 6–10 (`pip-audit`, `npm audit`, `SBOM nguồn`, `Build image`, `SBOM image`) bị `skipped`** |
| `Playwright · ${{ matrix.suite }} (stack sạch)` | **SKIPPED** | Do `if: github.ref == 'refs/heads/v3/thi-truong'` tại `.github/workflows/ci.yml:526` |
| `Gói nộp · make-package.sh và SHA256SUMS` | **SKIPPED** | Bị chặn bởi `needs: [..., demo-v2, security]` |

### 18.3 Sửa lỗi gốc đã thực hiện trên `661e031`

1. **S20 `import-rate-21` (`deploy/nginx/default.conf.template`, `backend/tests/test_deploy_config.py`):**
   - Nguyên nhân: `imports_by_ip` đặt `rate=6r/m burst=3 nodelay;` nên sau 4 request tải lên từ `S06`/`S07`, `S20` (gửi 21 request cùng IP để kiểm quota ứng dụng **20 lượt/10 phút/user**) bị Nginx chặn với `Retry-After: 5` thay vì tới ứng dụng trả `Retry-After: 600` (trong khi `S19 report-rate-21` đi qua `api_by_ip` `120r/m burst=60` nên đạt).
   - Sửa: nâng `imports_by_ip` lên **`rate=30r/m burst=30 nodelay`** (vẫn thấp hơn 4× tốc độ và 2× burst của `api_by_ip`, giữ lớp chặn flood tại biên nhưng cho phép đủ quota 20/10 phút/user đi tới ứng dụng).
   - Thêm test tĩnh TDD `test_nginx_imports_rate_limit_allows_app_per_user_quota` (RED `assert 3 >= 25` → GREEN).
2. **Bảo toàn scan/SBOM khi `gitleaks` đỏ + hỗ trợ chạy đúng SHA (`.github/workflows/ci.yml`):**
   - Thêm `if: ${{ !cancelled() }}` cho các bước `pip-audit`, `npm audit`, `SBOM nguồn`, `Build image`, `SBOM image` để luôn có đủ bằng chứng dependency scan và SBOM/image thực tế trên CI ngay cả khi `gitleaks` vẫn đỏ chờ duyệt ngoại lệ. Job `security` vẫn **FAIL** và `goi-nop` vẫn bị chặn khi `gitleaks` đỏ.
   - Thêm trigger `workflow_dispatch:` để có thể chạy CI trực tiếp trên đúng **full SHA** của nhánh ứng viên (không dùng merge commit `refs/pull/*/merge`).
3. **Triage secret scan 48/20 (`docs/security/ngoai-le-de-xuat.md` mục 4):**
   - Đã tải và phân loại đầy đủ artifact `security-evidence` của run `50972460502`: toàn bộ 9 phát hiện tăng thêm đến từ nhánh lịch sử `refs/remotes/origin/v3/email-verify-google-link` (`U-019` dùng chung với `v3-ho-so.e2e.ts`, và `U-020` history-only). **Không tự duyệt ngoại lệ**, `security/exceptions.json` vẫn rỗng; **G5** giữ **`BLOCKED`**.

### 18.4 Kiểm chứng cục bộ trên `661e031` & cổng còn mở

- `pytest` backend mục tiêu (`test_deploy_config.py`, `test_e1_e9_api_ps1.py`, `test_request_id.py`, `test_v3_google_oauth.py`): **190 passed, 11 skipped** (exit 0; 11 skip do Windows thiếu `sh`).
- `nginx -t` trên `nginx:1.27-alpine` (`20-envsubst`, `45-hsts.sh`, `46-csp.sh`, `EDGE_HSTS_MAX_AGE=300`, `EDGE_HSTS_HOSTS=localhost`, `EDGE_CSP_MODE=enforce`): **`syntax is ok` / `test is successful`**.
- **Chưa chạy lại cục bộ / vẫn `BLOCKED`:**
  - Chạy lại stack `Demo v2` đầy đủ (`security-v2.py` gồm S20 + S06/S07/S19) trên `661e031`.
  - Chạy CI `workflow_dispatch` trên đúng SHA `661e031` (lượt này không push).
  - Duyệt ngoại lệ `gitleaks` (48/20 trên CI ref set) & xác nhận xoay/thu hồi G5.
  - Matrix `Playwright` V1/V2 (chỉ chạy trên `refs/heads/v3/thi-truong`), Playwright V3 đầy đủ dưới CSP enforce.
  - Registry digest, staging thật (TLS/HSTS domain duyệt, Google F11 thật), dấu thử trong artifact CI, rollback image nền, retention, và QA độc lập trên `661e031`.

**Kết luận:** đã xác định đúng nguyên nhân gốc và đóng băng **`661e03113908fdd7b7886a616bf9a236e84fe5aa`**; **SEC-02 vẫn BLOCKED**, không tự ký nghiệm thu.

## 19. Hồ sơ trình Decision Owner trên ứng viên `661e031` (22/12/2026)

### 19.1 Định danh SHA và DB revision

- **SHA sản phẩm đã QA (không đổi mã nguồn):** `661e03113908fdd7b7886a616bf9a236e84fe5aa`
- **SHA hồ sơ đầu vào:** `61355d869af43b9579e0519fb67b4e8ac4f7e4a6`
- **SHA hồ sơ mới:** commit tài liệu kế tiếp (**chỉ sửa `docs/security/`**, không phải CI của SHA sản phẩm)
- **Base `v3/thi-truong`:** `793c3c7f09f16ce1a1f24b3a577536cf38cfeab9`
- **DB revision:** `0024_twelvedata_fx_source` (0 chỗ sai chính tả còn lại trong `docs/` và `deploy/`).

### 19.2 Trình Decision Owner: chính sách giới hạn `imports_by_ip`

| Cấu hình | Giá trị | Tác động |
|---|---|---|
| **Cũ (trên `47747eb`)** | `rate=6r/m burst=3 nodelay` | Sau 4 request từ `S06`/`S07`, `S20` (`import-rate-21`, quota app **20 lượt/10 phút/user**) bị Nginx chặn với `429 rate_limited`, `Retry-After=5` → **S20 FAIL** (`first20=[202, 429] 21st=429`) |
| **Mới (trên `661e031`)** | `rate=30r/m burst=30 nodelay` | Giữ thấp hơn 4× tốc độ và 2× burst của `api_by_ip` (`120r/m burst=60`), cho phép đủ 20 lượt upload hợp lệ của user (cùng các request `S06`/`S07` trước đó) đi tới ứng dụng để app trả `Retry-After=600` |
| **Thử vượt giới hạn cùng IP (theo số đo QA trình duyệt)** | 45 request cùng IP | **14/45 request cùng IP nhận `429`** (lớp chặn flood biên vẫn hoạt động khi vượt burst 30) |

- **Trạng thái:** **CHỜ DECISION OWNER** chấp nhận chính sách `rate=30r/m burst=30 nodelay` hoặc yêu cầu ngưỡng khác; **không** tự nới thêm hay đổi chính sách chỉ để đạt test.

### 19.3 Đường chạy CI checkout đúng full SHA sản phẩm (không dùng PR merge preview)

Đã xác minh `origin/main:.github/workflows/ci.yml` chỉ có:

```yaml
on:
  pull_request:
  push:
    branches: [main]
```

**`workflow_dispatch` chưa tồn tại trên nhánh mặc định `main`**, nên không thể gọi `gh workflow run` trên `main` hiện tại. Không tự sửa `main` và không coi PR merge preview (`refs/pull/99/merge` = `545520f4...`) là checkout SHA sản phẩm.

Hai đường thực thi sạch để Decision Owner chọn:

| Phương án | Cách làm | Điều kiện / quyền cần |
|---|---|---|
| **A (ít chạm nhất, không sửa `main`)** | Trên nhánh ứng viên riêng (vd. `sec/sec-02-ci-661e031`), thêm mẫu nhánh vào `on.push.branches` rồi push commit `661e031` (hoặc commit 1 dòng thêm pattern). Sự kiện `push` checkout **trực tiếp full SHA** của nhánh, không tạo merge preview | Phê duyệt push nhánh CI riêng |
| **B (chuẩn lâu dài)** | Decision Owner duyệt một PR nhỏ đưa riêng `workflow_dispatch:` lên `main`. Sau đó chạy `gh workflow run ci.yml --ref <nhánh-ứng-viên>` cho mọi SHA | Phê duyệt sửa `main` + quyền `workflow` |

- **Bằng chứng cần thu trên run hợp lệ khi có điều kiện:** URL run, SHA checkout thực tế (`github.sha` == full SHA ứng viên), `gitleaks-ref-set.txt`, kết quả từng job, artifact `security-evidence` gồm scan + `pip-audit.json` + `npm-audit.json` + SBOM nguồn/image + provenance; đồng thời xác nhận job `security` **vẫn `FAILURE`** khi `gitleaks` đỏ nhưng các bước 6–10 vẫn thực sự chạy (`if: ${{ !cancelled() }}`).

### 19.4 Secret scan, G5 và ngoại lệ

- Kết quả đã che gần nhất từ artifact CI run `50972460502` (42 refs gồm `refs/pull/99/merge` `545520f4...`): **48 phát hiện / 20 giá trị duy nhất** (chi tiết ở [ngoai-le-de-xuat.md](ngoai-le-de-xuat.md) mục 4). Kết quả cục bộ trên 167 refs (`gitleaks-ref-set-167.txt`, SHA-256 `5c668605...`): **39 phát hiện / 19 giá trị duy nhất**. Cả hai **chưa** phải CI run checkout trực tiếp `661e031`.
- **G5 (`U-011`, mật khẩu QA mặc định cũ history-only):** đã xóa khỏi `HEAD` và chặn thiếu/rỗng trước HTTP; chưa xác minh được có từng dùng/chia sẻ ngoài môi trường cục bộ → **`BLOCKED`** chờ chủ dự án xác nhận hoặc xoay/thu hồi.
- **Không tự duyệt ngoại lệ:** `security/exceptions.json` vẫn rỗng; `.gitleaks.toml` không allowlist mã nguồn/tài liệu.

### 19.5 Các cổng còn `BLOCKED` và điều kiện mở lại

| Cổng | Trạng thái | Điều kiện mở lại |
|---|---|---|
| **CI đúng full SHA `661e031` + bằng chứng scan/SBOM đầy đủ** | **BLOCKED** | Chọn phương án A hoặc B (mục 19.3) và phê duyệt push/trigger CI |
| **Registry digest & staging theo digest** | **BLOCKED** | Cấp URL registry đích, credential push (`~/.docker/config.json` hiện rỗng) và phê duyệt push 3 image; gắn SBOM/provenance với digest thật |
| **Duyệt ngoại lệ `gitleaks` & G5** | **BLOCKED** | Quyết định ký của chủ dự án cho từng nhóm (G1/G1b/G2/G3/G4/G5, `U-019`/`U-020`) và xác nhận xoay/thu hồi G5 |
| **TLS / HSTS hostname thật** | **BLOCKED** | Cấp hostname + chứng chỉ CA tin cậy, duyệt `EDGE_HSTS_HOSTS`/`EDGE_HSTS_MAX_AGE` (không tự bật `includeSubDomains`/`preload`) |
| **Google F11 thật** | **BLOCKED** | Cấp cặp `IPRM_STAGING_GOOGLE_CLIENT_ID`/`SECRET` và redirect URI staging hợp lệ |
| **Playwright V1/V2/V3 đầy đủ dưới CSP enforce** | **BLOCKED** | Mở matrix Playwright (`v1`/`v2` hiện chỉ chạy khi `push` lên `refs/heads/v3/thi-truong`) và chạy đầy đủ V3 (gồm `blob:` tải báo cáo, biểu đồ, hộp thoại, OAuth/reset) trên stack dựng từ `661e031` |
| **Rollback image nền** | **BLOCKED** | Diễn tập theo [rollback-runbook.md](rollback-runbook.md) trên staging riêng, đo thời gian và kiểm `/api/v1/health`, header, đăng nhập, `audit_logs` |
| **Retention dữ liệu** | **BLOCKED** | Decision Owner chốt thời hạn cho 5 nhóm tại mục 17.5 ([bi-mat-va-du-lieu.md](bi-mat-va-du-lieu.md) mục 2.1) |

**Kết luận:** SEC-02 giữ trạng thái **`BLOCKED`**; không merge, không push image, không tự ký nghiệm thu.

## 20. Chuẩn bị CI push đúng SHA (phương án A) & khảo sát `imports_by_ip` (22/12/2026)

### 20.1 Checkpoint và SHA đóng băng mới

- **SHA sản phẩm đầu vào:** `661e03113908fdd7b7886a616bf9a236e84fe5aa`
- **SHA hồ sơ đầu vào:** `ce959f8a2267dabf0db99565ca9998c365fb06c5`
- **SHA sản phẩm mới (đóng băng):** **`b82afbebc68db94063f076b1a261f76d5c2c0d61`** (diff từ `661e031`: `.github/workflows/ci.yml`, `backend/tests/test_deploy_config.py`, `+45/-1`; không đổi DB revision `0024_twelvedata_fx_source`)
- **SHA hồ sơ mới:** commit tài liệu kế tiếp (chỉ sửa `docs/security/`)
- **Base `v3/thi-truong`:** `793c3c7f09f16ce1a1f24b3a577536cf38cfeab9` (không sửa `main` hay `v3/thi-truong`)

### 20.2 CI đúng full SHA — phương án A

- Đã thêm mẫu nhánh hẹp **`"sec/sec-02-ci-*"`** vào `on.push.branches` trong `.github/workflows/ci.yml` (giữ nguyên `main`, `v3/thi-truong`, `pull_request`, `workflow_dispatch`).
- Đã thêm bước **`Xác minh SHA checkout đúng sự kiện`** ngay sau `actions/checkout@v4` trong job `security`: ghi `event`, `ref`, `github_sha`, `checkout_head` vào `ci-checkout.txt` (đưa vào artifact `security-evidence` với `if: always()`) và **exit 1** nếu `GITHUB_SHA` rỗng hoặc `git rev-parse HEAD != GITHUB_SHA`.
- Các bước `pip-audit`, `npm audit`, `SBOM nguồn`, `Build image`, `SBOM image` giữ `if: ${{ !cancelled() }}` để vẫn thu đủ bằng chứng khi `gitleaks` đỏ; job `security` vẫn **`FAILURE`** và `goi-nop` vẫn bị chặn khi scan đỏ.
- **Lệnh chạy khi được ủy quyền push** (không push trong lượt này):
  ```powershell
  git -C "C:\iprm-w\sec02-integrated" push origin b82afbebc68db94063f076b1a261f76d5c2c0d61:refs/heads/sec/sec-02-ci-b82afbe
  ```
- **Ref dự kiến:** `refs/heads/sec/sec-02-ci-b82afbe` (sự kiện `push`, checkout trực tiếp full SHA `b82afbe...`, không tạo `refs/pull/*/merge`).
- **Trạng thái CI đúng SHA:** **`BLOCKED`** — chưa được ủy quyền push SHA `b82afbe...` lên remote.
- **Kiểm chứng cục bộ:**
  - `pytest` mục tiêu (`test_deploy_config.py`, `test_e1_e9_api_ps1.py`, `test_request_id.py`, `test_v3_google_oauth.py`): **191 passed, 11 skipped** (exit 0; 11 skip do Windows thiếu `sh`).
  - Kiểm logic SHA guard qua WSL `sh`: `TEST_MATCH=PASS`, `TEST_MISMATCH=PASS`, `TEST_EMPTY=PASS`.

### 20.3 Khảo sát thực nghiệm `imports_by_ip` cho nhiều user chung IP

- **Môi trường & giả định:** container `nginx:1.27-alpine` cô lập cổng `127.0.0.1:19655` (không chạm `8443`/`9443`/`19472`/`19543`), dùng `proxy_pass` tới upstream stub nội bộ `127.0.0.1:9000` trả `202` (để Nginx chạy đúng phase `limit_req` preaccess), `Retry-After=5` ở `@rate_limited`. Tệp thật bị ứng dụng giới hạn tối đa **2 MB** (`file_too_large`), biên Nginx **3 MB** (`payload_too_large`), quota ứng dụng **20 lượt/10 phút/user** (`Retry-After=600`).
- **Tái lập:** script ngoài repo `C:\Users\Thanh Thuy Tran\.gemini\antigravity\brain\4b7b7fe5-f57f-4bb8-92be-3efa78cae1fb\scratch\survey_import_rate.py`.

| Chính sách | `rate / burst` | 1 user (20 tuần tự) | 3 user tuần tự (60) | 3 user đồng thời (45) | Flood 1 IP (100) | `Retry-After` biên |
|---|---|---|---|---|---|---|
| `old_6_b3` (cũ) | `6r/m b=3` | `4/20` (**16**×429) | `4/60` (**56**×429) | `4/45` (**41**×429) | `4/100` (**96**×429) | `5` |
| **`current_30_b30`** (hiện tại `b82afbe`) | `30r/m b=30` | **`20/20`** (0×429) | `31/60` (**29**×429) | `31/45` (**14**×429) | `31/100` (**69**×429) | `5` |
| `opt_a_60_b40` | `60r/m b=40` | `20/20` (0×429) | `41/60` (**19**×429) | `41/45` (**4**×429) | `41/100` (**59**×429) | `5` |
| `opt_b_60_b60` | `60r/m b=60` | `20/20` (0×429) | `60/60` (0×429) | `45/45` (0×429) | `61/100` (**39**×429) | `5` |
| `opt_c_120_b60` | `120r/m b=60` | `20/20` (0×429) | `60/60` (0×429) | `45/45` (0×429) | `61/100` (**39**×429) | `5` |

- **Khớp số liệu QA:** `current_30_b30` tái hiện **chính xác `14/45` request nhận `429`** khi 3 user đồng thời cùng IP.
- **Đánh đổi & tác động tài nguyên:**
  - `current_30_b30`: bảo vệ flood tốt nhất (`69/100` bị chặn), nhưng chặn **14/45 (31%)** khi 3 user NAT/văn phòng upload đồng thời.
  - `opt_a_60_b40`: giảm chặn đồng thời xuống **4/45 (9%)**, vẫn chặn **59/100** flood; chấp nhận burst tối đa ~80–120 MB tạm thời nếu tệp tối đa 2–3 MB.
  - `opt_b_60_b60`: **0%** chặn nhầm cho 3 user tuần tự/đồng thời, giữ `rate` thấp hơn 2× `api_by_ip` (`120r/m`), chặn **39/100** flood; rủi ro bộ nhớ/I/O cao hơn nếu cùng lúc nhận 60 tệp tối đa (tới ~120–180 MB trước khi app kiểm kích thước/quota).
  - `opt_c_120_b60`: không cải thiện thêm burst so với `opt_b` nhưng tăng gấp đôi tốc độ duy trì cho flood.
- **Quyết định cần Decision Owner:** chưa có tiêu chí tải NAT/office và trần tài nguyên production đã duyệt → **không tự chốt chính sách mới**. Nếu Decision Owner đổi ngưỡng, sẽ đóng băng SHA mới và giao QA kiểm lại.

### 20.4 Trạng thái cổng mở

- **CI đúng SHA `b82afbe`:** `BLOCKED` (chờ ủy quyền push `refs/heads/sec/sec-02-ci-b82afbe`).
- **Secret scan / G5 (`U-011`):** `BLOCKED` (không tự duyệt ngoại lệ; `security/exceptions.json` vẫn rỗng).
- **Registry digest, TLS/HSTS hostname duyệt, Google F11 thật, Playwright V1/V2/V3 đầy đủ dưới CSP enforce, rollback image nền, retention, QA độc lập trên `b82afbe`:** tiếp tục `BLOCKED`.
- **SEC-03:** giữ backlog.
