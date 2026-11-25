# 08 · Rà soát DO · T23-IMP-1

**Quyết định DO: TRẢ SỬA, mở T23-IMP-2.** Giữ `c4f1272293eb35c3e736629d8bfc3cea501b7ada` làm mốc bàn giao IMP-1. Chưa chuyển TV1 chạy QA chéo chính thức.

## Đã xác minh trực tiếp

- Nhánh cục bộ `tv2/t23-kien-truc-api-ci-v2` trỏ đúng ứng viên, tree `4a53deeb55a9ab2b1dda9ae1158487a9f83dbd15`, cha trực tiếp `f72e384741c9ee42bb153a47376990457fc70141`. Diff 13 tệp, +8.482/−2.836, `git diff --check` exit 0. Worktree IMPLEMENT sạch.
- GitHub trả commit mới nhất của nhánh mặc định là `f72e384741c9ee42bb153a47376990457fc70141`, tìm `tv2/t23` trên remote trả rỗng tại thời điểm rà.
- Từ `C:\workspace\iprm-t23-imp-f72e384\backend`, DO chạy lại `.\.venv\Scripts\python.exe ../docs/hop-dong/kiem_tra_mau.py`, exit 0. Kết quả 64 thao tác, 160 ví dụ nhúng, 163 ví dụ trong `mau/` và 24 endpoint implemented.
- Manifest bàn giao khớp 13/13 tệp trong checkout gốc của IMPLEMENT. So byte Git blob chênh 6/13, cả sáu chỉ khác LF/CRLF. Manifest hiện băm tệp nguồn trong checkout và chưa bao phủ log bằng chứng.
- Backend 1097 pass/11 skip, frontend 82 pass, T18 oracle và hai ca worker là kết quả do IMPLEMENT cung cấp. DO chưa tái chạy các bộ này. Handoff ghi rõ demo-flow 67/67 trên stack `iprm-g5-buildcheck`, chưa có căn cứ gắn image với SHA T23. Bằng chứng CI run còn chờ ủy quyền.

## Đầu vào liên quan

| Đầu vào | SHA / tree đã kiểm local | Cách dùng |
|---|---|---|
| T22-IMP-2 | `bda9f2a6c480e63289448a73832c83f3014c3e92` / `2256e8016b0d1f678d9ac95da1c451abd19a726e` | Có ma trận và ba ca tiền mặt. Dùng để đối chiếu IMP-2, QA chính thức theo SHA Leader chuyển. |
| T24-IMP-1 | `8cc9604216812210e378fa55158b75eb9c20ece1` / `78a03e882778ae42635bd1d3f0393f434e59e9f4` | Có fixture FX-1…7. Hồ sơ 09 của DO TV3 ghi trả sửa vì oracle exit 1 do hash. Dùng số để phát hiện lệch sớm, chờ T24-IMP-2 để khóa số và mở T24-QAC-1. |

## Phát hiện

| ID | Bằng chứng | Quyết định và xử lý |
|---|---|---|
| T23-CA-01 | `Holdings`, `Valuation`, `Performance` và `Allocation` còn khóa `currency: const USD`. Ví dụ holdings giữ cash chuỗi và 498.00 USD. Ma trận T22 có ca cash rỗng/đã giao dịch/đa tiền tệ, cần thêm chi tiết tiền mặt ở valuation. `PortfolioCreate.base_currency` khai báo `default: VND` và mô tả chung chưa xác định rõ request của tài khoản cũ. | Chốt phương án triển khai A trong phạm vi TV2: giữ kiểu `holdings.cash` dạng chuỗi cho client v1, dùng `cash_by_currency` và `cash_total_base` cho hợp đồng v2, trình Leader xác nhận khác biệt với khung 03. Khai báo đơn vị từng trường, hành vi thiếu FX, USD/VND và ngữ nghĩa của tài khoản cũ khi bỏ trường. Trình Leader phần mặc định còn thiếu quyết định trước khi khóa. |
| T23-CA-02 | T22 E33 cần bật/tắt AI. Tài liệu 04 yêu cầu opt-in mặc định tắt. OpenAPI chỉ có summary, news, feedback, usage trong nhóm assistant và chưa thấy thao tác lưu hoặc đọc trạng thái bật/tắt. | Chốt với Leader và TV1 đường dẫn/ownership, trạng thái mặc định và lỗi khi chưa bật. Bổ sung phần hợp đồng và ví dụ theo phương án được duyệt, không nối provider thật ở T23. |
| T23-CA-03 | `fx-map.md` chưa ghim đầu vào. Ví dụ FX-5 công bố TE `0.05` với unit `percent` và IR `0.40`, khác số mẫu T24 là TE `0.03549648` dạng tỷ lệ và IR `0.14198591`. Ví dụ leaderboard chỉ có một phần tử, T24 FX-6 có ba người. | Đối chiếu từng fixture theo ca, JSON Path, kỳ/ngày chốt, đơn vị, trạng thái, số quan sát và làm tròn. Gắn nguồn T22 và SHA T24 được DO TV3 bàn giao mới. Chốt riêng null/zero và giá trị VND trên API so với định dạng UI. |
| T23-CA-04 | Demo-flow bàn giao chạy trên stack G5 chưa xác minh SHA ảnh. `LOCAL-VERIFICATION.md` ghi nhầm SHA rút gọn `c5e9248…` ở mục CI. Workflow có T18 oracle, chưa chỉ ra bước đối chiếu T18 qua runtime theo phiếu IMP-1. | Chạy FX-0 trên đúng ứng viên hoặc merge ref có ghi head/base. Chứng minh stack lấy từ ref đó, ghi T03, T18 và demo-flow 67/67 riêng. Phân biệt oracle T18 với đối chiếu runtime. CI thật chờ quyền push. |
| T23-CA-05 | Manifest hiện khớp checkout, 6 lệch EOL khi kiểm blob, chưa băm log. Tài liệu kiểm cục bộ viết chuỗi kết nối có mật khẩu thử nghiệm. | Ghi rõ loại byte, bổ sung manifest theo Git blob và manifest bằng chứng riêng. Ghi lệnh bằng biến môi trường hoặc placeholder, xuất log đã che bí mật. |
| T23-CA-06 | `job_runs` tạo qua mã worker trong schema QA. Luồng scheduler dùng DB mặc định khi chạy lệnh nền. Trong nhánh lỗi DB của tác vụ mẫu, lần UPDATE sau exception dùng cùng session, có thể gặp transaction đã bị PostgreSQL đánh dấu lỗi. | DO chốt thử bảng trên DB QA, `0008`/T32 giữ migration sản phẩm. Làm rõ cách chạy mẫu/scheduler trên QA và kiểm lỗi tác vụ thực sự ghi trạng thái kết thúc, kể cả rollback nếu câu SQL của tác vụ lỗi. Compose worker sản phẩm theo lượt tích hợp của T32. |

Các số công bố từ T24-IMP-1 trong hồ sơ này dùng để minh họa chênh lệch, chưa tính vào đo độc lập T24-QAC-1.
