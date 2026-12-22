# Đề xuất ngoại lệ secret scan (gitleaks) - SEC-02-FIX2 - CHỜ CHỦ DỰ ÁN DUYỆT

Báo cáo FIX2 dùng phạm vi **CI-tương đương** (gitleaks v8.28.0, `.gitleaks.toml`, `--log-opts="--all"`,
`--redact`, `--exit-code 1`; 167 refs: origin 164 + tag 2 + nhánh ứng viên 1). Kết quả:
**39 phát hiện / 22 giá trị duy nhất**, trong đó có 2 mục **chỉ còn trong lịch sử** (đã xóa khỏi cây hiện
tại). Báo cáo đã che: `bang-chung/gitleaks-history-ci.json`; phân loại che:
`bang-chung/gitleaks-history-metadata.md`. Không có giá trị bí mật nào trong tài liệu này.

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
- Không có tiền tố khóa nhà cung cấp thật (`sk-`, `AKIA`, `ghp_`, JWT, ...) trong 22 giá trị; mục duy nhất
  có tiền tố nhà cung cấp là `stub-` của harness T18. **Chủ dự án vẫn phải xác nhận từng nhóm.**

## 3. Các nhóm đề xuất ngoại lệ

Mọi ngoại lệ dưới đây **chưa được duyệt**: `security/exceptions.json` đang rỗng
(`{"schema_version":1,"exceptions":[]}`) và `.gitleaks.toml` không allowlist mã nguồn/tài liệu. Bảng ghi
thông tin cần có để chủ dự án quyết định; không tự duyệt, không ghi giá trị bí mật.

| Nhóm | Mục | Số phát hiện (số giá trị) | Lý do đề xuất | Người duyệt cần | Người phụ trách | Hết hạn đề xuất |
|---|---|---|---|---|---|---|
| G1 - hash SHA-256 | `file_sha256_api` trong bằng chứng TV3 (`docs/tv3/v2/nghiem-thu/qd9-chot-*.json`) | 18 (7) | Là hash SHA-256 của tệp báo cáo, không phải credential. | Chủ dự án | TV3/QA | 2027-06-30 |
| G1b - git commit ref history-only | `docs/hop-dong/fx-map.md` (đã xóa khỏi HEAD, chỉ còn lịch sử) | 1 (1) | Là tham chiếu commit Git trong tài liệu cũ, không phải credential; cần che/không tái sử dụng. | Chủ dự án | TV2/Tài liệu | 2027-06-30 |
| G2 - test fixture | Test backend và E2E frontend (`*/tests/*`, `*.e2e.ts`) | 14 (9) | Giá trị thử/mật khẩu giả trong test; không trùng env hiện tại (không đủ chứng minh an toàn). | Chủ dự án | QA + DEV | 2027-06-30 |
| G3 - tài liệu ví dụ | Ví dụ lệnh API trong `docs/tv2` | 4 (3) | Ví dụ tài liệu, không phải credential triển khai. | Chủ dự án | TV1/TV2 | 2027-06-30 |
| G4 - stub T18 | `deploy/compose.t18-stub.yaml` | 1 (1) | Khóa giả tiền tố `stub-` cho harness T18, không gọi nhà cung cấp thật. | Chủ dự án | QA/T18 | 2027-06-30 |
| G5 - mật khẩu QA mặc định cũ (history-only) | `deploy/qa/e1-e9-api.ps1` (không còn ở HEAD, chỉ còn lịch sử) | 1 (1) | Đã bỏ khỏi HEAD và chặn thiếu/rỗng trước HTTP; **nhưng không được coi là an toàn**. Nếu mật khẩu cũ từng được dùng/chia sẻ, phải xoay/thu hồi; không được tái sử dụng. Đề xuất chỉ miễn sau khi chủ dự án xác nhận chưa từng dùng/chia sẻ và chấp nhận rủi ro lịch sử. | Chủ dự án (+ vận hành/QA xác nhận) | QA + Vận hành | 2027-06-30 |
| **Tổng** | | **39 (22)** | | | | |

Điều kiện đề xuất: nếu được duyệt, ghi ngoại lệ theo **đường dẫn + rule + thời hạn** (không theo giá trị),
cập nhật `security/exceptions.json` và allowlist `.gitleaks.toml` có ngày hết hạn; hết hạn thì CI đỏ lại
cho tới khi rà soát. Nếu chủ dự án không duyệt, phải sửa/xóa lịch sử hoặc chấp nhận cổng đỏ; không tự ý
allowlist.

## 4. Trạng thái cổng

- Secret scan CI: **ĐỎ CÓ CHỦ Ý / CHỜ DUYỆT** cho tới khi có quyết định của chủ dự án.
- Không tự đánh dấu tất cả là false positive; các nhóm trên là đề xuất kèm lý do, không phải phê duyệt.
- Khi được duyệt: cập nhật `security/exceptions.json` (đủ trường), allowlist `.gitleaks.toml` theo nhóm,
  chạy lại gitleaks trên đúng commit sản phẩm/hồ sơ và lưu báo cáo mới; không xóa bằng chứng FIX2.
