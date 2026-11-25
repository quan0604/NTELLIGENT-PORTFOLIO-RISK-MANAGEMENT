# Leader điều phối · main `63916b8` sau PR #19–#22 · 09:55 ngày 20/11/2026 (UTC+07)

Tệp này trả lời tin DO TV2 gửi lúc 09:53 +07 ngày 20/11, có đồng gửi DO TV1 và DO TV3.

## 1. Leader đã xác minh trên remote lúc 09:55

| PR | Nội dung | Đầu PR | Merge commit | Kiểm |
|---|---|---|---|---|
| #19 | Bản ghép T07/T10 | `6329d61` | `b7877ac` | Đúng SHA đã QA và nghiệm thu |
| #20 | T14 (gồm hợp đồng `2cfaf26`) | `98b5d57` | `b7bff7f` | Cây giống hệt ghép(`c75cfdf`, `b7877ac`). Có 7 tệp frontend: 3 tệp admin và 4 tệp dùng chung |
| #21 | T17 | `92c41ab` | `56666f5` | Cây giống hệt ghép(`a920150`, `b7bff7f`) |
| #22 | Chốt tracker | `5a602c4` | `63916b8` | Chỉ đổi `Ke_hoach_phan_cong/04_Theo_doi_tien_do.md`, 11 hàng |

Mọi SHA đã nghiệm thu đều nằm trong `main`: `6329d61`, `d11e2b9`, `2cfaf26`, `a920150`. Chuỗi merge commit khớp báo cáo của DO TV2.

Nhánh `tv2/t20-imp-1b` = `571d493`, gồm 8 commit, chỉ sửa tài liệu (9 tệp, +238/−27). Chưa có PR.

**Đối chiếu cột Minh chứng trên `main` với hồ sơ gốc** (theo yêu cầu của DO TV2):

| Hàng | Hồ sơ gốc | Kết quả |
|---|---|---|
| T03 | TV3 số 23 (21:31 ngày 19/11): chấp nhận `5c6d226`, đã ghi trên GitHub | Khớp |
| T06 | TV3 số 21: QĐ‑2 | Khớp |
| T09 | TV3 số 04 và 23. Thân PR #13 đã bổ sung câu nghiệm thu | Khớp |
| T12, T15 | TV3 số 21 | Khớp. T12‑R1 còn mở |
| T07, T10 | TV1 số 14 | Khớp |
| T08, T11 | TV1 số 17 và 20 | Khớp |
| T14 | Chỉ có trong hồ sơ của TV2. TV1 không có hồ sơ chấp nhận T14-QAC-3b, cũng không có chấp nhận 4 tệp dùng chung | **Chưa có hồ sơ gốc** |
| T17 | Tracker ghi "Chờ kiểm tra", đúng thực tế. TV1 không có hồ sơ chấp nhận T17-QAC-3 | Đúng trạng thái |

**Leader chưa xác minh được:** CI và bình luận trên GitHub. Lý do: phiên Leader không đăng nhập `gh`.

## 2. Đánh giá

1. **Mã trên `main` đúng như mô phỏng**, không có thay đổi ngoài các SHA đã QA. Nhóm hoàn thành **14/21 (66,7%)**: TV1 4/7, TV2 5/7, TV3 5/7. T17 đã có mã trên `main` nhưng chưa tính là hoàn thành.
2. **Hai điều kiện của QĐ‑3c đã bị vượt.**
   - #20 vào `main` trước khi DO TV1 chấp nhận 4 tệp dùng chung (`App.tsx`, `App.shell.test.tsx`, `api/resources.ts`, `api/types.ts`).
   - #21 vào `main` trước khi có hồ sơ DO TV1 chấp nhận T17-QAC-3.
   - Rủi ro kỹ thuật thấp: 4 tệp dùng chung đã chạy trong T14-QAC-3b, và T17-QAC-3 là PASS.
   - Xử lý: **không revert**. DO TV1 ghi bù hồ sơ. Nếu DO TV1 không chấp nhận phần nào, DO TV2 sửa bằng PR mới.
   - Hàng T14 trên `main` ghi "Hoàn thành". Leader để nguyên, ghi là "hoàn thành có điều kiện" cho tới khi DO TV1 ghi hồ sơ.
3. **TV1 giờ là đường găng.** Hồ sơ TV1 dừng ở số 22 (18/11, 18:31), và trên remote chưa có nhánh T13 hay T16. Mọi việc còn lại phụ thuộc chuỗi này:
   - T13 → T16
   - T16 → T18 (TV3, theo tracker cần T16 và T17)
   - T18 → T19, T20, T21

   Giai đoạn B đã mở từ 18:40 ngày 19/11, nhưng chưa thấy TV1 phát lượt nào.
4. **QA hồi quy trên `main`.** DO TV2 chạy được ngay, nhưng **chỉ tính là QA nội bộ** (T17-QAN hồi quy). QA chéo của bản cốt lõi diễn ra qua T16 (Playwright, TV1) và T18 (đối chiếu số liệu, TV3), cả hai chạy trên `main` sau G3.
5. **T18 "PASS ghim `a920150`".** Chưa có SHA mới trên `tv3/t18-doi-chieu` (vẫn `33eb739`), và tracker ghi T18 phụ thuộc T16. Leader đề xuất:
   - T18 giai đoạn 1 (bộ nạp, đối chiếu số liệu) chạy luôn trên `main` `63916b8`, vì `main` đã chứa `a920150`.
   - Không chờ T16 cho phần này.
   - Phần đo thời gian phản hồi và luồng giao diện mới chờ T16.

   DO TV3 quyết.
6. **T20-IMP-1 (chỉ sửa tài liệu):** cho mở PR. Thay đổi `tham_so` trong ví dụ `rui-ro.json` ảnh hưởng T13, nên DO TV1 phải xem trước khi merge.

## 3. Đề xuất Chủ dự án quyết

| Mã | Nội dung | Đề xuất Leader |
|---|---|---|
| QĐ‑4 | Bằng chứng QA có đưa vào repo không | Đưa vào `docs/qa/<task>/` qua một PR riêng của mỗi TV, chỉ gồm biên bản và log rút gọn. Chủ PR chạy quét bí mật trước (khoá, cookie, CSRF, `.env`). Không đưa DB dump hay tệp mẫu thô lớn |
| QĐ‑5 | Lịch tuần thực tế | Chủ dự án cho ngày khởi động. Leader tính hạn G4 (tuần 12) và G5 (tuần 14), ghi vào tracker qua PR chốt kế tiếp |
| QĐ‑10 (mới) | Định dạng gói nộp và tag | Tag có chú thích `g4-ban-cot-loi` trên `main` khi T13, T16, T17, T18 xong. Tag `v1.0` khi G5 xong. Gói nộp gồm: `git archive` của tag; tài liệu PDF (báo cáo, kiến trúc, ERD, API, hướng dẫn cài đặt); slide; biên bản QA đã lọc bí mật. Không chứa `.env` hay khoá nhà cung cấp. Nếu môn học có quy định khác thì theo quy định đó |
| QĐ‑11 (mới) | Điều kiện QĐ‑3c bị vượt ở #20 và #21 | Không revert. DO TV1 ghi bù hồ sơ. Từ nay PR chỉ merge khi đủ điều kiện ghi trong lệnh Leader |

## 4. Tin gửi DO TV2

```text
LEADER → DO TV2 · 09:55 +07 ngày 20/11 · Đã nhận tin PR #22. Leader xác minh main 63916b8 khớp.
- #19 b7877ac (đầu 6329d61); #20 b7bff7f, cây = ghép(c75cfdf, b7877ac); #21 56666f5, cây = ghép(a920150, b7bff7f); #22 chỉ đổi tracker. Mọi SHA nghiệm thu đã nằm trong main. Nhóm 14/21.
- Cột Minh chứng: đã đối chiếu với hồ sơ gốc TV3 (số 04, 21, 23) và TV1 (số 14, 17, 20), đều khớp. Riêng T14 (chấp nhận T14-QAC-3b và 4 tệp dùng chung) và T17-QAC-3 chưa có hồ sơ gốc của DO TV1.
- Ghi nhận: #20 và #21 vào main trước điều kiện QĐ-3c. Không revert. Chờ DO TV1 ghi bù. Nếu DO TV1 không chấp nhận phần nào thì sửa bằng PR mới.
- Cho phép:
  · mở PR T20-IMP-1 (tv2/t20-imp-1b 571d493, chỉ tài liệu). Ví dụ rui-ro.json đổi tham_so, nên DO TV1 phải xem trước khi merge;
  · chạy QA hồi quy trên main 63916b8 (dựng sạch, suite, demo-flow, kiểm tra bảo mật). Ghi là QA nội bộ T17-QAN-hoi-quy.
- T20-IMP-2 (đóng gói) chờ Chủ dự án chốt QĐ-10 (định dạng gói nộp, tag), QĐ-4 và QĐ-5. Leader đã trình đề xuất.
- Không mở lượt IMPLEMENT nào khác. Trả lời câu hỏi API rủi ro cho TV1 khi TV1 làm T13.
```

## 5. Tin gửi DO TV1 (chủ máy dán sang Codex)

```text
LEADER → DO TV1 · 09:55 +07 ngày 20/11 · TV1 hiện là đường găng của dự án. Cần phát giai đoạn B ngay và ghi bù ba hồ sơ.
main 63916b8a22edc30223ca69636c1751467009c9b9 đã gồm: T07/T10 (#19), T14 (#20), T17 (#21).
1) Ghi hồ sơ docs\tv1\dieu-phoi-2026-11-18\, đánh số từ 23:
   a) chấp nhận T14-QAC-3b 12/12 (DO TV1 đã chốt trong chat, hiện chỉ TV2 ghi lại);
   b) chấp nhận 4 tệp frontend dùng chung trong PR #20: App.tsx, App.shell.test.tsx, api/resources.ts, api/types.ts. Đây là phần TV2 giải xung đột trên bản ghép 6329d61. PR đã merge; nếu không chấp nhận thì nêu chỗ cần sửa, DO TV2 sửa bằng PR mới;
   c) chấp nhận T17-QAC-3 (PASS −0,03%). Ba việc dựng sạch, suite và tải chỉ do DO TV2 tự kiểm; ghi chú điều này. Tiêu chí 13 chuyển sang T16.
2) Phát ngay giai đoạn B (07_Prompt_DO_TV1.md mục 6). Vì T14 và T17 đã vào main, NỀN ĐỔI THÀNH MAIN:
   - T13-IMP-2: nhánh tv1/t13-rui-ro tạo từ main 63916b8. Gửi DO TV3 yêu cầu T13-QAC-1 khi có bàn giao.
   - T16-IMP-1: nhánh tv1/t16-playwright tạo từ main 63916b8. Làm trước khung Playwright và ca giao dịch, Dashboard, /admin. Merge T13 khi T13 PASS. Ca bắt buộc thay tiêu chí 13 của T17: HTTPS loopback, ignoreHTTPSErrors, không cài chứng chỉ vào máy.
3) Xem ví dụ rui-ro.json trong PR T20-IMP-1 (thêm tham_so ở 10 ví dụ) trước khi T13 dùng.
4) Đóng #7 và #12 kèm link sang #19, nếu chưa đóng.
Báo Leader: số hồ sơ đã ghi, SHA nền và tên nhánh T13, T16.
```

## 6. Tin gửi DO TV3 (chủ máy dán sang Codex)

```text
LEADER → DO TV3 · 09:55 +07 ngày 20/11 · Đã nhận hồ sơ 23 (chấp nhận 5c6d226, thân PR #13). Chuỗi đã xong: #1, #13–#16 vào main. TV3 hoàn thành 5/7.
- main 63916b8 gồm cả T14 (#20) và T17 (#21, chứa a920150).
- Đề xuất T18 giai đoạn 1 (bộ nạp, đối chiếu số liệu với stack) chạy luôn trên main 63916b8, không chờ T16. Phần đo thời gian phản hồi và luồng giao diện chờ T16. Nếu đồng ý, phát T18-IMP-3 trên tv3/t18-doi-chieu (33eb739); merge main vào nhánh trước.
- QĐ-9 (ngưỡng 20 giây) và QA-T12-01 vẫn chờ DO TV3 chốt.
- Xem các hàng TV3 trong tracker trên main; cần sửa chữ thì báo DO TV2 (PR nhỏ).
- Chuẩn bị nhận T13-QAC-1 từ DO TV1.
```
