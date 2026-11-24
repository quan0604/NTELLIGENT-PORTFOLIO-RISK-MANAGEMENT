# T22 · Đối chiếu 10 dòng T24

T23 ứng viên e4c602e9a798a35eabc3d4a5800d54964ee58635 · T24 86d91de. Quyết định F-02 theo hồ sơ 39. Trạng thái ma trận giữ chờ head cuối và CI/FX-0.

| ID | Operation | Mapping và nguồn | Fixture | Kết quả đối chiếu | Trạng thái |
| --- | --- | --- | --- | --- | --- |
| MT-05-06 | `getBenchmarkAnalytics` | getBenchmarkAnalytics.beta · FX-5 | FX-5: beta=1.20000000; flat null | Khớp ứng viên | Chờ head cuối và CI |
| MT-05-07 | `getBenchmarkAnalytics` | getBenchmarkAnalytics.alpha · FX-5 | FX-5: alpha=0.00504000; flat/19 cặp null | Khớp ứng viên | Chờ head cuối và CI |
| MT-08-02 | `uploadImport` | uploadImport 202 response.id → commitImport {batch_id} cùng danh mục · hồ sơ 39 | FX-4: batch id | Khớp ứng viên | Chờ head cuối và CI |
| MT-08-03 | `uploadImport` | uploadImport.status · FX-4 | FX-4: preview/committed/failed | Khớp ứng viên | Chờ head cuối và CI |
| MT-08-06 | `uploadImport` | uploadImport.sample · FX-4 | FX-4: 30 dòng, 25 hợp lệ/5 lỗi | Khớp ứng viên | Chờ head cuối và CI |
| MT-16-01 | `createPaperGroup` | createPaperGroup name/start_cash/currency · FX-6 | FX-6: start_cash 100000000, VND | Khớp ứng viên | Chờ head cuối và CI |
| MT-16-02 | `createPaperGroup` | createPaperGroup start_date/end_date · FX-6 | FX-6: 10 phiên 02–13/11 | Khớp ứng viên | Chờ head cuối và CI |
| MT-16-03 | `createPaperGroup`/`joinPaperGroup` | createPaperGroup/joinPaperGroup response.join_code · hồ sơ 39 | FX-6: 3 tài khoản; join trả `PaperGroup` | Khớp ứng viên | Chờ head cuối và CI |
| MT-16-04 | `joinPaperGroup` | joinPaperGroup 200 response.portfolio_id của người gọi trong đúng nhóm · ứng viên F-02 | Ví dụ nhóm A, nhóm B và join lặp nhóm A | Khớp ứng viên | Chờ head cuối và CI |
| MT-17-05 | `createPaperOrder` | createPaperOrder 201 status=rejected, reject_reason=invalid_lot_size · FX-6 B2, hồ sơ 39 | FX-6 B2: 150/lô 100; fill_price và transaction_id null | Khớp ứng viên | Chờ head cuối và CI |

| Dòng cần quyết định | Nguồn | Quyết định và mốc |
| --- | --- | --- |
| MT-06-04 | listAssets và TransactionCreate, ma trận mục 10 | Chờ Leader chốt định danh tài sản và mốc. |
| MT-06-09 | Đặc tả fx_exchange, ma trận mục 10 | Chờ Leader chốt chiều tỷ giá, phí và mốc. |
| MT-06-10 | insufficient_cash, ma trận mục 10 | Chờ Leader chốt trường chi tiết lỗi và mốc. |
| MT-09-01 | listImports/ImportBatch, ma trận mục 10 | Chờ Leader chốt metadata và mốc. |
