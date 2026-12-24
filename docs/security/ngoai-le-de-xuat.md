# Hồ sơ ngoại lệ secret scan & dependency scan (SEC-02)

> **Trạng thái hiện tại (2026-12-23, ứng viên sản phẩm `64173a3b9c1ee726c9543598c060090d1afb75ce`):**
> **ĐÃ DUYỆT** toàn bộ 6 nhóm ngoại lệ Gitleaks (`EX-G1`, `EX-G1B`, `EX-G2`, `EX-G3`, `EX-G4`, `EX-G5`, hạn `2027-06-30`) và 1 ngoại lệ tạm `pip-audit` (`EX-PIP-PILLOW-01` cho `pillow==13.0.0` / `GHSA-rr9w-vmjp-9cg9`, hạn `2027-02-28`) trong [security/exceptions.json](../../security/exceptions.json) và [.gitleaks.toml](../../.gitleaks.toml). Xem mục **5** và bảng phê duyệt cuối mục **4b**.
>
> **Lưu ý tách biệt SHA:** Tài liệu này được đồng bộ ở commit **hồ sơ** riêng, tách khỏi SHA **sản phẩm** `64173a3b9c1ee726c9543598c060090d1afb75ce` (CI [`51256156656`](https://github.com/quan0604/NTELLIGENT-PORTFOLIO-RISK-MANAGEMENT/actions/runs/51256156656) — 11/11 PASS). Không gọi kết quả của SHA cũ (`bce2178`, `0d344de`, `47747eb`, `b82afbe`, `6b782e5`, `9c1482a`) là bằng chứng PASS cho `64173a3`.
>
> *(Các mục 1–4 bên dưới là **hồ sơ lịch sử** từ lượt rà soát FIX1/FIX2 trước khi Chủ dự án phê duyệt ngày 2026-12-22; giữ nguyên để truy vết.)*

Báo cáo lịch sử dùng tập ref thực tế của lượt quét cục bộ (gitleaks v8.28.0, `.gitleaks.toml`, `--log-opts="--all"`,
`--redact`, `--exit-code 1`; 167 refs: origin 164 + tag 2 + nhánh ứng viên 1). **Không gọi đây là kết quả
CI chính thức** vì chưa có CI run tương ứng. Kết quả:
**39 phát hiện / 19 giá trị duy nhất** (đã sửa lỗi `candidate_value()` cũ chọn nhầm chuỗi dài nhất trên
cùng dòng khiến số đếm bị thổi từ 19 lên 22; 1 giá trị `U-001` dùng chung giữa G2 và G3), trong đó có 2 mục
**chỉ còn trong lịch sử** (đã xóa khỏi cây hiện tại). Báo cáo đã che: `bang-chung/gitleaks-history-ci.json`;
phân loại che: `bang-chung/gitleaks-history-metadata.md`. Không có giá trị bí mật nào trong tài liệu này.

Bản FIX1 cũ (37 mục theo cây nguồn hiện tại) không thấy 2 mục history-only nên **không còn dùng làm phạm vi
chốt**; các mục FIX1 vẫn nằm trong 39 mục này.

## 1. Mục đã xử lý ở cây hiện tại (không cần ngoại lệ cho HEAD)

| Mục | Tệp | Xử lý |
|---|---|---|
| Mật khẩu QA mặc định cũ | `deploy/qa/e1-e9-api.ps1` | FIX1 bỏ literal, dùng `$env:QA_PASSWORD` / `-Password`; FIX2 thêm chặn `QA_PASSWORD` thiếu/rỗng/toàn khoảng trắng trước mọi HTTP request, giữ BOM UTF-8 và không in mật khẩu. |

Tuy nhiên giá trị mật khẩu mặc định cũ **vẫn còn trong lịch sử Git** (mục G5 dưới đây), nên vẫn phải xử lý
như một phát hiện lịch sử, không được coi là "đã xóa nên an toàn".

## 2. Kiểm credential thật

- Đối chiếu từng giá trị với biến môi trường của các container đang chạy và tệp env cục bộ: **0 mục trùng**
  (chỉ ghi tên biến/container, không ghi giá trị; `bang-chung/gitleaks-history-metadata.md`).
- **Không trùng env hiện tại không phải bằng chứng giá trị an toàn.** Một giá trị có thể đã từng dùng,
  nằm trong log/backup, hoặc là secret thật ở nơi khác.
- Không có tiền tố khóa nhà cung cấp thật (`sk-`, `AKIA`, `ghp_`, JWT, ...) trong 19 giá trị; mục duy nhất
  có tiền tố nhà cung cấp là `stub-` của harness T18. **Chủ dự án vẫn phải xác nhận từng nhóm.**

## 3. Các nhóm đề xuất ngoại lệ (LỊCH SỬ trước quyết định 2026-12-22)

> **Lưu ý lịch sử:** Đoạn này ghi trạng thái **trước** ngày 2026-12-22. Hiện tại `security/exceptions.json` **không còn rỗng** — đã chứa đủ `EX-G1..EX-G5` (hạn `2027-06-30`) và `EX-PIP-PILLOW-01` (hạn `2027-02-28`). Trạng thái hiện hành xem bảng phê duyệt tại mục **4b** và mục **5**.

| Nhóm | Mục | Số phát hiện (số giá trị) | Lý do đề xuất | Người duyệt cần | Người phụ trách | Hết hạn đề xuất |
|---|---|---|---|---|---|---|
| G1 - hash SHA-256 | `file_sha256_api` trong bằng chứng TV3 (`docs/tv3/v2/nghiem-thu/qd9-chot-*.json`) | 18 (7) | Là hash SHA-256 của tệp báo cáo, không phải credential. | Chủ dự án | TV3/QA | 2027-06-30 |
| G1b - git commit ref history-only | `docs/hop-dong/fx-map.md` (đã xóa khỏi HEAD, chỉ còn lịch sử) | 1 (1) | Là tham chiếu commit Git trong tài liệu cũ, không phải credential; cần che/không tái sử dụng. | Chủ dự án | TV2/Tài liệu | 2027-06-30 |
| G2 - test fixture | Test backend và E2E frontend (`*/tests/*`, `*.e2e.ts`) | 14 (9) | Giá trị thử/mật khẩu giả trong test; không trùng env hiện tại (không đủ chứng minh an toàn). | Chủ dự án | QA + DEV | 2027-06-30 |
| G3 - tài liệu ví dụ | Ví dụ lệnh API trong `docs/tv2` | 4 (1; dùng chung `U-001` với G2) | Ví dụ tài liệu, không phải credential triển khai. | Chủ dự án | TV1/TV2 | 2027-06-30 |
| G4 - stub T18 | `deploy/compose.t18-stub.yaml` | 1 (1) | Khóa giả tiền tố `stub-` cho harness T18, không gọi nhà cung cấp thật. | Chủ dự án | QA/T18 | 2027-06-30 |
| G5 - mật khẩu QA mặc định cũ (history-only) | `deploy/qa/e1-e9-api.ps1` (không còn ở HEAD, chỉ còn lịch sử) | 1 (1) | Đã bỏ khỏi HEAD và chặn thiếu/rỗng trước HTTP; **không được coi là an toàn**. Trạng thái xoay/thu hồi: **BLOCKED / CHỜ CHỦ DỰ ÁN** xác nhận mật khẩu cũ chưa từng dùng/chia sẻ trên tài khoản thật, hoặc xoay mọi tài khoản liên quan. | Chủ dự án (+ vận hành/QA xác nhận) | QA + Vận hành | 2027-06-30 |
| **Tổng** | | **39 (19 duy nhất)** | | | | |

Điều kiện đề xuất: nếu được duyệt, ghi ngoại lệ theo **đường dẫn + rule + thời hạn** (không theo giá trị),
cập nhật `security/exceptions.json` và allowlist `.gitleaks.toml` có ngày hết hạn; hết hạn thì CI đỏ lại
cho tới khi rà soát. Nếu chủ dự án không duyệt, phải sửa/xóa lịch sử hoặc chấp nhận cổng đỏ; không tự ý
allowlist.

## 4. Đối chiếu thêm từ artifact CI run `50972460502` (PR #99, merge preview `545520f4...`)

- Tập ref quét trên CI: **42 refs** (`refs/remotes/origin`: 39 + `refs/tags`: 2 + `refs/pull/99/merge` `545520f416be81b8a250ae61a4b74d50ecf9433c`).
  (Lưu ý: đây là run `pull_request` checkout commit merge thử, **không** phải checkout trực tiếp `47747eb`.)
- Kết quả `gitleaks`: **48 phát hiện / 20 giá trị duy nhất** (tăng +9 phát hiện / +1 giá trị mới `U-020` so với bản cục bộ 39/19).
- Toàn bộ 9 phát hiện mới (`GH-040..GH-048`) nằm trên nhánh lịch sử `refs/remotes/origin/v3/email-verify-google-link` (`7a2703e4c1b4`, `6ca9721d3bc8`, `dee70c8d8380`):
  - `GH-040`, `GH-041`, `GH-043..GH-048`: đều là **`U-019`** (dùng chung với `GH-039` trong `frontend/e2e/v3-ho-so.e2e.ts:479`, 17 ký tự, có từ khóa giả, **history-only** ở các tệp `test_v3_password_reset_{pg,unit}.py` và `docs/superpowers/plans/2026-12-20-password-reset-and-change.md`).
  - `GH-042`: **`U-020`** (`backend/tests/test_v3_password_reset_pg.py:442`, 17 ký tự, có từ khóa giả, **history-only**).
- Các đề xuất dưới đây **vẫn chưa được duyệt** (`security/exceptions.json` rỗng). **G5 (`U-011`)** vẫn giữ **`BLOCKED`** cho tới khi chủ dự án xác nhận chưa từng dùng/chia sẻ hoặc xoay tài khoản liên quan.

## 4b. Đối chiếu từ artifact CI run `50985000605` (`push` `sec/sec-02-ci-b82afbe`, SHA `b82afbebc68db94063f076b1a261f76d5c2c0d61`)

- Sự kiện CI: `push` (`CHECKOUT_SHA_MATCH=OK` trong `ci-checkout.txt`).
- Tập ref quét trên CI (`gitleaks-ref-set.txt`): **43 refs** (`refs/heads`: 1, `refs/remotes/origin`: 40, `refs/tags`: 2).
  - Đối chiếu với repo cục bộ hiện tại (346 refs): có 304 ref cục bộ/worktree không nằm trên `origin` và `refs/remotes/origin/v3/email-verify-google-link` đã đổi SHA; do đó **không giả định số lượng phát hiện không đổi** khi chạy CI trên SHA mới (`43fb2e468830108237a2ef77b2734b50bc93498b` chưa push).
- Kết quả `gitleaks-history-metadata.md` (đã che): **48 phát hiện / 20 giá trị duy nhất** (`U-001`..`U-020`), **0 giá trị trùng env hiện tại** (không suy ra an toàn từ việc không trùng env):
  - **G1 - hash SHA-256** (`U-012`..`U-018`): 18 phát hiện / 7 giá trị (`docs/tv3/v2/nghiem-thu/qd9-chot-*.json`).
  - **G1b - git commit ref** (`U-010`, history-only): 1 phát hiện / 1 giá trị (`docs/hop-dong/fx-map.md:4`).
  - **G2 - test fixture** (`U-002`..`U-006`, `U-008`, `U-009`, `U-019` [8/9 lần trong `tests/` và `e2e`], `U-020`): 22 phát hiện / 10 giá trị (`U-001` dùng chung với G3; `U-019` còn 1 lần ở `docs/superpowers/plans/2026-12-20-password-reset-and-change.md:259` được xếp `CAN-CHU-DU-AN-XEM`).
  - **G3 - tài liệu ví dụ** (`U-001`): 4 phát hiện / 1 giá trị (`docs/tv2/*`).
  - **G4 - stub T18** (`U-007`, tiền tố `stub-`): 1 phát hiện / 1 giá trị (`deploy/compose.t18-stub.yaml:22`).
  - **G5 - mật khẩu QA mặc định cũ** (`U-011`, history-only tại `8e84af19eec2`, `deploy/qa/e1-e9-api.ps1:15`): 1 phát hiện / 1 giá trị. Đã xóa khỏi HEAD ở `bce2178`/`0d344de`, nhưng **BLOCKED** cho tới khi Chủ dự án xác nhận chưa từng dùng/chia sẻ trên tài khoản thật hoặc xác nhận đã xoay/thu hồi mọi tài khoản liên quan.

### Bảng phê duyệt ngoại lệ (đã áp dụng vào `security/exceptions.json` và `.gitleaks.toml`)

| Mã đề xuất | Nhóm | Phạm vi chính xác (path / rule) | Lý do | Người phụ trách | Người duyệt | Hạn | Trạng thái |
|---|---|---|---|---|---|---|---|
| `EX-G1` | G1 | `docs/tv3/v2/nghiem-thu/qd9-chot-*.json` (`generic-api-key`) | Hash SHA-256 của tệp báo cáo, không phải credential | TV3/QA | Quân (Chủ dự án) | 2027-06-30 | **ĐÃ DUYỆT** |
| `EX-G1B` | G1b | `docs/hop-dong/fx-map.md` (commit `485c16079609`, history-only, `generic-api-key`) | Tham chiếu commit Git 40-hex cũ | TV2/Tài liệu | Quân (Chủ dự án) | 2027-06-30 | **ĐÃ DUYỆT** |
| `EX-G2` | G2 | `backend/tests/test_*.py`, `frontend/e2e/v3-ho-so.e2e.ts`, `docs/superpowers/plans/2026-12-20-password-reset-and-change.md` (khóa riêng từng `(commit, path)` lịch sử, `generic-api-key`) | Giá trị thử/fixture mật khẩu giả trong test & plan | QA + DEV | Quân (Chủ dự án) | 2027-06-30 | **ĐÃ DUYỆT** |
| `EX-G3` | G3 | `docs/tv2/*` (khóa riêng từng `(commit, path)` lịch sử, `generic-api-key`) | Ví dụ tài liệu gọi API | TV1/TV2 | Quân (Chủ dự án) | 2027-06-30 | **ĐÃ DUYỆT** |
| `EX-G4` | G4 | `deploy/compose.t18-stub.yaml` (commit `05f63ee7b1de`, `generic-api-key`) | Khóa giả tiền tố `stub-` cho harness T18 | QA/T18 | Quân (Chủ dự án) | 2027-06-30 | **ĐÃ DUYỆT** |
| `EX-G5` | G5 | `deploy/qa/e1-e9-api.ps1` (commit `8e84af19eec2`, history-only, `generic-api-key`) | Chủ dự án xác nhận mật khẩu QA cũ chỉ dùng thử cục bộ và mọi môi trường thật dùng khóa riêng từ `gen-secrets`; chỉ miễn đúng commit lịch sử | QA + Vận hành | Quân (Chủ dự án) | 2027-06-30 | **ĐÃ DUYỆT** |

## 5. Trạng thái cổng

- **Quyết định ngày 2026-12-22 (qua hội thoại closeout):** Chủ dự án (**Quân**) đã phê duyệt `G5` (`U-011`) và cả 6 nhóm ngoại lệ `EX-G1..EX-G5` (hạn `2027-06-30`). Đã cập nhật [security/exceptions.json](../../security/exceptions.json) và khóa chặt từng `(commit, path)` bằng `condition = "AND"` trong [.gitleaks.toml](../../.gitleaks.toml) (không gộp chéo commit/path).
- **Xác minh sau duyệt:** Quét `gitleaks v8.28.0` đạt `0` phát hiện trên local (835 commits) và CI run `51001944176` (`45` refs, SHA `6b782e57983502b783b3b644f06eba03e0cddf5a`). Các báo cáo đỏ trước đó (`50985000605`, `50991186797`) vẫn được bảo toàn.
- Hết hạn `2027-06-30`, `security/check_exceptions.py` sẽ làm job `security` đỏ lại cho tới khi Chủ dự án rà soát/gia hạn.
- **Cập nhật ngoại lệ `pip-audit` (`EX-PIP-PILLOW-01`, 2026-12-22):** Chủ dự án (**Quân**) đã phê duyệt ngoại lệ tạm thời cho `pillow==13.0.0` (`GHSA-rr9w-vmjp-9cg9` / `CVE-2026-137940`, transitive từ `reportlab==5.1.2`) trong [security/exceptions.json](../../security/exceptions.json) với hạn ngắn **`2027-02-28`**, lý do chưa có bản phát hành trên PyPI (PR `#10641` đã merge), `reports.py` không dùng `ImageMath`, không nhận ảnh/TIFF và mọi đầu vào PDF đi qua `html.escape`. Khi Pillow phát hành bản `> 13.0.0`, nâng cấp dependency và gỡ ngoại lệ này.
- **Đối chiếu ứng viên `64173a3b9c1ee726c9543598c060090d1afb75ce` (2026-12-23):** Job `Bảo mật chuỗi cung ứng · scan, SBOM, định danh image` trên CI run [`51256156656`](https://github.com/quan0604/NTELLIGENT-PORTFOLIO-RISK-MANAGEMENT/actions/runs/51256156656) đạt **success** (`CHECKOUT_SHA_MATCH=OK`, cùng bộ ngoại lệ `EX-G1..EX-G5` và `EX-PIP-PILLOW-01` không đổi). Không gộp bằng chứng staging của các SHA cũ (`9c1482a`, `1a468a4`, `bce2178`, `0d344de`) thành PASS cho `64173a3`.
