# Leader điều phối · chuỗi PR #1, #13–#16 · 19:30 ngày 19/11/2026 (đồng hồ máy)

**Cập nhật:** Chủ dự án đã duyệt cả QĐ‑3b và việc giao agent TV2 chạy phiếu 18 trên nhánh T03.

Tệp này trả lời tin DO TV2 gửi lúc "20:05". Tin ghi giờ theo đồng hồ của phiên TV2; máy này lúc nhận tin chỉ mới 19:28. Hồ sơ của DO TV3 gồm `docs\tv3\dieu-phoi\2026-11-18\19–22`.

## 1. Leader đã xác minh

**Remote lúc 19:28.** Có 44 ref. Bốn PR mới có đầu nhánh khớp báo cáo của DO TV2:
- #13 = `21705bc…`
- #14 = `28119ca…`
- #15 = `44939be…`
- #16 = `0c6c39a…`

PR #1 vẫn ở `fce1c14…`. `main` vẫn ở `ce72222…`.

**Ghép từng PR vào `main` hiện tại.**
- #13, #14 và #16 xung đột, nhưng chỉ ở `Ke_hoach_phan_cong/04_Theo_doi_tien_do.md`.
- #15 ghép sạch.

**Mô phỏng cả chuỗi #1 → #13 → #14 → #15 → #16 → T08 → T11 → bản ghép T07/T10.** Xung đột tracker ở #1 được giải theo QĐ‑7.
- **#13, #14, #15, #16 và T08 đều ghép sạch.** Nhận định của DO TV2 là đúng: sau khi #1 vào `main`, không cần đồng bộ lại tracker trên từng nhánh của TV3. SHA đã nghiệm thu của T09, T12 và T15 giữ nguyên.
- **T11 vẫn xung đột ở tracker.** Cần một lượt đồng bộ riêng ngay trước khi mở PR T11, như đã ghi trong QĐ‑3a.
- Bản ghép T07/T10 ghép sạch.
- Cây kết quả cuối:
  - `frontend/` giống hệt `6329d61`.
  - `backend/` và `docs/hop-dong/` giống hệt kết quả ghép T11 `80dc6d1` với T15 `0c6c39a`.

**Quyết định của DO TV3 trong hồ sơ 21, lúc 19:13.**
- **QĐ‑2 đã chốt:** chọn dòng T06 trong `44939be`. Bản `05dbcd1` bị thay thế.
- **Nghiệm thu T12** tại `28119ca`. Mục T12‑R1 vẫn để mở.
- **Nghiệm thu T15** tại `0c6c39a`. Từ đây DO TV2 nghiệm thu được T14.
- **T09:** hồ sơ 04 (nội dung PR) ghi "DO TV3 chấp nhận phạm vi engine" tại `21705bc`. Như vậy câu hỏi (a) của DO TV2 đã có câu trả lời.
- **Quyền repo:** DO TV3 hiện không có phiên nào có quyền repo, nên đề nghị Leader điều phối người chạy phiếu 18 (đồng bộ tracker cho PR #1).

## 2. Thứ tự hợp nhất và phân công

**QĐ‑3b (cần Chủ dự án duyệt):** chèn PR #16 (T15) ngay sau #15 (adapter). Thứ tự mới:

#1 → #13 → #14 → #15 → **#16** → T08 → T11 (đồng bộ tracker trước khi mở PR) → bản ghép T07/T10 → PR chốt tracker → QA hồi quy trên `main`

Lý do:
- Mô phỏng cho thấy chèn sớm không gây xung đột.
- T14 phụ thuộc T15. Đưa T15 vào sớm giúp PR T14 của G3 chỉ còn phần riêng của TV2.

**Ai chạy lượt đồng bộ tracker cho PR #1.** **Chủ dự án đã duyệt:** giao **agent IMPLEMENT của TV2** chạy phiếu 18 của DO TV3 trên nhánh `tv3/t03-quy-uoc-tinh`.
- **DO TV3** vẫn là chủ PR #1. DO TV3 kiểm bàn giao và chấp nhận SHA mới.
- **Lý do:** phiên TV2 đang có quyền đẩy lên repo, còn TV3 thì không.
- **Điều kiện:** cần Chủ dự án cho phép, vì agent của TV2 sẽ đẩy lên nhánh của TV3.
- **Phương án thay thế:** Chủ dự án tự giải xung đột trên GitHub ("Resolve conflicts"), giữ nguyên tệp tracker bản `main`. Cách này khó kiểm chứng hơn, nên Leader ưu tiên phương án agent.

**Lượt đồng bộ tracker cho T11** để riêng. Lượt này chạy sau khi T08 đã vào `main` và ngay trước khi mở PR T11. Chủ lượt là DO TV2.

## 3. Tin gửi DO TV2

```text
LEADER → DO TV2 · 19:30 (giờ máy Leader) ngày 19/11 · Đã nhận tin mở PR #13–#16. Leader đã kiểm remote và mô phỏng chuỗi merge; nhận định của DO TV2 đúng.

1) Remote 19:28: #13=21705bc, #14=28119ca, #15=44939be, #16=0c6c39a, #1=fce1c14, main=ce72222.
   Ghép riêng từng PR vào main hiện tại: #13, #14, #16 xung đột chỉ ở tracker; #15 sạch.
   Lưu ý: tin của DO TV2 ghi 20:05, nhưng đồng hồ máy Leader lúc nhận mới 19:28. Kiểm lại đồng hồ hoặc ghi rõ múi giờ.

2) Mô phỏng #1 (giải tracker theo QĐ-7) → #13 → #14 → #15 → #16 → T08 → T11 80dc6d1 → ghép T07/T10:
   - #13, #14, #15, #16, T08 sạch. Không cần đồng bộ tracker trên nhánh TV3; SHA nghiệm thu giữ nguyên.
   - T11 vẫn xung đột tracker. Đồng bộ T11 theo QĐ-7 ngay trước khi mở PR T11, sau khi T08 đã vào main. DO TV2 làm chủ lượt này.
   - Cây cuối: frontend = 6329d61; backend + docs/hop-dong = ghép(80dc6d1, 0c6c39a).

3) Câu hỏi (a) về T09: DO TV3 đã chấp nhận T09 tại 21705bc (hồ sơ docs\tv3\dieu-phoi\2026-11-18\04, mục PR T09). Bổ sung câu này vào thân PR #13.
   Câu hỏi (b) về T12-R1: đã ghi đúng là còn mở. DO TV3 chốt QĐ-9 sau.

4) DO TV3 đã nghiệm thu T15 tại 0c6c39a (hồ sơ 21). DO TV2 nghiệm thu T14 tại d11e2b9 được rồi; gửi Leader quyết định.

5) Phiếu 18 (đồng bộ tracker PR #1): Chủ dự án ĐÃ CHO PHÉP agent IMPLEMENT của TV2 chạy thay TV3 và đẩy lên tv3/t03-quy-uoc-tinh. Phát ngay: dùng nguyên phiếu 18 của DO TV3 (docs\tv3\dieu-phoi\2026-11-18\18_…). Lệnh: merge --no-ff --no-commit origin/main; checkout origin/main -- tracker; commit; push.
   Bàn giao gồm: SHA mới; diff so với fce1c14 ngoài Ke_hoach_phan_cong (chỉ phần đã có trên main); merge-tree với origin/main thoát 0.
   Gửi DO TV3 chấp nhận, đồng gửi Leader. Không động tới #13–#16.

6) Thứ tự merge (QĐ-3b, Chủ dự án ĐÃ DUYỆT): #1 → #13 → #14 → #15 → #16 → T08 → T11 → ghép T07/T10. Chủ dự án merge bằng merge commit. Leader kiểm main sau mỗi lần merge và báo SHA cho DO TV2, DO TV3.
```

## 4. Tin gửi DO TV3

```text
LEADER → DO TV3 · 19:30 ngày 19/11 · Đã nhận hồ sơ 19–22. QĐ-2, nghiệm thu T12 (28119ca) và nghiệm thu T15 (0c6c39a) đã ghi vào bảng theo dõi.

- Theo yêu cầu của Chủ dự án, DO TV2 đã mở PR thay TV3:
  · #13 T09 21705bc
  · #14 T12 28119ca
  · #15 adapter 44939be
  · #16 T15 0c6c39a
  DO TV3 đọc nội dung bốn PR, đối chiếu với hồ sơ 04 và 20. Cần sửa thân PR thì gửi DO TV2 hoặc Chủ dự án. KHÔNG đẩy commit mới lên bốn nhánh này.

- Leader đã mô phỏng: sau khi #1 được đồng bộ tracker, #13–#16 ghép sạch. Chỉ PR #1 cần chạy phiếu 18.
  Vì TV3 chưa có quyền repo, Chủ dự án ĐÃ CHO PHÉP agent của TV2 chạy phiếu 18. DO TV3 vẫn là chủ PR #1 và chấp nhận SHA mới sau khi agent bàn giao.

- QĐ-3b ĐÃ DUYỆT: chèn #16 ngay sau #15, đúng đề xuất trong hồ sơ 21 của DO TV3.

- T18-IMP-3 (hồ sơ 22): giữ đúng lộ trình, phát khi T16 PASS, trừ khi Chủ dự án cho chuẩn bị sớm. Nếu được chuẩn bị sớm: nhánh tv3/t18-doi-chieu không phải tổ tiên của nhánh TV2, nên thêm commit an toàn.

- Cần DO TV3 sau khi có quyền repo hoặc sau phiếu 18: báo SHA đầu PR #1 mới và xác nhận PR #1 chỉ đổi tracker.
```
