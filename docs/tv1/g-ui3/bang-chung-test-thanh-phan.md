# B2 · bằng chứng test thành phần và cổng frontend

Head mã nguồn: `fbcf972b17ca3619b8f1ede043ec579ebd14943d`.

## 1. Cổng

| Lệnh | Kết quả |
|---|---|
| `npm ci` | exit 0 |
| `npm test` | **315/315 PASS**, 28 tệp (nền 281 + B2 34) |
| `npm run build` | exit 0 |
| `npm run build:v2` | exit 0 |
| `npm run check:offline` | **0** tham chiếu URL ngoài trong HTML/CSS |
| `npm run test:e2e:typecheck` | exit 0 |
| `npx playwright test --list` | v1 **14** ca; `IPRM_E2E_V2=on` v2 **32** ca (27 cũ + 5 B2) |

## 2. Test B2 mới — 34 ca / 5 tệp

| Tệp | Số ca | Nội dung được khẳng định |
|---|---|---|
| `src/v2/imports/import-model.test.ts` | 9 | Thứ tự cột mẫu; ô trống `—`, số 0 giữ `0`; diễn giải 5 mã lỗi FX-4; ưu tiên `message` khi mã lạ; câu 403/404/413/422/429; nhãn trạng thái lô; giờ Việt Nam |
| `src/v2/benchmark/benchmark-model.test.ts` | 9 | Beta `1.20 → 1,20`; alpha `0.00504000 → 0,50%`, `0 → 0,00%`, null → thiếu; lợi suất vượt 4 lẻ; IR 2 lẻ; lý do `zero_variance`/`insufficient_observations`/`missing_prices`; notice 19 cặp; ghi chú quy đổi; bỏ điểm lỗi |
| `src/v2/benchmark/benchmark-chart.test.tsx` | 2 | Vẽ hai `polyline`, có bảng dữ liệu thay thế 25 dòng; dưới 2 điểm báo chưa đủ để vẽ (SSR, không cần DOM) |
| `src/v2/screener/screener-model.test.ts` | 6 | Đúng tên tham số OpenAPI, bỏ giá trị rỗng, chuẩn hóa `10.000`/`1,5`/`-2,5`; phân trang; nhãn loại; lỗi 422 theo trường |
| `src/v2/watchlist/watchlist-model.test.ts` | 8 | Ghép quote theo mã **và sàn**; mã thiếu giá; tiền lấy từ quote/tài sản; nhãn có sàn; **bỏ phản hồi của danh sách trước**; giới hạn 10 danh sách/100 mã; 404 |

Cộng thêm: `src/v2/App.test.tsx` cập nhật danh sách điều hướng có bốn mục B2 và lát `B2` (tổng 16 ca của tệp,
không đổi tổng nền ngoài 34 ca B2 mới).

## 3. Vì sao đủ bằng chứng thành phần

- Mọi logic định dạng/ánh xạ lỗi/ghép dữ liệu nằm trong hàm thuần ở thư mục tính năng và được test trực tiếp,
  không phụ thuộc mạng.
- `BenchmarkChart` được render tĩnh bằng `renderToStaticMarkup`, khẳng định cả SVG và bảng thay thế.
- Trạng thái chống ghi đè phản hồi đến muộn của danh sách theo dõi có test riêng (`quotesAfterFetch`).
