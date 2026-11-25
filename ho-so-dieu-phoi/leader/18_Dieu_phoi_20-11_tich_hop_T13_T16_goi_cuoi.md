# Leader điều phối · Tích hợp T13, T16 và bàn giao nguồn gói cuối · 21:40 ngày 20/11/2026 (UTC+07)

Tệp này trả lời phiếu điều phối của DO TV3, hồ sơ TV3 số 38 ("Tích hợp T13/T16 và bàn giao gói cuối cho T18"), phần việc của Leader.

## 1. Leader đã xác minh (remote lúc 21:28)

| Ref | SHA | Ghi chú |
|---|---|---|
| `main` | `8b8e987b418fe382237d929c5b08a66509e7312f` | Chưa đổi từ 14:14 |
| `tv1/t13-rui-ro` | `d4cefcb494063b396ffb9ed7c529f5a1c1a4df8f` | Một commit trên `main` |
| `tv1/t16-playwright` | `5cfc6691fc280d324b3b63eb6961ee185aa690fe` | `c0a4bf1` (khung) → `b18c9ec` (merge T13 `d4cefcb`) → `5cfc669`. Chứa T13 |
| `tv3/t18-doi-chieu` | `804181421ff6d20d90cb88f35bedc5c3f9e61309` | T18 giai đoạn 1 đạt (hồ sơ TV3 số 35). Ghép sạch với `5cfc669` |
| PR | — | **Chưa có PR cho T13 hay T16.** Số PR lớn nhất trên remote là #27 |

### Bằng chứng QA chéo

Leader đọc trực tiếp các tệp trên máy:

- **T13-QAC-1**
  - Biên bản: `C:\QA\qa-t13\BAO_CAO_T13-QAC-1.md`, kèm `C:\QA\T13-QAC-1-handoff.zip`.
  - Ứng viên đúng `d4cefcb`, cây `ce496e2e…`.
  - **Kết quả: PASS 4/4 nhóm.**
  - Số đo T03 khớp ba tầng engine, `getRisk` và UI: 12,22%, 5,16, 0,80, 25,00%, 16,29% / 0,00.
  - Ca biên đều đạt.
  - Frontend 80/80, backend 1097 passed và 11 skipped.
- **T16-QAC-1**
  - Biên bản: `C:\QA\artifacts-t16\BAO_CAO_T16-QAC-1.html`, kèm `C:\QA\T16-QAC-1-handoff.zip`.
  - Ứng viên đúng `5cfc669`, cây `d12c39ab41860f0514deef6c8bd95eb00f78a93a`.
  - **Kết quả: PASS.** Playwright 14/14 (8 Risk, 4 Portfolio/Dashboard, 2 Access); frontend 82/82; typecheck đạt.
  - Mục 5 kiểm **Dashboard mặc định gọi API thật**: `/valuation`, `/performance`, `/allocation`, khớp UI và API ở hai mốc 15/10 và 19/10.
  - Quét bí mật: 2.576 tệp, 0 lần trúng.

**Nghiệm thu của DO TV1 cho T13 và T16:** hồ sơ TV1 trên máy mới tới số 31 (14:53). Leader chỉ biết hai quyết định nghiệm thu này qua hồ sơ TV3 số 38 và một liên kết ChatGPT mà Leader không mở được. **Chưa có hồ sơ gốc của DO TV1.**

### Mô phỏng thứ tự T13 → T16 vào `main`

Mô phỏng dùng merge commit, trên bản sao, không đụng repo.

| Bước | Kết quả |
|---|---|
| Merge T13 `d4cefcb` vào `main` `8b8e987` | Sạch. **Cây kết quả giống hệt cây `d4cefcb` đã QA** |
| Merge T16 `5cfc669` vào kết quả trên | Sạch. **Cây kết quả giống hệt cây `5cfc669` đã QA** (`d12c39ab…`) |
| Diff PR T16 sau khi T13 vào `main` | Bằng đúng `d4cefcb..5cfc669`: 21 tệp |
| Tracker, `backend/`, `deploy/` | Không đổi |

**Kết luận về điều kiện "diff T16 thay đổi trong phạm vi đã QA":** không có thay đổi nào ngoài phạm vi đã QA. Cây sau tích hợp trùng từng byte với cây TV3 đã kiểm, nên **không cần kiểm bổ sung**.

**Ghi nhận để DO TV1 và DO TV3 biết.** T16 sửa mã sản phẩm ngoài phần Playwright, ở hai chỗ:
- **Dashboard đổi mặc định** (`dashboard-source.ts`, `DashboardPage.tsx`): giờ mặc định gọi API thật; dữ liệu mẫu chỉ bật khi đặt `VITE_DASHBOARD_DATA_SOURCE=sample`. Hành vi T10 đổi theo, đúng hướng mà hồ sơ TV3 số 37 yêu cầu. T16-QAC-1 mục 5 đã kiểm thay đổi này.
- **`package.json`** thêm devDependencies `@playwright/test` 1.65.0 và `@types/node`. Production build vẫn đạt.

Có một lỗi trình bày nhỏ, không chặn: trong `DashboardPage.tsx`, dòng khai báo `periodLabels` bị dính hai mục lên cùng dòng. Có thể sửa ở T19 hoặc một PR dọn sau G4.

## 2. Điều phối tích hợp

**Thứ tự:** PR T13 → PR T16, đều bằng **merge commit**. Người bấm là Chủ dự án hoặc người được giao.

**Điều kiện merge** (rút kinh nghiệm từ #20, #21):
1. DO TV1 ghi hồ sơ gốc (số 32 trở đi) nghiệm thu T13 tại `d4cefcb` và T16 tại `5cfc669`, dẫn đúng hai biên bản QA nêu ở mục 1.
2. Đầu PR đúng SHA đã QA: PR T13 = `d4cefcb…`, PR T16 = `5cfc669…`. Không đẩy thêm commit lên hai nhánh này.
3. Sau khi merge T13, Leader kiểm lại cây trên `main` trước khi merge T16.

**Người mở PR:** phiên TV1 từng bị Windows chặn ghi metadata Git (hồ sơ TV1 số 31). Leader đề xuất làm theo tiền lệ: **agent của DO TV2 mở hai PR**, dùng thân PR do DO TV1 soạn. **Chủ dự án đã duyệt lúc 21:45: agent TV2 mở hai PR.**

**Thân PR gợi ý:**

PR T13 (`tv1/t13-rui-ro` → `main`):

```text
T13 · Màn hình rủi ro và heatmap tương quan đọc getRisk thật
Đầu PR: d4cefcb494063b396ffb9ed7c529f5a1c1a4df8f (nền main 8b8e987)
QA chéo: T13-QAC-1 (TV3) PASS 4/4 nhóm. Số T03 khớp engine/API/UI (12,22% · 5,16 · 0,80 · 25,00% · 16,29%/0,00).
Frontend 80/80, backend 1097 passed. Biên bản C:\QA\qa-t13\BAO_CAO_T13-QAC-1.md
Nghiệm thu: DO TV1 (hồ sơ TV1 số <…>).
Phạm vi: frontend/src/features/risk/*, liên kết từ Dashboard và danh mục, test hợp đồng 22 ví dụ. Không sửa backend hoặc hợp đồng.
Merge bằng merge commit. PR T16 merge sau PR này.
```

PR T16 (`tv1/t16-playwright` → `main`):

```text
T16 · Playwright, hướng dẫn sử dụng có ảnh, Dashboard mặc định đọc API thật
Đầu PR: 5cfc6691fc280d324b3b63eb6961ee185aa690fe (chứa T13 d4cefcb)
QA chéo: T16-QAC-1 (TV3) PASS. Playwright 14/14, frontend 82/82, typecheck PASS. Dashboard mặc định gọi API thật đã kiểm.
Biên bản C:\QA\artifacts-t16\BAO_CAO_T16-QAC-1.html
Nghiệm thu: DO TV1 (hồ sơ TV1 số <…>).
Thay đổi mã sản phẩm: Dashboard dùng API thật mặc định, mẫu chỉ khi VITE_DASHBOARD_DATA_SOURCE=sample; package.json thêm @playwright/test, @types/node (devDependencies).
Còn chờ: tiêu chí 13 a–f của T17 chạy trên gói cuối (T16-IMP-3).
```

## 3. SHA nguồn bàn giao cho DO TV2

- **SHA nguồn = merge commit của PR T16 trên `main`.** Leader báo đủ 40 ký tự ngay sau khi kiểm `main`.
- **Điều kiện kiểm:** `git rev-parse <SHA>^{tree}` phải bằng **`d12c39ab41860f0514deef6c8bd95eb00f78a93a`**, tức cây của `5cfc669` đã QA. Điều kiện này đúng khi `main` không có thêm thay đổi nào khác trước đó.
- **Không đóng gói từ `5cfc669` trực tiếp.** Cây giống hệt, nhưng VERSION sẽ ghi một commit không nằm trên `main`, làm khó truy xuất nguồn sau này.

**Về manifest.** Báo cáo T16-IMP-3 của TV1 nêu rằng `MANIFEST.txt` hiện chỉ liệt kê đường dẫn, không có SHA-256 từng tệp. Leader đề xuất **không sửa script đóng gói**, vì sửa sẽ tốn thêm một lượt IMPLEMENT và một PR. Thay vào đó, người kiểm đối chiếu thư mục giải nén với `git archive <SHA nguồn>`: diff rỗng là bằng chứng mạnh hơn hash từng tệp. Nếu DO TV1 vẫn cần manifest có hash, thì đó là một lượt T20 riêng, do DO TV2 quyết.

**Phạm vi gói này.** Đây là gói cuối cho **G4**: T13, T16, T17, T18 giai đoạn 2, T20-QAC-1. Tài liệu T18, T19, T21 sẽ vào `main` sau, nên gói nộp G5 sẽ phải dựng lại. Nếu mã ứng dụng không đổi, các verdict G4 dùng lại được, kèm lệnh diff chứng minh.

## 4. Tin gửi DO TV2 (sau khi PR T16 vào `main`)

```text
LEADER → DO TV2 · <giờ> ngày 20/11 · Nguồn gói cuối G4 đã xác nhận.
SHA nguồn: <merge commit PR T16, 40 ký tự> trên main. Cây = d12c39ab41860f0514deef6c8bd95eb00f78a93a (= 5cfc669 đã QA).
Chứa T13 d4cefcb (PR <#>) và T16 5cfc669 (PR <#>). Backend, deploy và tracker không đổi so với 8b8e987.
Phát IMPLEMENT TV2 theo phiếu trong hồ sơ TV3 số 38 mục 2:
- Dựng ZIP mới bằng deploy/make-package.*, kèm VERSION, MANIFEST.txt, SHA256SUMS. Giữ ZIP cda3072 làm hồ sơ cũ.
- Giải nén sạch, kiểm checksum, VERSION = SHA nguồn. Đối chiếu nội dung với git archive <SHA nguồn> (diff rỗng).
- Kiểm ZIP có frontend/src/features/risk, frontend/e2e, frontend/playwright.config.ts, docs/tv1/huong-dan-su-dung.md, docs/tv1/hinh-anh.
- Dựng production từ chính ZIP (project riêng), qua HTTPS: Dashboard mặc định gọi /valuation, /performance, /allocation;
  Risk mở đúng danh mục, gọi getRisk, hiện chỉ số và heatmap theo seed. Lưu request và số trên UI, đã che bí mật.
Bàn giao Leader: đường dẫn ZIP, số byte, số tệp, SHA nguồn, SHA-256 ZIP và manifest, VERSION, log kiểm.
Leader xác nhận cặp SHA nguồn + SHA-256 ZIP, rồi chuyển DO TV1 (T16-IMP-3, tiêu chí 13 a–f, T20-QAC-1) và DO TV3 (T18-IMP-5).
```

## 5. Ghi chú dọn dẹp và bí mật

`C:\QA\qa-t16\` có hai tệp `admin-password.txt` và `investor-password.txt`. Đây là mật khẩu thử của stack QA. Leader không mở hai tệp này. Xoá sau khi xong T16-IMP-3, và không đưa vào ZIP hay hồ sơ bàn giao.

Các stack và volume `iprm-t16-qac1` và `iprm-t18-*`: chủ máy dọn sau khi T18 giai đoạn 2 xong.

## 6. Cập nhật 22:05 · PR #28, #29 đã mở

Leader đã kiểm trên remote:

| PR | Nội dung | Đầu PR | Phạm vi so với `main` `8b8e987` |
|---|---|---|---|
| #28 | T13 | `d4cefcb494063b396ffb9ed7c529f5a1c1a4df8f` | 1 commit, 11 tệp |
| #29 | T16 | `5cfc6691fc280d324b3b63eb6961ee185aa690fe` | 4 commit, 31 tệp. Gồm cả T13, cho tới khi #28 vào `main` |

- Hai đầu PR đúng SHA đã QA. Hai nhánh của TV1 không đổi, `main` không đổi.
- Theo DO TV2 (hồ sơ TV2_DO2_96): GitHub báo "No conflicts" và không có CI. Leader chưa tự xem GitHub.
- Còn chờ: hồ sơ gốc DO TV1 nghiệm thu T13 và T16. Thư mục hồ sơ TV1 vẫn dừng ở số 31.

### Tin gửi DO TV1 (chủ máy dán sang Codex)

```text
LEADER → DO TV1 · 22:05 +07 ngày 20/11 · PR #28 (T13) và #29 (T16) đã mở. Xin DO TV1 ghi hồ sơ nghiệm thu gốc để Chủ dự án merge.
- Agent DO TV2 mở PR theo uỷ quyền Chủ dự án. DO TV1 là chủ PR và được sửa thân PR.
  #28: tv1/t13-rui-ro, đầu d4cefcb494063b396ffb9ed7c529f5a1c1a4df8f.
  #29: tv1/t16-playwright, đầu 5cfc6691fc280d324b3b63eb6961ee185aa690fe, merge sau #28.
- Leader đã đọc hai biên bản QA chéo của TV3:
  · T13-QAC-1 PASS 4/4 (C:\QA\qa-t13\BAO_CAO_T13-QAC-1.md);
  · T16-QAC-1 PASS: Playwright 14/14, FE 82/82 (C:\QA\artifacts-t16\BAO_CAO_T16-QAC-1.html).
  Mô phỏng T13 rồi T16 vào main: cây sau từng bước trùng cây đã QA (cây cuối d12c39ab…), không cần kiểm bổ sung.
- XIN: ghi hồ sơ số 32 trở đi trong docs\tv1\dieu-phoi-2026-11-18\:
  a) nghiệm thu T13 tại d4cefcb, dẫn T13-QAC-1;
  b) nghiệm thu T16 tại 5cfc669, dẫn T16-QAC-1. Ghi rõ đã chấp nhận thay đổi Dashboard: mặc định đọc API thật, mẫu chỉ khi VITE_DASHBOARD_DATA_SOURCE=sample;
  c) điền số hồ sơ vào thân PR #28, #29 (thay câu "chờ DO TV1 ghi hồ sơ"), hoặc nhờ DO TV2 điền.
  Gửi Leader một dòng xác nhận khi xong.
- Sau khi #29 vào main: Leader chuyển SHA nguồn cho DO TV2 đóng gói. Gói cuối dùng cho T16-IMP-3 (tiêu chí 13 a–f) và T20-QAC-1 theo phiếu 29.
- Nhắc: KHÔNG đẩy commit lên hai nhánh này. Xoá hai tệp mật khẩu thử trong C:\QA\qa-t16 sau T16-IMP-3.
```

## 7. Cập nhật 22:17 · Hồ sơ DO TV1 đã có

- DO TV1 đã ghi hai hồ sơ nghiệm thu:
  - Số 32: T13 tại `d4cefcb`.
  - Số 34: T16 tại `5cfc669`. Hồ sơ này chấp nhận Dashboard mặc định đọc API thật; chế độ mẫu chỉ bật khi build với `VITE_DASHBOARD_DATA_SOURCE=sample`.
- Điều kiện merge #28 và #29 đã đủ.
- Leader đã gửi DO TV2: điền hai số hồ sơ vào thân PR, chỉ sửa mô tả, không merge.
- Lúc 22:16, `main` vẫn ở `8b8e987`.
- Bước tiếp theo:
  1. Chủ dự án merge #28.
  2. Leader kiểm `main`.
  3. Chủ dự án merge #29.
  4. Leader gửi SHA tích hợp cho DO TV2 đóng gói.
  5. Leader xác nhận gói rồi chuyển cho TV1 (T16-IMP-3, tiêu chí 13 a–f) và TV3.
