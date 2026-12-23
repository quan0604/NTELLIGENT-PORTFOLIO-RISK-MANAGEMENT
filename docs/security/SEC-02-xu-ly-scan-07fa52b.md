# SEC-02 · Xử lý kết quả scan Grype cho ba image GHCR

> **Trạng thái: CHƯA NGHIỆM THU / BLOCKED.** Đã có scan trực tiếp trên digest GHCR, CI đúng SHA và
> image mới; còn thiếu quyết định của Chủ dự án cho các phát hiện OS không có bản vá trong Debian 13,
> QA độc lập và các cổng staging/công khai đã nêu từ trước. Không có ngoại lệ mới nào được tự duyệt.
> PR #99 vẫn là Draft; không merge, không ký nghiệm thu.

## 1. Định danh

| Mục | Giá trị |
|---|---|
| SHA sản phẩm đầu vào | `64173a3b9c1ee726c9543598c060090d1afb75ce` |
| SHA hồ sơ SBOM đầu vào | `b29f161ab0a83f201b73b032ae68789704f8f8ec` (`docs/sec-02-sync-64173a3`) |
| PR | Draft #99 |
| CI đầu vào | `51256156656` (11/11 success) |
| SHA sản phẩm mới | `07fa52b0aaa50bd72d6d99f9bafb61460ae9dbab` |
| CI đúng SHA mới | `51344423481` (`push` nhánh PR) — **11/11 success**; `51344414212` (`push` nhánh `sec/sec-02-ci-07fa52b`, cùng SHA) — **11/11 success** |
| Thay đổi sản phẩm | Chỉ 3 Dockerfile (`backend/Dockerfile`, `frontend/Dockerfile`, `deploy/nginx/Dockerfile`) |
| Không đổi | Các stack `8443`, `9443`, `19472`, `19543`; tệp kế hoạch; staging/volume QA; mặc định `IPRM_EURUSD_LIVE=false`, `IPRM_USD_CALENDAR_LIVE=false`, `IPRM_FEED_MODE=simulated` |

## 2. Công cụ, DB, nguồn advisory và phạm vi

- Scanner: `anchore/grype:0.124.0` (Syft `v1.58.0`), DB schema `v6.1.11`, built
  `2026-12-23T06:20:21Z`, từ `grype.anchore.io`.
- Nguồn advisory dùng bởi DB: Debian security tracker, Alpine secdb, NVD, GitHub advisories,
  KEV, EPSS (thời điểm captured trong `grype-scan-metadata-07fa52b.md`).
- Cách quét: `registry:ghcr.io/...@sha256:<index>` trực tiếp trên digest GHCR, `--platform linux/amd64`,
  scope mặc định `squashed`, JSON đầy đủ. Không dùng `--only-fixed`, `--ignore-states`, VEX hay rule ignore.
  Không dùng scan của image build cục bộ hoặc image SHA khác thay thế.
- Phạm vi tìm kiếm: gói OS + gói Python/Rust phát hiện trong image cuối. Không gộp source-tree scan,
  không gộp build stage (Node/uv) vào image runtime.

## 3. Tái lập và phân loại scan baseline `64173a3`

Ba báo cáo registry-mode đầy đủ nằm ở `bang-chung/grype-*-64173a3.json`; metadata ở
`grype-scan-metadata-07fa52b.md`.

| Dịch vụ | Matches | Unique CVE/advisory | Critical | High | Critical/High (match/id) | Fix state chính |
|---|---:|---:|---:|---:|---:|---|
| backend | 484 | 234 | 8 | 120 | 128 / 53 | fixed 104, not-fixed 263, wont-fix 117 |
| frontend | 290 | 216 | 30 | 126 | 156 / 120 | fixed 231, unknown 51, trống 8 |
| edge | 208 | 176 | 18 | 94 | 112 / 99 | fixed 149, unknown 51, trống 8 |

Phân loại chính (không gộp tất cả thành false positive và không gộp tất cả thành khai thác được):

1. **Build-time trong runtime image (backend):** `uv` `0.11.13` và các crate Rust nhúng trong
   `/usr/local/bin/uv` + `/usr/local/bin/uvx` (`zip 8.1.0`, `quinn-proto 0.11.14`). Đây là công cụ build
   còn sót trong image runtime, không phải thành phần ứng dụng. Đã xử lý bằng multi-stage: uv chỉ ở stage
   build, runtime không còn uv/uvx; uv nâng lên `0.14.0`.
2. **Base cũ (backend):** Debian 12 bookworm có glibc/sqlite/perl/OpenSSL cũ. Một số Critical/High có bản
   vá trong Debian 13 trixie; chuyển base và `apt-get upgrade` khi build.
3. **Base cũ (frontend/edge):** Nginx 1.27.5 / Alpine 3.21.3 đã hết hỗ trợ; phần lớn Critical/High có
   `fix` trong Alpine/nginx mới. Nâng lên nginx 1.30 (stable) / Alpine 3.24 và `apk upgrade`.
4. **Không áp dụng cho image:** audit `perl-base` các CVE của `Module::Load` (CVE-2026-151128/151129)
   và `CPAN::Meta::YAML` (CVE-2026-148636): file `Module/Load.pm` và `YAML.pm` không có trong image
   (đã kiểm `find /usr`), ứng dụng không gọi Perl. Đây là ánh xạ từ source package sang binary package,
   không phải bằng chứng toàn bộ finding vô hại.
5. **Còn lại cần quyết định:** các High OS mà Debian trixie đánh dấu `wont-fix`/`not-fixed`
   (glibc, OpenSSL, util-linux, ncurses, libacl, sqlite, gcc runtime, perl). Xem mục 7.
6. **Không kết luận:** không có kết luận "mọi match đều khai thác được" hoặc "mọi match đều false positive";
   báo cáo giữ nguyên toàn bộ match và nêu điều kiện áp dụng cụ thể.

## 4. Kiểm chứng trạng thái hỗ trợ và CVE Critical/High từ nguồn chính thức

- **Debian 12 bookworm** là oldstable, đang LTS đến `2028-06-30`; một số CVE chỉ được đánh dấu
  `<no-dsa> (Minor issue)`/<postponed> nên không có bản vá trong trixie/bookworm tại thời điểm scan.
  **Debian 13 trixie** là stable hiện tại (hỗ trợ chính thức đến `2028-08-09`, LTS đến `2030-06-30`).
- **Alpine 3.21** hết hỗ trợ `2026-11-01`; **Alpine 3.24** còn hỗ trợ đến `2028-06-01`.
- **nginx 1.30** là stable hiện tại (`1.30.9` tại thời điểm kiểm); 1.27 không còn trong danh sách stable/legacy
  hiện hành. **Node 24** là LTS và đang được CI dùng (`node-version: "24"`).
- **uv `0.14.0`** (PyPI) là bản hiện hành, đã sửa `GHSA-hq85-5cpj-mr62` (CA store emSign) và kéo theo
  `zip`/`quinn-proto` mới hơn; bản cũ `0.11.13` bị ảnh hưởng.
- **CVE-2026-5450 (glibc)** — Debian bookworm `no-dsa` (Minor), trixie fixed; đã xử lý bằng chuyển trixie.
- **CVE-2025-7458 (sqlite)** — Debian bookworm `no-dsa` (Minor), trixie fixed; đã xử lý bằng chuyển trixie.
- **CVE-2026-151128 / CVE-2026-151129 (perl, Module::Load)** — file `Module/Load.pm` không tồn tại
  trong image; không áp dụng. Không tắt rule, chỉ ghi nhận phạm vi file/module cụ thể.
- **CVE-2026-146837 (glibc catopen/LANG)** — trixie `no-dsa` (Minor); cần attacker điều khiển biến môi
  trường `LANG` của tiến trình dùng `catopen`. Tiến trình ứng dụng không nhận `LANG` từ người dùng qua mạng.
- **CVE-2026-146838 (glibc CP1255/yi_US)** — trixie `no-dsa` (Minor); cần locale `yi_US`/CP1255. Image
  dùng locale mặc định, không cấu hình locale này.
- **CVE-2026-120664 (OpenSSL)** — trixie `<postponed> (Minor issue)`; chỉ gây DoS khi verify callback
  chấp nhận mọi lỗi xác thực chứng chỉ. Python `ssl` dùng xác thực chặt, không bật callback kiểu này.
- **CVE-2026-102010 (gcc/libstdc++)** — trixie `no-dsa` (Minor); cần ứng dụng gọi `erase_if` trên
  binary-heap `priority_queue`. Ứng dụng Python không dùng API C++ này.
- **CVE-2025-69720 (ncurses infocmp)** — trixie `no-dsa` (Minor); `infocmp` có trong image nhưng
  không được ứng dụng gọi.
- **CVE-2026-76642 / 78408 / 78409 / 78410 (util-linux)** — trixie `no-dsa` (Minor); cần thao tác
  mount/nsenter đặc quyền, container không chạy tác vụ đó.
- **CVE-2026-54369 / 54370 (libacl)** — trixie `no-dsa` (Minor); cần privileged caller theo path do
  attacker kiểm soát; ứng dụng không dùng ACL API.
- Các CVE sqlite còn lại (`CVE-2026-119373/119374/119379/119586/154739/154740`) — trixie `no-dsa`
  (Minor); ứng dụng dùng PostgreSQL, không import `sqlite3` (đã kiểm source).
- Các CVE perl còn lại (`CVE-2026-148636/82560/9538`) — trixie `no-dsa`/`postponed`; lỗi ở module
  CPAN/Archive::Tar/Pod::Text, ứng dụng không chạy Perl và image không chứa các module liên quan.

## 5. Thay đổi image

### 5.1 Backend

- Base: `python:3.12-slim-trixie@sha256:d3483490...` (Debian 13.8, Python 3.12.16), thay cho
  `python:3.12-slim-bookworm`.
- Multi-stage: `uv==0.14.0` chỉ cài ở stage builder; `uv sync --locked --no-dev --no-install-project`
  tạo `/opt/venv`; runtime chỉ nhận `/opt/venv`, không có `uv`/`uvx`.
- `apt-get update && apt-get upgrade -y --no-install-recommends` ở runtime để nhận bản vá Debian còn lại;
  `uv.lock` không đổi (đã kiểm `uv sync --locked --no-dev` với uv 0.14.0).
- Label `org.opencontainers.image.revision` là full SHA mới.

### 5.2 Frontend

- Build stage: `node:24-bookworm-slim@sha256:57701ab7...` (Node 24 LTS, khớp CI).
- Runtime: `nginxinc/nginx-unprivileged:1.30-alpine@sha256:f5116ed...` (Alpine 3.24, nginx 1.30),
  `apk upgrade`, bỏ `nginx-module-geoip`, `nginx-module-image-filter`, `nginx-module-njs`,
  `nginx-module-xslt` (không được dùng bởi `frontend/nginx-static.conf`), nâng `nginx` lên `1.30.9-r0`.
  Image vẫn chạy uid 101 `nginx`, cổng 8080, cấu hình tĩnh giữ nguyên.

### 5.3 Edge

- Runtime: `nginx:1.30-alpine@sha256:83cc137b...` (Alpine 3.24.4, nginx 1.30.9), `apk upgrade`,
  cài `openssl` (OpenSSL 3.5.10). Giữ các module mặc định của nginx vì không cần bỏ và scan đã sạch;
  cấu hình TLS/HSTS/CSP/rate limit/log giữ nguyên.

## 6. Bằng chứng image mới `07fa52b`

| Dịch vụ | Registry index digest | Platform manifest | Attestation manifest | SBOM SHA-256 | `verify-packages` | Grype |
|---|---|---|---|---|---|---|
| backend | `sha256:f891e507dd97154dac7e4e1b218989c157272960a297c2ad95a45f08a8375bbd` | `sha256:f969f6aa423350e67545a1e62b80cf56c9593b0c9017d0ccc5523987c41b0331` | `sha256:765fe3a4089497cbd745be045a6ca474033b02b3cb26e8b3961517a3ceb8a2b8` | `c14e9cfba85da404cf794476ca2620e9b23e97a42185395a742b8bd019420d05` | PASS pypi 60/60, deb 87/87 | 2 Critical, 64 High (residual) |
| frontend | `sha256:f22e26aa0dbf0fe43901ea500135f6cb44e51c9a3804636c8cd54a1761a47b43` | `sha256:c4f30ddf0847e62bee24aa465c755c5e0c18995911dc5f32cc18d65500e4d048` | `sha256:5a06ecad97d75569773dba3a6d3cdb1baa1b21c912db0b5bb106783b306f33be` | `537cc59a8924eaf44502a8b1ce4bccb3b4fdf4658b295addc166477aef64fa71` | PASS apk 31/31 | **0** |
| edge | `sha256:05b27c7c0f6f84578df617d95f25fde7218a43c52a6d77d1194b8958fa04b922` | `sha256:9d56bb59e646ae391b0f1f8410c27154a9fcbb6571748318d2300715b30a5c87` | `sha256:ca29af88b56e49a0fb9c446cd1b1a5028f6ff415e23da75f32af97a3ec4ccd69` | `881b52151398aa1ea3cac66054120e2f5b66c7833033ea5c945fc198001d766f` | PASS apk 72/72 | **0** |

- SBOM: `syft v1.58.0` quét trực tiếp `registry:ghcr.io/...@sha256:<platform manifest>`;
  `metadata.component.version` là platform manifest digest, không phải hash tar.
- Provenance: ghi index digest, platform manifest, attestation, revision label, rootfs layers, SBOM SHA-256,
  `verify-packages` và metadata scan; file nằm cạnh SBOM.
- `pip-audit 2.9.0` trên 59 gói cài trong image backend: **1 phát hiện** `pillow==13.0.0`
  (`GHSA-rr9w-vmjp-9cg9` / `CVE-2026-137940`), chưa có bản vá; ngoại lệ đã duyệt `EX-PIP-PILLOW-01`
  (hạn `2027-02-28`) áp dụng. `npm audit` của frontend: 0.
- Buildx attestations: mỗi index có platform manifest + attestation manifest; digest attestation đã ghi ở bảng.

## 7. Phát hiện Critical/High còn lại và đề xuất xử lý

### 7.1 Backend: 2 Critical, 64 High (66 match; 23 CVE duy nhất)

Tất cả đều là gói OS Debian 13, trạng thái `not-fixed`/`wont-fix` tại thời điểm scan; không có bản vá
trong trixie. Nhóm theo CVE:

| Nhóm | CVE | Gói bị ảnh hưởng | Trạng thái trixie | Đánh giá áp dụng / hướng xử lý |
|---|---|---|---|---|
| Perl Critical | `CVE-2026-151128`, `CVE-2026-151129` | `perl-base` | not-fixed | `Module::Load` không có trong image; ứng dụng không gọi Perl. Không áp dụng; đề xuất exception phạm vi module. |
| Perl High | `CVE-2026-148636`, `CVE-2026-82560`, `CVE-2026-9538` | `perl-base` | not-fixed/wont-fix | Module CPAN/Archive::Tar/Pod::Text không có trong image và không được ứng dụng dùng. Đề xuất exception. |
| glibc High | `CVE-2026-146837`, `CVE-2026-146838` | `libc6`, `libc-bin` | wont-fix (no-dsa Minor) | Điều kiện LANG/locale đặc biệt, không có luồng vào từ người dùng; cần theo dõi point release. Đề xuất exception tạm, owner DEV+Vận hành. |
| OpenSSL High | `CVE-2026-120664` | `libssl3t64`, `openssl`, `openssl-provider-legacy` | wont-fix (postponed Minor) | DoS chỉ khi verify callback chấp nhận mọi lỗi; Python `ssl` không dùng cấu hình đó. Đề xuất exception tạm, ưu tiên nâng OpenSSL khi Debian phát hành DSA. |
| util-linux High | `CVE-2026-76642`, `CVE-2026-78408`, `CVE-2026-78409`, `CVE-2026-78410` | `util-linux`, `bsdutils`, `login`, `mount`, `libblkid1`, `libmount1`, `libsmartcols1`, `libuuid1`, `liblastlog2-2` | wont-fix (no-dsa Minor) | Cần mount/nsenter đặc quyền; container không chạy tác vụ này, không có CAP_SYS_ADMIN. Đề xuất exception. |
| ncurses High | `CVE-2025-69720` | `ncurses-bin`, `ncurses-base`, `libtinfo6`, `libncursesw6` | wont-fix (no-dsa Minor) | Lỗi ở CLI `infocmp`; ứng dụng không gọi. Đề xuất exception. |
| libacl High | `CVE-2026-54369`, `CVE-2026-54370` | `libacl1` | wont-fix (no-dsa Minor) | Cần privileged caller theo path do attacker kiểm soát; ứng dụng không dùng ACL API. Đề xuất exception. |
| sqlite High | `CVE-2026-119373`, `CVE-2026-119374`, `CVE-2026-119379`, `CVE-2026-119586`, `CVE-2026-154739`, `CVE-2026-154740` | `libsqlite3-0` | wont-fix (no-dsa Minor) | Ứng dụng dùng PostgreSQL, không import `sqlite3`; thư viện còn trong image do base Python. Đề xuất exception; rà soát bỏ module `_sqlite3` ở đợt sau nếu muốn giảm bề mặt. |
| gcc/libstdc++ High | `CVE-2026-102010`, `CVE-2026-95619` | `gcc-14-base`, `libgcc-s1`, `libstdc++6` | wont-fix (no-dsa Minor) | Cần API C++ `erase_if`/aligned `operator new` với đầu vào đặc biệt; ứng dụng Python không gọi. Đề xuất exception. |

**Ngoại lệ đã được duyệt thực tế** (trong `security/exceptions.json`): `EX-G1`, `EX-G1B`, `EX-G2`,
`EX-G3`, `EX-G4`, `EX-G5` (gitleaks, hạn `2027-06-30`, duyệt Quân — Chủ dự án) và
`EX-PIP-PILLOW-01` (pip-audit, `pillow==13.0.0`, hạn `2027-02-28`, duyệt Quân — Chủ dự án).
Các ngoại lệ này đã có từ trước; công việc này **không thêm** ngoại lệ mới nào và **không tự duyệt**
nhóm OS ở trên.

**Đề xuất chưa được duyệt** (cần Chủ dự án quyết định; không ghi vào `security/exceptions.json` cho đến khi
có phê duyệt thật): một exception theo nhóm OS trên, phạm vi là đúng các gói/CVE trong image backend
`07fa52b`, lý do là Debian trixie chưa có bản vá và luồng khai thác không có trong ứng dụng; owner
`DEV + Vận hành`; người duyệt `Chủ dự án`; hạn đề xuất `2027-03-31` (rà soát lại khi Debian 13 point
release hoặc khi có DSA). Rủi ro còn lại: thư viện nền vẫn tồn tại trong container; nếu có lỗi khác trong
cùng thư viện hoặc cấu hình thay đổi làm lộ luồng khai thác, đánh giá phải mở lại.

### 7.2 Frontend / edge

Không còn match Grype nào (0 Critical, 0 High, 0 Medium/Low/Negligible) trên digest cuối. Không cần
ngoại lệ mới cho hai image này.

## 8. Kiểm thử và CI

- CI đúng SHA `07fa52b` (run `51344423481`, nhánh `sec/sec-02-ci-47747eb`): **11/11 job success**, gồm
  Frontend, Backend/FX-0, Migration V3, Playwright v1/v2, Playwright v3 + Docker smoke, Demo v2 E1–E9,
  security scan/SBOM, Windows PowerShell, FX-0 demo-flow, gói nộp.
- Run `51344414212` trên nhánh `sec/sec-02-ci-07fa52b` cùng SHA cũng **11/11 success**.
- Run `pull_request` `51344438768` cùng SHA đang xếp hàng/chưa dùng làm căn cứ; không thay thế hai run
  `push` đã hoàn tất.
- Local: build cả ba image mới thành công; frontend trả HTTP 200 trên cổng tạm 18080; edge khởi động,
  TLS/openssl tạo chứng chỉ và worker nginx chạy (proxy backend không có trong lượt cô lập nên không
  kiểm luồng API đầy đủ; CI Docker smoke/Playwright v3 kiểm luồng stack).
- `uv sync --locked --no-dev` với uv 0.14.0 trên backend: PASS; `uv.lock` không đổi.
- `verify-packages`: PASS cả 3 (backend pypi 60/60, deb 87/87; frontend apk 31/31; edge apk 72/72).
- `pip-audit` backend image: 1 finding pillow, đã có exception đã duyệt; `npm audit`: 0.
- Không thay đổi các stack/cổng, tệp kế hoạch, staging/volume QA, mặc định mô phỏng EURUSD/USD.

## 9. Cổng và trạng thái bàn giao

| Cổng | Trạng thái | Điều kiện mở lại |
|---|---|---|
| Ba scan Grype trực tiếp trên digest GHCR của image mới | **PASS** | Đã có báo cáo + SBOM/provenance + `verify-packages`. |
| CI đúng SHA mới | **PASS** (run `51344423481` và `51344414212`, đều 11/11) | Giữ URL run và artifact; không dùng run `pull_request` đang xếp hàng thay thế. |
| Image mới trên GHCR | **PASS** | Index/platform/attestation digest đã ghi; push trong phạm vi quyền GHCR hiện có. |
| Critical/High backend còn lại (OS no-fix) | **BLOCKED** | Chủ dự án phê duyệt exception nhóm hoặc quyết định nâng base/chấp nhận rủi ro; cập nhật `security/exceptions.json` nếu duyệt. |
| QA độc lập và nghiệm thu | **BLOCKED** | QA độc lập kiểm lại đúng SHA `07fa52b` và quyết định; không tự ký. |
| Staging chính thức (hostname, CA công khai, HSTS dài, đường vào edge) | **BLOCKED** | Chờ Chủ dự án/Vận hành cấp và duyệt; giữ staging/volume QA hiện có. |
| Merge PR #99 | **KHÔNG** | PR vẫn Draft; không merge, không ký nghiệm thu. |

## 10. Tệp bằng chứng

- `bang-chung/grype-backend-64173a3.json`, `grype-frontend-64173a3.json`, `grype-edge-64173a3.json`
  và các file `.summary.md`.
- `bang-chung/grype-backend-07fa52b.json`, `grype-frontend-07fa52b.json`, `grype-edge-07fa52b.json`
  và các file `.summary.md`.
- `bang-chung/grype-scan-metadata-07fa52b.md`.
- `bang-chung/sbom-backend-07fa52b-ghcr.cyclonedx.json` + `.provenance.json`; tương tự frontend/edge.
- `bang-chung/verify-packages-07fa52b.txt`.
- `bang-chung/pip-audit-backend-07fa52b.json` + `backend-07fa52b-installed.txt`.
