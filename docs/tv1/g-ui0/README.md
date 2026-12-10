# G-UI0 · Gói thiết kế và nguyên mẫu IPRM v2

Gói thiết kế của G-UI0-IMP-02 và bản chỉnh trước QA của IMP-03. Chủ dự án duyệt hình ảnh qua Leader trước khi mở G-UI1.
Nền: `4f72a2c3ab6e715a4137b09df22adef56e1d12bb`. Ứng dụng v1 và hợp đồng API không thay đổi.

## Mở để rà soát

1. Mở **[index.html](index.html)**: mục lục 11 màn × tối/sáng × desktop/mobile = 44 tổ hợp.
2. Mở **[thanh-phan.html](thanh-phan.html)**: bảng token, mẫu thành phần, trạng thái, và focus bàn phím (nhấn Tab).
3. Mỗi trang nguyên mẫu có khung rà soát ở đầu: màn SCR-V2, dòng ma trận, và liên kết đổi nhanh chủ đề hoặc cỡ màn.

Dữ liệu là mô phỏng. Không gọi API. Nếu mở bằng đường dẫn tệp (file://), CSS có thể không tải; hãy mở qua máy chủ tĩnh bất kỳ, ví dụ:

```powershell
python -m http.server 8765 --directory "docs/tv1/g-ui0"
```

Sau đó mở `http://localhost:8765/index.html`.

## Tài liệu bàn giao

Dùng [hồ sơ T22 sau các PR #68–#90](../t22/README.md) khi đối chiếu ứng dụng hiện tại. Các nguyên mẫu HTML dùng dữ liệu thiết kế ở mốc G-UI0.

| Tệp | Nội dung |
|---|---|
| [Hồ sơ bàn giao IMP-01](ho-so-do/01_G-UI0-IMP-01_Nhan_ban_giao.md) | Khảo sát frontend v1 và đầu vào thiết kế G-UI0 |
| [bao-cao-ban-giao.md](bao-cao-ban-giao.md) | Báo cáo bàn giao: SHA, đường dẫn, kiểm đã chạy, mục còn vướng |
| [ma-tran-ui-api-g-ui0.md](ma-tran-ui-api-g-ui0.md) | Cập nhật sáu mục T22 (MT-06-04, 06-09, 06-10, 09-01, 05-07, 08-06) và ánh xạ màn |
| [ke-hoach-g-ui1-cat-chuyen-v1.md](ke-hoach-g-ui1-cat-chuyen-v1.md) | Kế hoạch G-UI1 theo lát, luồng v1 phải hồi quy, PR cắt chuyển |
| [kiem-tuong-phan.md](kiem-tuong-phan.md) | Bằng chứng tương phản WCAG AA cho hai chủ đề (sinh tự động) |
| [ui-preview-cases.json](fixtures/ui-preview-cases.json) | Ca mô phỏng kiểm cách hiện alpha, dòng mẫu và giờ Việt Nam. TV3 quản lý fixture chuẩn cho API. |

## Nguồn chỉnh sửa

| Tệp | Vai trò |
|---|---|
| `src/tokens.css` | Token tối và sáng (màu, chữ, khoảng cách, viền, focus) |
| `src/app.css` | Bố cục và thành phần; lớp `vp-desktop` / `vp-mobile` trên `<body>` |
| `src/build.py` | Sinh 44 nguyên mẫu, mục lục, trang thành phần từ 11 hàm màn |
| `src/check.py` | Kiểm tương phản, cấu trúc 44 tổ hợp, liên kết mục lục, tài nguyên ngoài |

Sau khi sửa nguồn, chạy từ thư mục gốc repo:

```powershell
python docs/tv1/g-ui0/src/build.py
python docs/tv1/g-ui0/src/check.py
```

Bộ sinh dùng dữ liệu múi giờ IANA `Asia/Ho_Chi_Minh` của Python. Nếu bản Python không có dữ liệu này, cài gói `tzdata` trong môi trường tạo nguyên mẫu.

`check.py` ghi lại `kiem-tuong-phan.md` và thoát mã 1 nếu có mục không đạt. Thư mục `proto/` là đầu ra sinh tự động; sửa nội dung trong `src/build.py`, không sửa tay tệp HTML.

## Phạm vi

- Trong phạm vi: `docs/tv1/g-ui0/` (tài liệu, ma trận, nguyên mẫu độc lập).
- Ngoài phạm vi: `frontend/` (v1), `docs/hop-dong/` (hợp đồng API), `backend/`, và mọi thứ đang chạy.
