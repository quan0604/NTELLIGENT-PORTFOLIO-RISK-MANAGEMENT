# Lịch kinh tế Mỹ và Chat AI

Dùng Trading Economics REST và streaming trên v3/thi-truong. Tích hợp trực tiếp BLS, BEA và Fed cần adapter cho từng cơ quan và nguồn dự báo riêng. Hướng đã duyệt tận dụng feed hiện có và đối chiếu nguồn công bố khi nghiệm thu live.

Tổng quan và Biểu đồ tự tải lại. API và chatbot dùng chung dữ liệu đã lưu. Phản hồi về lịch ghi giờ Việt Nam, kỳ, trạng thái, số xác nhận và nguồn. Dùng mốc đồng bộ để phân biệt lịch trống và lịch chưa xác minh. Giữ dữ liệu demo cho giao diện và giữ luồng chatbot thông thường.

Bản chụp lấy khoảng 30 ngày trước đến 15 ngày tới theo UTC và đối soát mỗi 5 phút. Giao diện tải mỗi phút và mỗi 5 giây quanh giờ công bố khi tab đang mở. `DateSpan=1` được ghi là dự kiến. Dùng `Previous` cho số kỳ trước hiện hành và `Revised` cho số kỳ trước trước điều chỉnh. [API theo ngày](https://docs.tradingeconomics.com/economic_calendar/country/) · [Schema Trading Economics](https://docs.tradingeconomics.com/economic_calendar/schema/)

Áp dụng migration `0028_economic_calendar_sync` trước khi chạy bản mới. Bật `IPRM_USD_CALENDAR_LIVE=true` với `IPRM_USD_CALENDAR_PROVIDER=trading_economics` và cấp `IPRM_TRADING_ECONOMICS_API_KEY` cho feed. Compose staging dùng các biến tương ứng với tiền tố `IPRM_STAGING_`.

Đo độ trễ qua một kỳ công bố thật khi có quyền sử dụng feed.
