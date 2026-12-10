# T22 · Hồ sơ giao diện IPRM v2

Đối chiếu tại `f7f4cb7e1284cbd9a32fabf2285fe92e3cb0de2e` trên `main`. Hồ sơ dùng [OpenAPI](../../hop-dong/openapi.yaml), [ví dụ v2](../../hop-dong/mau/v2.json), [đặc tả nghiệp vụ](../../../Ke_hoach_v2/02_Dac_ta_nghiep_vu_v2.md) và mã tại cùng mốc.

| Tài liệu | Nội dung |
| --- | --- |
| [SRS v2](srs-v2.md) | Tám use case, quy tắc dữ liệu và tiêu chí nghiệm thu |
| [Wireframe](wireframe-v2.md) | Bố cục từng màn, luồng điều hướng và vị trí hạn mức/câu miễn trừ |
| [Ma trận UI ↔ API](ma-tran-truong-ui-api.md) | Trường nhập, trường hiển thị và các delta hợp đồng đã tích hợp |
| [Nguyên mẫu G-UI0](../g-ui0/index.html) | Bản thiết kế tĩnh để đối chiếu bố cục desktop/mobile, sáng/tối |
| [Đối chiếu G-UI0](../g-ui0/ma-tran-ui-api-g-ui0.md) | Lịch sử quyết định theo từng phiếu thiết kế |

TV3 kiểm độc lập theo tiêu chí ở SRS. Kết quả đọc mã và hợp đồng chỉ xác lập căn cứ tài liệu. Kết quả trình duyệt và điều kiện cắt chuyển theo C1/C4.

## Việc chờ quyết định

Các mục dưới đây chưa được chốt. TV1 không tự chọn phương án. Chênh lệch chi tiết theo màn nằm ở [wireframe](wireframe-v2.md#chênh-lệch-wireframe-và-ui-thực-tế).

### 1. Phạm vi hiển thị câu miễn trừ AI

Ba nguồn nói ba điều khác nhau:

- SRS UC-V2-08 (`srs-v2.md:25`): câu miễn trừ hiện khi có tóm tắt và có tin.
- G-UI0 mục 3 (`../g-ui0/ma-tran-ui-api-g-ui0.md:111`): hiện ở màn 07, 19, 20 và 21.
- Nguồn nghiệp vụ `Ke_hoach_v2/04_Tro_ly_AI.md:167-169` (mục 3.5): “backend gắn vào, UI luôn hiển thị”.

UI hiện tại: màn 20 chỉ hiện trong khối tóm tắt (`frontend/src/v2/assistant/AssistantCard.tsx:70, 220`); màn 21 luôn hiện (`AssistantCard.tsx:242`); màn 07 không có câu này (`frontend/src/v2/profile/AssistantConsentCard.tsx`).

Phương án để Leader chọn:

- A (sửa hồ sơ): chốt theo SRS. Câu miễn trừ hiện khi có tóm tắt hoặc tin. Màn 07 không bắt buộc. Sửa G-UI0 mục 3, wireframe dòng 40 và nguồn 04 mục 3.5 cho khớp.
- B (sửa UI): thêm câu miễn trừ vào màn 07 và hiện câu ở màn 20 cả khi chưa có tóm tắt, theo nguồn 04 mục 3.5. Phương án này cần TV1 sửa `frontend/`.

Người quyết: Leader.

Quyết định về vị trí hiển thị câu miễn trừ (thêm vào màn 07, hoặc hiện ở màn 20 cả khi chưa có tóm tắt) phải được Leader ghi thành quyết định riêng, nêu phương án và ngày, trước khi TV1 sửa `frontend/`. Chưa có quyết định đó thì không đổi vị trí câu miễn trừ trong sản phẩm.

### 2. Ghép giá watchlist khi cùng mã ở hai sàn (W-1, tiềm ẩn)

Trạng thái: chưa xác nhận bằng fixture hai sàn. Chưa chạy.

Mã cho thấy:

- Hợp đồng `WatchlistItem` (`docs/hop-dong/openapi.yaml:8115-8130`) chỉ khai `asset_id`, `symbol`, `added_at`. Không khai `exchange`. `additionalProperties: true`, nên hợp đồng không cấm trường khác.
- Backend trả sàn: `backend/app/schemas/watchlist.py:23-27` (`WatchlistItemOut.exchange: str`) và `backend/app/services/watchlists.py:90, 147` điền `asset.exchange`. Theo mã tĩnh, phản hồi có sàn. Chưa đo runtime.
- UI: `frontend/src/v2/watchlist/watchlist-model.ts:23-31` bỏ qua sàn khi `item.exchange` vắng, nên so theo mã. `WatchlistView.tsx:208` không bổ sung sàn từ `Asset` (`assetsBySymbol`, :131).

Kết luận: lỗi chỉ xảy ra khi `item.exchange` vắng. Với backend hiện tại thì lỗi chưa thấy được qua mã. Đây là lỗi tiềm ẩn, không phải lỗi đang xảy ra. Khi đó vấn đề thực sự là hợp đồng không khai `exchange` dù backend trả, và UI phụ thuộc vào trường không được khai báo. Báo cáo rà soát trước đó nói “API thật trả undefined”, điều này không đúng với mã backend tại `542cd1d`.

Việc cần làm nếu Leader chọn sửa:

- Hợp đồng (TV2): khai `exchange` vào `WatchlistItem`. Phiếu nháp ở mục 3 bên dưới.
- UI (TV1, sau quyết định): lấy sàn từ `Asset` theo `asset_id` khi item không có sàn. Thêm test với item không có `exchange` và hai quote cùng mã khác sàn.

Người quyết: Leader (có cần đổi hợp đồng không). TV2 quyết định nội dung hợp đồng.

### 3. Phiếu DO TV2 nháp: khai `exchange` vào `WatchlistItem`

Phiếu này chưa gửi. Chỉ gửi nếu Leader chọn cách sửa hợp đồng ở mục 2.

- SHA: `542cd1d`.
- Endpoint: `GET /api/v1/watchlists` (trả `items[]` của từng danh sách).
- Request đã che: không có. Chỉ đọc, không gửi tham số nhạy cảm. Chưa gọi endpoint trên môi trường chạy.
- Phản hồi thực tế: chưa đo. Theo mã tĩnh, `items[]` có `asset_id`, `symbol`, `exchange`, `added_at` (`backend/app/schemas/watchlist.py:23-27`; `backend/app/services/watchlists.py:90`).
- Phản hồi mong đợi: `WatchlistItem` khai `exchange` (string, sàn của tài sản), khớp phản hồi thực tế. Nếu hợp đồng cố ý bỏ trường này thì ghi rõ và TV1 sẽ lấy sàn từ `Asset`.
- Căn cứ hợp đồng: `docs/hop-dong/openapi.yaml:8115-8130` (`WatchlistItem` không khai `exchange`). Mẫu cùng kiểu: `openapi.yaml:8239` (`ScreenerItem.exchange`).

## Đã ghi nhận

Hai mục dưới đây đã được ghi nhận, không còn chờ chọn. Hồ sơ mô tả theo trạng thái này.

### 4. Nhãn chế độ nhập

- Mô tả UI hiện hành ghi nhãn “Tất cả hoặc không gì” (`frontend/src/v2/imports/import-model.ts:147`, `frontend/src/v2/imports/ImportView.tsx:355`).
- SRS UC-V2-02 (`docs/tv1/t22/srs-v2.md:19`) ghi “Tất cả hoặc không”, lệch một chữ so với nhãn UI.

### 5. Số dòng mẫu

- Nguyên mẫu G-UI0 hiện 20 dòng đầu (`docs/tv1/g-ui0/src/build.py:734`, chú thích `:780`).
- Ứng dụng hiện 5 dòng đầu (`backend/app/services/imports.py:588`, chú thích `frontend/src/v2/imports/ImportView.tsx:61`).
- Hợp đồng không giới hạn số phần tử (`docs/hop-dong/openapi.yaml:7698`).
