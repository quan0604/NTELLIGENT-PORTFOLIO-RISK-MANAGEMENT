# Trình tự merge G1/G2 · 19:21 ngày 18/11/2026

Chủ dự án đã duyệt **QĐ‑3, QĐ‑7, QĐ‑8 và L2** lúc 19:2x ngày 18/11. Khi lập trình tự này, `main` = `ce7222266c3ab3e061b16cf0fefff84712a8cf93`, trên remote có 39 ref.

## 1. Kết quả mô phỏng và điều chỉnh kỹ thuật QĐ‑3a

Leader mô phỏng toàn chuỗi bằng `git merge-tree` và `commit-tree`. Các thao tác này không đổi checkout, không push. Xung đột tracker được giải theo QĐ‑7, tức giữ bản của `main`.

- **Thứ tự đã duyệt bị dừng ở bước T06 tích hợp `5dfd0ac`.** Merge riêng nhánh này sau adapter gây xung đột ở 5 tệp mã trong `backend/app/market_data/` và test importer. Hai dòng T06 song song đã được hợp lại bên trong T11 bằng một merge commit có giải xung đột. Vì vậy không thể merge `5dfd0ac` như một PR riêng.
- **Thứ tự điều chỉnh QĐ‑3a chạy hết chuỗi:** #1 T03 → T09 → T12 → adapter → T08 → T11 → PR bản ghép T07/T10. T11 đã chứa `5dfd0ac` cùng phần giải xung đột, nên T06 tích hợp vào `main` qua PR T11.
- **Xung đột chỉ còn ở tracker,** tại hai bước PR #1 và T11.
- **Cây kết quả đã kiểm:** `frontend/` giống hệt bản ghép `6329d61`. `backend/` và `docs/hop-dong/` giống hệt T11 `9b8afa1`.

QĐ‑3a giữ đúng ý định của QĐ‑3 về thứ tự phụ thuộc, chỉ bỏ PR riêng cho `5dfd0ac`. **Chủ dự án đã xác nhận QĐ‑3a.**

## 2. Trình tự

Mỗi bước chỉ merge khi bước trước đã nằm trên `main`. Chỉ dùng **merge commit**, không dùng squash hoặc rebase.

| Bước | PR | Head cần đúng | Người mở | Chuẩn bị trước khi merge | Kiểm sau merge (Leader) |
|---:|---|---|---|---|---|
| 0 | — | — | DO TV2 | Giao **T11-IMP-doc** theo L2: sửa câu chữ OpenAPI và `AsOf` cho khớp hành vi, chỉ đổi `docs/`. QA dùng lại verdict cũ nếu `git diff 9b8afa1 <SHA mới> -- . ':!docs'` rỗng và `kiem_tra_mau.py` thoát 0 | SHA mới thay `9b8afa1` ở bước 6 |
| 1 | #1 T03 | `fce1c14` + commit đồng bộ tracker | DO TV3 | Agent `IMPLEMENT` chạy các lệnh ở mục 3. Xác nhận diff so với `fce1c14` chỉ ở tracker | `fce1c14` là tổ tiên của `origin/main` |
| 2 | T09 | `21705bc` | DO TV3 | Mở PR sau bước 1. Ghép không xung đột | `21705bc` ⊂ `main` |
| 3 | T12 | `28119ca` | DO TV3 | Ghép không xung đột | `28119ca` ⊂ `main` |
| 4 | Adapter | `44939be` | DO TV3 | Ghép không xung đột. Thân PR ghi QĐ‑2: dòng T06 được chọn, `05dbcd1` bị thay thế | `44939be` ⊂ `main` |
| 5 | T08 | `cdf95d1` | DO TV2 | Ghép không xung đột | `cdf95d1` ⊂ `main` |
| 6 | T11, gồm T06 tích hợp | SHA sau bước 0 + commit đồng bộ tracker | DO TV2 | Đồng bộ tracker như mục 3. Thân PR ghi rõ có `5dfd0ac` và không có PR riêng cho nhánh này | `git diff <SHA-T11> origin/main -- backend docs/hop-dong` rỗng |
| 7 | Bản ghép T07/T10 (QĐ‑8) | `6329d61` | DO TV1 | Mở PR từ `tv1/t07-t10-ghep`. Đóng #7 và #12 kèm link sang PR mới | `git diff 6329d61 origin/main -- frontend` rỗng |
| 8 | Chốt tracker G1/G2 (QĐ‑7) | nhánh mới từ `main` | Leader soạn khi được giao | Ghi T03, T06, T07, T08, T09, T10, T11, T12 là Hoàn thành, kèm SHA, QA và PR | Tracker khớp bảng theo dõi |
| 9 | — | `main` sau bước 8 | DO TV1 hoặc TV3 giao `QA_TESTER` | Hồi quy trên `main`: toàn suite PostgreSQL 0 failed, 0 skipped; frontend build và test; `chay-ba-ca.ps1` 23/23 | Đóng G1, G2 |

## 3. Đồng bộ tracker theo QĐ‑7 cho bước 1 và bước 6

Agent `IMPLEMENT` chạy trên worktree của nhánh PR:

```powershell
git fetch origin
git merge --no-ff --no-commit origin/main
git checkout origin/main -- Ke_hoach_phan_cong/04_Theo_doi_tien_do.md
git diff --cached --name-only origin/main -- Ke_hoach_phan_cong/04_Theo_doi_tien_do.md   # phải rỗng
git commit -m "merge: đồng bộ main, giữ tracker của main theo QĐ-7"
git push
```

Nếu `git merge` báo xung đột ngoài tracker, dừng lại và báo DO. Bàn giao gồm SHA mới đủ 40 ký tự và kết quả hai lệnh:
- `git diff --stat <head cũ> <head mới> -- . ':!Ke_hoach_phan_cong'`: rỗng, hoặc chỉ là phần của `main` đã có trên đó.
- `git merge-tree --write-tree origin/main <head mới>`: thoát 0.

**Lưu ý:** các bước ghép không xung đột vẫn mang theo dòng tracker cũ của nhánh. Ví dụ T08 sẽ ghi "Chờ kiểm tra". Bước 8 viết lại toàn bộ tracker nên các dòng này sẽ được sửa ở đó.

## 4. Tin gửi ba DO

### Gửi DO TV3

```text
LEADER → DO TV3 · 19:25 ngày 18/11 · Chủ dự án đã duyệt QĐ-3, QĐ-7, QĐ-8, L2. Bắt đầu chuỗi merge G1/G2 từ PR của TV3.
1) Giao một agent IMPLEMENT mới: đồng bộ PR #1 (tv3/t03-quy-uoc-tinh @ fce1c149c2f0e8942da269e03a7ec919edaa5990) với main ce7222266c3ab3e061b16cf0fefff84712a8cf93 theo QĐ-7.
   Lệnh: git merge --no-ff --no-commit origin/main; git checkout origin/main -- Ke_hoach_phan_cong/04_Theo_doi_tien_do.md; commit; push.
   Nếu xung đột ngoài tracker thì dừng. Bàn giao SHA mới và diff chứng minh chỉ đổi tracker.
2) Sau khi Chủ dự án merge #1: mở lần lượt PR T09 (21705bcbeb48b711b57c89b10cb0d56a7f18d2a6), T12 (28119caf47e0e7474517ca56d90f03341851cc5a), adapter (44939be3d3f40e0d8d44f3e99fcdc885e0a54e7b) vào main. Mỗi PR dùng merge commit; mở PR sau khi PR trước đã merge.
   Leader đã mô phỏng: cả ba ghép không xung đột.
   Thân PR adapter ghi QĐ-2: dòng T06 trong 44939be được chọn, 05dbcd1 bị thay thế, không merge.
3) Trước khi mở PR: chốt QĐ-2 và nghiệm thu T12, T15 (nếu chưa). Ghi link QA trong thân PR.
4) Không mở PR cho tv3/t06-du-lieu-gia-lich-su. Đóng nhánh sau khi adapter vào main.
Báo Leader SHA và link PR sau mỗi bước.
```

### Gửi DO TV2

```text
LEADER → DO TV2 · 19:25 ngày 18/11 · Chủ dự án đã duyệt QĐ-3, QĐ-7, QĐ-8, L2.
Leader mô phỏng chuỗi merge và phát hiện: merge riêng tv2/t06-tich-hop (5dfd0ac) sau adapter xung đột 5 tệp backend/app/market_data. Áp dụng QĐ-3a (Chủ dự án đã xác nhận): KHÔNG mở PR riêng cho 5dfd0ac; T06 tích hợp vào main qua PR T11 (T11 đã chứa merge giải xung đột). Cây sau chuỗi: backend/ và docs/hop-dong/ khớp T11, frontend/ khớp bản ghép 6329d61.
1) L2 đã duyệt theo đề xuất: giữ hành vi as_of của T11.
   Giao ngay T11-IMP-doc: chỉ sửa câu chữ OpenAPI và AsOf trên tv2/t11-api-phan-tich cho khớp hành vi (ngày tường minh là phiên XNYS thì giữ ngày, thiếu giá trả missing_prices; ngày ngoài phiên lùi về phiên XNYS trước đó; bỏ trống lấy phiên mới nhất có giá).
   Tiêu chí: git diff 9b8afa1 <SHA mới> -- . ':!docs' rỗng; kiem_tra_mau.py thoát 0. Với điều kiện đó, verdict T08/T11-QAC-1 dùng lại được. Gửi DO TV1 xác nhận hai điểm này.
   Kiểm luôn hợp đồng T14 (2cfaf26) có câu nào trái hành vi không; nếu có, sửa trong T14 runtime.
2) Sau khi Chủ dự án merge adapter (bước 4): mở PR T08 (cdf95d13df1f286a735e3fe4cf66e5c663c75fca). Leader đã mô phỏng: ghép không xung đột.
3) Sau khi T08 vào main: đồng bộ tracker cho nhánh T11 theo QĐ-7 (lệnh trong 05_Trinh_tu_merge_G1_G2.md mục 3), rồi mở PR T11. Thân PR ghi có 5dfd0ac và không có PR riêng cho nhánh đó.
4) Lệnh trục chính 18:40 vẫn giữ nguyên: T14 runtime, T17-IMP-2, đầu vào cho T18. Khi T11 vào main, merge main vào tv2/t14-api-rui-ro và tv2/t17-dong-goi.
Báo Leader SHA và link PR sau mỗi bước.
```

### Gửi DO TV1

```text
LEADER → DO TV1 · 19:25 ngày 18/11 · Chủ dự án đã duyệt QĐ-3, QĐ-7, QĐ-8, L2.
1) QĐ-8: sau khi PR T11 vào main, mở MỘT PR từ tv1/t07-t10-ghep @ 6329d612d65153dccf13546cd061bd5cf75e9bd8 vào main, dùng merge commit.
   Đóng PR #7 và #12, ghi link sang PR mới, nêu lý do: bản ghép có sửa F-QAC-04 và đã được nghiệm thu.
   Leader đã mô phỏng: sau T11, bản ghép vào không xung đột và frontend/ trên main sẽ giống hệt 6329d61.
2) L2 đã duyệt: giữ hành vi as_of của T11; TV2 chỉ sửa câu chữ OpenAPI (T11-IMP-doc). F01 đóng khi DO TV1 xác nhận hai điểm: git diff 9b8afa1 <SHA mới> -- . ':!docs' rỗng, và kiem_tra_mau.py thoát 0.
3) Sau khi toàn chuỗi vào main (bước 9 trong 05_Trinh_tu_merge_G1_G2.md): DO TV1 giao một QA_TESTER hồi quy trên main. Kiểm: toàn suite PG 0 failed/0 skipped; frontend build và test 0 failed; chay-ba-ca.ps1 23/23; luồng T07 và Dashboard T10 trên trình duyệt.
4) Ưu tiên khác giữ nguyên theo tin 18:40: T14-QAC-3, T17-QAC-1, T13 mock, T16.
Báo Leader SHA và link PR.
```
