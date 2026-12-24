# Chuỗi cung ứng (SEC-02) - trạng thái cập nhật (2026-12-22)

> **Cập nhật 2026-12-23 (ứng viên `07fa52b0aaa50bd72d6d99f9bafb61460ae9dbab`):** ba image mới đã có
> registry index digest, platform manifest, attestation manifest, SBOM/provenance gắn digest GHCR và ba
> báo cáo Grype quét trực tiếp trên digest cuối; xem [SEC-02-xu-ly-scan-07fa52b.md](SEC-02-xu-ly-scan-07fa52b.md).
> Các mục bên dưới giữ nguyên làm lịch sử `64173a3`; nghiệm thu vẫn **BLOCKED** vì còn quyết định
> Critical/High OS và QA độc lập.

> **Cập nhật sau closeout & SEC-02-ACCEPTANCE-FIX:**
> - **Gitleaks:** Chủ dự án (**Quân**) đã phê duyệt `G5` (`U-011`) và `EX-G1..EX-G5` (hạn `2027-06-30`) tại `security/exceptions.json` và `.gitleaks.toml` (khóa chặt từng `(commit, path)` với `condition = "AND"`). Lượt CI run `51001944176` (`6b782e5`) ghi nhận **0 phát hiện** trên 45 refs.
> - **pip-audit (phạm vi thực tế):** Phát hiện bản CI cũ (`50991186797`, `51001944176`) và `bang-chung/pip-audit.json` chỉ quét 27 gói trong môi trường `uvx` của `pip-audit` (thiếu `fastapi`, `sqlalchemy`, `uvicorn`, `psycopg`). Sau khi sửa workflow dùng `uv export --locked --all-groups --no-emit-project` + `--no-deps --disable-pip --strict` và ép `audit_gate.py` fail-closed + `--require-package`, lượt quét đầy đủ `backend/uv.lock` (**79** gói trên Windows / **78** gói trên Linux) **phát hiện `pillow==13.0.0` (`GHSA-rr9w-vmjp-9cg9` / `CVE-2026-137940`, `first_patched_version=null`)**. Chủ dự án (**Quân**) đã phê duyệt ngoại lệ tạm thời `EX-PIP-PILLOW-01` (hạn ngắn **`2027-02-28`**) tại `security/exceptions.json` vì PR `#10641` chưa được phát hành lên PyPI và ứng dụng không gọi `PIL.ImageMath` / không xử lý TIFF.
> - Nội dung FIX2 (`0d344de`) bên dưới được giữ nguyên làm hồ sơ lịch sử.

---

# Chuỗi cung ứng (SEC-02) - trạng thái FIX2

Tài liệu này đã được cập nhật theo **SEC-02-FIX2** trên nhánh `sec/sec-02-fix2`, sản phẩm ứng viên
`0d344de14c02a41560ac5fb65bcca7736a7d87fa` (sinh từ hồ sơ FIX1 `07f2e9549eda8489037ee29da19af90ad0440790`).
Các số liệu FIX1 cũ (37 phát hiện theo cây nguồn, SBOM lấy hash tar `docker save` làm định danh) chỉ còn
giá trị lịch sử trong `SEC-02-ban-giao.md` mục 13 và các tệp bằng chứng FIX1; không dùng làm kết luận FIX2.

## 1. CI

Job `security` trong `.github/workflows/ci.yml` (đã sửa ở FIX2):
- `permissions: contents: read` ở cấp workflow và job; không job nào cần quyền ghi.
- Chạy: kiểm ngoại lệ → gitleaks toàn lịch sử (ghi báo cáo đã che + metadata phân loại, vẫn trả mã lỗi
  của gitleaks) → pip-audit backend → npm audit frontend → SBOM nguồn (CycloneDX) → build 3 image theo
  `GITHUB_SHA` → ghi định danh cục bộ → SBOM từng image bằng `anchore/syft:v1.58.0` → gắn/kiểm
  provenance và đối chiếu gói → lưu artifact `security-evidence`.
- Artifact gồm: `image-sha.txt`, `image-identity.txt`, `image-identity/*.json`,
  `sbom-*-image.cyclonedx.json`, `sbom-*-image.provenance.json`, `sbom-verification.txt`,
  `gitleaks-history.json`, `gitleaks-history-metadata.md`, `pip-audit.json`, `npm-audit.json`.
- `goi-nop` phụ thuộc job `security`, nên gói nộp không hoàn tất khi cổng bảo mật đỏ.

Định danh image trong CI:
- Build kèm `--build-arg GIT_SHA=$GITHUB_SHA`; Dockerfile backend/frontend/edge gắn label
  `org.opencontainers.image.revision`, `source`, `title`.
- `security/sbom_provenance.py identity` ghi `docs/security/bang-chung/dinh-danh-image-*.json` gồm tag,
  `image_id` lấy từ `docker image inspect .Id`, `image_id_kind=local-docker-image-inspect-id`,
  revision đầy đủ, `source`, `title`, kiến trúc, OS, `created`, danh sách `rootfs_layers`.
- **Không** dùng hash tệp tar `docker save`, không gọi image ID cục bộ là registry digest, không suy
  registry digest từ `RepoDigests` của local store.
- Registry digest chỉ có sau khi push registry - **BLOCKED** vì chưa có registry/quyền push được duyệt.

## 2. Secret scan toàn bộ lịch sử (CI-equivalent)

Công cụ và lệnh đã chạy trên clone sạch có đủ refs của `origin`:

```sh
docker run --rm -v /repo:/repo ghcr.io/gitleaks/gitleaks:v8.28.0 \
  detect --source=/repo --config=/repo/.gitleaks.toml \
  --log-opts="--all" --redact --exit-code 1 --no-banner \
  --report-format json --report-path /repo/gitleaks-history.json
```

- Tool: gitleaks **v8.28.0**; cấu hình `.gitleaks.toml` của repo, không allowlist mã nguồn/tài liệu;
  cờ bắt buộc trong CI: `--log-opts="--all"`, `--redact`, `--exit-code 1`.
- Phạm vi CI-tương đương: các ref của `origin` (`refs/remotes/origin/*`: 164) + tag (`refs/tags/*`: 2) +
  nhánh ứng viên (`refs/heads/sec/sec-02-fix2`: 1) = **167 refs**, quét toàn lịch sử bằng `--all`.
  Không tính nhánh cục bộ chưa push; bản quét toàn bộ ref cục bộ `--all` rộng hơn (162 phát hiện) do
  có thêm các bản sao/ý kiến trong nhánh chưa push `tv1/t37-playwright-v2` (không thuộc phạm vi CI).
- Kết quả CI-equivalent: **39 phát hiện / 22 giá trị duy nhất**, đã che (`--redact`), **chưa allowlist**.
  Báo cáo: `bang-chung/gitleaks-history-ci.json`; phân loại che: `bang-chung/gitleaks-history-metadata.md`.
- Phân loại từng mục (không nêu giá trị):
  - **18** phát hiện `hash-sha256` (7 giá trị duy nhất): trường `file_sha256_api` trong bằng chứng TV3,
    không phải credential.
  - **14** phát hiện test fixture (9 giá trị duy nhất): giá trị thử/khóa giả trong test backend/E2E.
  - **4** phát hiện ví dụ tài liệu (3 giá trị duy nhất): ví dụ lệnh/API trong `docs/tv2`.
  - **1** phát hiện stub T18: khóa giả tiền tố `stub-` cho harness T18.
  - **1** phát hiện git commit ref trong `docs/hop-dong/fx-map.md`: **chỉ còn trong lịch sử**, tệp đã xóa
    khỏi cây hiện tại; đã che, không phải credential.
  - **1** phát hiện mật khẩu QA mặc định cũ trong `deploy/qa/e1-e9-api.ps1`: **chỉ còn trong lịch sử**,
    không còn ở HEAD (FIX1 đã bỏ literal, FIX2 thêm chặn rỗng trước HTTP). Không được coi là bí mật an toàn;
    nếu mật khẩu cũ từng được dùng/chia sẻ thì phải xoay/thu hồi.
- Không có tiền tố khóa nhà cung cấp thật (`sk-`, `AKIA`, `ghp_`, JWT, ...) trong các phát hiện; mục duy nhất
  có tiền tố nhà cung cấp là `stub-` của T18. Đối chiếu env container/tệp env hiện tại: **0 trùng** (chỉ
  ghi tên biến/container, không ghi giá trị). **Lưu ý:** không trùng env hiện tại **không** chứng minh giá trị
  an toàn; vẫn phải phân loại theo ngữ cảnh và chủ dự án duyệt.
- Đề xuất ngoại lệ theo nhóm, lý do, người duyệt/người phụ trách/ngày hết hạn nằm ở
  [ngoai-le-de-xuat.md](ngoai-le-de-xuat.md). `security/exceptions.json` vẫn **rỗng** và không có
  allowlist mới. Vì vậy bước secret scan trong CI vẫn **ĐỎ CÓ CHỦ Ý / CHỜ CHỦ DỰ ÁN DUYỆT**, không phải PASS.

### 2.1 Dependency scan

| Công cụ | Phạm vi | Kết quả | Tệp |
|---|---|---|---|
| `pip-audit 2.9.0` | backend `uv.lock` (môi trường dev) | **0 phát hiện** | `bang-chung/pip-audit.json` |
| `npm audit` | frontend `package-lock.json` | **0 phát hiện** (0 high/critical) | `bang-chung/npm-audit.json` |

## 3. SBOM và provenance image

Nguyên nhân lỗi FIX1: SBOM do syft tạo từ `docker save` có `metadata.component.version` là SHA-256 của
tệp tar; xuất lại cùng image cho hash tar khác (`d992d1...` cũ so với `053dcd...` khi xuất lại), nên hash
tar không phải định danh ổn định và không gắn được SBOM với image cụ thể.

Quy trình FIX2:
1. Build 3 image từ `GIT_SHA=0d344de14c02a41560ac5fb65bcca7736a7d87fa`.
2. `security/sbom_provenance.py identity` ghi định danh image cục bộ (`docker image inspect .Id`, tag,
   revision đầy đủ, `rootfs_layers`, arch/os/created) vào `dinh-danh-image-*.json`.
3. Tạo SBOM image bằng `anchore/syft:v1.58.0` từ `docker-archive`; **không** dùng hash tar làm định danh.
4. `security/sbom_provenance.py bind` ghi đè `metadata.component` bằng định danh cục bộ + thuộc tính
   `iprm:image:*`, ghi provenance gồm SHA-256 SBOM, định danh image, `registry_digest: null` và trạng thái
   `BLOCKED` (không có registry/quyền push).
5. `verify` kiểm SBOM + provenance khớp image hiện tại và từ chối nếu `--registry-digest` trùng image ID
   cục bộ; `verify-packages` đối chiếu danh sách gói trong SBOM với gói thực trong container.
6. CI chạy đủ các bước trên và upload artifact; cục bộ đã kiểm trên đúng sản phẩm FIX2 (xem
   `bang-chung/sbom-verification.txt`).

Kết quả cục bộ trên sản phẩm `0d344de14c02a41560ac5fb65bcca7736a7d87fa`:

| Image | Định danh cục bộ (`image inspect .Id`, KHÔNG phải registry digest) | Revision | SBOM SHA-256 |
|---|---|---|---|
| `iprm-sec02-backend:0d344de...` | `sha256:e7155756d64b091e0bedf681ded318061730e0de5a3f6fb6a55e950269d86050` | `0d344de14c02a41560ac5fb65bcca7736a7d87fa` | `32d9f192777146c300dbf78fb2295dd820634e4b767886a607afbb154bb2b4cd` |
| `iprm-sec02-frontend:0d344de...` | `sha256:2da623ec67ecafd9c0f7b5e03f874f68a714a6d124cfa7318de604c84bf8caaa` | `0d344de14c02a41560ac5fb65bcca7736a7d87fa` | `f1e9dd86a86b956756957f8c00a6b607e12032a6ebf87854035941164c5a9485` |
| `iprm-sec02-edge:0d344de...` | `sha256:36f2cd610c153eb6b8a81c7296daf89ef5ddf0164b538ec0fd5312d5f2fabc28` | `0d344de14c02a41560ac5fb65bcca7736a7d87fa` | `f0e9a1c54e23e728fffafb866605f8ce5e194d8cf2cb4d5866cfc758800e62be` |

- `verify` cả 3 image: **PASS** (tag, local image ID, revision, layers, SBOM SHA-256, registry_digest BLOCKED).
- `verify-packages`: backend pypi **61/61** (hợp nhất venv và base python), deb **105/105**;
  frontend apk **68/68**; edge apk **69/69** - tất cả **PASS**, 0 thiếu/0 thừa/0 lệch.
- Kiểm âm trong `sbom-verification.txt`: (1) đưa image ID cục bộ làm `--registry-digest` bị từ chối exit 1,
  không ghi provenance; (2) SBOM/provenance backend kiểm với image frontend bị FAIL exit 1;
  (3) SBOM bị sửa `metadata.component.version` bị FAIL exit 1 (lệch SHA-256 và version).
- Nguồn: `bang-chung/sbom-backend-source.cyclonedx.json` (từ `uv export`) và
  `bang-chung/sbom-frontend-source.cyclonedx.json` (CycloneDX npm). SBOM image: 3 tệp
  `bang-chung/sbom-*-image.cyclonedx.json` + `.provenance.json` + `dinh-danh-image-*.json`.
- **Giới hạn:** artifact CI và registry digest vẫn **BLOCKED**; local image ID không thay thế registry
  digest. SBOM image và provenance hiện là bằng chứng cục bộ trên máy này, chưa phải artifact CI.

## 4. Ngoại lệ

- Sổ ngoại lệ: `security/exceptions.json` (hiện rỗng: `{"schema_version":1,"exceptions":[]}`).
- Bộ kiểm `security/check_exceptions.py` bắt buộc đủ `id`, `tool`, `finding`, `package`, `version`,
  `scope`, `approver`, `reason`, `owner`, `expires`; ngoại lệ hết hạn làm CI đỏ.
- `security/audit_gate.py` chỉ miễn khi tool + package + mã finding (+ version nếu khác `*`) khớp và
  ngoại lệ còn hạn; mọi phát hiện khác bị chặn.
- Tự kiểm: `deploy/qa/sec02-tools-check.ps1` - 5/5 kịch bản PASS (chặn khi chưa có ngoại lệ, chấp nhận
  ngoại lệ hợp lệ, chặn npm high, từ chối ngoại lệ hết hạn, sổ repo hợp lệ).

## 5. Giới hạn và điều kiện mở lại

| Mục | Trạng thái | Điều kiện mở lại |
|---|---|---|
| CI run đúng SHA | **BLOCKED** | Chủ dự án duyệt push + đăng nhập lại `gh`; push nhánh; ghi URL run và artifact `security-evidence` |
| SBOM image / provenance | **PASS cục bộ** (3 image, syft v1.58.0, bind/verify/verify-packages); artifact CI **BLOCKED** | Có CI run để lưu artifact, hoặc registry image |
| Registry digest | **BLOCKED** | Registry đích + quyền push; push và ghi digest thật, không dùng local image ID |
| Secret scan xanh | **ĐỎ CÓ CHỦ Ý / CHỜ DUYỆT** | Chủ dự án duyệt ngoại lệ 39 mục / 22 giá trị theo nhóm hoặc sửa nguồn; cập nhật `exceptions.json` + `.gitleaks.toml` có thời hạn rồi quét lại |
| pip-audit chạy trên image runtime (không chỉ lock) | **CHƯA** | Có image theo digest và job CI |
| Secret scan toàn bộ ref cục bộ (gồm nhánh chưa push) | **Chạy tham khảo: 162 phát hiện**, rộng hơn CI-equivalent 39 | Push/dọn nhánh cục bộ hoặc chạy lại phạm vi CI sau khi duyệt |
| QA FIX1 report độc lập | **KHÔNG TÌM THẤY TRONG WORKSPACE** | Dùng phát hiện trong giao việc + script/log QA FIX1 trong temp; QA độc lập kiểm lại FIX2 |
| Mandatory staging / E2E / public CA / HSTS thật / rollback / retention / SEC-03 | **CHƯA LÀM / CHỜ DUYỆT** | Như `SEC-02-ban-giao.md` mục 10; FIX2 không chạy lại các stack 8443/9443/19472/19543 và không xóa staging/volume QA |
