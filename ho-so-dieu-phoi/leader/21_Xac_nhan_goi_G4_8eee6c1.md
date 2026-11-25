# Leader xác nhận gói cuối G4 · 08:30 ngày 21/11/2026 (UTC+07)

## 1. Kết luận

**`iprm-submission-8eee6c1.zip` là gói G4 chính thức.** Từ nay mọi lượt kiểm trên gói đều dùng đúng tệp này. Không dựng lại gói G4 với cùng tên.

| Mục | Giá trị |
|---|---|
| Tệp | `C:\iprm-t17-do-d8d11e6-pack5\sh\iprm-submission-8eee6c1.zip`, 1.531.708 byte, 341 tệp |
| SHA-256 ZIP | `f73f1aefc0c4752457db8308de9d00e10d7024d5e9ba4734b80602ecda0a77ed` |
| SHA-256 `MANIFEST.txt` | `6cb52dde1eb46d6f6df148b6bc566e269935923adea28b70025bafdd08a36e0b` |
| `SHA256SUMS` cùng thư mục | Khớp cả hai dòng |
| SHA nguồn (VERSION) | `8eee6c142d688fad0991d1be9f4cdbed46e45aee`, ngày 2026-11-20T22:20:22+07:00, là merge commit của PR #29 trên `main` |

## 2. Leader đã tự kiểm lúc 08:25

- Tính lại SHA-256 của ZIP và manifest: khớp hai giá trị TV1 nêu, và khớp `SHA256SUMS`.
- Giải nén ZIP vào thư mục tạm, rồi so với `git archive 8eee6c1`. Hai bên khác nhau ở đúng hai thư mục mà `deploy/make-package.sh` cố ý loại: `Ke_hoach_phan_cong/` và `.github/`.
  - Với 341 tệp còn lại, nội dung giống nhau khi bỏ qua khác biệt CRLF. Khác biệt CRLF đến từ cấu hình `core.autocrlf` của máy Leader, không nằm trong gói.
- Gói có đủ phần T13 và T16: `frontend/src/features/risk`, `frontend/e2e`, `frontend/playwright.config.ts`, `docs/tv1/huong-dan-su-dung.md`.

## 3. Kết quả đã có trên gói này

Leader đã đọc báo cáo `C:\iprm-t16-imp3-evidence\BAO-CAO-T16-IMP-3.md`.

| Lượt | Kết quả |
|---|---|
| **T16-IMP-3** (TV1) | **PASS.** Hai volume mới, mỗi volume 14/14, 0 fail, 0 skip. Số Dashboard/Risk trên UI khớp API: NAV 1.018,00 USD, TWR 1,80%, AAPL 51,08%, tiền mặt 48,92%. Ở mốc 15/10: 50,35% / 49,65%, MDD 0,50% |
| **Tiêu chí 13 a–f của T17** | **a–f PASS.** Mục e có ghi chú: 11 dòng "Failed to load resource" đến từ các ca kiểm âm có chủ đích (404, 401, 422, mất kết nối giả lập). Không có lỗi JS nào chưa được bắt |

Lượt T16-IMP-3 đã dựng production từ chính ZIP qua HTTPS và kiểm Dashboard gọi API thật, Risk hiện chỉ số và heatmap. Như vậy **phần kiểm runtime trong phiếu đóng gói của DO TV2 đã được phủ.** DO TV2 không cần dựng lại gói. Nếu muốn, DO TV2 có thể ghi thêm một lượt kiểm nội bộ, nhưng không được thay ZIP.

**Phát hiện cần sửa sau G4** (đưa vào T16-IMP-4, bảo trì của TV1):
- `frontend/e2e/sanitize-traces.ps1` chưa che hết. Lượt đầu bỏ sót 164 chỗ header dạng dòng log, phải chạy thêm `sanitize_extra.py` mới quét sạch. Cần gộp phần che bổ sung này vào script của repo.
- Log provision báo số âm (`-21`, `-29`).
- Một dòng định dạng trong `DashboardPage.tsx`.

## 4. Việc tiếp theo trên gói G4

| Lượt | Chủ | Ghi chú |
|---|---|---|
| Ghi nhận verdict 13 a–f vào hồ sơ T17 | DO TV2 | Kết hợp với T18 PASS để đóng T17 |
| **T16-QAC-2** | DO TV3 giao QA_TESTER độc lập | Chạy một lượt 14 ca trên cùng ZIP, project và volume mới. Kiểm nguồn gốc. Làm theo hướng dẫn sử dụng |
| **T18-IMP-5 lượt 2** | DO TV3 | Đối chiếu kỳ vọng–engine–API–UI và đo QĐ‑9 (ghi đủ CPU/RAM/OS/Python). Sau đó TV2 làm T18-QAC-1 giai đoạn 2 trên cùng ZIP |
| **T20-QAC-1** | DO TV1, phiếu hồ sơ 29 | Chạy trong môi trường QA độc lập |

**Lịch chạy:** các lượt chạy lần lượt, mỗi lượt một project Compose riêng. Giãn các lần đăng nhập vì hệ thống giới hạn 5 lần mỗi phút.

**Dọn máy** (sau khi đủ verdict, chủ máy làm): các volume `iprm-t16-imp3-v1_*`, `iprm-t16-imp3-v2_*`; `deploy/.env` trong thư mục giải nén `C:\iprm-t16-imp3-g4\zip\…`, vì tệp này chứa `SECRET_KEY` và mật khẩu DB do script sinh ra.

## 5. Tin gửi DO TV3 (chủ máy dán sang Codex)

```text
LEADER → DO TV3 · 08:30 +07 ngày 21/11 · GÓI G4 CHÍNH THỨC ĐÃ XÁC NHẬN. Phát T16-QAC-2 và T18-IMP-5 lượt 2.
Gói: C:\iprm-t17-do-d8d11e6-pack5\sh\iprm-submission-8eee6c1.zip (1.531.708 byte, 341 tệp)
SHA-256 ZIP f73f1aefc0c4752457db8308de9d00e10d7024d5e9ba4734b80602ecda0a77ed
SHA-256 MANIFEST 6cb52dde1eb46d6f6df148b6bc566e269935923adea28b70025bafdd08a36e0b
VERSION 8eee6c142d688fad0991d1be9f4cdbed46e45aee (main sau PR #29; cây d12c39ab… = cây T16 đã QA)
So với git archive 8eee6c1: chỉ thiếu Ke_hoach_phan_cong/ và .github/ (cố ý loại). Phần còn lại giống hệt.
Đã có: T16-IMP-3 (TV1) PASS, hai volume, mỗi volume 14/14; tiêu chí 13 a–f PASS.
1) T16-QAC-2: QA_TESTER độc lập; một lượt 14 ca trên chính ZIP này, project và volume mới; kiểm nguồn gốc (hai checksum, VERSION,
   diff với git archive); làm theo docs/tv1/huong-dan-su-dung.md. Verdict gửi DO TV1, đồng gửi Leader.
2) T18-IMP-5 lượt 2 (phiếu ở tệp Leader 19 mục 3.1), cùng ZIP, project riêng. Đo QĐ-9 ghi đủ CPU, RAM, OS, Python.
   Sau đó bàn giao DO TV2 làm T18-QAC-1 giai đoạn 2 trên cùng ZIP.
Chạy lần lượt với lượt của TV1/TV2 (giới hạn 5 lần đăng nhập/phút). Không sửa ZIP.
```

## 6. Tin gửi DO TV1 (chủ máy dán sang Codex)

```text
LEADER → DO TV1 · 08:30 +07 ngày 21/11 · Gói G4 chính thức = iprm-submission-8eee6c1.zip (SHA-256 f73f1aef…77ed; manifest 6cb52dde…6e0b).
Leader đã kiểm lại: checksum, VERSION 8eee6c1, và nội dung giống git archive 8eee6c1 (chỉ loại Ke_hoach_phan_cong/, .github/).
Verdict T16-IMP-3 dùng được: PASS, hai volume, mỗi volume 14/14; tiêu chí 13 a–f PASS. Leader đã chuyển DO TV2 ghi nhận, và DO TV3 phát T16-QAC-2.
- T20-QAC-1: chạy trên chính gói này theo phiếu 29, trong môi trường QA độc lập.
- Ghi vào T16-IMP-4 (bảo trì sau G4): sanitize-traces.ps1 sót 164 chỗ header dạng dòng log (đưa phần che bổ sung vào script repo);
  số âm trong log provision; dòng định dạng DashboardPage.tsx.
- Nghiệm thu T16 hoàn tất khi T16-QAC-2 PASS.
```
