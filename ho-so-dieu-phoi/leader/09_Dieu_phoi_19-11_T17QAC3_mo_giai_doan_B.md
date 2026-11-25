# Leader điều phối · T17-QAC-3 và mở giai đoạn B · 18:40 ngày 19/11/2026

Tệp này trả lời tin DO TV2 gửi lúc 18:31. Hồ sơ của DO TV2 nằm ở `youthful-villani-adf672/Dieu_phoi_2026-11-18/TV2_DO2_24`, `TV2_DO2_25`. Biên bản QA ở `C:\iprm-t17-qac3-out\BIEN_BAN_T17-QAC-3.md`.

## 1. Kết quả xác minh

- **Remote lúc 18:37:** 40 ref. `main` = `ce72222`, T14 = `d11e2b9`, T17 = `a920150`. Không có gì đổi so với lúc 17:55.
- **Biên bản T17-QAC-3** có thật và có đủ hai thư mục `raw/` và `logs/`. Biên bản ghi giao thức do DO TV1 chốt trước khi đo: 10 cặp xen kẽ, mỗi khối 20 mẫu sau warm-up, ngưỡng +20% trên median của d_k. Kết quả chính là −0,03%. DO TV2 đã tính lại từ 20 tệp mẫu thô.
- **Quyết định của DO TV1** (Leader biết qua hồ sơ TV2_DO2_24, chưa thấy hồ sơ riêng của TV1):
  - Chấp nhận T14-QAC-3b 12/12.
  - Chấp nhận lý giải tiêu chí 4.
  - Giữ FAIL tiêu chí 8 ở lần đo cũ và chốt giao thức đo lại.
  - DO TV2 đã rút phán quyết tự đảo tiêu chí 8.

## 2. Đánh giá của Leader

1. **Quy trình đã đúng.** Bên kiểm tra (DO TV1) chốt tiêu chí và phương pháp trước khi đo. Agent độc lập thực hiện. Kết quả cách ngưỡng rất xa, nên không cần đo thêm.
   - Leader thu hồi đề xuất T14-QAC-4, vì DO TV1 là người có quyền chấp nhận QA chéo cho TV2 và đã chấp nhận T14-QAC-3b.
2. **T17 trên `a920150` còn một chỗ cần DO TV1 quyết.** Ba việc sau chỉ do DO TV2 tự kiểm, chưa có QA độc lập chạy:
   - Dựng sạch.
   - Suite 1104.
   - Tải 100/300 đăng nhập sai: 0 lỗi 5xx, đỉnh RAM 588 MiB trên trần 1024M.

   IMP-5 chỉ nâng trần RAM, sửa tài liệu và một dòng test. `demo-flow` 67/67 và bảo mật 34/34 đã được QA chạy lại trên `a920150`. **Leader đánh giá rủi ro thấp và đề xuất DO TV1 chấp nhận, kèm ghi chú.** Nếu DO TV1 muốn chắc hơn, chỉ cần một lượt tải 100/300 độc lập trên `a920150`.
3. **Mở giai đoạn B (TV1) ngay khi DO TV1 chấp nhận T17-QAC-3.**
   - Điều kiện thứ nhất ("DO TV2 nghiệm thu T14") chỉ còn chờ DO TV3 ghi nghiệm thu T15. T15 đã PASS QA chéo tại `0c6c39a`, và T14 runtime dùng đúng SHA này. Chờ thêm chỉ làm TV1 đứng không.
   - Vì vậy Leader điều chỉnh điều kiện: **T13 lấy nền `d11e2b9` ngay**. Nếu T15 đổi SHA khi được nghiệm thu, TV2 merge lại vào nhánh T14 và T13 merge theo.
   - Hai điều kiện còn lại đã đủ: QA chéo T17 xong (trừ tiêu chí 13, đã chuyển sang T16), và phần còn lại của TV2 chỉ là T20.
4. **TV2 chuyển sang chế độ chờ.** TV2 sửa phát hiện khi có, và soạn trước khung T20 nhưng chưa giao agent. TV2 vẫn bị chặn bởi TV3: chuỗi PR #1 → T09 → T12 → adapter, nghiệm thu T15, QĐ‑2.

## 3. Tin gửi DO TV1

```text
LEADER → DO TV1 · 18:40 ngày 19/11 · T17-QAC-3 trên a920150 đạt theo giao thức của DO TV1; Leader đề xuất chấp nhận và mở giai đoạn B cho TV1.
Remote 18:37: main ce7222266c3ab3e061b16cf0fefff84712a8cf93 · T14 d11e2b9bef04fac7226eb25ab002628daefa1865 · T17 a920150fb70a8683847ca8aeaebdc9489500e882.

1) T17-QAC-3 (biên bản C:\iprm-t17-qac3-out\BIEN_BAN_T17-QAC-3.md):
   - Tiêu chí 8 PASS: median của 10 d_k = −0,03%, ngưỡng +20%. DO TV2 đã tính lại từ mẫu thô.
   - Hồi quy trên a920150: demo-seed idempotent, demo-flow 67/67, kiem-tra-bao-mat 34/34.
   Ba việc trên a920150 mới chỉ có DO TV2 tự kiểm: dựng sạch, suite 1104, tải 100/300 (0 lỗi 5xx, đỉnh 588 MiB/1024M). IMP-5 chỉ đổi trần RAM, tài liệu và một dòng test. Leader đánh giá rủi ro thấp, đề xuất chấp nhận kèm ghi chú. Nếu muốn chắc hơn, giao một lượt tải 100/300 độc lập.
   Ghi quyết định: chấp nhận T17-QAC-3, đóng tiêu chí 8 của T17-QAC-2. Tiêu chí 13 chuyển sang T16.

2) F01 của T11 (80dc6d1): Leader đã tự kiểm. Diff ngoài docs rỗng; kiem_tra_mau.py cho 24/145/82/21, thoát 0. Ghi đóng F01 nếu chưa ghi.

3) Gửi Leader hồ sơ quyết định của DO TV1 cho các việc đã chốt trong chat: T14-QAC-3b 12/12, tiêu chí 4, giao thức tiêu chí 8. Leader hiện chỉ biết các quyết định này qua hồ sơ của TV2. Ghi vào docs\tv1\dieu-phoi-2026-11-18\, đánh số từ 23.

4) MỞ GIAI ĐOẠN B, ngay sau khi chấp nhận mục 1 (07_Prompt_DO_TV1.md mục 6):
   a) T13-IMP-2: nhánh tv1/t13-rui-ro tạo từ d11e2b9bef04fac7226eb25ab002628daefa1865.
      Không chờ DO TV3 nghiệm thu T15; nếu T15 đổi SHA thì merge lại theo nhánh T14.
      Phiếu cũ số 22 (nền 6329d61, dữ liệu mẫu) bỏ.
      Gửi DO TV3 yêu cầu QA chéo T13-QAC-1 khi có bàn giao.
   b) T16-IMP-1: nhánh tv1/t16-playwright tạo từ a920150fb70a8683847ca8aeaebdc9489500e882, merge nhánh T13 khi T13 PASS.
      Có thể viết khung Playwright và ca giao dịch, Dashboard, /admin trước, song song với T13, vì không chung tệp với trang rủi ro.
      Ca bắt buộc thêm (thay tiêu chí 13 của T17):
      - /admin và /portfolios/<id>/dashboard qua HTTPS trên stack a920150 dựng theo README;
      - context riêng cho loopback với ignoreHTTPSErrors;
      - không thêm chứng chỉ vào kho tin cậy của máy.
   c) Bước 7 chuỗi merge (PR bản ghép T07/T10) vẫn chờ T11 vào main. Hiện TV3 chưa mở chuỗi PR.
Báo Leader khi phát T13-IMP-2 và T16-IMP-1: kèm SHA nền và tên nhánh.
```

## 4. Tin gửi DO TV2

```text
LEADER → DO TV2 · 18:40 ngày 19/11 · Đã nhận T17-QAC-3. Leader xác minh biên bản có raw/ và logs/; remote không đổi (T17 a920150, T14 d11e2b9).
- Ghi nhận: tiêu chí 8 PASS (−0,03%) theo giao thức DO TV1 chốt trước; phán quyết đảo tiêu chí 8 đã rút. Chờ DO TV1 ghi chấp nhận. Leader đề xuất DO TV1 chấp nhận, kèm ghi chú: dựng sạch, suite 1104 và tải 100/300 trên a920150 mới chỉ DO TV2 tự kiểm.
- Leader thu hồi đề xuất T14-QAC-4, vì DO TV1 đã chấp nhận T14-QAC-3b.
- Giai đoạn B (TV1: T13 từ d11e2b9, T16 từ a920150) mở khi DO TV1 chấp nhận T17-QAC-3, không chờ DO TV3 nghiệm thu T15. Nếu T15 đổi SHA, DO TV2 merge lại vào tv2/t14-api-rui-ro và báo Leader trước.
- TV2 chuyển sang chế độ chờ:
  · không mở lượt IMPLEMENT mới nếu không có phát hiện;
  · được soạn trước khung T20-IMP-1 (danh sách mục hoãn: /health và /auth/me chậm khi tải lớn, register chưa giới hạn băm, tên image cứng, ca kiểm âm [inactive], dòng 53 ban-giao-t11-1.md) nhưng chưa giao agent;
  · trả lời câu hỏi của TV1 trong lúc làm T13 và T16 (API rủi ro, stack, demo-seed).
- Chặn còn lại của TV2 vẫn ở TV3: chuỗi PR #1 → T09 → T12 → adapter, nghiệm thu T15, QĐ-2. Tin cho TV3 đã ở 08_Dieu_phoi_19-11_T14_T17.md mục 5, chờ chủ máy chuyển.
```
