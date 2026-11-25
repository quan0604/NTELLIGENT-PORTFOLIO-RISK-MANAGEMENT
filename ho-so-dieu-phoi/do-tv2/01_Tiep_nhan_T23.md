# 01 · Tiếp nhận T23 · DO TV2

Ngày 22/11/2026 (+07). Quyết định DO: **đủ đầu vào chuẩn bị và mở lượt IMPLEMENT T23-IMP-1 cục bộ**. Hạn cảnh báo cổng V1 là 06/12/2026 (+07).

| Hạng mục | Kết quả kiểm |
|---|---|
| GitHub `main` | Commit mới nhất GitHub trả cho nhánh mặc định và `origin/main` cục bộ cùng là `f72e384741c9ee42bb153a47376990457fc70141`, khớp hồ sơ Leader. |
| PR #37 | Đã merge vào `main` lúc 21:00:17 (+07). Head `13db8e0e8942ae2425b9e6314ab2ed052f091f30` từ `claude/portfolio-risk-handover-f25462`, base trước merge `d2926da4decc8198ad2b41049de0c1f1f24c1351`. SHA merge trùng nền. |
| Nhánh T22/T23/T24 | GitHub tìm theo `tv1/t22`, `tv2/t23`, `tv3/t24` trả rỗng. Không có nhánh địa phương cùng tên đề xuất. GitHub vẫn liệt kê nhánh nguồn #37. |
| Cây của nền | `3a4be75118607b9d91e1c5dc1ad7fb989f440fc8` |
| Checkout DO | `C:\workspace\iprm-t23-do-f72e384`, Git riêng, HEAD tách tại nền, đọc Git objects từ repo gốc. Checkout sạch trước khi lưu hồ sơ. |
| Giới hạn xác minh | `git ls-remote` lỗi kết nối DNS/thread. GitHub cho kết quả qua truy vấn PR, nhánh và commit mới nhất mặc định. SHA hiện tại của nhánh nguồn #37 chưa được tra trực tiếp qua Git ref. `git worktree add` vào repo gốc bị từ chối ghi `.git/worktrees`, nên DO dùng checkout riêng. |

Đã đọc kế hoạch 00, 01, 02, 03, 04, 06 mục T23 và 08 tại nền, cùng phiếu T22/T24 và hồ sơ theo dõi Leader. Đã đối chiếu hợp đồng holdings v1, cách gọi trình kiểm mẫu, T18 oracle, frontend test và đường chạy demo-flow. Các phiếu T22/T24 xác nhận hướng bàn giao. Chưa tìm thấy ma trận T22, gói fixture T24 hoặc SHA đóng băng của hai DO trong các nguồn đã kiểm.

| Đầu vào chốt nghiệm thu | Cần bàn giao |
|---|---|
| T22 · DO TV1 | SHA, ma trận trường UI ↔ API và các trạng thái tải/rỗng/lỗi/thiếu dữ liệu theo wireframe. |
| T24 · DO TV3 | SHA, đặc tả, FX-1 đến FX-7, lời giải, đáp án và oracle. TV3 xác nhận số liệu trong ví dụ T23 theo FX-1 đến FX-7. |

Các đầu vào này được rà cùng bộ SHA tương thích trước khi ký verdict. Có thể soạn kiến trúc, khung hợp đồng, ví dụ dự thảo, worker/CLI và CI ngay trên nền đã ghim.

- [PR #37](https://github.com/quan0604/NTELLIGENT-PORTFOLIO-RISK-MANAGEMENT/pull/37)
- [Commit nền](https://github.com/quan0604/NTELLIGENT-PORTFOLIO-RISK-MANAGEMENT/commit/f72e384741c9ee42bb153a47376990457fc70141)
- [Leader theo dõi IPRM v2](https://chatgpt.com/library?file_id=libfile_c673ba29da508191863c995af76f20a8&account_id=personal)
