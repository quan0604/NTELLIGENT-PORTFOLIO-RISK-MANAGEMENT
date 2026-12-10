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

## Chênh lệch wireframe và UI thực tế

Đối chiếu tĩnh tại `542cd1d`. Chưa chạy trình duyệt, nên mỗi dòng là chênh lệch trong mã, chưa kiểm runtime. Đường dẫn file tính từ gốc repo.

| Mục | Hồ sơ yêu cầu | UI thực tế (file:dòng) | Trạng thái |
| --- | --- | --- | --- |
| Banner dữ liệu thiếu, màn 04 | Wireframe dòng 10: “Banner dữ liệu thiếu và nhãn nguồn giá cạnh số liệu”. | Không có banner cấp phản hồi trong `frontend/src/v2/portfolio/`. Có danh sách thiếu giá `MissingPrices` (`frontend/src/v2/portfolio/sections.tsx:124-141`, dùng ở :234 và :326) và nhãn nguồn `sourceLabel` (`frontend/src/v2/portfolio/sections.tsx:36`, dùng ở :228 và :309). | LỆCH |
| Lời nhắc chọn quy tắc, màn 14 | Wireframe dòng 20: “Hiện lời nhắc chọn khi chưa có quy tắc”. | `frontend/src/v2/pages/AlertsPage.tsx:18` chỉ hiện khu vực lịch sử khi `eventRule` có giá trị. Khi đã có quy tắc nhưng chưa chọn, không có lời nhắc. Khi chưa có quy tắc, dòng 18 hiện “Chưa có quy tắc.”. | LỆCH |
| Thông báo `ambiguous_symbol`, màn 06 | G-UI0 MT-06-04 (`docs/tv1/g-ui0/ma-tran-ui-api-g-ui0.md`, dòng 30): ô Mã “Chọn sàn trước”, thông báo “Mã có ở nhiều sàn, hãy chọn sàn trước”. | Ô Mã hiện “Chọn mã tài sản…” (`frontend/src/v2/transactions/TransactionForm.tsx:516`) và gợi ý “Chỉ chọn mã thuộc sàn đã chọn.” (`frontend/src/v2/transactions/TransactionForm.tsx:526`). “Chọn sàn trước” nằm ở ô Sàn (`frontend/src/v2/transactions/TransactionForm.tsx:485`). Không có nhánh riêng cho `ambiguous_symbol` trong `frontend/src/v2/transactions/`; chuỗi chỉ có ở `frontend/src/v2/imports/import-model.ts:27`. Lỗi 422 đi qua `fieldErrorsFrom` (`frontend/src/api/client.ts:137-143`), nên hiện nguyên `detail.message`. | LỆCH |
| Nhãn chế độ nhập, màn 08 | SRS UC-V2-02 (`docs/tv1/t22/srs-v2.md:19`): “Tất cả hoặc không”. | `frontend/src/v2/imports/import-model.ts:147`: “Tất cả hoặc không gì”. Cũng xuất hiện ở `frontend/src/v2/imports/ImportView.tsx:355`. Nhãn UI hiện hành đã ghi nhận, xem [README mục 4](README.md#đã-ghi-nhận); SRS còn lệch một chữ. | LỆCH |
| Câu miễn trừ, màn 07 | SRS UC-V2-08 (`docs/tv1/t22/srs-v2.md:25`): hiện khi có tóm tắt và có tin. G-UI0 mục 3 (`docs/tv1/g-ui0/ma-tran-ui-api-g-ui0.md:111`) và wireframe dòng 40: có câu miễn trừ tại điểm đồng ý. | `frontend/src/v2/profile/AssistantConsentCard.tsx` không có câu miễn trừ, chỉ có đoạn quyền riêng tư (dòng 78-82). Phạm vi chưa chốt, xem [việc chờ quyết định](README.md#việc-chờ-quyết-định). | LỆCH |
| Câu miễn trừ, màn 20 | Wireframe dòng 41: dưới nội dung tóm tắt. Nguồn 04 mục 3.5 (`Ke_hoach_v2/04_Tro_ly_AI.md:167-169`): “UI luôn hiển thị”. | `frontend/src/v2/assistant/AssistantCard.tsx:70` nằm trong `AssistantSummaryBody`, chỉ hiện khi có tóm tắt (`:220`). Khác với “UI luôn hiển thị”. | Chờ quyết định |
| Số dòng mẫu, màn 08 | G-UI0 nguyên mẫu: 20 dòng đầu (`docs/tv1/g-ui0/src/build.py:734, 780`). | Ứng dụng cắt 5 dòng (`backend/app/services/imports.py:588`, caption `frontend/src/v2/imports/ImportView.tsx:61`). Hợp đồng không giới hạn số phần tử (`docs/hop-dong/openapi.yaml:7698`). | LỆCH giữa nguyên mẫu và ứng dụng |
| Lý do thiếu giá, màn 04 và 05 | Wireframe dòng 31: khi thiếu một phần, “giữ dòng hoặc thẻ, hiện “—” và lý do phù hợp”. | `MissingPrice.reason` (`docs/hop-dong/openapi.yaml:5673`) không được hiện. Danh sách chỉ có `symbol · date` (`frontend/src/v2/portfolio/sections.tsx:124-141`; `frontend/src/v2/risk/RiskView.tsx:144-155`). | LỆCH |

Dòng câu miễn trừ màn 07 và màn 20 (chờ quyết định) cần Leader chốt trước khi sửa UI hoặc hồ sơ. Nhãn chế độ nhập và số dòng mẫu đã ghi nhận, xem [README mục 4–5](README.md#đã-ghi-nhận). Các dòng còn lại là lệch trong mã, cần kiểm runtime trước khi đóng.
