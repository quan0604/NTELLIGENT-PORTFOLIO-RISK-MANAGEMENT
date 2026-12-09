# T22 · Wireframe v2

[Nguyên mẫu G-UI0](../g-ui0/index.html) có bốn biến thể desktop/mobile và sáng/tối cho mỗi bố cục. Các chỉ dẫn dưới đây ánh xạ mã màn T22 sang tuyến hiện có. Một số màn là một vùng trong cùng tuyến.

| SCR-V2 | Tuyến/vùng | Bố cục theo thứ tự đọc | G-UI0 |
| --- | --- | --- | --- |
| 01 | `#/danh-muc` · danh sách | Tiêu đề → tạo danh mục → các danh mục (tên/tiền cơ sở) → chọn. Dùng trạng thái rỗng có nút tạo. | [01](../g-ui0/proto/01-tong-quan-light-desktop.html) |
| 02 | `#/danh-muc` · tạo | Tên → mô tả → tiền cơ sở VND/USD → tạo. Báo lỗi cạnh trường. Xác nhận sau lưu. | [01](../g-ui0/proto/01-tong-quan-light-desktop.html) |
| 03 | `#/danh-muc` · nắm giữ | Danh mục đã chọn → chốt sổ, số dư tổng và từng tiền → bảng mã/sàn, tiền, số lượng, giá vốn, giá trị. | [02](../g-ui0/proto/02-chi-tiet-danh-muc-light-desktop.html) |
| 04 | `#/danh-muc` · phân tích | Danh mục → ngày chốt và kỳ → định giá → hiệu suất, biểu đồ → phân bổ. Banner dữ liệu thiếu và nhãn nguồn giá cạnh số liệu. | [01](../g-ui0/proto/01-tong-quan-light-desktop.html) |
| 05 | `#/rui-ro` | Ngày chốt/kỳ → thẻ biến động, Sharpe, MDD → tập trung, tương quan → thông tin thiếu dữ liệu. | [02](../g-ui0/proto/02-chi-tiet-danh-muc-light-desktop.html) |
| 06 | `#/giao-dich` | Danh mục → loại/ngày → sàn → mã/tiền niêm yết → trường theo loại → phí/thuế dự kiến → ghi → lịch sử. Với đổi tiền hiện nguồn, đích, tỷ giá, số tiền, phí và tiền đích dự kiến. | [04](../g-ui0/proto/04-dat-giao-dich-light-desktop.html) |
| 07 | `#/ho-so-rui-ro` | Form hồ sơ rủi ro → thẻ Quyền riêng tư/Trợ lý AI → giải thích dữ liệu dùng → trạng thái đã tải → Bật/Tắt → Lưu lựa chọn → xác nhận hoặc thử lại. | [10](../g-ui0/proto/10-tro-ly-ai-tin-tuc-light-desktop.html) |
| 08 | `#/nhap-sao-ke` · nhập | 1 Mẫu → 2 Tệp → 3 Xem trước và chọn chế độ ghi → 4 Kết quả. Bảng lỗi gồm dòng, mã giao dịch, trường, lý do. | [05](../g-ui0/proto/05-nhap-sao-ke-light-desktop.html) |
| 09 | `#/nhap-sao-ke` · lịch sử | Nút tải lại → bảng lịch sử chỉ đọc với thời điểm, tệp, mẫu, tình trạng, số dòng, số dòng hợp lệ, số dòng lỗi và thời điểm ghi. | [05](../g-ui0/proto/05-nhap-sao-ke-light-desktop.html) |
| 10 | `#/theo-doi` | Chọn/tạo danh sách → chọn sàn và mã → thêm → bảng giá/ngày chốt → bỏ từng mã. | [03](../g-ui0/proto/03-bang-gia-theo-doi-light-desktop.html) |
| 11 | `#/bo-loc` | Bộ lọc → tìm/xóa lọc → bảng mã, sàn, thông tin giá, tiền và phân trang. | [03](../g-ui0/proto/03-bang-gia-theo-doi-light-desktop.html) |
| 12 | `#/so-sanh-chi-so` | Chọn mã chỉ số/kỳ/ngày → ghi chú quy đổi → biểu đồ hai đường → chỉ số và lý do theo thẻ. | [06](../g-ui0/proto/06-so-sanh-chi-so-light-desktop.html) |
| 13 | `#/canh-bao` | Loại/đối tượng → ngưỡng và kênh → lưu → danh sách và bật/tắt. | [07](../g-ui0/proto/07-canh-bao-thong-bao-light-desktop.html) |
| 14 | `#/canh-bao` · lịch sử | Chọn quy tắc → các lần kích hoạt và chi tiết. Hiện lời nhắc chọn khi chưa có quy tắc. | [07](../g-ui0/proto/07-canh-bao-thong-bao-light-desktop.html) |
| 15 | Chuông ở khung ứng dụng | Số chưa đọc → mở bảng → xem thời điểm/nội dung → đánh dấu đã đọc. | [07](../g-ui0/proto/07-canh-bao-thong-bao-light-desktop.html) |
| 16 | `#/nhom-giay` | Nhãn Mô phỏng → tạo nhóm hoặc tham gia theo mã → xác nhận nhóm/danh mục giấy. | [08](../g-ui0/proto/08-giao-dich-giay-xep-hang-light-desktop.html) |
| 17 | `#/lenh-giay` | Nhóm → tài sản/bên/số lượng → quy cách lô, phiên và phí dự kiến → đặt lệnh → danh sách trạng thái, lý do và giá khớp. | [08](../g-ui0/proto/08-giao-dich-giay-xep-hang-light-desktop.html) |
| 18 | `#/nhom-giay` · xếp hạng | Nhóm/ngày chốt → hạng, tên, TWR, MDD, số giao dịch. | [08](../g-ui0/proto/08-giao-dich-giay-xep-hang-light-desktop.html) |
| 19 | `#/bao-cao` | Chọn kỳ, định dạng, tùy chọn kèm AI → nút tạo và thời gian chờ → danh sách tác vụ → SHA-256 và Tải khi Hoàn tất. Trong tệp, khối metadata đứng trước các phần số liệu. | [09](../g-ui0/proto/09-bao-cao-light-desktop.html) |
| 20 | `#/danh-muc` · tab Tóm tắt | Ngày chốt/kỳ → dòng hạn mức → tóm tắt, dữ kiện, phần thiếu và miễn trừ → nút Tạo tóm tắt và phản hồi. | [10](../g-ui0/proto/10-tro-ly-ai-tin-tuc-light-desktop.html) |
| 21 | `#/danh-muc` · tab Tin tức | Ngày chốt/kỳ → danh sách tin theo danh mục → câu miễn trừ dưới danh sách. | [10](../g-ui0/proto/10-tro-ly-ai-tin-tuc-light-desktop.html) |

## Trạng thái và bố trí

- Đặt trạng thái đang tải cạnh vùng dữ liệu tương ứng và khóa thao tác cần dữ liệu chưa sẵn sàng. Khi rỗng, giữ tiêu đề và ghi rõ chưa có dữ liệu, dòng hoặc tác vụ. Khi thiếu một phần, giữ dòng hoặc thẻ, hiện “—” và lý do phù hợp. Đặt lỗi cạnh trường hoặc đầu vùng để người dùng bàn phím và trình đọc màn hình nhận biết.
- Desktop có điều hướng cạnh nội dung. Mobile giữ bốn mục chính trên thanh dưới, các mục khác vào Thêm, form một cột và bảng dài cuộn ngang. Tin tức và tóm tắt đổi qua tab. Tab chuyển focus vào nội dung, phím mũi tên đổi tab.

## Câu miễn trừ và hạn mức

> Nội dung do trợ lý AI tạo từ số liệu của chính danh mục và tin tức tổng hợp, chỉ nhằm mô tả, không phải khuyến nghị hay tư vấn đầu tư. Số liệu có thể là dữ liệu mô phỏng. Hãy kiểm tra lại trước khi ra quyết định.

| Điểm đặt | Cách đọc trong phiên bản hiện tại |
| --- | --- |
| 07 · dưới tiêu đề thẻ Trợ lý AI, trên điều khiển Bật/Tắt | Hiện phần giải thích quyền riêng tư và trạng thái đã lưu. Câu miễn trừ đầy đủ tại điểm đồng ý là vị trí quy định trong thiết kế T22, phần giao diện hiện tại dùng đoạn giải thích quyền riêng tư. |
| 20 · dưới nội dung tóm tắt và dữ kiện | Câu cố định nằm trong khối tóm tắt. Dòng “Lượt còn lại: {remaining}/{limit} hôm nay” đặt trên nút Tạo, lấy từ `GET /api/v1/assistant/usage` và làm mới sau khi tạo. Giá trị cấu hình mặc định là 20. Wireframe hiển thị theo API. |
| 21 · cuối vùng Tin tức | Câu cố định nằm trong chính panel Tin tức. |
| 19 · trong phần tóm tắt AI của tệp | Câu cố định nằm trong khối tóm tắt được xuất khi có tóm tắt. Màn tạo hiện có nhãn tùy chọn và ghi chú chế độ không kèm AI. |

Các vùng AI đối chiếu [đặc tả mục 3.5 và 7](../../../Ke_hoach_v2/04_Tro_ly_AI.md) và [ma trận](ma-tran-truong-ui-api.md).
