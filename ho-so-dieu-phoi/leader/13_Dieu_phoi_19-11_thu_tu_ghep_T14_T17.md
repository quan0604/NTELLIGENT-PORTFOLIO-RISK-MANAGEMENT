# Leader điều phối · thứ tự PR bản ghép T07/T10, T14, T17 · 23:10 ngày 19/11/2026 (UTC+07)

Tệp này trả lời tin DO TV2 gửi lúc 23:06 +07, có đồng gửi DO TV1.

## 1. Leader đã xác minh trên remote lúc 23:08

**`main` = `94174034`.** Bảy PR đã vào `main` bằng merge commit, theo đúng thứ tự QĐ‑3b:

| PR | Nội dung | Đầu PR | Merge commit |
|---|---|---|---|
| #1 | T03 | `5c6d226` | `9b04959` |
| #13 | T09 | `21705bc` | `8dd05c8` |
| #14 | T12 | `28119ca` | `155f603` |
| #15 | adapter (T06/T12) | `44939be` | `e98258e` |
| #16 | T15 | `0c6c39a` | `491c0c6` |
| #17 | T08 | `e99a269` (= `cdf95d1` đồng bộ main) | `37c4643` |
| #18 | T11 | `93468f4` (= `80dc6d1` đồng bộ main) | `9417403` |

- Cây `#17` giống hệt kết quả ghép `cdf95d1` với `main` lúc đó. Không có thay đổi lạ.
- `backend/` và `docs/hop-dong/` trên `main` giống hệt ghép(`80dc6d1`, `0c6c39a`), đúng như mô phỏng 19:28.
- **Tracker trên `main` đổi 1 dòng (hàng T08).** Dòng này đi vào từ commit `156ad6b` của nhánh T08. Nội dung đã cũ, còn ghi "Chưa mở PR". PR chốt tracker phải sửa lại dòng này.

**Nhánh T14 `c75cfdf`:**
- Cha là `d11e2b9` (SHA T14 đã nghiệm thu) và `9417403` (`main`).
- Cây giống hệt kết quả ghép `d11e2b9` với `main`. Không có thay đổi lạ.
- Nhánh chứa hợp đồng `2cfaf26`, bản ghép `6329d61`, và đầu PR #7 (`ea25347`) và #12 (`4b2ae26`).
- So với `main`: 22 commit, 57 tệp, 23 tệp frontend. Khớp báo cáo của DO TV2.

**Bản ghép `6329d61`:** hơn `main` 7 commit. Ghép với `main` sạch (19 tệp frontend).

**T17 `a920150`:** ghép với `c75cfdf` sạch.

**Mô phỏng hai phương án:**
- (A) bản ghép trước rồi T14, và (B) chỉ T14: **cây cuối giống hệt nhau**, và giống cây `c75cfdf`. Hai phương án chỉ khác ở lịch sử và người chịu trách nhiệm.
- Theo (A), nếu không đồng bộ lại, PR T14 có **hai điểm gốc chung** với `main` (`main` cũ và `6329d61`). Diff trên GitHub khi đó dễ gây hiểu lầm, nên bước đồng bộ T14 của DO TV2 là cần. Bước này dự kiến không có xung đột.
- Sau (A), PR T14 so với `main` còn **40 tệp, trong đó 7 tệp frontend:**
  - Ba tệp quản trị: `features/admin/AdminPage.tsx`, `AdminPage.test.tsx`, `admin.css`.
  - Bốn tệp dùng chung với TV1: `App.tsx`, `App.shell.test.tsx`, `api/resources.ts`, `api/types.ts`. Đây là phần giải xung đột của T14-IMP-7.
  - Như vậy câu "PR T14 chỉ còn backend, hợp đồng và phần quản trị" chưa đủ. DO TV1 cần xem bốn tệp dùng chung này.

**Hồ sơ TV1:** mới tới số 22. Leader chưa thấy hồ sơ DO TV1 chấp nhận T17-QAC-3.

## 2. QĐ‑3c (Chủ dự án ĐÃ DUYỆT lúc 23:15 ngày 19/11, agent TV2 mở PR bản ghép)

1. **Chọn (A).** Lý do:
   - Đúng QĐ‑8 đã duyệt: mở một PR từ `tv1/t07-t10-ghep` thay #7 và #12.
   - Frontend của TV1 vào `main` qua PR của TV1. DO TV1 chịu trách nhiệm phần này.
   - Cây cuối giống (B), nên không có rủi ro kỹ thuật thêm. Chi phí chỉ là một lượt đồng bộ không xung đột.
   - Điều kiện của QĐ‑8 đã đủ: T07T10-QAC-2 PASS 5/5 và DO TV1 đã nghiệm thu.
2. **Thứ tự còn lại:**

   … → T11 ✅ → **PR bản ghép T07/T10** → **PR T14** (gồm hợp đồng `2cfaf26`) → **PR T17** → PR chốt tracker → QA hồi quy trên `main`

   - Không mở PR hợp đồng T14 riêng. `2cfaf26` đã nằm trong nhánh T14, và trên remote chưa có PR nào cho `tv2/hop-dong-t14`. Sau khi T14 vào `main`, nhánh này được xoá.
   - **Điều kiện PR T14:** DO TV1 xem và chấp nhận bốn tệp frontend dùng chung trong PR T14. Chỉ chấp nhận nội dung, không cần QA lại vì QA chéo T14 đã chạy trên cây có các tệp này.
   - **Điều kiện PR T17:** đồng bộ `main` sau khi T14 đã vào. DO TV1 ghi hồ sơ chấp nhận T17-QAC-3 (số 23 trở đi) trước khi merge. Tiêu chí 13 vẫn thuộc T16.
   - **PR chốt tracker:** cập nhật các hàng T03, T06, T08, T09, T11, T12, T15, T07, T10, T14, T17. Sửa dòng T08 cũ đang có trên `main`.
3. **Người mở PR bản ghép.** DO TV1 là chủ PR: viết thân PR, đóng #7 và #12 kèm link sang PR mới. Người bấm mở trên GitHub là một trong ba bên, theo quyền repo hiện có:
   - TV1, nếu có quyền repo;
   - Chủ dự án;
   - agent của DO TV2, theo tiền lệ #13–#16, nếu Chủ dự án cho phép.

   Leader không mở được, vì phiên này không đăng nhập `gh`.

   Sau khi Chủ dự án merge, Leader kiểm `main` và báo SHA merge commit cho DO TV2 và DO TV1.

## 3. Tin gửi DO TV2 (sau khi Chủ dự án duyệt)

```text
LEADER → DO TV2 · 23:10 +07 ngày 19/11 · Trả lời câu hỏi thứ tự PR T14/T17.
Đã kiểm: main 9417403 chứa đủ 7 PR (#1, #13–#18). c75cfdf = ghép(d11e2b9, main), không có thay đổi lạ. 6329d61 ghép sạch với main. a920150 ghép sạch với c75cfdf. (A) và (B) cho cây cuối giống hệt nhau.
1) Chọn (A), theo QĐ-8.
2) Thứ tự (QĐ-3c): … → T11 ✅ → PR bản ghép T07/T10 → PR T14 (gồm 2cfaf26, không mở PR hợp đồng riêng) → PR T17 → PR chốt tracker → QA hồi quy.
3) PR bản ghép: DO TV1 làm chủ PR. Chủ dự án ĐÃ DUYỆT: agent của DO TV2 mở PR (tiền lệ #13–#16), thân PR theo hồ sơ DO TV1 (T07T10-QAC-2 PASS 5/5, nghiệm thu 14:30 ngày 18/11). Leader báo SHA merge commit khi vào main.
Sau khi bản ghép vào main:
- Đồng bộ main vào tv2/t14-api-rui-ro bằng merge commit, giữ tracker của main. Bước này cần, vì không đồng bộ thì PR có hai điểm gốc chung.
- Báo SHA mới, cây trước và sau, merge-tree.
- Thân PR T14 ghi rõ bốn tệp frontend dùng chung (App.tsx, App.shell.test.tsx, api/resources.ts, api/types.ts) là phần giải xung đột của T14-IMP-7. Xin DO TV1 chấp nhận bốn tệp này. Sau (A), PR còn 40 tệp, 7 tệp frontend; câu "chỉ còn backend, hợp đồng và phần quản trị" chưa đủ.
- PR T17 mở sau khi T14 vào main. Cần hồ sơ DO TV1 chấp nhận T17-QAC-3.
- PR chốt tracker: sửa dòng T08 đang có trên main (đến từ 156ad6b, còn ghi "Chưa mở PR").
```

## 4. Tin gửi DO TV1

```text
LEADER → DO TV1 · 23:10 +07 ngày 19/11 · Bản ghép T07/T10 vào main trước T14 (QĐ-3c, phương án A theo QĐ-8).
- main 9417403 đã có T03, T06, T08, T09, T11, T12, T15. tv1/t07-t10-ghep 6329d61 ghép sạch với main (7 commit, 19 tệp frontend).
- DO TV1 là chủ PR bản ghép tv1/t07-t10-ghep → main:
  · thân PR dẫn T07T10-QAC-2 PASS 5/5 và nghiệm thu của DO TV1;
  · sau khi merge, đóng #7 và #12 kèm link sang PR mới. Đầu #7 và #12 nằm trong bản ghép, nên GitHub có thể tự báo Merged.
  Chủ dự án đã cho agent của DO TV2 bấm mở PR. Nếu DO TV1 muốn sửa thân PR thì báo DO TV2 hoặc Chủ dự án. Không đẩy commit mới lên tv1/t07-t10-ghep.
- Sau đó, trong PR T14: xem và chấp nhận bốn tệp frontend dùng chung mà TV2 đã giải xung đột: App.tsx, App.shell.test.tsx, api/resources.ts, api/types.ts.
- Gửi Leader hồ sơ số 23 trở đi:
  · chấp nhận T17-QAC-3 (điều kiện merge PR T17);
  · trạng thái giai đoạn B: T13-IMP-2 và T16-IMP-1, kèm SHA nền và tên nhánh.
```
