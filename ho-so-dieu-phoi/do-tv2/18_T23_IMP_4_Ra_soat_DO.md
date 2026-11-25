# 18 · Quyết định DO TV2 · T23-IMP-4

**Đóng băng ứng viên để QA**, nhánh `tv2/t23-kien-truc-api-ci-v2` tại `cacef6db1c0746c7174e29c5915e5adba0a6e6ff`, tree `e371aac4b6bb3bb8eb9709a04e53459fe0c2f0c5`. Đây là đầu vào T23 chính thức cho T24-QAC-2, thay mốc tham chiếu `796f4dc6030fbd76c3b3c17d6ef6eb44003e14a0`. Trình Leader giao QA TV1 trên đúng ứng viên. Chưa nghiệm thu. Nếu cần sửa trong QA, tạo lượt mới theo quy trình đóng băng SHA.

| Phạm vi | Kết quả DO |
|---|---|
| Git | Cha trực tiếp là IMP-3 `afa70aabdd80c3c0b4309c508d3b8e14a5274a75`. Diff nền 15 tệp +9.771/−2.839, diff check exit 0. GitHub trả main mặc định `f72e384741c9ee42bb153a47376990457fc70141`; tìm nhánh T23 trên GitHub trả rỗng. |
| Checker và manifest | DO chạy lại checker, exit 0, 65 thao tác, 161 ví dụ nhúng, 188 ví dụ ngoài YAML, 24 endpoint implemented. Băm lại 15/15 Git blob và 17/17 mục bằng chứng đều khớp. |
| Runtime | So Git với nền thấy `backend/app/api/v1/analytics.py` không còn diff. OpenAPI giữ lịch v2 theo thiết kế. Log demo-flow T23 có 67/67, runtime do IMPLEMENT chạy. CI trên GitHub chưa có URL. |
| T22 | Đầu vào mới nhất kiểm local `4dbac6982bb6db322612396cb75e4addbb7ad78d`, tree `ffbf49740660dc7207d6f997678a22fa08fae148`. Báo cáo IMP-9 đối chiếu `796f4dc`. Diff tới `cacef6d` chỉ một tệp OpenAPI, đổi biểu diễn MoneyV2/nullable từ anyOf sang type/pattern. QA phải kiểm lại trên đầu cuối. |
| T24 | Dùng bản DO TV3 giao cho QAC-2 `1117aa60f74bda3733d65076c94ecb87a343a25d`, tree `6cc9c02da6a7a97dff96d2d2e2169a09b5025e7d`. DO TV3 đã đóng F-02/CA-T24-03 ở lượt rà nội bộ bằng log T24 đúng nguồn, QA độc lập còn phải xác nhận. |

## Điểm QA cần trả verdict

- FX-3 D2 của T24 có cả `fx_gain_cash` và `fx_gain_position`, cùng 2.500.000 VND. Ví dụ T23 chỉ có `unrealized_fx_gain_base` và bảng ánh xạ gọi nó là lãi FX tiền mặt. Chưa có căn cứ nhận hai cấu phần đã được biểu diễn riêng. T24-QAC-2 phải ghi rõ trường nào ánh xạ được, rồi DO chốt nghĩa hoặc bổ sung ví dụ/schema theo phạm vi được xác nhận.
- T23 `fx-examples-map.md` còn ghi SHA T24-IMP-3. Dùng T24-IMP-4 trong biên bản QA để rà delta, gồm FX-1 average cost, FX-3 ngày 5/6 và FX-6 lệnh 150, đơn vị TWR/MDD. Ghi rõ ca fixture, ví dụ minh họa và các khoảng trống.
- T22-IMP-9 còn 42 dòng chờ. TV1 đánh giá theo phạm vi T23, ưu tiên F7-01/03/04/06, nhất là enum dimension cho allocation theo sàn/tiền và các trường hiển thị thiếu nguồn. F7-07 giờ/múi giờ FX-6 thuộc DO TV3. F7-10 ở trạng thái thiết kế v2, đánh giá tương thích runtime v1 theo phạm vi T23.
- Chờ Leader/TV1 xác nhận mặc định tài khoản cũ bỏ `base_currency`, giao diện/tên trường opt-in, mã lỗi khóa tiền cơ sở và giới hạn watchlist. Chờ ủy quyền push để có GitHub Actions trên đúng head hoặc merge ref truy được head/base.

T24-QAC-1 giữ BLOCKED trong hồ sơ lịch sử. T24-QAC-2 đã có cặp SHA để đo, verdict do QA độc lập trả.
