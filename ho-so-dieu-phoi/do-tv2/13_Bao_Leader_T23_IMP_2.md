# 13 · Báo Leader · T23-IMP-2 · Bản sẵn chuyển

DO TV2 → LEADER · 09:52 +07, 23/11/2026  
main `f72e384741c9ee42bb153a47376990457fc70141` · GitHub trả đúng nền nhánh mặc định, chưa thấy nhánh T23 remote · nguồn kiểm: GitHub, Git object, gói bàn giao local.

| Task | Lượt IMP/QAN/QAC | Nhánh/gói @ SHA | Kết quả/verdict | Quyết định DO | PR/main | Bước tiếp |
|---|---|---|---|---|---|---|
| T23 | IMP-2 | `tv2/t23-kien-truc-api-ci-v2` @ `485c16079609b4c32ccffe027975fd0245eba070` | Checker exit 0, manifest 13/13 blob + 15/15 bằng chứng, log IMPLEMENT demo-flow 67/67 | Trả sửa giới hạn, mở IMP-3 | Chưa có PR | Khép tiền mặt thiếu FX, disclaimer, mã lỗi và rà bộ SHA T22/T24 mới |
| T22 | IMP-4 · đầu vào | `c67bdf6062802688473e77ee78ce8b8f21f563c9` | TV1 đã rà T23-IMP-2, cập nhật ma trận và ghi F4-01…05 | Dùng để xử lý F4-01…04 trong IMP-3 | — | Chuyển F4-05 FX-6 về DO TV3 |
| T24 | IMP-3 · đầu vào / QAC-1 | `e0dfe2d94935501e40a79b9c263e0f32b0421674` local | Đã xác minh object/tree, có cập nhật FX-3 primary | Chờ DO TV3 xác nhận SHA đóng băng để mở QAC-1 | — | Rà hợp đồng mới và chuẩn bị kiểm độc lập theo phiếu 04 |

DO TV2 chốt tổng tiền mặt quy đổi thiếu FX là null. Cần Leader xác nhận cách xử lý tài khoản cũ bỏ `base_currency`, phương án giữ chuỗi `cash` và hợp đồng opt-in AI. GitHub Actions run chờ ủy quyền push. Hồ sơ 11–12 chứa kết quả kiểm và phiếu IMPLEMENT. Báo cáo đang chờ chuyển qua kênh được ủy quyền.
