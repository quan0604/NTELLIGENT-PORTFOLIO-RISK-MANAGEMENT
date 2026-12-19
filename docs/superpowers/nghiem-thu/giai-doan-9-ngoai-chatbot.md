# F12 · Hồ sơ nghiệm thu riêng ngoài chatbot

**ĐÃ MỞ HỒ SƠ · CHƯA ĐỦ ĐIỀU KIỆN KÝ.** Chủ dự án quyết định ký. Không coi Task 49–50 hoặc toàn bộ Giai đoạn 9 đã hoàn tất.

| Mục | Mốc / kết quả | Trạng thái và giới hạn |
|---|---|---|
| SHA sản phẩm | `33ab6b1ff646f9c26ae8f8a019d709dca033aff3` | CI [50477716798](https://github.com/quan0604/NTELLIGENT-PORTFOLIO-RISK-MANAGEMENT/actions/runs/50477716798), 10 job success; SHA kiểm hồ sơ và SHA commit hồ sơ **CHỜ QA** |
| F09 parity | F09 được Chủ dự án nghiệm thu; review 37 mục × 2 nền | 17 mục thiếu chuẩn sáng riêng; một số dữ liệu/trạng thái khác chuẩn. [Ma trận](C:/iprm-f09-qa-5bb4fbf-20261218-01/parity-matrix.md): bằng chứng cục bộ, QA xác minh khả dụng |
| F14 | QA báo PASS `09838a7`: worker chết sau running phục hồi, đồng thời | kiểm runtime lại trên đích ứng viên: **CHỜ BẰNG CHỨNG** |
| F15 | QA báo Security V2 20/20, Demo 93/93; CI tích hợp 53b28ce attempt 2 success | attempt 1 Docker Hub 502; giữ hồ sơ lỗi và chạy lại; xác minh trên ứng viên **CHỜ QA** |
| F16 | QA báo V3 266/266 tại `53da518`, 8/8 mục tiêu trên `53b28ce` | Ctrl+K trên đích ứng viên **CHỜ BẰNG CHỨNG** |
| F17 | QA báo 53 PG mục tiêu PASS; 2 stored-news SKIP khi thiếu DB, 2 PASS với PG; CI 33ab6b1 success | Lần QA không PG đầu FAIL do biến QA, lần sau 1803 PASS/12 SKIP/1 XFAIL; reset trên đích ứng viên **CHỜ BẰNG CHỨNG** |
| F10 backup/restore | Theo bàn giao: dump và reports tar kiểm hash; restore thử DB 0017 đối chiếu trước nâng 0021; rollback đã diễn tập trên dữ liệu giả | Hồ sơ gốc ngoài Git phải được QA đối chiếu. Rollback website thật không thực hiện; không thay bằng diễn tập |

## Hai cổng bắt buộc còn mở

| Cổng | Trạng thái | Phụ trách | Bằng chứng cần nộp |
|---|---|---|---|
| Website 9443 | **CHỜ BẰNG CHỨNG** | DEVOPS thực hiện theo phê duyệt riêng; QA độc lập xác minh | Website đang phục vụ bản cũ hơn SHA ứng viên. Nếu đề cử 9443: URL, SHA/digest image, bundle V3, revision DB, CI đúng SHA; phục hồi report, Ctrl+K và reset. Không nâng website trong F12 tài liệu. |
| Staging thực F11 | **CHỜ BẰNG CHỨNG** | DEVOPS cung cấp hồ sơ triển khai, QA độc lập xác minh | URL, SHA/digest ứng viên, chứng chỉ TLS tin cậy, Google OAuth thật 8 kịch bản, SMTP sandbox, backup/restore/rollback và giám sát theo plan; từng ca PASS/FAIL/CHƯA KIỂM. |

Ngoại lệ chỉ có hiệu lực nếu Chủ dự án quyết định rõ phạm vi và giới hạn; không thay bằng fixture, kiểm tự ký hoặc CI. Chưa có ngoại lệ mới được suy ra từ tài liệu này. TLS 9443 trước đây tự ký; email/Google thật không được suy là đã kiểm từ Mailpit hoặc mock.

## Danh mục cần hoàn thiện trước trình ký

- QA kiểm README dựng sạch, ERD tại revision 0021, kịch bản 5/10 phút và bản dự phòng; ghi thời gian đo, lỗi và phần chưa chạy.
- QA đối chiếu từng mục parity và ngoại lệ ảnh; ghi link ảnh, 37 khóa, nền, mức sai lệch và quyết định duyệt. Không đánh dấu 41/41 ngoài chatbot.
- Với mỗi nhóm kiểm, bổ sung lệnh, SHA, môi trường, PASS/FAIL/SKIP/XFAIL, lần lỗi/chạy lại và đường dẫn bằng chứng đã che; số liệu trên là thông tin bàn giao, không thay log gốc.
- Xác minh CI cho chính SHA hồ sơ sau khi được phép push; ghi SHA sản phẩm, SHA kiểm, SHA commit hồ sơ và URL CI riêng. Chưa có chữ ký hoặc ngày ký.
- Người phụ trách DEVOPS cung cấp bản sao đã che của hồ sơ F10 backup/restore, rollback, staging và bằng chứng runtime ứng viên; QA đối chiếu độc lập.

Điều kiện trình ký: CI đạt trên SHA ứng viên, QA xác minh đúng bản chạy tại đích nghiệm thu và các kiểm bắt buộc đạt; mọi ngoại lệ có quyết định rõ của Chủ dự án. F13 là quyết định phát hành riêng.
