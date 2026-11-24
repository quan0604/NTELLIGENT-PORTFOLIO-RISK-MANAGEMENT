# T22 · Đối chiếu 10 dòng T24

T23 c0cb28b327fda6132acfd9b21604e29be28753ee · T24 86d91de. Quyết định F-02 theo hồ sơ 39. QAC-6 và CI run 45411107444 xác nhận nền hợp đồng; **QAC-3 FAIL trên T22 `ccccb16`** (MT-05-07/MT-08-06 sai) và **QAC-4 FAIL trên `9913e59`** (alpha ghi 2 lẻ nhưng ví dụ 3 lẻ). IMP-18 chốt 2 lẻ `0,50%`/`0,00%`, dùng `alpha_status` cho `null`, làm mới MT-12-03 về `c0cb28b`; chờ QAC-5.

| ID | Operation | Mapping và nguồn | Fixture | Kết quả đối chiếu | Trạng thái |
| --- | --- | --- | --- | --- | --- |
| MT-05-06 | `getBenchmarkAnalytics` | getBenchmarkAnalytics.beta · FX-5 | FX-5: beta=1.20000000; flat null | PASS QAC-6 | đã khớp |
| MT-05-07 | `getBenchmarkAnalytics` | getBenchmarkAnalytics.alpha · FX-5 | FX-5: alpha=0.00504000 → 0,50% (×100, 2 lẻ ROUND_HALF_UP); null theo alpha_status; 0 → 0,00% | PASS sau IMP-18, chờ QAC-5 | đã khớp |
| MT-08-02 | `uploadImport` | uploadImport 202 response.id → commitImport {batch_id} cùng danh mục · hồ sơ 39 | FX-4: batch id | PASS QAC-6 | đã khớp |
| MT-08-03 | `uploadImport` | uploadImport.status · FX-4 | FX-4: preview/committed/failed | PASS QAC-6 | đã khớp |
| MT-08-06 | `uploadImport` | uploadImport.sample required, array, không nullable · FX-4 | FX-4: 30 dòng, 25 hợp lệ/5 lỗi; `[]` rỗng hợp lệ; `null`/thiếu sai hợp đồng; UI vẽ 20 dòng đầu | PASS QAC-4 (schema/đặc tả) | đã khớp |
| MT-16-01 | `createPaperGroup` | createPaperGroup name/start_cash/currency · FX-6 | FX-6: start_cash 100000000, VND | PASS QAC-6 | đã khớp |
| MT-16-02 | `createPaperGroup` | createPaperGroup start_date/end_date · FX-6 | FX-6: 10 phiên 02–13/11 | PASS QAC-6 | đã khớp |
| MT-16-03 | `createPaperGroup`/`joinPaperGroup` | createPaperGroup/joinPaperGroup response.join_code · hồ sơ 39 | FX-6: 3 tài khoản; join trả `PaperGroup` | PASS QAC-6 | đã khớp |
| MT-16-04 | `joinPaperGroup` | joinPaperGroup 200 response.portfolio_id của người gọi trong đúng nhóm · ứng viên F-02 | Ví dụ nhóm A, nhóm B và join lặp nhóm A | PASS QAC-6 | đã khớp |
| MT-17-05 | `createPaperOrder` | createPaperOrder 201 status=rejected, reject_reason=invalid_lot_size · FX-6 B2, hồ sơ 39 | FX-6 B2: 150/lô 100; fill_price và transaction_id null | PASS QAC-6 | đã khớp |

| Dòng cần quyết định | Nguồn | Quyết định và mốc |
| --- | --- | --- |
| MT-06-04 | listAssets và TransactionCreate, ma trận mục 10 | Chờ Leader chốt định danh tài sản và mốc. |
| MT-06-09 | Đặc tả fx_exchange, ma trận mục 10 | Chờ Leader chốt chiều tỷ giá, phí và mốc. |
| MT-06-10 | insufficient_cash, ma trận mục 10 | Chờ Leader chốt trường chi tiết lỗi và mốc. |
| MT-09-01 | listImports/ImportBatch, ma trận mục 10 | Chờ Leader chốt metadata và mốc. |
