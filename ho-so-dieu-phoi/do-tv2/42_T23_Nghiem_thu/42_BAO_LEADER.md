# 42 · Báo Leader · Trình nghiệm thu T23 (PR #38)

**Từ:** DO TV2 · **Ngày:** 2026-11-24 (Asia/Saigon)
**Trạng thái:** T23 **PASS kỹ thuật** phạm vi TLS/F-02/CI; **PR #38 giữ OPEN**, chưa merge; còn **4 quyết định Leader** và **12 dòng ngoài F-02**.

## 1. Bộ SHA/tree đề nghị ghi nhận

| Thành phần | SHA | Tree | Ghi chú |
|---|---|---|---|
| T22 đầu vào IMP-14 | `9103d73` | `844d9a5ec1252f96a3bc8a92faa7639533b7343b` | SRS/ma trận nền |
| **T22 bàn giao thực tế IMP-15** | `37e3146dff264d8e3568642f4fba766e008979a9` | `795a50f007735ef70c91e5ad3db9ef940ba878c1` | 21/21 manifest; checker 61/61; ma trận 91/26/28/3 |
| **T23 PR #38 head** | `c0cb28b327fda6132acfd9b21604e29be28753ee` | `0c828f69eabc721f451eca674658c312d7c52d54` | 18/18 manifest; checker 200; CI 3/3 |
| **T24 fixture/oracle** | `86d91ded1c52284bed045ec0f67e831124d7627a` | `04d9a4948f7673713cb72555c98cb54dfc01ad2f` | Oracle PASS; manifest 16/16 |
| Base | `f72e384741c9ee42bb153a47376990457fc70141` | — | main |

PR #38: OPEN, **không merge**; CI run **45411107444** success 3/3; merge ref `559ef142668390beac0609a05349d86c6b48190d`.

## 2. Verdict

| Mục | Verdict | Ghi chú |
|---|---|---|
| TLS QAC-5 | **PASS trên `c0cb28b`** | Đã gỡ bypass; CI từ chối cert không tin cậy/sai hostname; 67/67 |
| T23-04 · CI | **PASS** | Backend 1108, frontend 82, FX-0 67/67 |
| T23-08 · FX-0 | **PASS** | Job FX-0 success |
| T23-01 · head/manifest | **PASS** | 18/18; diff check 0 |
| T23-02 · F-02/planned | **PASS** | 10/10 dòng F-02 |
| T23-03/05/06/09 | **PASS** (kế thừa) | Checker/client/worker/query không đổi |
| T23-07 · 43 dòng | **PASS trong phạm vi F-02** | 16 dòng còn chờ (4 Leader + 12 ngoài F-02) |

**QAC-5 FAIL trên `0507b79` giữ lịch sử**; QAC-6 PASS trên `c0cb28b`.

## 3. Bốn quyết định cần Leader

| ID | Quyết định cần chốt | Ảnh hưởng | Bằng chứng hiện có |
|---|---|---|---|
| **MT-06-04** | `asset_id` hay `symbol` + `exchange` cho giao dịch cùng mã nhiều sàn | Form giao dịch/ô Sàn; SRS/ma trận E4 | `listAssets`, `TransactionCreate`, ma trận mục 10 |
| **MT-06-09** | Chiều tỷ giá, tên trường, phí `fx_exchange` | Khối Đổi tiền; rate 1 nguồn → bao nhiêu đích | Đặc tả §2.1, T24 FX-3 |
| **MT-06-10** | `insufficient_cash.shortfall` + `currency` | Thông báo thiếu tiền | Mã lỗi có, chi tiết chưa có |
| **MT-09-01** | `file_name`/`created_at` lịch sử nhập | Cột lịch sử nhập | `ImportBatch.file_sha256`; thiếu metadata |

Đề nghị Leader chốt từng dòng hoặc **chấp thuận defer có văn bản** trước cổng V1. Bốn dòng này không chặn nghiệm thu phạm vi T23 F-02/TLS.

## 4. Phạm vi TLS và PR

- QAC-5 từng FAIL vì `demo-flow.ps1` bỏ xác thực chứng chỉ diện rộng. `c0cb28b` đã gỡ cả callback toàn cục và `SkipCertificateCheck`; CI dùng CA edge qua `SSL_CERT_FILE`, giới hạn trong tiến trình demo.
- **Không cần ngoại lệ bảo mật.** Đề nghị Leader ghi nhận `deploy/demo-flow.ps1` là thay đổi **test/CI** trong PR, không mở rộng cho runtime.
- PR body nháp: `42_PR38_BODY_DRAFT.md`; biên bản đầy đủ: `42_T23_BIEN_BAN_NGHIEM_THU.md`.

## 5. Đề nghị

1. **Chấp thuận nghiệm thu T23** phạm vi TLS/F-02/CI trên `c0cb28b` (PASS kỹ thuật).
2. **Chốt hoặc defer** `MT-06-04/09/10`, `MT-09-01` kèm owner/mốc.
3. **Ghi nhận phạm vi test/CI** của `deploy/demo-flow.ps1`.
4. Giao người được ủy quyền merge sau khi đủ điều kiện; nếu head đổi, yêu cầu CI đúng head và rà lại QAC-6/F-02.
5. Giữ 12 dòng ngoài F-02 theo owner; không mở rộng sang runtime planned T32.

**Không push/merge trong lượt DO TV2.** PR #38 giữ OPEN.

## 6. Bằng chứng

- `C:\iprm-t23-qac6-evidence\BAO-CAO-T23-QAC-6.md` + `ci-*.log`, `tls-check.txt`, `f02-check.log`, `SHA256SUMS.txt`
- `C:\iprm-t23-qac5-evidence\BAO-CAO-T23-QAC-5.md` (lịch sử FAIL)
- `C:\workspace\iprm-tv3-f02-pre-5d72db1a\{f02,cutoff,oracle,contract-static}.log`
- `C:\workspace\iprm-t22-imp15-9103d73\docs\tv1\v2\kiem-tra\t24-10-doi-chieu.md`; SRS/ma trận
- `42_EVIDENCE_SHA256.txt` cùng thư mục
