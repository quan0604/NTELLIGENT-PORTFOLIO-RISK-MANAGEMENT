# 11 · Rà soát DO · T23-IMP-2

**Quyết định DO: trả sửa giới hạn qua T23-IMP-3.** Giữ ứng viên IMP-2 làm mốc đối chiếu, chưa giao QAC chính thức.

| Mốc | SHA và tình trạng |
|---|---|
| main | `f72e384741c9ee42bb153a47376990457fc70141`. Khớp `origin/main` local và commit mới nhất GitHub trả cho nhánh mặc định. |
| T23-IMP-2 | `485c16079609b4c32ccffe027975fd0245eba070`, tree `4c85a90fa1e6d91eeae7311a8d1d54ec595a3429`. Cha là IMP-1. Nhánh sạch local, tìm nhánh T23 trên GitHub trả rỗng. |
| T22-IMP-4 | `c67bdf6062802688473e77ee78ce8b8f21f563c9`, tree `5ab6252bf17ea74048ab4e4c913bbfa3461afa9a`. Hồ sơ TV1 đã rà T23-IMP-2 và T24 `399fd287b96a363d356cd1b768ac11ae13324ab8`, ghi F4-01…05. |
| T24-IMP-3 | `e0dfe2d94935501e40a79b9c263e0f32b0421674`, tree `b4c57c06f66a4ff696c4501d2321710323f91a62`, kiểm Git object local. Bản có thay đổi FX-3 và oracle sau mốc TV1 dùng. Chưa thấy biên bản đóng băng IMP-3 từ DO TV3 trong thư mục bàn giao DO. |

## Kết quả kiểm

- Diff với nền 13 tệp, +8.969/−2.840. `git diff --check c4f1272 485c160` exit 0.
- DO chạy lại checker với Python trong venv của backend, exit 0. Kết quả 65 thao tác, 161 ví dụ nhúng, 170 ví dụ `mau/`, 24 endpoint implemented.
- DO băm lại 13/13 blob Git và 15/15 tệp bằng chứng, tất cả khớp SHA-256.
- Log bàn giao cho thấy demo-flow 67/67, stack riêng và các image ID. Đây là kết quả runtime của IMPLEMENT. DO đối chiếu log và manifest, chưa dựng lại stack, chưa chạy lại full backend/frontend, T18 runtime hoặc worker. CI thật chưa có run URL. Manifest xác nhận tính toàn vẹn của gói bằng chứng, không tự xác nhận provenance build.
- `CA-05` đạt theo kiểm tra manifest. `CA-06` chấp nhận bằng chứng IMP-2 cho phạm vi smoke QA, gồm nhánh SQL error rollback, trạng thái failed và finished_at. `CA-04` có bằng chứng cục bộ, giữ trạng thái chờ CI và tái kiểm trên ứng viên tiếp theo. `CA-01/02/03` tiếp tục theo bảng dưới.

| Phát hiện | Đã xác minh | Quyết định và bước xử lý |
|---|---|---|
| T23-IMP2-F01 · T22 F4-01/02 | `Holdings` và `Valuation` dùng schema Money cho `cash_total_base`. Ví dụ thiếu FX của holdings trả `"0.00"`. Ca đa tiền đủ FX có `cash="0.00"` và tổng `"37700000.00"`. | DO chốt `cash_total_base: null` khi tổng chưa xác định do thiếu FX. Giữ số dư gốc, đặt quy đổi của đồng tiền thiếu tỷ giá thành null, giữ `missing_fx`. Chuỗi `cash` của phản hồi USD v1 giữ tương thích. Với danh mục đa tiền, ghi rõ ngữ nghĩa trường cũ và tránh dùng 0 làm dấu hiệu thiếu dữ liệu. TV1 dùng `cash_total_base` làm tổng. Leader vẫn cần xác nhận cách xử lý tài khoản cũ bỏ `base_currency` và phương án hợp đồng khác khung 03. |
| T23-IMP2-F02 · T22 F4-03/04 | `PATCH /profile` và ví dụ 403 `assistant_disabled` đã có. Ví dụ summary dùng câu miễn trừ rút gọn so với 04 `3.5. Schema có response 422 tổng quát nhưng chưa công bố ví dụ/mã `ai_output_rejected`. Còn thiếu chốt ánh xạ lỗi khóa tiền cơ sở và giới hạn watchlist. | Dùng nguyên văn disclaimer của 04 `3.5. Thêm 422 `ai_output_rejected` theo 03/04. Chốt với TV1 và Leader status/mã cho `base_currency_locked` và giới hạn watchlist 10 danh sách/100 mã theo đặc tả. Xác nhận endpoint/tên trường opt-in trước khi khóa. |
| T23-IMP2-F03 · lệch mốc phối hợp | `fx-map.md` còn ghim T22 IMP-2 và T24 IMP-1. T24 local IMP-3 có thêm FX-3 về `calendar=union|primary`, `primary_exchange` và lỗi `422 primary_exchange_required`. T23 thiếu ví dụ v2 Risk mất dữ liệu mà TV1 cần. | Dùng T22-IMP-4 và T24-IMP-3 để rà ngay. Đối chiếu trường/query/lỗi và ví dụ FX-1…7 trên SHA TV3 bàn giao, rà FX-3 sàn nghỉ với sàn mở nhưng thiếu close. Bổ sung ví dụ Risk missing-data. Chuyển F4-05 về dữ liệu giờ/múi giờ FX-6 cho DO TV3 xử lý. |
| T23-IMP2-F04 · bằng chứng CI | Workflow có bước oracle T18 và demo-flow, chưa thấy bước T18 runtime trong workflow. Gói local có bằng chứng T18 runtime. | Duy trì bằng chứng runtime cục bộ trên SHA mới, ghi rõ phạm vi T18 của CI, xác nhận với Leader nếu cần đưa runtime vào workflow. GitHub Actions run đúng HEAD hoặc merge ref có head/base vẫn cần trước nghiệm thu. |

T24-QAC-1 chờ DO TV3 bàn giao SHA đóng băng. Lượt tính độc lập thực hiện theo phiếu 04 khi đủ đầu vào.
