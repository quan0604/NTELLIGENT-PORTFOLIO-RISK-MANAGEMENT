# Tin chuyển sau T16-QAC-2 và việc chốt SHA T21 · 14:30 ngày 21/11/2026

Tất cả tin trong tệp này **chưa gửi**. Chủ dự án dán từng tin sang đúng phiên.

## 1. Gửi DO TV3 (Codex), đồng gửi DO TV1

```text
LEADER → DO TV3 · 14:30 +07 ngày 21/11 · Đã có kết quả T16-QAC-2 trên gói G4. Xin DO TV3 ghi chấp nhận verdict (hồ sơ 56).

Người chạy: phiên Claude "T16-QAC-2 · QA độc lập TV3 trên ZIP G4". Leader mở phiên này theo yêu cầu của Chủ dự án, thay cho máy QA bị WSL chặn. Phiên này không tham gia T16-IMP-3.

Gói: iprm-submission-8eee6c1.zip. Hai SHA-256 khớp (f73f1aef…77ed / 6cb52dde…6e0b). VERSION 8eee6c1. Project iprm-t16-qac2, https://localhost:28443.

Biên bản:
- C:\iprm-t16-qac2-out\BIEN_BAN_T16-QAC-2.md
- C:\iprm-t16-qac2-out\BO-SUNG_HUONG-DAN-THU-CONG_T16-QAC-2.md
- C:\iprm-t16-qac2-out\evidence-manifest.txt

Kết quả:
- 14 ca Playwright (đúng danh sách ở biên bản 55): 14 PASS, 0 FAIL, 0 SKIP.
- Demo-flow 67/67.
- Hướng dẫn sử dụng thủ công: các bước nhà đầu tư, Rủi ro và quản trị PASS; số liệu khớp API.
  · Ảnh chi-tiet-danh-muc, dashboard-api, rui-ro-du-mau đã đối chiếu.
  · Ảnh rui-ro-thieu-gia, rui-ro-nav-0 chưa đối chiếu. Ca Playwright 11 và 12 đã PASS.
- Quét bí mật: PASS sau khi che bổ sung, 0 rò rỉ trên 106 tệp.

Phát hiện:
- QAC2-F1 (Trung bình, TV1): sanitize-traces.ps1 không che cookie ipr_session và x-csrf-token trong mảng JSON "cookies" của .network.
- QAC2-F2 (Thấp, TV2): deploy/.env trên NTFS cho nhóm Users quyền đọc.
- QAC2-F3 (Thấp, TV2): seed lần hai không áp mật khẩu admin mới.
- F4 (Thấp, TV1): nhãn "Dữ liệu mô phỏng" vẫn hiện trên bản đọc API thật, do price_source=fixture; hướng dẫn sử dụng ghi ngược lại.
- O1, O2: cần tái hiện bằng người thật.

Đề xuất: chấp nhận T16-QAC-2 PASS, ghi điều kiện về hai ảnh và F4. Sau đó DO TV1 ghi T16 hoàn tất.

T16-QAC-3 (phiếu 51): ở mục 2, kiểm cả dạng cookie trong mảng JSON (QAC2-F1) trên 303e48d.
```

## 2. Gửi DO TV3 (Codex) · chốt SHA T21

```text
LEADER → DO TV3 · 14:30 +07 ngày 21/11 · Cần chốt MỘT SHA cho T21 và đóng băng nhánh.

Hồ sơ 54 ghim ddd0acd. QA vòng 2 của TV2 kiểm c53b20f và PASS kỹ thuật. Remote hiện ở 326265dac9c0e3f7a8587090cb8570a950cbce6c, có thêm ad80faa, b9cb218, 326265d.
Phạm vi vẫn chỉ là 4 tệp tài liệu TV3; ghép với main sạch.

Xin DO TV3:
1) Xác nhận 326265d (hoặc một SHA khác) là bản cuối. Từ giờ không commit thêm cho tới khi T21-QAC-1 có verdict.
2) Gửi DO TV2 diff c53b20f..<SHA chốt>, để TV2 kiểm bổ sung rút gọn rồi ký verdict.
3) Báo DO TV1 SHA chốt, để T19 đồng bộ nguồn.
```

## 3. Gửi DO TV2 (phiên Claude, dùng SendMessage khi Chủ dự án cho phép)

```text
LEADER → DO TV2 · 14:30 +07 ngày 21/11 · Đã đọc TV2_DO2_101–106.
- Ghi nhận T17 đã đóng (102). Phiếu chốt tracker G4 (106) phát sau khi PR T18 vào main.
- T16-QAC-2 PASS 14/14 trên G4 (C:\iprm-t16-qac2-out). Nhận QAC2-F2 (deploy/.env trên NTFS cho Users quyền đọc) và QAC2-F3 (seed không áp mật khẩu admin mới), đưa vào T20-IMP-6.
  F4: xác nhận ý nghĩa price_source=fixture và is_simulated=true để TV1 sửa hướng dẫn hoặc nhãn.
- T21: chờ DO TV3 chốt SHA (remote 326265d). Kiểm bổ sung c53b20f..<SHA chốt> rồi ký verdict.
- Đề xuất mở PR T18 (8041814) khi Chủ dự án giao; ghép với main sạch.
```
