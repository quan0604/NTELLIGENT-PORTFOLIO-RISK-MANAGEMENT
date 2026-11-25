# 10 · Báo Leader · T23-IMP-1 · Bản sẵn chuyển

DO TV2 → LEADER · 22:42 +07, 22/11/2026  
main `f72e384741c9ee42bb153a47376990457fc70141` · GitHub trả đúng commit nền cho nhánh mặc định, tìm nhánh T23 remote trả rỗng · nguồn kiểm: GitHub và Git object local.

| Task | Lượt IMP/QAN/QAC | Nhánh/gói @ SHA | Kết quả/verdict | Quyết định DO | PR/main | Bước tiếp |
|---|---|---|---|---|---|---|
| T23 | T23-IMP-1 | `tv2/t23-kien-truc-api-ci-v2` @ `c4f1272293eb35c3e736629d8bfc3cea501b7ada` | Diff và checker exit 0. Manifest 13/13 trên checkout. Còn CA hợp đồng và bằng chứng. | Trả sửa, mở T23-IMP-2 | Chưa có PR | Sửa và nộp SHA mới trước QAC TV1 |
| T24 | T24-QAC-1 | T24-IMP-1 @ `8cc9604216812210e378fa55158b75eb9c20ece1` | DO TV3 trả sửa vì oracle lỗi hash | Chờ T24-IMP-2 và hợp đồng mới | — | Dùng fixture hiện có để rà lệch sớm, chờ đầu vào được bàn giao để mở đo độc lập |
| T22 | Đầu vào T23 | T22-IMP-2 @ `bda9f2a6c480e63289448a73832c83f3014c3e92` | Có SHA, ma trận và ca cash | Đã dùng đối chiếu sơ bộ | — | Rà ma trận theo ví dụ T23 sau sửa |

Cần Leader xác nhận phương án A cho `holdings.cash`, mặc định khi tài khoản cũ bỏ `base_currency` và phạm vi hợp đồng opt-in AI ở T23. Demo-flow trong handoff chưa gắn stack với SHA ứng viên. CI thật chờ ủy quyền push. Phiếu sửa và bảng CA nằm ở hồ sơ 08–09 trong thư mục DO TV2.
