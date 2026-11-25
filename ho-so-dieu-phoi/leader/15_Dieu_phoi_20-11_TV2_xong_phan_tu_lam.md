# Leader điều phối · TV2 đã xong phần tự làm, chuyển trục sang TV1 và TV3 · 14:20 ngày 20/11/2026 (UTC+07)

Tệp này thay phần tin gửi trong tệp 14. Tin lúc 09:55 chưa được gửi vì lệnh gửi bị ngắt, và nay phần lớn nội dung đã lỗi thời.

## 1. Leader đã xác minh trên remote lúc 14:18

- **`main` = `8b8e987`.** Các PR #23–#27 của TV2 đã vào `main`. Cây `main` bằng cây đầu PR #27.
  - #23: T20-IMP-1, tài liệu.
  - #24: T17-IMP-6, sửa seed UTF-8.
  - #25: T20-IMP-2, công cụ đóng gói.
  - #26: T20-IMP-4, tài liệu.
  - #27: T20-IMP-5, README.
- **Mã ứng dụng** (`backend/app`, `backend/alembic`, `frontend/src`) không đổi so với `a920150`, SHA mà T17-QAC-3 đã kiểm. Phần thêm vào `deploy/` chỉ gồm script đóng gói và sửa script seed.
- **Gói tạm** `C:\iprm-pack-out\official\iprm-submission-cda3072.zip`: Leader tự tính SHA-256 được `58e1ad0c…be33`, khớp `SHA256SUMS`.
- **Không có nhánh T13 hay T16 trên remote.**
- **Leader chưa xác minh:** CI và bình luận trên GitHub. Biên bản T18-QAC-1A ở `C:\iprm-t18-out` mới đọc qua hồ sơ của TV2, chưa đọc trực tiếp.

## 2. Các task TV2 đảm nhận

| Task | Trạng thái | Căn cứ | Còn thiếu |
|---|---|---|---|
| T02 | ✅ Hoàn thành | Trên main từ trước | — |
| T05 | ✅ Hoàn thành | Trên main từ trước | — |
| T08 | ✅ Hoàn thành | PR #17, TV1 số 17 và 20 | — |
| T11 | ✅ Hoàn thành | PR #18, TV1 số 20, F01 đóng | — |
| T14 | ✅ Hoàn thành | PR #20, TV1 số 23 và 24: chấp nhận T14-QAC-3b 12/12 và 4/4 tệp dùng chung | — |
| T17 | 🔍 Mã đã trên main, chưa đóng | PR #21 và #24. TV1 số 24 chấp nhận T17-QAC-3 | Tiêu chí 13 (chạy qua T16 của TV1); T18 PASS (TV3) |
| T20 | ⏳ Phần TV2 tự làm đã xong | IMP-1…5 đã vào main; gói tạm `cda3072` đã diễn tập | Gói cuối dựng lại sau T13/T16; T20-QAC-1 chính thức trên gói cuối (TV1 kiểm) |

TV2 còn hai việc **trong vai người kiểm**:
- **T18:** phần A đã chấp nhận. Còn phần B (đối chiếu đầu ra của TV3) và giai đoạn 2 (giao diện, trên gói cuối).
- **T21:** kiểm khi TV3 bàn giao.

**Kết luận:** TV2 đã làm đủ mọi phần không phụ thuộc người khác. 5/7 task hoàn thành. T17 và T20 không thể đóng cho tới khi TV1 xong T13 → T16 và TV3 xong T18. Leader đồng ý với nhận định trong hồ sơ TV2 số 94.

**Về T18-QAC-1 phần A:**
- Đây là QA chéo đúng vai: TV2 là người kiểm T18. Agent QA độc lập với TV3, nên kết quả được tính.
- Ba ca lỗi nguồn giá P-01, P-02, P-03 và lượt chạy lại đều đạt.
- 2 FAIL của QA không phải lỗi phần mềm:
  - Một là lỗi tài liệu về tệp chồng. Đã sửa ở PR #27.
  - Một là phép thử thiết kế chưa chồng lấp được hai lượt.

## 3. TV2 đã yêu cầu gì cho TV1 và TV3, và đã có trả lời chưa

Hồ sơ TV2 số 82 nêu bốn điều kiện ngoài TV2:

| # | Yêu cầu của TV2 | Người làm | Trạng thái 14:20 |
|---|---|---|---|
| 1 | Hồ sơ chấp nhận T17-QAC-3 | DO TV1 | **Đạt** (TV1 số 24) |
| 2 | T13 rồi T16, kèm verdict tiêu chí 13 a–f | TV1 làm, TV3 kiểm | **Chưa bắt đầu.** Phiếu T16 đã có (TV1 số 25), nhưng **T13-IMP-2 chưa phát**. Không có nhánh |
| 3 | T18 bàn giao để TV2 nghiệm thu | TV3 | **Chờ Chủ dự án** cho mở sớm T18-IMP-3 (TV3 số 25) |
| 4 | T20-QAC-1 dựng từ gói | TV1 | **BLOCKED** vì môi trường: phiên Codex của TV1 bị WSL từ chối (`E_ACCESSDENIED`). Gói không lỗi: phần checksum, manifest và VERSION đều PASS |

**Có, TV2 đã yêu cầu, và giờ đến lượt TV1 rồi TV3**, đúng thứ tự Chủ dự án chốt (TV2 → TV1 → TV3).

## 4. Đề xuất của Leader

1. **TV1 phát T13-IMP-2 ngay, nền `main` `8b8e987`.** Đây là việc chặn nhiều nhất: T16, T17, T18 giai đoạn 2, T20 và T19 đều chờ nó. Song song, IMPLEMENT T16 dựng khung Playwright và các ca giao dịch, Dashboard, `/admin` (phiếu số 25 đã cho phép).
2. **Chủ dự án cho TV3 mở sớm T18-IMP-3** theo phiếu TV3 số 25. Leader đề xuất đồng ý. Lý do:
   - Nhánh `tv3/t18-doi-chieu` không phải tổ tiên của nhánh nào khác, nên làm sớm không gây xung đột.
   - Phần A của TV2 đã chứng minh harness dùng được.
   - Phần đối chiếu engine/API làm được ngay, rút ngắn đường găng.

   Nền: `63916b8` hoặc `8b8e987` đều được, vì mã ứng dụng giống hệt nhau. Bằng chứng ghi SHA thực tế của stack.
3. **T20-QAC-1: hoãn lượt chính thức tới gói cuối.** Gói tạm chưa có T13, nên chạy chính thức bây giờ sẽ phải chạy lại. Trước khi có gói cuối, cần gỡ chặn môi trường cho QA của TV1. Leader đề xuất cách (a). Lượt thử của TV2 trên gói tạm là không cần, vì TV2 đã tự diễn tập (hồ sơ số 81).
   - **(a)** Chủ dự án mở một phiên Claude Code riêng trên máy này, chạy phiếu QA do DO TV1 soạn. Kết quả tính là QA chéo nếu DO TV1 chốt tiêu chí trước và tự chấp nhận verdict.
   - **(b)** Cấp quyền WSL và Docker cho phiên Codex của TV1.
4. **TV2 giữ chế độ chờ.** Trả lời câu hỏi API rủi ro cho TV1. Nhận bàn giao T18 để làm phần B. Không mở lượt IMPLEMENT mới khi chưa có phát hiện.

## 5. Tin gửi DO TV1 (chủ máy dán sang Codex)

```text
LEADER → DO TV1 · 14:20 +07 ngày 20/11 · TV2 đã xong phần tự làm; TV1 giờ là đường găng. Phát T13-IMP-2 ngay.
Đã nhận hồ sơ 23–26: ghi bù T14 (4/4 tệp dùng chung) và T17-QAC-3 đã đủ. T14 đóng hẳn; T17 còn tiêu chí 13 (T16) và T18.
main = 8b8e987b418fe382237d929c5b08a66509e7312f (PR #1, #13–#27). Mã ứng dụng = a920150. Trên remote chưa có nhánh T13, T16.
1) T13-IMP-2, PHÁT NGAY: nhánh tv1/t13-rui-ro tạo từ 8b8e987. Màn hình rủi ro và heatmap nối getRisk (T14, hợp đồng docs/hop-dong/openapi.yaml, ví dụ mau/rui-ro.json đã có tham_so). Khi bàn giao, gửi DO TV3 yêu cầu T13-QAC-1. Hỏi DO TV2 về API nếu cần.
2) T16-IMP-1 song song (phiếu số 25): nhánh tv1/t16-playwright từ 8b8e987. Làm khung, các ca giao dịch, Dashboard, /admin. Merge T13 khi T13 PASS. Ca rủi ro và verdict tiêu chí 13 a–f chạy trên gói cuối.
3) T20-QAC-1: giữ BLOCKED. Lượt chính thức chạy trên gói cuối (sau T13/T16). Trước đó, DO TV1 chốt sẵn phiếu QA (tiêu chí như hồ sơ 26). Môi trường: Chủ dự án mở một phiên Claude riêng trên máy có Docker để chạy phiếu của DO TV1, hoặc cấp WSL/Docker cho phiên Codex. DO TV1 tự chấp nhận verdict.
4) Đóng #7 và #12 kèm link sang #19, nếu chưa đóng (hồ sơ 23 ghi còn cần đối chiếu GitHub).
Báo Leader: SHA nền, tên nhánh T13 và T16, giờ phát.
```

## 6. Tin gửi DO TV3 (chủ máy dán sang Codex)

```text
LEADER → DO TV3 · 14:20 +07 ngày 20/11 · Đã nhận hồ sơ 24–26. QĐ-9 và QA-T12-01 ghi là đã chốt.
- main = 8b8e987. Mã ứng dụng giống 63916b8 và a920150 (chỉ khác tài liệu, script seed và công cụ đóng gói).
- TV2 đã chấp nhận T18-QAC-1 phần A (P-01/P-02/P-03, chạy lại, requests.jsonl, không rò khoá). Hồ sơ TV2_DO2_90; biên bản C:\iprm-t18-out\BIEN_BAN_T18-QAC-1A.md. Harness dùng được. Lưu ý: mọi lệnh compose trên project dựng với compose.t18-stub.yaml phải truyền cùng bộ -f (README mục 5 đã sửa ở PR #27).
- T18-IMP-3 mở sớm: [Chủ dự án ĐÃ DUYỆT / CHƯA DUYỆT]. Nếu đã duyệt, phát phiếu số 25. Nền stack 63916b8 hoặc 8b8e987 đều được; ghi SHA thực tế của stack. Sau đó IMP-4 phần CSV, API và đối chiếu. Bàn giao cho DO TV2 làm phần B.
- Đo hiệu năng (QĐ-9) và đối chiếu UI chờ gói cuối có T13 và T16.
- Chuẩn bị nhận T13-QAC-1 từ DO TV1. TV1 được yêu cầu phát T13-IMP-2 ngay.
```

## 7. Tin gửi DO TV2

```text
LEADER → DO TV2 · 14:20 +07 ngày 20/11 · Đã xác minh main 8b8e987 (PR #23–#27). Mã ứng dụng = a920150. SHA-256 gói tạm khớp. TV2 đã xong mọi phần tự làm được; Leader đồng ý với hồ sơ 94.
- T14 đóng hẳn: DO TV1 chấp nhận 4/4 tệp dùng chung (TV1 số 23). T17 còn tiêu chí 13 và T18.
- Ghi nhận T18-QAC-1 phần A: chấp nhận, đúng vai người kiểm.
- T20-QAC-1 thử trên máy DO: KHÔNG chạy. Lượt chính thức làm trên gói cuối, phiếu do DO TV1 soạn, môi trường do Chủ dự án bố trí.
- Chờ: T13 và T16 (TV1), T18 bàn giao (TV3). Nhận câu hỏi API rủi ro từ TV1. Khi T13 và T16 vào main: dựng gói cuối (T20-IMP-3 lặp), rồi T18 giai đoạn 2 và PR đóng hàng T17, T20.
- Dọn (chủ máy): C:\iprm-t18-run (có deploy\.env chứa khoá), C:\iprm-t03-imp-fce1c14.
```
