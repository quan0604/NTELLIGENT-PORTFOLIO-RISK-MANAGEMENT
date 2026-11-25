# Leader theo dõi roadmap TV1, TV2, TV3

Lập lúc 10:31 ngày 18/11/2026. `main` = `ce7222266c3ab3e061b16cf0fefff84712a8cf93`, remote không đổi so với 10:01.

## Cách dùng bộ prompt

1. Mở **một chat mới cho mỗi TV**. Dán toàn bộ nội dung tệp tương ứng làm tin nhắn đầu tiên:
   - [01_Prompt_DO_TV1.md](01_Prompt_DO_TV1.md)
   - [02_Prompt_DO_TV2.md](02_Prompt_DO_TV2.md)
   - [03_Prompt_DO_TV3.md](03_Prompt_DO_TV3.md)

   Mỗi tệp tự đủ thông tin nên không cần gửi thêm tệp nào khác.
2. Mỗi chat DO soạn **phiếu cho agent**:
   - Phiếu `IMPLEMENT` cho task TV đó phụ trách.
   - Phiếu `QA_TESTER` cho task TV đó kiểm tra chéo.

   Chủ dự án hoặc TV dán từng phiếu vào **một phiên agent mới**. Mỗi phiên agent nhận đúng một phiếu.
3. Agent trả bàn giao hoặc verdict. Dán kết quả đó về chat DO để DO chốt.
4. DO gửi **Báo cáo DO → Leader**. Dán báo cáo đó vào chat Leader này để Leader xác minh và cập nhật bảng dưới.

## Phân biệt hai loại phiếu

| | `IMPLEMENT` | `QA_TESTER` |
|---|---|---|
| Ai soạn | DO chủ task | DO của TV kiểm tra chéo (QA chéo) hoặc DO chủ task (QA nội bộ, tùy chọn) |
| Đầu vào | SHA nền, phạm vi, tiêu chí | SHA ứng viên đã ghim, tiêu chí, đáp án |
| Được làm | Sửa mã, commit, push nhánh task | Chạy, đo, tạo ca, đột biến trên bản sao riêng |
| Không được làm | Merge, push `main`, sửa ngoài phạm vi | Sửa ứng viên, đổi tiêu chí, push |
| Đầu ra | Nhánh, SHA 40 ký tự, delta, lệnh, kết quả, điểm mở | `PASS` / `FAIL` / `BLOCKED` từng tiêu chí, log, bằng chứng, phát hiện |
| Tính cho nghiệm thu | Không | Chỉ tính QA chéo trên đúng SHA |

## Bảng theo dõi theo cổng

Ký hiệu cột Trạng thái: ⏳ đang làm · 🔍 chờ QA · ✅ đạt · ⛔ bị chặn · ○ chưa mở.

| Cổng | Task | Chủ → kiểm tra | Lượt đang mở | SHA ứng viên | QA chéo | Quyết định DO | Vào main | Trạng thái |
|---|---|---|---|---|---|---|---|---|
| G1 | T03 | TV3 → TV2 | Xong | `5c6d226` | T03-QAC-2 PASS | DO TV2 chấp nhận; DO TV3 chấp nhận `5c6d226` (hồ sơ 23, 21:31 ngày 19/11) | ✅ PR #1 → `9b04959` | ✅ |
| G1 | T06 | TV3 → TV2 | Xong | dòng `44939be` (QĐ‑2 chốt 19:13 ngày 19/11) | T06-QAC-1 PASS có ghi chú | DO TV3 chốt, DO TV2 đồng ý | ✅ qua PR #15 → `e98258e` | ✅ |
| G1 | T09 | TV3 → TV2 | Xong | `21705bc` | Đạt | DO TV2 chấp nhận; DO TV3 chấp nhận theo hồ sơ 04 | ✅ PR #13 → `8dd05c8` | ✅ |
| G1 | T08 | TV2 → TV1 | Xong | `cdf95d1`, PR #17 đầu `e99a269` (đồng bộ main) | T08-QAC-1 PASS 7/7 | DO TV2 nghiệm thu | ✅ PR #17 → `37c4643` | ✅ |
| G1 | T07 | TV1 → TV3 | Xong | ghép `6329d61` | T07T10-QAC-2 PASS 5/5 | DO TV1 nghiệm thu (hồ sơ TV1 số 14) | ✅ PR #19 → `b7877ac` | ✅ |
| G2 | T12 | TV3 → TV2 | Xong. T12‑R1 còn mở | `28119ca`, `44939be` | T12-QAC-1 PASS | DO TV3 nghiệm thu (hồ sơ 21) | ✅ PR #14 → `155f603`, PR #15 → `e98258e` | ✅ |
| G2 | T11 | TV2 → TV1 | Xong | `80dc6d1`, PR #18 đầu `93468f4` (đồng bộ main) | T11-QAC-1 PASS; F01 đóng | DO TV2 nghiệm thu | ✅ PR #18 → `9417403` | ✅ |
| G2 | T10 | TV1 → TV3 | Xong | ghép `6329d61` | PASS | DO TV1 nghiệm thu (hồ sơ TV1 số 14) | ✅ PR #19 → `b7877ac` | ✅ |
| G3 | T15 | TV3 → TV2 | Xong | `0c6c39a` | T15-QAC-2 **PASS** có ghi chú | DO TV3 nghiệm thu (hồ sơ 21) | ✅ PR #16 → `491c0c6` | ✅ |
| G3 | T14 | TV2 → TV1 | Xong | `d11e2b9`, PR #20 đầu `98b5d57` | T14-QAC-3b 12/12 | DO TV2 nghiệm thu; DO TV1 chấp nhận QA và 4/4 tệp dùng chung (hồ sơ TV1 số 23, 24) | ✅ PR #20 → `b7bff7f` | ✅ |
| G3 | T13 | TV1 → TV3 | Xong | `d4cefcb` | T13-QAC-1 **PASS** 4/4 | DO TV1 nghiệm thu (hồ sơ TV1 số 32) | ✅ PR #28 → `bd8eaab` | ✅ |
| G4 | T17 | TV2 → TV1 | Mã trên main; tiêu chí 13 a–f PASS trên gói G4 (T16-IMP-3). Chỉ còn chờ T18 PASS | `a920150`, gói `8eee6c1` | T17-QAC-3 PASS; tiêu chí 13 PASS | DO TV1 chấp nhận (hồ sơ TV1 số 24) | ✅ PR #21 | 🔍 chờ T18 |
| G4 | T16 | TV1 → TV3 | Mã trên main. T16-IMP-3 PASS trên gói G4 (2 volume × 14/14). Chờ T16-QAC-2 | `5cfc669`, gói `8eee6c1` | T16-QAC-1 **PASS**; T16-QAC-2 chưa chạy | DO TV1 nghiệm thu ứng viên (hồ sơ TV1 số 34) | ✅ PR #29 → `8eee6c1` | 🔍 chờ T16-QAC-2 |
| G4 | T18 | TV3 → TV2 | Giai đoạn 1 đạt (QAC-1 phần A, phần B 4/4). IMP-5 BLOCKED trên `cda3072` (UI dùng dữ liệu mẫu, thiếu T13); chạy lại trên gói cuối | `8041814` | Phần A, phần B PASS | DO TV3 nghiệm thu giai đoạn 1 (hồ sơ 35). QĐ‑9: engine 6,62 s trên `cda3072` | — | ⏳ chờ gói cuối |
| G5 | T20 | TV2 → TV1 | Gói G4 `8eee6c1` chính thức. **T20-QAC-1 PASS** (hồ sơ TV1 số 40). Còn T20-IMP-6: README, build --no-cache; gói G5 | gói `8eee6c1` (SHA-256 `f73f1aef…`) | T20-QAC-1 PASS: 5/5 healthy, 67/67, 34/34, a–f 24/24 | DO TV1 nghiệm thu QA | ✅ phần tài liệu, công cụ | ⏳ chờ T18 và gói G5 |
| G5 | T21 | TV3 → TV2 | Sau T18 | — | — | — | — | ○ |
| G5 | T19 | TV1 → TV3 | Sau G4 | — | — | — | — | ○ |

**Tỷ lệ tại 14:20 ngày 20/11** (main `8b8e987`): không đổi so với 09:55, 14/21 (66,7%). TV2 đã làm hết phần tự làm được; T17, T20 chờ TV1 (T13 → T16) và TV3 (T18).

**Tỷ lệ tại 09:55 ngày 20/11** (main `63916b8`):

| TV | Hoàn thành trên main |
|---|---:|
| TV1 | 4/7 · T01, T04, T07, T10 (T13, T16, T19 chưa có nhánh) |
| TV2 | 5/7 · T02, T05, T08, T11, T14 (T17 đã vào main, chờ hồ sơ DO TV1; T20 đang làm) |
| TV3 | 5/7 · T03, T06, T09, T12, T15 (T18 chờ T16; T21 sau T18) |
| **Nhóm** | **14/21 · 66,7%** (15/21 có mã trên main) |

**Tỷ lệ tại 23:08 ngày 19/11** (main `9417403`):

| TV | Hoàn thành trên main |
|---|---:|
| TV1 | 2/7 · T01, T04 (T07, T10 chờ PR bản ghép) |
| TV2 | 4/7 · T02, T05, T08, T11 (T14 chờ PR, T17 chờ PR) |
| TV3 | 5/7 · T03, T06, T09, T12, T15 |
| **Nhóm** | **11/21 · 52,4%** |

**Tỷ lệ tại 18:32 ngày 18/11:**

| TV | Có đầu ra | QA chéo đạt, chờ chốt hoặc merge | Hoàn thành trên main |
|---|---:|---:|---:|
| TV1 | 4/7 · 57,1% (T13 mới có phiếu) | 2/7 · T07, T10 | 2/7 · 28,6% |
| TV2 | 6/7 · 85,7% (T14 mới xong hợp đồng, T17 xong giai đoạn 1) | 2/7 · T08, T11 | 2/7 · 28,6% |
| TV3 | 6/7 · 85,7% (T18 mới xong phần chuẩn bị) | 5/7 · T03, T06, T09, T12, T15 | 0/7 · 0% |
| **Nhóm** | **16/21 · 76,2%** | **9/21 · 42,9%** | **4/21 · 19,0%** |

*Tỷ lệ lịch sử:*
**Tỷ lệ tại 10:31:**
- Có đầu ra: 12/21 · 57,1%.
- QA đạt và chờ chốt: 4/21.
- Hoàn thành trên `main`: 4/21 · 19,0%. Theo từng TV: TV1 2/7, TV2 2/7, TV3 0/7.

## Đợt phát đầu tiên

Các lượt dưới đây không trùng nhau và chạy song song được.

| TV | Lượt | Loại | Người làm | Gửi kết quả cho |
|---|---|---|---|---|
| TV1 | T07-QAC-1 + T10-QAC-1 | Yêu cầu QA chéo | DO TV1 | DO TV3 |
| TV1 | T08-QAC-1 + T11-QAC-1 | `QA_TESTER` | Agent QA TV1 | DO TV2 |
| TV2 | T08-QAC-1 + T11-QAC-1 | Yêu cầu QA chéo | DO TV2 | DO TV1 |
| TV2 | T14-IMP-1 | `IMPLEMENT` hợp đồng | Agent TV2 | DO TV2, rồi TV1 QA |
| TV2 | T06-QAC-1 + T12-QAC-1 | `QA_TESTER` | Agent QA TV2 | DO TV3 |
| TV3 | T07-QAC-1 + T10-QAC-1 | `QA_TESTER` | Agent QA TV3 | DO TV1 |
| TV3 | T06-QAC-1 + T12-QAC-1 | Yêu cầu QA chéo | DO TV3 | DO TV2 |
| TV3 | T15-IMP-1 | `IMPLEMENT` | Agent TV3 | DO TV3, rồi TV2 QA |

**Không được phát lại khi chưa có kết quả:** QA trình duyệt T07/T10 trên `e4a39df` đã có verdict lúc 10:16 và được dùng làm QA nội bộ. QA chéo của TV3 là lượt kế tiếp, không phải chạy lại cùng phạm vi.

## Việc Leader làm ở mỗi lượt cập nhật

1. **Kiểm remote.** Chạy `git fetch` và `git ls-remote`, so với bảng. Ghi mọi SHA mới hoặc PR mới.
2. **Khớp bàn giao với SHA.** Báo cáo `IMPLEMENT` phải có SHA 40 ký tự đã có trên remote, và `git diff --stat` khớp phạm vi phiếu. Verdict QA phải nêu đúng SHA ứng viên.
3. **Dùng lại PASS cũ** chỉ khi có lệnh diff chứng minh phần đổi nằm ngoài phạm vi đã kiểm.
4. **Phát hiện giao trùng.** Hai phiếu không được sửa cùng tệp. Backend chỉ có một nhánh tích hợp cho tới khi T11 vào `main`. Không chạy hai QA cùng phạm vi trên cùng SHA.
5. **Kiểm cổng.** Chỉ đánh ✅ khi QA chéo PASS, có quyết định DO và `main` chứa đúng SHA.
6. **Đưa quyết định lên đúng người.** Công thức thuộc DO TV3, hợp đồng thuộc DO TV2, giao diện thuộc DO TV1. Phạm vi, merge và lịch thuộc Chủ dự án.
7. **Báo cáo cho Chủ dự án** gồm thời điểm, `main`, thay đổi, bảng cổng, tỷ lệ, quyết định chờ, rủi ro tiến độ.

## Nhật ký cập nhật

**15:16 ngày 18/11.** `main` vẫn là `ce72222`.

Thay đổi trên remote kể từ 10:31:
- PR #1 lên `fce1c14`.
- Nhánh mới: `tv1/t07-t10-ghep` `6329d61`, `tv2/t17-dong-goi` `937e499`, `tv3/t15-risk-engine` `0c6c39a`, `tv3/t18-doi-chieu` `b8e1ec7`.
- `tv2/hop-dong-t14` đã lên remote ở `ddd1b6a`.

Báo cáo T03-QAC-2 của DO TV2 khớp Git:
- `4cd79cc..fce1c14` có 1 commit, sửa 1 dòng trong `docs/tv3/ban-giao-t03.md`.
- `merge-tree` với `main` thoát 1, chỉ xung đột ở `Ke_hoach_phan_cong/04_Theo_doi_tien_do.md`.

Điểm cần lưu ý:
- (1) Bản ghép T07+T10 có sửa mã ngoài phép ghép. PR #7 và #12 chưa chứa phần sửa này, nên cần chốt đường hợp nhất.
- (2) T17 làm trên nền `main`. Khi nghiệm thu, phải chạy lại trên nền có T08/T11/T14.

**15:19 ngày 18/11.** Remote không đổi so với 15:16 (39 ref). Báo cáo DO TV2 lúc 15:27:
- **T17:** TV2 đồng ý QA chéo trên nền đã có T08/T11/T14. Nếu T11 chưa vào `main`, lượt T17-IMP-2 sẽ merge commit `9b8afa1` vào `tv2/t17-dong-goi`.
- **T14-QAC-1 FAIL** trên `ddd1b6a`, khiến T13 mock bị chặn. DO TV2 chốt F‑01 đến F‑06:
  - F‑01: thêm `largest_position_symbol`, `by_symbol` và `by_sector` vào `concentration`, không lấy ghép từ T11.
  - F‑02: bốn trường hợp `as_of`, dùng chung hàm phân giải với T11.
- **T14-IMP-3** đã soạn phiếu nhưng chưa giao agent.
- **T08/T11-QAC-1** đã soạn phiếu, chờ chủ máy chuyển cho DO TV1.
- **T06/T12-QAC-1** chưa có verdict.

Leader đính chính quy tắc `as_of` trong ba prompt DO:
- Hợp đồng T11 lùi `as_of` về phiên XNYS, không bắt buộc phiên đó có giá.
- Mặc định khi bỏ trống là phiên mới nhất có giá.
- Ba tệp prompt đã sửa, chat DO đang chạy cần được báo lại.

**15:3x ngày 18/11.** DO TV2 đã sửa câu `as_of` ở ba phiếu: T14-IMP-3, T08/T11-QAC-1 và T06/T12 bản đầu.

F‑01 sẽ được ghi thành "quyết định thay thế 9.4" trong T14-IMP-3. Leader đã đối chiếu căn cứ với mã T15: `backend/app/analytics/risk.py` tại `0c6c39a` có `largest_position_symbol` (dòng 50), `by_symbol` và `by_sector` (dòng 53–54), cùng `calculate_concentration` (dòng 169).

Còn chờ: SHA T14-IMP-3 và verdict T06/T12-QAC-1.

**15:48 ngày 18/11.** T14-IMP-3 đã push `tv2/hop-dong-t14` = `52d7fa69d6f273314fac8c8796041ea3ac7ceb6c`, một commit trên `ddd1b6a`. Leader xác minh:
- Commit sửa 5 tệp, tất cả nằm trong `docs/hop-dong` và `docs/tv2`.
- Tracker giống `ce72222`.
- Trong `getRisk.concentration` chỉ có `largest_position_symbol`, chưa có `by_symbol` và `by_sector`. Chữ `by_symbol` trong `openapi.yaml` chỉ là tên một ví dụ của `/allocation`.

Báo cáo của DO TV2 đúng. **IMP-3 chưa đạt F‑01 và F‑02**, vì phần bổ sung của DO đến sau khi agent đã bắt đầu. Bước tiếp theo là T14-IMP-4, chưa giao agent.

Chưa báo TV3 trường mới, theo đề nghị của DO TV2. T13 vẫn bị chặn.

**Bài học điều phối:** phiếu đã giao agent thì không bổ sung giữa chừng. Mọi thay đổi đi vào một lượt mới có mã riêng.

**18:13 ngày 18/11.** T14-IMP-4 đã push: `tv2/hop-dong-t14` = `2cfaf2617f4b83c321176a23b22676d31ccb0aa6`, một commit trên `52d7fa6`. Leader kiểm trên bản `git archive` sạch:
- 8 tệp, toàn bộ trong `docs/hop-dong` và `docs/tv2`. Tracker giống `ce72222`.
- `kiem_tra_mau.py` chạy từ `backend/` theo hướng dẫn trong script: exit 0, báo "24 thao tác, 146 ví dụ nhúng, 108 ví dụ trong mau/, 11 endpoint implemented".
- `kiem_tra_rui_ro_t14.py` exit 0. `tinh_lai_rui_ro_t03.py` exit 0.
- Schema `RiskAnalytics.concentration` có `largest_position`, `cash_weight`, `largest_position_symbol`, `by_symbol`, `by_sector`. Cả 18/18 ví dụ trong `mau/rui-ro.json` có hai trường mới.
- Bàn giao ghi đủ bốn trường hợp `as_of`.

Kiểm âm (cố ý xóa trường để xem script có báo lỗi không) do DO TV2 báo, Leader không chạy lại.

T14 chuyển sang chờ TV1 retest T14-QAC-2. Cần chuyển tin cho DO TV1 và DO TV3. Hiện không có phiên TV1/TV3 nào để nhắn trực tiếp, nên phải qua chủ máy.

**18:15 ngày 18/11.** Remote không đổi, vẫn 39 ref.

DO TV2 báo hai verdict QA chéo, đều do agent QA độc lập trả lúc 15:37:
- T12-QAC-1: **PASS**.
- T06-QAC-1: **PASS có ghi chú**.

Leader kiểm số liệu diff mà TV2 nêu: `git diff --shortstat 05dbcd1 44939be -- backend/app/market_data backend/tests/test_market_data_importer.py` cho 8 tệp, +838 −5, khớp. Log chạy QA thì cả DO TV2 lẫn Leader đều chưa kiểm lại.

**Phát hiện mở:**
- QA-T12-01: cần đặc tả cho trường hợp TWR khi NAV về 0 rồi không phục hồi. DO TV3 làm rõ.
- QA-T06-05: JSON catalog có số nguyên quá dài làm CLI quản trị báo ValueError thô. Hoãn sang T17, ghi vào phiếu T17-IMP-2.

**Hiệu năng T12‑R1:** agent đo 500 giao dịch × 1260 phiên được 7,9 / 8,9 / 8,0 giây, trung vị 8,0 giây (Core Ultra 5 125H, 15,5 GB). TV3 từng báo 19 giây trên máy khác. DO TV2 đề xuất ngưỡng T18 là tối đa 20 giây. DO TV3 chốt.

**Dọn dẹp cho chủ máy:**
- Sáu database QA trên cổng 5433: `t12_qac1_9b8afa1`, `t06_qac1_t2`, `t06_qac1_t3`, `t06_qac1_t3b`, `t06_qac1_t3c_9b8afa1`, `t12_qac1_t4b_9b8afa1`.
- Các worktree `C:\iprm-t12-*` và `C:\iprm-t06-qa-05dbcd1`.

**18:40 ngày 18/11 · Chủ dự án duyệt phương án TV2 làm trục chính.**
- Chuỗi của TV2: chốt T08/T11 → T14 phần chạy thật → T17-IMP-2/3 → T20.
- TV1 chỉ gỡ chặn: kiểm chéo T14-QAC-3 và T17-QAC-1, T13 mock, T16.
- TV3 chỉ gỡ chặn: QĐ‑2, nghiệm thu T12 và T15, chuẩn bị PR, T18 sau khi có bộ SHA được ghim.

Lệnh và tin nằm ở [04_Lenh_truc_chinh_TV2_va_go_chan.md](04_Lenh_truc_chinh_TV2_va_go_chan.md). Lúc 18:40 phiên TV2 không chạy nên không nhắn trực tiếp được. Cả ba tin cần chủ máy dán vào chat.

Kết quả ghép thử, đều không xung đột:
- `9b8afa1` + `0c6c39a`
- kết quả trên + `2cfaf26`
- `937e499` + `9b8afa1`

Phương án này chưa duyệt QĐ‑3, QĐ‑7, QĐ‑8 và L2.

**19:21 ngày 18/11 · Chủ dự án duyệt QĐ‑3, QĐ‑7, QĐ‑8, L2.**

Leader mô phỏng chuỗi merge. Kết quả: merge riêng `5dfd0ac` (T06 tích hợp) xung đột 5 tệp trong `market_data`. Thứ tự điều chỉnh **QĐ‑3a** bỏ PR riêng của `5dfd0ac`, đưa nhánh này vào `main` qua PR T11:

#1 → T09 → T12 → adapter → T08 → T11 → bản ghép T07/T10

Với thứ tự này, xung đột chỉ còn ở tracker (bước PR #1 và bước T11), và cây kết quả khớp T11 cùng bản ghép. QĐ‑3a đã được Chủ dự án xác nhận.

Trình tự và tin cho ba DO: [05_Trinh_tu_merge_G1_G2.md](05_Trinh_tu_merge_G1_G2.md).

**09:28 ngày 19/11.** `main` vẫn là `ce72222`. Remote có 40 ref.

TV2 tiến xa trong đêm, theo hồ sơ DO TV2 ở `youthful-villani-adf672/Dieu_phoi_2026-11-18/TV2_DO2_01…17`:
- T08 và T11 đã được nghiệm thu.
- T11-IMP-doc: `80dc6d1`. F01 còn chờ TV1 xác nhận.
- T14 runtime `tv2/t14-api-rui-ro` = `d11e2b9`. Nhánh đã gồm IMP-5, IMP-6, IMP-7 và bản ghép frontend `6329d61`. Còn chờ T14-QAC-3 của TV1.
- T17 `tv2/t17-dong-goi` = `7626d69`. Nhánh chứa `d11e2b9`, migration `0005_login_attempts`. Còn chờ T17-QAC-1 của TV1.

Leader đã kiểm quan hệ tổ tiên của các SHA trên.

Chủ dự án chốt thứ tự giai đoạn: TV2 → TV1 → TV3 → chốt G5. Prompt cho DO TV1 nằm ở [07_Prompt_DO_TV1.md](07_Prompt_DO_TV1.md). Trong giai đoạn A, TV1 chỉ làm A1 (F01), A2 (T14-QAC-3) và A3 (T17-QAC-1). Phiếu T13 cũ dựng trên `6329d61` đã lỗi thời. T13 mới sẽ lấy nền là SHA T14 đã được nghiệm thu.

**17:55 ngày 19/11.** `main` vẫn là `ce72222`. T17 = `a920150`, đã kiểm: chứa `cdf95d1`, `80dc6d1`, `d11e2b9`, `7626d69`, `8092e64`.

**F01:** Leader tự kiểm `80dc6d1` trên bản sạch. Diff ngoài thư mục docs rỗng. `kiem_tra_mau.py` báo 24/145/82/21, thoát 0. Chờ DO TV1 ghi đóng.

**T14 và T17:** DO TV2 tự giao ba lượt QA, mỗi lượt do một agent độc lập chạy:
- T14-QAC-3b: 12/12 PASS.
- T17-QAC-1b: FAIL tiêu chí 8 (tải), tiêu chí 13 BLOCKED.
- T17-QAC-2: QA chấm FAIL tiêu chí 4 và 8, DO TV2 đảo thành PASS.

Leader ghi các lượt này là **QA nội bộ**, vì chưa phải QA chéo của TV1. Leader đề xuất DO TV1 chạy T14-QAC-4 (rút gọn) trên `d11e2b9` và T17-QAC-3 trên `a920150`. Lượt T17-QAC-3 đo lại tiêu chí 8 theo phương pháp chốt trước. Tiêu chí 13 chuyển sang T16. T18 giai đoạn 1 ghim vào `a920150`.

**TV1 và TV3:** không có hoạt động mới từ chiều 18/11. Đây là điểm nghẽn chính, vì TV2 chỉ còn chờ hai bên này. Tin gửi ba DO nằm ở [08_Dieu_phoi_19-11_T14_T17.md](08_Dieu_phoi_19-11_T14_T17.md).

**Hoãn sang T20-IMP-1 (mức Thấp):**
- `/health` và `/auth/me` chậm khi có nhiều đăng nhập sai.
- Đăng ký (register) chưa giới hạn băm mật khẩu đồng thời.
- Tên image trong compose đặt cứng.
- Ca kiểm âm `[inactive]` chưa rõ nguyên nhân.

**18:40 ngày 19/11.** Remote không đổi so với 17:55.

**T17-QAC-3 trên `a920150`:** tiêu chí 8 **PASS**, median d_k = −0,03%. Giao thức đo do DO TV1 chốt trước, agent độc lập thực hiện. Hồi quy: `demo-flow` 67/67, bảo mật 34/34. Còn chờ DO TV1 ghi chấp nhận.

**Quyết định của DO TV1** (Leader biết qua hồ sơ TV2_DO2_24, chưa thấy hồ sơ của chính TV1):
- Chấp nhận T14-QAC-3b 12/12.
- Chấp nhận giải thích của tiêu chí 4.
- Giữ FAIL tiêu chí 8 cho đến khi đo lại.

Vì DO TV1 đã chấp nhận T14-QAC-3b, Leader thu hồi đề xuất chạy T14-QAC-4.

**Mở giai đoạn B ngay khi DO TV1 chấp nhận T17-QAC-3.** Không chờ DO TV3 nghiệm thu T15.
- T13 lấy nền `d11e2b9`.
- T16 lấy nền `a920150`.

Tin gửi DO TV1 và DO TV2 nằm ở [09_Dieu_phoi_19-11_T17QAC3_mo_giai_doan_B.md](09_Dieu_phoi_19-11_T17QAC3_mo_giai_doan_B.md).

**18:45 ngày 19/11.** Đã soạn prompt cho DO TV3: [10_Prompt_DO_TV3.md](10_Prompt_DO_TV3.md).

**Ưu tiên gỡ chặn**, làm theo thứ tự:
1. QĐ‑2.
2. Nghiệm thu T12 và T15.
3. Đồng bộ tracker cho PR #1.
4. Chuỗi PR T09 → T12 → adapter.

**Quy tắc mới:** không thêm commit vào bốn nhánh `tv3/t09`, `tv3/t12`, adapter và `tv3/t15` trước khi các PR này vào `main`. Bốn nhánh đó đã là tổ tiên của T11, T14 và T17. Hai mục F6, F9 dồn vào một PR tài liệu chạy sau G2, hoặc gộp vào T21.

**Đề xuất thứ tự G3:** T15 → T14 → T13. Leader đã mô phỏng: `0c6c39a` ghép không xung đột lên kết quả của chuỗi G1/G2. Thứ tự này sẽ trình Chủ dự án duyệt sau khi G2 xong.

**19:28 ngày 19/11, giờ máy.** DO TV2 đã mở thay TV3 các PR sau: #13 T09 `21705bc`, #14 T12 `28119ca`, #15 adapter `44939be`, #16 T15 `0c6c39a`.

Kết quả mô phỏng chuỗi #1 → #13 → #14 → #15 → #16 → T08 → T11 `80dc6d1` → ghép:
- Xung đột tracker chỉ còn ở PR #1 và T11.
- `frontend/` khớp `6329d61`.
- `backend/` cùng `docs/hop-dong/` khớp kết quả ghép `80dc6d1` + `0c6c39a`.

Quyết định của DO TV3 (hồ sơ 21):
- QĐ‑2 đã chốt.
- Nghiệm thu T12 `28119ca`.
- Nghiệm thu T15 `0c6c39a`.
- T09 được chấp nhận theo hồ sơ 04.

Hai việc chờ Chủ dự án quyết:
- **QĐ‑3b:** chèn PR #16 ngay sau #15.
- Cho phép agent của TV2 chạy phiếu 18 để đẩy commit đồng bộ tracker lên `tv3/t03-quy-uoc-tinh`. Lý do: TV3 hiện không có quyền repo.

Tin gửi các bên: [11_Dieu_phoi_19-11_chuoi_PR_13_16.md](11_Dieu_phoi_19-11_chuoi_PR_13_16.md).

**Ngày 19/11, sau 19:30:** Chủ dự án duyệt hai việc:
- **QĐ‑3b:** thứ tự merge là #1 → #13 → #14 → #15 → #16 → T08 → T11 → bản ghép T07/T10 → PR chốt tracker → QA hồi quy.
- Cho agent của TV2 chạy phiếu 18, tức là đẩy lượt đồng bộ tracker lên nhánh `tv3/t03-quy-uoc-tinh`. DO TV3 vẫn là chủ của PR #1.

**Ngày 19/11, 21:20 (đồng hồ máy, UTC+07; giờ trong tin DO TV2 lúc này khớp đồng hồ máy):** DO TV2 báo phiếu 18 xong. Leader đã xác minh trên remote:
- `tv3/t03-quy-uoc-tinh` = `refs/pull/1/head` = `5c6d22666366437313d7c16273e5e788f104bd15`. Cha 1 là `fce1c14`, cha 2 là `ce72222`. `main` vẫn ở `ce72222`.
- Tracker của `5c6d226` giống hệt `main`.
- `diff ce72222..5c6d226` giống hệt diff gốc của T03 (`6d7d92d..fce1c14`, không tính tracker). PR #1 chỉ đưa vào `main` đúng phần T03.
- `diff fce1c14..5c6d226` (không tính tracker) giống hệt `6d7d92d..ce72222`: 21 tệp, đều là phần `main` đã có. `backend/` và `docs/tv3/` không đổi, nên kết quả QA nội dung T03 vẫn dùng được.
- `merge-tree origin/main 5c6d226` thoát 0.
- Mô phỏng lại chuỗi với #1 = `5c6d226`: #1, #13, #14, #15, #16, T08 (`cdf95d1`) đều ghép sạch. T11 `80dc6d1` vẫn xung đột ở tracker như dự kiến. Bản ghép `6329d61` ghép sạch. Cây cuối: `frontend` = `6329d61`; `backend` + `docs/hop-dong` = ghép(`80dc6d1`, `0c6c39a`).
- #13–#16 không đổi SHA.
- Leader chưa xác minh: thân PR, bình luận và CI trên GitHub (repo private, phiên Leader không đăng nhập `gh`).
- Còn chờ: DO TV3 chấp nhận SHA `5c6d226`, sau đó Chủ dự án merge PR #1.

**Ngày 19/11, 21:24:** Chủ dự án quyết định **merge PR #1 ngay**, không chờ DO TV3. DO TV3 sẽ ghi chấp nhận SHA `5c6d226` sau. Lúc 21:24, `main` vẫn ở `ce72222`, chưa merge. Chủ dự án merge trên GitHub bằng merge commit.

**Ngày 19/11, 23:08:** `main` = `94174034`. Bảy PR #1, #13–#18 đã vào `main` theo QĐ‑3b. T03, T06, T08, T09, T11, T12, T15 hoàn thành, nhóm đạt 11/21.
- DO TV2 hỏi thứ tự bản ghép T07/T10, T14 và T17. Leader đề xuất QĐ‑3c, phương án (A): bản ghép → T14 → T17 → PR chốt tracker → QA hồi quy. Chi tiết và tin gửi các bên ở [13_Dieu_phoi_19-11_thu_tu_ghep_T14_T17.md](13_Dieu_phoi_19-11_thu_tu_ghep_T14_T17.md).
- Dòng T08 trên tracker `main` đã cũ. PR chốt tracker sẽ sửa.
- **23:15:** Chủ dự án duyệt QĐ‑3c (A) và giao agent TV2 mở PR bản ghép. Leader gửi lệnh cho DO TV2; tin cho DO TV1 chờ chủ máy dán sang Codex.

**Ngày 20/11, 09:55:** `main` = `63916b8`. Đã merge thêm #19 bản ghép T07/T10 (`b7877ac`), #20 T14 (`b7bff7f`), #21 T17 (`56666f5`) và #22 chốt tracker (`63916b8`). Leader xác minh:
- Cây #20 giống hệt ghép(`c75cfdf`, `b7877ac`).
- Cây #21 giống hệt ghép(`a920150`, `b7bff7f`).
- #22 chỉ đổi tracker (11 hàng).
- Lệch điều kiện QĐ‑3c: #20 vào `main` trước khi DO TV1 chấp nhận 4 tệp frontend dùng chung; #21 vào trước khi có hồ sơ DO TV1 chấp nhận T17-QAC-3. Cần DO TV1 ghi bù hồ sơ. Nếu DO TV1 không chấp nhận, sửa bằng PR mới, không revert.
- Hồ sơ TV1 vẫn dừng ở số 22 (18/11, 18:31). Trên remote chưa có nhánh T13, T16. **TV1 giờ là đường găng:** T13 → T16 → T18 → T19, T20, T21.
- Chi tiết ở [14_Dieu_phoi_20-11_main_63916b8.md](14_Dieu_phoi_20-11_main_63916b8.md).

**Ngày 20/11, 14:20:** `main` = `8b8e987` (thêm PR #23–#27 của TV2, chỉ tài liệu, script seed và công cụ đóng gói). Leader xác minh:
- Mã ứng dụng (`backend/app`, `backend/alembic`, `frontend/src`) không đổi so với `a920150`.
- Cây `main` bằng đầu PR #27.
- SHA-256 của gói tạm khớp `SHA256SUMS`.

Hồ sơ mới:
- TV1 số 23–26: ghi bù chấp nhận T14 (4 tệp dùng chung) và T17-QAC-3; phiếu T16-IMP-1; T20-QAC-1 BLOCKED.
- TV3 số 24–26: rà tracker; T18 giai đoạn 1 nền `63916b8` chờ Chủ dự án cho mở sớm; chốt QĐ‑9 và QA-T12-01.

Tin Leader 09:55 (tệp 14) **chưa gửi** vì lệnh gửi bị ngắt, và nay phần lớn đã lỗi thời. Đánh giá mới ở [15_Dieu_phoi_20-11_TV2_xong_phan_tu_lam.md](15_Dieu_phoi_20-11_TV2_xong_phan_tu_lam.md).

**Ngày 20/11, 14:30:** Chủ dự án yêu cầu TV1 và TV3 bắt đầu triển khai phần còn lại. Leader ghi việc này là **cho TV3 mở sớm T18-IMP-3**. Đã soạn hai prompt DO tự đủ:
- [16_Prompt_DO_TV1_giai_doan_B_den_G5.md](16_Prompt_DO_TV1_giai_doan_B_den_G5.md): T13-IMP-2 và T16-IMP-1 phát ngay trên nền `8b8e987`; T20-QAC-1 chạy trên gói cuối; T19 viết nháp.
- [17_Prompt_DO_TV3_giai_doan_C_den_G5.md](17_Prompt_DO_TV3_giai_doan_C_den_G5.md): T18-IMP-3 phát ngay (merge `8b8e987`); IMP-4; bàn giao giai đoạn 1 cho TV2; kiểm chéo T13, T16, T19; T21 viết nháp.

Hai prompt này thay `07_…` và `10_…`. Tin ở mục 5–6 của tệp 15 nằm gọn trong hai prompt mới.

**Ngày 20/11, 21:40:** T13 ở `d4cefcb`, T16 ở `5cfc669`. QA chéo của TV3 PASS cả hai; Leader đã đọc trực tiếp hai biên bản. Mô phỏng T13 → T16 vào `main`: cây sau mỗi bước trùng cây đã QA, nên không cần kiểm bổ sung. Chưa có PR. Hồ sơ gốc của DO TV1 nghiệm thu hai task này chưa có trên máy. Nguồn gói cuối sẽ là merge commit PR T16, cây `d12c39ab…`. Chi tiết ở [18_Dieu_phoi_20-11_tich_hop_T13_T16_goi_cuoi.md](18_Dieu_phoi_20-11_tich_hop_T13_T16_goi_cuoi.md). **21:45:** Chủ dự án giao agent TV2 mở PR T13 và T16. Leader đã gửi lệnh cho DO TV2. **22:05:** Leader xác minh PR #28 có đầu `d4cefcb` (11 tệp) và PR #29 có đầu `5cfc669` (4 commit, 31 tệp); GitHub báo không xung đột (theo DO TV2, hồ sơ TV2_DO2_96). `main` vẫn ở `8b8e987`. Hồ sơ DO TV1 vẫn dừng ở số 31.

**Ngày 20/11, 22:20:** DO TV1 đã ghi hồ sơ nghiệm thu T13 (số 32) và T16 (số 34) lúc 22:10, nên điều kiện merge #28 và #29 đã đủ. Tiến độ TV3: 5/7 task trên `main`. T18 giai đoạn 1 đạt (IMP-3, IMP-4, QAC-1 phần A và B). T18-IMP-5 BLOCKED trên `cda3072`, chờ gói cuối. TV3 đã kiểm chéo T13 và T16 (đều PASS) nhưng chưa ghi verdict thành tệp trong thư mục hồ sơ. T21 chưa bắt đầu. Prompt DO TV3 mới: [19_Prompt_DO_TV3_tiep_tuc_T18_gd2_T21.md](19_Prompt_DO_TV3_tiep_tuc_T18_gd2_T21.md).

**Ngày 20/11, 22:35:** `main` = `8eee6c1`. PR #28 và #29 do DO TV2 merge theo lệnh trực tiếp của Chủ dự án. Leader xác minh cây sau từng bước trùng cây đã QA. **SHA tích hợp cho gói cuối G4 = `8eee6c142d688fad0991d1be9f4cdbed46e45aee`, Leader đã xác nhận.** DO TV2 đã tính trước một ZIP từ SHA này (SHA-256 `f73f1aef…`), nhưng chưa phải gói chính thức. Nhóm hoàn thành **15/21 (71,4%)**: T01–T15. T16 và T17 có mã trên `main`, còn chờ kiểm trên gói. Việc chưa gộp: T18, T19, T20 (gói và QAC), T21, PR chốt tracker. Nhánh cũ `tv3/t06-du-lieu-gia-lich-su` (`05dbcd1`) bị QĐ‑2 thay thế, chưa xoá. Prompt DO TV1 mới: [20_Prompt_DO_TV1_tiep_tuc_goi_cuoi_T19.md](20_Prompt_DO_TV1_tiep_tuc_goi_cuoi_T19.md).

**Ngày 21/11, 08:30:** Leader xác nhận **gói G4 chính thức** là `iprm-submission-8eee6c1.zip`: SHA-256 `f73f1aef…77ed`, manifest `6cb52dde…6e0b`, VERSION `8eee6c1`. Nội dung gói giống `git archive`, chỉ loại `Ke_hoach_phan_cong/` và `.github/`. T16-IMP-3 PASS trên gói này; tiêu chí 13 a–f của T17 PASS. Leader đã gửi lệnh cho DO TV2. Tin cho DO TV1 và DO TV3 nằm ở [21_Xac_nhan_goi_G4_8eee6c1.md](21_Xac_nhan_goi_G4_8eee6c1.md).

**Ngày 21/11, 08:45:** DO TV1 nghiệm thu T20-QAC-1 PASS trên gói G4 (hồ sơ TV1 số 40). Còn hai ghi chú, giao cho T20-IMP-6 làm khi chuẩn bị gói G5:
- README còn ghi chưa có giao diện Rủi ro.
- Build `--no-cache` chưa xác nhận được vì máy bị timeout khi tải từ PyPI.

Leader đã gửi DO TV2. Còn lại của G4: T16-QAC-2 (TV3), T18-IMP-5 lượt 2 (TV3), rồi T18-QAC-1 giai đoạn 2 (TV2). Khi xong, đóng T16, T17, T18.

**Ngày 21/11, 09:00:** DO TV1 nghiệm thu kỹ thuật T16-IMP-4 tại `303e48d` (hồ sơ TV1 số 44). Nhánh `tv1/t16-bao-tri` mới ở máy cục bộ, sửa 4 tệp của TV1. Leader đề xuất ba bước, chi tiết ở [22_T16-IMP-4_moc_push_PR.md](22_T16-IMP-4_moc_push_PR.md):
- Push nhánh ngay, chưa mở PR.
- TV3 làm T16-QAC-3 rút gọn sau các lượt G4.
- Mở PR sau khi G4 đóng.

**09:05:** Chủ dự án duyệt. Leader đã push `tv1/t16-bao-tri` @ `303e48d` lên remote (nhánh mới, không force, chưa mở PR).

**Ngày 21/11, 12:40 · theo dõi TV2:** `main` vẫn ở `8eee6c1`.
- **TV2:** 5/7 task trên `main`.
  - T17 đã đủ QAC-3 và tiêu chí 13. T18 được DO TV3 nghiệm thu (hồ sơ TV3 số 50), nhưng DO TV2 chưa ghi verdict T18-QAC-1 giai đoạn 2, nên T17 chưa đóng.
  - T20: G4 khoá, QAC-1 PASS. Còn T20-IMP-6 và G5.
  - Kiểm T21-QAC-1 đang chạy.
  - Ref T21 trên remote là `c53b20f`, sau SHA DO TV3 chốt (`ddd0acd`).
- **TV1:** T16-QAC-2 chưa có verdict. T19 bản xuất dự thảo đạt (hồ sơ 49).
- **TV3:** T18 PASS (hồ sơ 50). T21 đang được kiểm chéo.
- Prompt kế thừa DO TV2: [23_Prompt_ke_thua_DO_TV2_G5.md](23_Prompt_ke_thua_DO_TV2_G5.md).

**Ngày 21/11, 13:30:** Biên bản TV3 số 55 ghi T16-QAC-2 BLOCKED: phiên Codex bị WSL từ chối, phần kiểm gói vẫn PASS. Theo yêu cầu Chủ dự án, Leader mở phiên Claude riêng `t16-qac2` (local_656e8c8b…, cwd `C:\QA`) trên máy có WSL và Docker Compose v2.40.3, làm QA_TESTER độc lập của TV3. Phiên này dựng project `iprm-t16-qac2` từ ZIP G4, chạy 14 ca, ghi biên bản `C:\iprm-t16-qac2-out\BIEN_BAN_T16-QAC-2.md`.

**Ngày 21/11, 14:30 · tổng hợp toàn dự án:**
- **18/21 task đã nghiệm thu** (T01–T18). 17 task đã có trên `main`. T18 chưa có PR.
- **Còn lại:** T19 (TV1), T20 (TV2), T21 (TV3).
- **T16-QAC-2 PASS 14/14** trên gói G4. Lượt chạy trong phiên `t16-qac2`; hướng dẫn sử dụng PASS có điều kiện; phát hiện QAC2-F1/F2/F3, F4, O1/O2.
- **T17:** DO TV2 đã đóng (`TV2_DO2_102`).
- **T21:** nhánh vẫn nhận commit sau khi đã ghim SHA (remote `326265d`).
- **Mô phỏng thứ tự T18 → T16-IMP-4 → T21 → T19:** ghép sạch. Mã ứng dụng chỉ khác G4 một dòng định dạng.

Tài liệu bàn giao cho Leader mới: [24_Ban_giao_Leader_moi_2026-11-21.md](24_Ban_giao_Leader_moi_2026-11-21.md). Các tin chờ gửi: [25_Tin_T16-QAC-2_va_chot_SHA_T21.md](25_Tin_T16-QAC-2_va_chot_SHA_T21.md).

**Ngày 22/11 · chuyển sang v2:**
- Đã mở PR #37 (`docs: bộ tài liệu triển khai IPRM v2`).
  - Nhánh `claude/portfolio-risk-handover-f25462`, đầu `13db8e0`, nền `main` `d2926da`.
  - Chỉ thêm 11 tệp `Ke_hoach_v2/`.
  - GitHub báo MERGEABLE, không có CI.
- Prompt cho Leader v2 kế thừa: [28_Prompt_Leader_ke_thua_v2.md](28_Prompt_Leader_ke_thua_v2.md).

**Ngày 25/11, 09:45 · chuyển sang làm tuần tự theo TV:** Chủ dự án cho từng TV làm hết chặng của mình rồi mới gộp vào `main`. TV2 đi trước, làm toàn bộ backend v2.
- Leader đưa ra LĐ-V2-05: trong chặng tuần tự, TV2 viết luôn phần engine theo đặc tả và fixture T24. DO TV3 vẫn quyết các câu hỏi về công thức. TV3 nghiệm thu engine ở chặng của mình.
- Chặng TV2 gồm các lượt B0 (đóng V1 backend: T23-IMP-9, T24, PR #38) đến B5.
- Prompt: [30_Prompt_DO_TV2_chang_backend_v2.md](30_Prompt_DO_TV2_chang_backend_v2.md).
- Lúc 09:35, `main` vẫn ở `f72e384`. Remote không đổi so với 23:15 ngày 24/11.

**Ngày 25/11 · LĐ-V2-06 (FX-5 phẳng):** DO TV2 đã nhận lệnh chặng backend và ghi hồ sơ 43–52. Đầu PR #38 hiện là `f1daf56` (mốc hợp đồng V1, CI 45552344380 PASS 3/3). T24 giữ `86d91de`. T24-QAC-4 đạt 16/17, vướng IP-13.
- Leader chốt: cấp response của FX-5 phẳng đủ 25 quan sát là `ok/null`, cấp chỉ số giữ `beta` và IR `undefined/zero_variance`, TE `0.00000000/ok`. Không thêm `partial` vào enum. Chi tiết: [31_Phan_quyet_LD-V2-06_FX5_phang.md](31_Phan_quyet_LD-V2-06_FX5_phang.md).
- Việc tiếp: T24-IMP-6 (TV3, đồng bộ oracle, answers, ghi chú) → T23-IMP-11 (TV2, chỉ sửa `fx-examples-map.md`, đưa vào nhánh PR #38) → T24-QAC-5 (chỉ IP-13) → merge T24 → #38 → PR tracker.
- **T24-IMP-6 xong cục bộ (Leader đã kiểm):** nhánh `tv3/t24-imp6-fx5-response-status`, SHA `8c83e275ad7271bc10da5ac00c3a24786eaf2888`, cha `86d91de`, tree `4f2d761cc1de52a849f8c09cc5abf99482afc2a0`. Diff 6 tệp (+22/−20), chỉ nhãn ca phẳng, giá trị và hash manifest. Oracle FX-1…7 và hash PASS trong bản xuất sạch từ `git archive`. Chưa push, chưa chạy lại demo-flow 67/67 (phiên báo; không đụng backend/frontend). Chờ lệnh push.
- **B0 · T24-QAC-5 PASS (hồ sơ 55 của DO TV2, Leader đã kiểm Git):** T23-IMP-11 = `0d79bd8819c5718342ca48575459c76bddbb218b`, tree `461e38240a0fd8c34ab188ea43e167dcbbfdb220`, đầu PR #38. Diff so với `f1daf56` đúng 1 tệp `docs/hop-dong/fx-examples-map.md` (+2/−2), dòng FX-5 phẳng `ok/null/25`, tiêu đề dẫn T24-IMP-6 `8c83e27`. CI T23 run 45558563684 PASS 3/3, FX-0 67/67 (số liệu của DO TV2, Leader chưa mở log). Verdict tích hợp PASS: 16 điểm kế thừa QAC-4 + IP-13 PASS trên cặp mới. QAC-4 FAIL giữ theo cặp cũ.
- Tiếp theo (chờ lệnh Chủ dự án): công bố đúng `8c83e27` lên `origin/tv3/t24-imp6-fx5-response-status`, mở PR T24 → main, lấy CI; rồi merge T24 → #38 → PR tracker. Hiện `8c83e27` mới ở máy, chưa có trên remote.
- **PR #39 (T24) mở lúc 25/11 chiều:** head `8c83e275ad7271bc10da5ac00c3a24786eaf2888`, base `main` = `f72e384`, 18 tệp (+3391/−12), CLEAN và MERGEABLE (Leader kiểm bằng `gh`). Không có run CI vì `main` chưa có workflow `ci.yml`, tệp này đến từ PR #38. Diff không chạm `backend/app`, `frontend`, `deploy`, `.github`. Mô phỏng `git merge-tree` giữa #39 và #38 không xung đột (tree `cc5cdee`). Căn cứ nghiệm thu T24: T24-QAC-5 PASS, verdict tích hợp hồ sơ 55, oracle FX-1…7 và hash PASS trên bản xuất sạch từ `git archive`. Chờ lệnh merge theo thứ tự #39 → #38 → PR tracker.
- **PR #39 đã merge (25/11, theo lệnh Chủ dự án "Merge #39 ngay"):** merge commit `65949496b528482400bf0d3ff9c7ef647104e0a7`, cha `f72e384` và `8c83e27`, dùng `--match-head-commit`. Tree của `main` = `4f2d761cc1de52a849f8c09cc5abf99482afc2a0` = tree của `8c83e27` (khớp). Kế tiếp: kiểm #38 trên nền `main` mới rồi chờ lệnh merge #38.
- **Kiểm PR #38 trên `main` mới (`6594949`):** head `0d79bd8819c5718342ca48575459c76bddbb218b`, base GitHub vẫn ghi `f72e384`, CLEAN và MERGEABLE, 19 tệp (+11932/−2869). Ba check SUCCESS (Backend/hợp đồng/FX-0 tĩnh, Frontend, FX-0 demo-flow 67/67), run 45558563684, chạy trên nền trước #39. Không tệp nào trùng với #39; `ci.yml` chỉ gọi `docs/tv3/t18/oracle.py`, không đọc `docs/tv3/v2`, nên kết quả CI vẫn có giá trị. `git merge-tree` ghép `main` mới với #38 không xung đột (tree `cc5cdee`). PR #38 có thay đổi mã chạy: `backend/app/worker.py` (mới), `cli.py`, `main.py`, `market_data/twelvedata.py`, `pyproject.toml`, `uv.lock`, hai test OpenAPI, `deploy/demo-flow.ps1`, cộng `ci.yml`. Chờ lệnh merge #38.
- **PR #38 đã merge (25/11, lệnh Chủ dự án "Merge #38 ngay"):** merge commit `d512f528922ffebb7a85f17ed7b1df6cecba622f`, cha `6594949` và `0d79bd8`, dùng `--match-head-commit`. Tree của `main` = `cc5cdeef0ba784e486be902a4af6f6d80d429e97`, khớp tree mô phỏng trước khi merge. CI push đầu tiên trên `main`: run 45561735836, lúc ghi đang queued. **Hai PR hợp đồng đã vào `main`; B0 còn PR tracker backend và 4 mục MT.**
- **Task kế tiếp cho DO TV2 soạn xong:** [32_Task_DO_TV2_dong_B0_va_mo_B1.md](32_Task_DO_TV2_dong_B0_va_mo_B1.md). Gồm đóng B0 (theo dõi CI `main`, PR tracker), LĐ-V2-07 (mở B1 song song khi CI `main` xanh), LĐ-V2-08 (căn cứ nghiệm thu T24) và phiếu `V2B1-IMP-1` cho B1. Chưa gửi.
- **Dọn ổ C:** Chủ dự án nhờ soạn task cho agent phụ. Khảo sát chỉ đọc: 307 thư mục khớp `iprm-*` ở gốc `C:\` (154 có `.git`), ≈40 ở `C:\workspace\`, ≈20 ở `C:\QA\`, 77 nhánh cục bộ, `C:\iprm-tv1` là junction. Task: [33_Task_agent_don_dep_o_C.md](33_Task_agent_don_dep_o_C.md): kiểm kê chỉ đọc → phân loại K/E/W/N/T/D/S/U → dừng chờ Chủ dự án duyệt từng nhóm → nén bằng chứng, gỡ worktree, xóa rác. Chưa gửi, chưa xóa gì.
- **25/11 chiều · CI `main` xanh:** run 45561735836 (push, `d512f52`) completed success. DO TV2 đã mở PR #40 `tv2/v2-b0-tracker` (head `4486143612a617ebaacdf2bb999b6b61f90433ce`, tracker T23/T24 và manifest hợp đồng V1). Agent dọn dẹp thấy stack `iprm-v2b1-impl-pg` đang chạy, nghĩa là B1 đã bắt đầu. Leader chưa kiểm PR #40.
- **Dọn ổ C: kiểm kê xong (phiên `don-dep-o-c`, chỉ đọc):** 400 mục, 18,5 GB. K 29, E 137 (4,05 GB), W 122 (8,68 GB), T 41 (17 MB), N 31 nhánh, D 3 container migrate, S 62 tệp mật, U 70 (4,46 GB). Leader kiểm CSV: mọi W sạch và HEAD trên remote, không có W nào thuộc K. Khuyến nghị duyệt theo vòng: vòng 1 gồm N, T, D và W của T03–T15 (89 mục, 6,75 GB); hoãn 33 W của T16–T24, G5 và `C:\workspace` (1,72 GB) vì còn stack Docker đang chạy và DO TV2 còn dùng. Chờ Chủ dự án duyệt.
- **B1 giữa chừng (agent IMPLEMENT TV2 báo):** commit `43207460a86a3cdc337d12d1fa265196521400ba` trên `tv2/v2-b1-thi-truong-vn-da-tien-te`, nền `d512f52`. Báo pytest 1133 passed (baseline 1108), oracle FX-1…7 PASS, `kiem_tra_mau` 54/54, chưa chạy demo-flow. Leader chưa kiểm. Phán quyết [34](34_Phan_quyet_B1_LD-V2-09_10_11.md): LĐ-V2-09 (`amount` là tiền nguồn, test dịch từ fixture; fixture FX-3 ghi theo tiền đích, kinh tế giống hệt), LĐ-V2-10 (đổi `x-status` trong PR B1 là siêu dữ liệu, không phải đổi hợp đồng), LĐ-V2-11 (422 `ambiguous_symbol` bắt buộc ở B1, rà mọi chỗ tìm asset theo symbol).
- Còn nợ Leader: xác nhận MT-06-04, MT-06-09, MT-06-10, MT-09-01 (hồ sơ 51). Ghi chú N-4 chuyển vào B2.

## Quyết định đang chờ

| Mã | Nội dung | Người chốt | Đề xuất |
|---|---|---|---|
| QĐ‑1 | Chấp nhận fixture DEMO/AAA của QA T10 | DO TV1 | Chấp nhận, TV3 chạy thêm gói fixture TV2 |
| QĐ‑2 | Chọn bản T06 (**DO TV3 đã chốt 19:13 ngày 19/11**) | DO TV3, TV2 đồng ý | Chọn dòng trong `44939be`, `05dbcd1` bị thay thế. **DO TV2 đã đồng ý lúc 18:30**, còn chờ DO TV3 |
| QĐ‑9 | Ngưỡng hiệu năng T18 cho 500 giao dịch × 1260 phiên | DO TV3 | **Đã chốt (hồ sơ TV3 số 25):** trung vị ≤ 20,0 giây, 1 lượt làm nóng và ≥ 3 lượt đo |
| QĐ‑3 | Thứ tự merge | Chủ dự án | **Đã duyệt 19:2x.** QĐ‑3a (bỏ PR riêng `5dfd0ac`, T06 tích hợp vào qua PR T11) **đã xác nhận** |
| QĐ‑3c | Thứ tự sau T11: bản ghép T07/T10 → T14 (gồm hợp đồng `2cfaf26`) → T17 → PR chốt tracker → QA hồi quy. Ai mở PR bản ghép | Chủ dự án | **Đã duyệt 23:15 ngày 19/11:** phương án (A). DO TV1 là chủ PR bản ghép, agent TV2 bấm mở |
| QĐ‑4 | Commit bằng chứng QA T07/T10 | Chủ dự án | Đưa lên nhánh riêng sau khi TV3 kiểm không lộ bí mật |
| QĐ‑5 | Lịch tuần thực tế | Chủ dự án | Ghi ngày khởi động và hạn G4, G5 vào tracker |
| QĐ‑6 | Đẩy `tv2/hop-dong-t14` lên remote | DO TV2 | **Đã xong**, nhánh ở `ddd1b6a` |
| L2 | Cách phân giải `as_of` của analytics: hiện lùi về phiên XNYS. Phương án khác là lùi về phiên có giá | Chủ dự án | **Đã duyệt 19:2x ngày 18/11.** Giữ như hợp đồng T11 hiện hành, vì phiên thiếu giá đã có trạng thái `missing_prices`. Nếu đổi thì đổi T11 và T14 cùng lúc, trong một lượt IMPLEMENT kèm QA lại |
| QĐ‑7 | Xử lý xung đột tracker khi merge PR #1, #7 và các PR tương tự | Chủ dự án | **Đã duyệt 19:2x ngày 18/11.** Khi merge, giữ bản tracker của `main` (`git checkout --ours`), rồi cập nhật trạng thái bằng một PR chốt riêng sau mỗi cổng, theo mẫu PR #11 |
| QĐ‑8 | Đường hợp nhất T07/T10 khi bản ghép có sửa mã | DO TV1, Chủ dự án | **Đã duyệt 19:2x ngày 18/11.** Sau khi QA chéo bản ghép `6329d61` PASS, mở một PR từ `tv1/t07-t10-ghep` thay cho #7 và #12. Đóng #7 và #12 kèm link sang PR mới |
