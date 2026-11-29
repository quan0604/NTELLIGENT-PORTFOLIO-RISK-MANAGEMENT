# Báo cáo bàn giao G-UI0-IMP-02 và IMP-03 · Thiết kế và nguyên mẫu IPRM v2

| Mục | Giá trị |
|---|---|
| Loại phiếu | IMPLEMENT · Người nhận: Agent Implement TV1 → DO TV1 |
| SHA nền | `4f72a2c3ab6e715a4137b09df22adef56e1d12bb` (`main`) |
| Ứng viên đầu vào IMP-02 | Commit cục bộ `d673c742c4928a47f09ee0688a59ae4cf01f95c9`, tree `5c7e4de656aa9a9f95e06c5bdcfe6e0d8513baa6`, parent `4f72a2c3ab6e715a4137b09df22adef56e1d12bb`. |
| Nhánh đầu vào | `claude/iprm-v2-ui-prototype-13cb7f` tại worktree của Agent IMP-02. IMP-03 chuẩn bị bản vá trên bản xuất sạch từ commit trên. |
| Đường dẫn bàn giao | `docs/tv1/g-ui0/` (xem [README.md](README.md)) |
| Phạm vi | Chỉ thêm `docs/tv1/g-ui0/`. Không đổi `frontend/`, `backend/`, `docs/hop-dong/`, `Ke_hoach_v2/`. |

## 1. Nội dung đã giao

| Tiêu chí phiếu | Kết quả | Tệp |
|---|---|---|
| Token tối và sáng: màu, chữ, khoảng cách, viền, trạng thái tương tác | Có. Chữ hỗ trợ tiếng Việt, số thẳng cột (`tabular-nums`) | `src/tokens.css` |
| Mẫu thành phần: nút, ô nhập, bảng, thẻ, tab, hộp thoại, thông báo, biểu đồ | Có, cả hai chủ đề | `thanh-phan.html`, `src/app.css` |
| Mẫu focus bàn phím và tương phản token | Có mẫu focus. 64/64 cặp token đã chọn đạt ngưỡng WCAG AA | `thanh-phan.html`, `kiem-tuong-phan.md` |
| Quy ước tăng/giảm/tham chiếu/trần/sàn kèm ký hiệu | Có: ▲ ▼ ◆ T S, kèm chữ | `thanh-phan.html` |
| 11 màn × tối/sáng × desktop/mobile = 44 tổ hợp | Có, 44/44 tệp | `proto/NN-*.html` |
| Mục lục để DO mở đúng màn, chủ đề, cỡ màn | Có, 44 liên kết | `index.html` |
| Trạng thái tải, rỗng, lỗi, thiếu dữ liệu, thiếu quyền, hết hạn mức | Có, mỗi màn có khối “Trạng thái” | `proto/` |
| Ma trận UI ↔ API: sáu mục T22 (MT-06-04, 06-09, 06-10, 09-01, 05-07, 08-06) | Có, kèm dòng hợp đồng và quy tắc hiển thị | `ma-tran-ui-api-g-ui0.md` |
| Kế hoạch G-UI1 và phương án cắt chuyển v1 | Có, kèm 14 ca hồi quy v1 và PR cắt chuyển riêng | `ke-hoach-g-ui1-cat-chuyen-v1.md` |
| Nguồn thiết kế chỉnh sửa được | Có: token, CSS, bộ sinh HTML, bộ kiểm | `src/` |

## 2. Quyết định hiển thị đã áp dụng (cần DO và Leader xem)

1. **Alpha (MT-05-07):** `0.00504000` → **0,50%**; `"0.00000000"` → **0,00%** (0 là giá trị thật, không “—”); `null` → “—” kèm nhãn `alpha_status`. Ba ca này nằm ở màn 06. Quy đổi ×100 đúng một lần, 2 chữ số lẻ. Quy tắc 2 lẻ **chưa được Leader phê duyệt** (T22 mục 10).
2. **Sample nhập sao kê (MT-08-06):** `[]` → “Không có dòng mẫu” (rỗng hợp lệ); `null` hoặc thiếu → lỗi hợp đồng, không hiện như rỗng; hiện tối đa 20 dòng và ghi “20 trên N”.
3. **Lỗi thiếu tiền (MT-06-10):** khi có cả `shortfall` và `currency`, hiện “Thiếu {shortfall} {currency}”. Với phản hồi thiếu `currency`, dùng thông báo chung “Số dư tiền mặt không đủ cho lệnh này”. Trên sổ giao dịch thật, vi phạm số dư là HTTP 409. HTTP 422 xử lý lỗi đầu vào theo mã chi tiết.
4. **Đổi tiền (MT-06-09):** tiền đích làm tròn đúng một lần (USD 2 lẻ, VND 0 lẻ); phí tính theo tiền nguồn.
5. **Mã theo sàn (MT-06-04):** chọn sàn trước; form gửi `asset_id`.
6. **Thời điểm lô nhập (MT-09-01):** DO chốt chuyển timestamp có múi giờ từ backend sang `Asia/Ho_Chi_Minh` và ghi `UTC+07:00` trên giao diện. Ca mô phỏng `2026-10-14T18:30:00Z` hiện `15/10/2026 01:30 (UTC+07:00)`.
7. **Chế độ ghi nhập sao kê:** theo hợp đồng có `valid_only` và `all_or_nothing`. Nguyên mẫu hiện `all_or_nothing` ở trạng thái không khả dụng vì còn dòng lỗi.
8. **Kênh cảnh báo:** chỉ dùng `in_app` và `email`. Hợp đồng nền không có Telegram.

## 3. Kiểm tra Agent Implement

| Kiểm tra | Lệnh | Kết quả |
|---|---|---|
| Sinh lại toàn bộ nguyên mẫu trước và sau bản vá IMP-03 | `python -X utf8 docs/tv1/g-ui0/src/build.py` | 44 tổ hợp, mục lục, trang thành phần |
| Kiểm tự động trước và sau bản vá IMP-03 | `python -X utf8 docs/tv1/g-ui0/src/check.py` | **ĐẠT** với 64/64 cặp token và 44/44 cấu trúc. Kiểm chủ đề, cỡ màn khai báo, nhãn rà soát, mục lục và tài nguyên mạng ngoài theo phạm vi script. |
| Mở trình duyệt ở lượt IMP-02 | Máy chủ tĩnh cục bộ | Agent IMP-02 báo đã xem 6 tổ hợp, mục lục và trang thành phần. IMP-03 chưa xem lại bằng mắt. |

WCAG AA cho toàn giao diện, thứ tự Tab và hiển thị thực tế ở 44 tổ hợp còn cần kiểm tra bằng trình duyệt.

**Lỗi đã sửa trong lúc tự kiểm:** cột ghép bị tính sai khi có mục chiếm hai cột (`span-2`), khiến tab và thẻ tiền mặt nằm cạnh nhau; ô tìm kiếm co lại; form giao dịch quá hẹp trên cửa sổ vừa. Đã sửa trong `src/app.css` và chạy lại kiểm.

## 4. Mục còn vướng

| Mục | Ảnh hưởng | Người xử lý |
|---|---|---|
| Hồ sơ G-UI0-IMP-01 nằm ngoài repo | Bản bàn giao cục bộ tại `C:\workspace\iprm-tv1-gui0-imp01\ho-so-dieu-phoi\do-tv1\01_G-UI0-IMP-01_Nhan_ban_giao.md` | DO TV1 |
| Ảnh tham chiếu lịch sử v1 | [Chi tiết danh mục](../hinh-anh/chi-tiet-danh-muc.png), [Dashboard](../hinh-anh/dashboard-api.png), [rủi ro](../hinh-anh/g4-risk-1510.png). G-UI0-IMP-01 chưa chụp ảnh mới của SHA nền vì cài phụ thuộc npm thất bại. | DO TV1 |
| API giao dịch v2 đã có trên nền `main` | Đã xác minh tĩnh nhánh `TransactionCreateV2` nhận `asset_id`, `fx_exchange` và đường lỗi số dư v2 chứa `currency`. Ca runtime kiểm ở T27/G-UI2. G-UI1 kiểm tương đương luồng v1. | TV1 · TV2 |
| Quy tắc alpha 2 lẻ chưa được Leader phê duyệt | Thẻ alpha màn 06 | Leader |
| [Fixture mô phỏng G-UI0](fixtures/ui-preview-cases.json) | Có ca alpha dương, 0, null, sample rỗng/null/thiếu/trên 20 và UTC qua ngày Việt Nam. TV3 vẫn giữ trách nhiệm fixture chuẩn cho QA runtime. | TV3 |
| Cutoff phiên giấy (MT-17-06…08) chưa đối chiếu với SHA đóng băng | Màn 08 | TV2 · TV3 |
| Chưa kiểm ARIA và thứ tự Tab trên 44 trang | Chưa đạt chuẩn tiếp cận đầy đủ | QA TESTER (phiếu riêng) |
| Phông “Segoe UI” chỉ kiểm trên Windows | Máy khác có thể hiển thị khác | QA TESTER |
| Dữ liệu là mô phỏng, ngày chốt 27/11/2026 | Không dùng để đối chiếu số liệu thật | — |

## 5. Việc chưa làm và lý do

- **Trạng thái Git.** IMP-02 đã commit cục bộ. IMP-03 bàn giao bản vá trên commit đó. Chưa push nhánh hay mở PR Draft trong lượt này.
- **Không chạy Playwright tự động** trên 44 tổ hợp. Phiên không có môi trường npm đã cài; kiểm bằng cấu trúc và trình duyệt cục bộ thay thế.
- **Không thay đổi v1 và hợp đồng.** Mọi trường v2 trong nguyên mẫu chỉ theo hợp đồng nền, không gọi API.
