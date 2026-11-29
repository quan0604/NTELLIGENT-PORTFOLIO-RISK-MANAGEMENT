# Báo cáo bàn giao G-UI0-IMP-02 · Thiết kế giao diện và nguyên mẫu IPRM v2

| Mục | Giá trị |
|---|---|
| Loại phiếu | IMPLEMENT · Người nhận: Agent Implement TV1 → DO TV1 |
| SHA nền | `4f72a2c3ab6e715a4137b09df22adef56e1d12bb` (`main`) |
| SHA ứng viên | **Chưa có.** Thay đổi nằm trong worktree, chưa commit (chỉ commit khi được yêu cầu). |
| Nhánh | `claude/iprm-v2-ui-prototype-13cb7f` (worktree). Nhánh đề xuất trong phiếu `tv1/g-ui0-imp02-goi-thiet-ke-v2` chưa tạo. |
| Đường dẫn bàn giao | `docs/tv1/g-ui0/` (xem [README.md](README.md)) |
| Phạm vi | Chỉ thêm `docs/tv1/g-ui0/`. Không đổi `frontend/`, `backend/`, `docs/hop-dong/`, `Ke_hoach_v2/`. |

## 1. Nội dung đã giao

| Tiêu chí phiếu | Kết quả | Tệp |
|---|---|---|
| Token tối và sáng: màu, chữ, khoảng cách, viền, trạng thái tương tác | Có. Chữ hỗ trợ tiếng Việt, số thẳng cột (`tabular-nums`) | `src/tokens.css` |
| Mẫu thành phần: nút, ô nhập, bảng, thẻ, tab, hộp thoại, thông báo, biểu đồ | Có, cả hai chủ đề | `thanh-phan.html`, `src/app.css` |
| Focus bàn phím và kiểm tương phản WCAG AA ở cả hai chủ đề | Có. 64/64 cặp đạt | `thanh-phan.html`, `kiem-tuong-phan.md` |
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
3. **Lỗi thiếu tiền (MT-06-10):** khi có `currency`, hiện “Thiếu {shortfall} {currency}”. Khi thiếu `currency` (runtime v1), hiện thông báo chung, không đoán số tiền.
4. **Đổi tiền (MT-06-09):** tiền đích làm tròn đúng một lần (USD 2 lẻ, VND 0 lẻ); phí tính theo tiền nguồn.
5. **Mã theo sàn (MT-06-04):** chọn sàn trước; form gửi `asset_id`.
6. **Thời điểm lô nhập (MT-09-01):** hiện giờ Việt Nam (UTC+07:00), ghi rõ múi giờ. Đây là quyết định thiết kế, cần DO xác nhận.
7. **Chế độ ghi nhập sao kê:** theo hợp đồng có `valid_only` và `all_or_nothing`. Nguyên mẫu hiện `all_or_nothing` ở trạng thái không khả dụng vì còn dòng lỗi.
8. **Kênh cảnh báo:** chỉ dùng `in_app` và `email`. Hợp đồng nền không có Telegram.

## 3. Kiểm tra Agent đã tự chạy

| Kiểm tra | Lệnh | Kết quả |
|---|---|---|
| Sinh lại toàn bộ nguyên mẫu | `python docs/tv1/g-ui0/src/build.py` | 44 tổ hợp, mục lục, trang thành phần |
| Kiểm độc lập | `python docs/tv1/g-ui0/src/check.py` | **ĐẠT**: tương phản 64/64; 44/44 tổ hợp đúng chủ đề, cỡ màn, nhãn rà soát; mục lục có đủ 44 liên kết; không có tài nguyên mạng ngoài |
| Mở trong trình duyệt (máy chủ tĩnh cục bộ) | xem 6 trang | Đã xem: 01 sáng/mobile, 02 tối/desktop, 04 tối/desktop và mobile, 09 sáng/desktop, 11 tối/desktop, mục lục, trang thành phần |
| Chưa xem bằng mắt | — | 38 tổ hợp còn lại chỉ kiểm bằng cấu trúc, chưa xem ảnh chụp |

**Lỗi đã sửa trong lúc tự kiểm:** cột ghép bị tính sai khi có mục chiếm hai cột (`span-2`), khiến tab và thẻ tiền mặt nằm cạnh nhau; ô tìm kiếm co lại; form giao dịch quá hẹp trên cửa sổ vừa. Đã sửa trong `src/app.css` và chạy lại kiểm.

## 4. Mục còn vướng

| Mục | Ảnh hưởng | Người xử lý |
|---|---|---|
| Biên bản “01_G-UI0-IMP-01_Nhan_ban_giao.md” không có trong repo hoặc các nhánh đã tìm | Phiếu dùng SHA nền và ma trận T22 làm căn cứ thay cho biên bản này | Leader xác nhận |
| Ảnh hiện trạng v1 (`docs/tv1/hinh-anh/`) chưa được dùng làm căn cứ thiết kế | Bố cục v2 chưa đối chiếu trực tiếp với ảnh v1 | DO TV1 |
| Runtime v1 chưa nhận `asset_id`, `fx_exchange`, `currency` | G-UI1 gọi thật phải chờ backend v2 | TV2 |
| Quy tắc alpha 2 lẻ chưa được Leader phê duyệt | Thẻ alpha màn 06 | Leader |
| Fixture QA thiếu: alpha = `"0.00000000"`, `sample = []`, mảng trên 20 dòng | QA chưa kiểm được ba ca này | TV3 |
| Múi giờ hiển thị `created_at` | Cột thời điểm màn 05 | DO TV1 đề xuất, Leader duyệt |
| Cutoff phiên giấy (MT-17-06…08) chưa đối chiếu với SHA đóng băng | Màn 08 | TV2 · TV3 |
| Chưa kiểm ARIA và thứ tự Tab trên 44 trang | Chưa đạt chuẩn tiếp cận đầy đủ | QA TESTER (phiếu riêng) |
| Phông “Segoe UI” chỉ kiểm trên Windows | Máy khác có thể hiển thị khác | QA TESTER |
| Dữ liệu là mô phỏng, ngày chốt 27/11/2026 | Không dùng để đối chiếu số liệu thật | — |

## 5. Việc chưa làm và lý do

- **Chưa commit, chưa push, chưa mở PR Draft.** Quy tắc của phiên là chỉ commit khi được yêu cầu. Nếu cần đưa lên GitHub, dùng nhánh tính năng và PR Draft, như phiếu đã nêu.
- **Không chạy Playwright tự động** trên 44 tổ hợp. Phiên không có môi trường npm đã cài; kiểm bằng cấu trúc và trình duyệt cục bộ thay thế.
- **Không thay đổi v1 và hợp đồng.** Mọi trường v2 trong nguyên mẫu chỉ theo hợp đồng nền, không gọi API.
