# 06 · Thân PR T23 · Bản nháp chờ ứng viên và QA

**Tiêu đề đề xuất** `T23: kiến trúc, hợp đồng API và khung worker/CI IPRM v2`

## Phạm vi

- Kiến trúc và ERD v2, kế hoạch migration 0006–0009.
- Hợp đồng `openapi.yaml` phiên bản `2.0.0` và ví dụ cho thao tác mới/sửa, gồm thiếu dữ liệu và lỗi. Trình kiểm mẫu dùng cùng đường chạy với v1.
- Khung APScheduler, `job_runs` và CLI chạy một lượt. Workflow backend, frontend và FX-0.
- Tương thích v1 và phương án tiền mặt [điền quyết định đã duyệt và kết quả kiểm].

## SHA và kiểm tra

| Hạng mục | Minh chứng |
|---|---|
| Nền ban đầu | `f72e384741c9ee42bb153a47376990457fc70141` |
| Ứng viên / tree | [SHA 40 ký tự / SHA tree] |
| T22 / T24 ghim | [SHA ma trận] / [SHA fixture, oracle và đối chiếu ví dụ] |
| Kiểm mẫu / worker | [lệnh, exit code, kết quả] |
| CI / FX-0 | [run URL, SHA, backend, frontend, T03, T18, demo-flow /67] |
| QA chéo TV1 | [verdict, ngày và biên bản đúng SHA] |
| CA, nghiệm thu DO | [CA và cách xử lý, hồ sơ nghiệm thu, manifest SHA-256] |

## Đích hợp nhất

`main`, merge commit sau QA chéo PASS và quyết định nghiệm thu của DO. Tracker thuộc PR chốt riêng.
