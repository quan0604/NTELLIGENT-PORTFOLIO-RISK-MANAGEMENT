# 42 · Biên bản nghiệm thu T23 · DO TV2

**Người chủ trì:** DO TV2 · **Ngày:** 2026-11-24 (Asia/Saigon)
**Phạm vi:** T23 PR #38 tại head `c0cb28b`; T22-IMP-15 `37e3146`; T24-IMP-5 `86d91de`
**Trạng thái:** **PASS kỹ thuật phạm vi T23** (TLS, F-02, CI); **giữ PR #38 mở**, chờ Leader quyết định 4 dòng và chưa merge.

> T23-QAC-6 (TV1) kết luận **PASS** cho TLS/F-02/CI. T23-QAC-5 **FAIL** trên `0507b79` được giữ nguyên lịch sử, không dùng cho head `c0cb28b`. Bốn dòng `MT-06-04/09/10`, `MT-09-01` và 12 dòng ngoài F-02 vẫn theo owner, không chặn phạm vi nghiệm thu này.

---

## 1. Bộ SHA/tree bàn giao

| Thành phần | Commit | Tree | Manifest / nguồn |
|---|---|---|---|
| **T22 đầu vào IMP-14** | `9103d73` | `844d9a5ec1252f96a3bc8a92faa7639533b7343b` | Hồ sơ 42; SRS/ma trận nền |
| **T22 bàn giao thực tế IMP-15** | `37e3146dff264d8e3568642f4fba766e008979a9` | `795a50f007735ef70c91e5ad3db9ef940ba878c1` | **21/21**; checker **61/61**; ma trận **91/26/28/3** (148 dòng) |
| **T23 PR #38 head** | `c0cb28b327fda6132acfd9b21604e29be28753ee` | `0c828f69eabc721f451eca674658c312d7c52d54` | **18/18** manifest tổng hợp; checker **200** mẫu; diff `0507b79..c0cb28b` 7 tệp +342/−10 |
| **T24 fixture/oracle** | `86d91ded1c52284bed045ec0f67e831124d7627a` | `04d9a4948f7673713cb72555c98cb54dfc01ad2f` | Oracle **PASS FX-1…FX-7**; manifest **16/16** (QAC-3) |
| **Nền/base** | `f72e384741c9ee42bb153a47376990457fc70141` | — | PR #38 base |

- PR #38: **OPEN**, head `c0cb28b`, base `f72e384`; **chưa merge**.
- CI run **#45411107444** (`pull_request`, head `c0cb28b`, base `f72e384`, merge ref `559ef142668390beac0609a05349d86c6b48190d`): **success 3/3**.
- T23 parent `0507b79`; T24 parent `1117aa6`; T22 `37e3146` parent `9103d73`.

---

## 2. Verdict QA theo từng mục

### 2.1. T23-QAC-6 (TV1) và lịch sử QAC-5

| Mục | Verdict | Căn cứ |
|---|---|---|
| **TLS QAC-5** | **PASS trên `c0cb28b`** | Đã bỏ `ServerCertificateValidationCallback = { $true }` và `SkipCertificateCheck`; CI trust edge cert qua `SSL_CERT_FILE`, chứng chỉ không tin cậy và sai hostname bị từ chối; demo-flow 67/67 |
| **T23-04 · CI** | **PASS** | Run 45411107444 success; backend 1108 passed, frontend 82, FX-0 67/67 |
| **T23-08 · FX-0 CI** | **PASS** | Job FX-0 success, 67/67, TLS probes rejected |
| **T23-01 · head/tree/manifest/diff** | **PASS** | `c0cb28b`/`0c828f69`, parent `0507b79`; manifest 18/18; diff check 0 |
| **T23-02 · hợp đồng/examples/planned** | **PASS** | 10/10 dòng F-02 có ví dụ; F-02 checker PASS; paper vẫn planned T32 |
| **T23-03 · checker** | **PASS** (kế thừa QAC-5) | 65 thao tác, 161 ví dụ nhúng, 200 mẫu, 24 endpoint implemented |
| **T23-05 · client v1/FX-3** | **PASS** (kế thừa QAC-4) | Không đổi bởi 7 tệp IMP-8; QAC-3/17 mục đã PASS |
| **T23-06 · ERD/worker** | **PASS** (kế thừa QAC-4) | Worker/ERD không đổi; Twelvedata không thuộc worker |
| **T23-07 · 43 dòng/nguồn** | **PASS trong phạm vi F-02** | 10/10 dòng F-02 đủ căn cứ; 4 Leader + 12 dòng ngoài F-02 theo owner |
| **T23-09 · checker query/tham số** | **PASS** (kế thừa QAC-4) | Checker kiểm `tham_so`; ca exchange/currency PASS, industry bị bắt |

**Lịch sử:** QAC-5 `FAIL` trên `0507b79` (TLS bypass diện rộng); QAC-6 `PASS` trên `c0cb28b` (đã sửa). QAC-4 `9c0d3ac`, QAC-3 `5b8a9ec` BLOCKED; QAC-2 `8c265e3`, QAC-1 `cacef6d` FAIL — giữ nguyên theo SHA.

### 2.2. TLS · quyết định phạm vi

- `c0cb28b` **không còn** bypass xác thực chứng chỉ. CI dùng chứng chỉ edge qua `SSL_CERT_FILE`/`SSL_CERT_DIR`, giới hạn trong tiến trình demo và dọn thư mục sau bước.
- Ca kiểm: chứng chỉ demo tin cậy → **67/67 PASS**; chứng chỉ không tin cậy → **Untrusted certificate rejected**; sai hostname → **Hostname mismatch rejected**.
- **Quyết định DO:** không cần ngoại lệ bỏ xác thực; thay đổi `deploy/demo-flow.ps1` là **test/CI**, không mở rộng cho runtime sản phẩm. Đề nghị Leader ghi nhận phạm vi này khi duyệt PR.

---

## 3. Bảng F-02 kiểm chéo trên bộ SHA cuối

**Nguồn:** T22 `37e3146` bảng 10 dòng `t24-10-doi-chieu.md`; TV3 `f02.log`/`cutoff.log`; T23 `c0cb28b`; T24 `86d91de`.
**Kết quả checker:** `F-02 MT-16-04 PASS`; `cutoff` 33/33 PASS; T24 oracle PASS; checker static 65/161/200, 0 lỗi.

| ID | operationId | JSON path | Kiểu / đơn vị / nullable | Kỳ vọng | Kết quả |
|---|---|---|---|---|---|
| MT-05-06 | `getBenchmarkAnalytics` | `beta` | decimal / ratio / Y | `1.20000000`; flat `null` | **PASS QAC-6** |
| MT-05-07 | `getBenchmarkAnalytics` | `alpha` | decimal / ratio / Y | `0.00504000`; flat/19 cặp `null` | **PASS QAC-6** |
| MT-08-02 | `uploadImport` → `commitImport` | `202 response.id` → `request.batch_id` | string / — / N | cùng `batch_id`, cùng `portfolio_id` | **PASS** |
| MT-08-03 | `uploadImport` | `status` | enum / — / N | `preview` → `committed`/`failed` | **PASS** |
| MT-08-06 | `uploadImport` | `sample[]` | array / — / N | 30 dòng, 25 hợp lệ / 5 lỗi | **PASS** |
| MT-16-01 | `createPaperGroup` | `name` · `start_cash` · `currency` | string / VND / enum | `100000000`, VND | **PASS** |
| MT-16-02 | `createPaperGroup` | `start_date` · `end_date` | date / — / N | 10 phiên 02–13/11 | **PASS** |
| MT-16-03 | `createPaperGroup`/`joinPaperGroup` | `response.join_code` | string / — / N | có trong response tạo/tham gia; khớp | **PASS** |
| MT-16-04 | `joinPaperGroup` | `response.portfolio_id` | string / — / N | A/B khác nhau; join lặp A giữ đúng portfolio/group; ngoài nhóm 404, không lộ portfolio | **PASS QAC-6** |
| MT-17-05 | `createPaperOrder` | `status` · `reject_reason` | enum / — / N (reject_reason Y) | B2 150/lô 100: **201 rejected/invalid_lot_size**; `fill_price`/`transaction_id` null | **PASS QAC-6** |

**Ghi chú planned:** `createPaperOrder`, `listPaperOrders`, `getPaperLeaderboard` vẫn `x-status: planned`, `x-task: T32`; kết quả F-02 ở mức **hợp đồng/ví dụ**, không phải runtime. Sàn/Tiền v2 vẫn planned theo ma trận.

---

## 4. SRS/ma trận T22 sau đồng bộ

- T22 `37e3146` (IMP-15): **21/21** manifest, `check_t22` **61/61**, ma trận **91/26/28/3** (148 dòng). 10 dòng F-02 đã chuyển **`đã khớp`**.
- SRS có câu miễn trừ AI nguyên văn `04` mục 3.5, áp dụng SCR-V2-07/19/20/21:
  > “Nội dung do trợ lý AI tạo từ số liệu của chính danh mục và tin tức tổng hợp, chỉ nhằm mô tả, không phải khuyến nghị hay tư vấn đầu tư. Số liệu có thể là dữ liệu mô phỏng. Hãy kiểm tra lại trước khi ra quyết định.”
- Không thay đổi trạng thái planned của Sàn/Tiền v2 và giao dịch giấy T32.

### 4.1. Bốn quyết định còn chờ Leader

| ID | Nội dung | Owner | Nguồn hiện có | Bằng chứng cần bổ sung |
|---|---|---|---|---|
| **MT-06-04** | Định danh tài sản khi cùng mã ở nhiều sàn: `asset_id` hay `symbol` + `exchange` | **Leader** | `listAssets`, `TransactionCreate`; ma trận mục 10 | Quyết định + cập nhật SRS/ma trận/form giao dịch |
| **MT-06-09** | Tên trường, chiều tỷ giá, phí của `fx_exchange` | **Leader** | Đặc tả §2.1; `fx_from`/`fx_to`/`fx_rate`; T24 FX-3 | Quyết định rate 1 nguồn → bao nhiêu đích; phí trừ tiền nguồn |
| **MT-06-10** | Cấu trúc `insufficient_cash.shortfall` + `currency` | **Leader** | Mã lỗi có, chi tiết chưa có | Quyết định chi tiết lỗi + mẫu UI “Thiếu {shortfall} {currency}” |
| **MT-09-01** | Metadata lịch sử nhập `file_name`/`created_at` | **Leader** | `ImportBatch` có `file_sha256`; chưa có metadata | Quyết định lưu/ hiển thị tên tệp an toàn + thời điểm |

Bốn dòng này **không chặn** nghiệm thu T23 phạm vi F-02/TLS; cần Leader chốt trước cổng V1. Ngoài ra **12 dòng ngoài F-02** (T24/T34/V5/planned) tiếp tục theo owner.

---

## 5. Tổng hợp verdict và điều kiện

| Phạm vi | Verdict |
|---|---|
| T23 TLS | **PASS** |
| T23 F-02 (10 dòng) | **PASS** |
| T23 CI T23-04/08 | **PASS** |
| T23 head/manifest/checker | **PASS** |
| T23 toàn phần phạm vi nghiệm thu | **PASS kỹ thuật** |
| PR #38 | **OPEN — chưa merge**; chờ Leader quyết định 4 dòng + phạm vi test/CI |
| T22 `37e3146` | **PASS bàn giao** (21/21, 61/61, 10 F-02 đã khớp); 4 dòng Leader mở |
| T24 `86d91de` | **PASS fixture/oracle**; giữ làm mốc F-02/cutoff |

**Điều kiện trước merge/nghiệm thu cuối:**
1. Leader chốt `MT-06-04/09/10`, `MT-09-01` hoặc chấp thuận defer có văn bản.
2. Leader ghi nhận phạm vi `deploy/demo-flow.ps1` là test/CI (không bypass) và phạm vi 7 tệp IMP-8.
3. Giữ 12 dòng ngoài F-02 theo owner; không mở rộng sang runtime planned T32.
4. Merge commit do người được ủy quyền thực hiện; nếu head đổi, lấy lại CI đúng head và rà lại QAC-6/F-02.

---

## 6. Bằng chứng

- QAC-6 TV1: `C:\iprm-t23-qac6-evidence\BAO-CAO-T23-QAC-6.md`; `ci-jobs.json`, `ci-backend.log`, `ci-frontend.log`, `ci-fx0.log`, `tls-check.txt`, `f02-check.log`, `SHA256SUMS.txt`.
- QAC-5 TV1 (lịch sử FAIL): `C:\iprm-t23-qac5-evidence\BAO-CAO-T23-QAC-5.md`.
- TV3 F-02/cutoff: `C:\workspace\iprm-tv3-f02-pre-5d72db1a\f02.log`, `cutoff.log`, `oracle.log`, `contract-static.log`.
- T22: `C:\workspace\iprm-t22-imp15-9103d73\docs\tv1\v2\kiem-tra\t24-10-doi-chieu.md`; ma trận/SRS.
- Manifest hash của bộ biên bản: xem `42_EVIDENCE_SHA256.txt` cùng thư mục.

*Không push/merge/commit vào PR #38 trong lượt này. PR giữ OPEN theo phiếu 42.*
