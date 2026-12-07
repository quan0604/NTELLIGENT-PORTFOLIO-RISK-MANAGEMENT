# B2 · bằng chứng trình duyệt (Playwright, stack HTTPS thật)

Head mã nguồn: `fbcf972b17ca3619b8f1ede043ec579ebd14943d`. Stack `iprm-b2` (`VITE_UI_V2=true`,
`https://localhost:8448`), seed `deploy/demo-seed.sh` + `frontend/e2e/provision-b2.py`.
Tài khoản/CSRF/cookie không ghi vào tài liệu hay log.

## 1. Lệnh chạy

```sh
cd frontend
IPRM_E2E_BASE_URL=https://localhost:8448 \
IPRM_E2E_V2=on \
IPRM_E2E_ADMIN_EMAIL=<tài khoản thử nghiệm> \
IPRM_E2E_ADMIN_PASSWORD=<mật khẩu thử nghiệm> \
IPRM_E2E_COMPOSE_PROJECT=iprm-b2 \
IPRM_E2E_PROVISION_VIA=host \
npx playwright test e2e/v2-sao-ke-theo-doi.e2e.ts
```

Hồi quy v2/v1 chia nhóm và `docker compose … restart edge` giữa nhóm vì Nginx giới hạn 5 đăng nhập/phút/IP.
v1 chạy trên `iprm-b2-v1` (`VITE_UI_V2=false`, `https://localhost:8449`).

## 2. B2 — 5/5 PASS

| # | Ca | Kết quả | Bằng chứng chính trong ca |
|---|---|---|---|
| 1 | FX-4 · nhập `fx4_import.csv`, xem trước 25/5, ghi `valid_only`, nhập lại 0 dòng | PASS | Request multipart có boundary; preview 30/25/5; 5 dòng lỗi E026/E027/E028/E029/D001; commit 25 dòng, `500.068.580 VND`; nhập lại `0 dòng mới`, `25 dòng đã có`; lịch sử 2 lô; API lô `committed` 30/25/5 |
| 2 | FX-4 · danh mục giấy báo 403 `forbidden` | PASS | Alert chứa “Danh mục giấy … không nhận ghi sao kê” và `403 forbidden` |
| 3 | Theo dõi · tạo, đổi tên, thêm/bỏ mã, giá có `as_of`, xóa danh sách | PASS | Tạo/đổi tên/xóa; thêm `B2NP` (không giá) và `MSA` (XSTC); bảng hiện `Thiếu giá` cho B2NP, `2026-10-23`, `66.610 VND`, sàn XSTC cho MSA; bỏ mã; xóa danh sách |
| 4 | Bộ lọc · lọc kết hợp đúng tham số và phân trang | PASS | URL gửi đúng `exchange=XSTC`, `asset_type=stock`, `sector=B2 Screener`, `price_min=20000`, `price_max=50000`, `change_days=1`, `change_min=-100`, `change_max=100`, `page=1`, `page_size=20`; 25 mã, trang 1 có 20 dòng, trang 2 có 5 dòng; không có cột Điểm/Khuyến nghị |
| 5 | FX-5 · beta 1,20; ca phẳng và dưới 20 cặp | PASS | API `beta=1.20000000`, `alpha=0.00504000`, 25 cặp, `converted_currency=null`, `is_simulated=true`; UI 1,20 / 0,50% / 3,55% / 0,14%; ghi chú USD + nhãn mô phỏng; biểu đồ 2 polyline, 25 điểm. Phẳng: API `beta=null/zero_variance`, UI — + “phương sai bằng 0”, TE 19,12%. 19 cặp: API `observations=19`, UI notice “hiện có 19 cặp” |

## 3. Hồi quy v2 hiện có — 27/27 PASS

| Nhóm | Tệp | Số ca | Kết quả |
|---|---|---|---|
| B1 + L4 | `v2-da-tien-te-fx`, `v2-da-tien-te`, `v2-danh-muc-giu-lua-chon`, `v2-giao-dich-l4` | 16 | 16/16 PASS |
| L5 | `v2-rui-ro-l5` | 8 | 8/8 PASS |
| L6 | `v2-truy-cap-l6` | 3 | 3/3 PASS |

## 4. Hồi quy v1 — 14/14 PASS (stack riêng, cờ v2 tắt)

| Nhóm | Số ca | Kết quả |
|---|---|---|
| `access.e2e.ts` | 2 | 2/2 PASS |
| `portfolio.e2e.ts` | 4 | 4/4 PASS |
| `risk.e2e.ts` (hai nhóm 4+4, restart edge giữa nhóm) | 8 | 8/8 PASS |

Dữ liệu v1: `demo-seed.sh` + `frontend/e2e/provision-portfolio.py` (AAPL 20–23/10), **không** dùng dữ liệu B2;
B2 thêm giá 11-xx nên sẽ làm lệch phiên giá mới nhất toàn kho của bộ v1.

## 5. Đối chiếu API được ca kiểm khẳng định

- FX-4: `POST /imports` 202 30/25/5; lỗi dòng đúng mã; `POST …/commit` 25 mới/0 có/0 nhập lại; lần hai
  0 mới/25 có; `GET /imports` lô `committed` 30/25/5.
- FX-5: `GET /portfolios/{id}/benchmark?code=SPX&period=ALL&as_of=<phiên cuối>` trả đúng năm số và trạng thái
  ở bảng mục 2; ba giai đoạn `main/flat/short` do `provision-b2.py` nạp (idempotent theo phiên XNYS).
- Bộ lọc: URL request tại trình duyệt khớp đúng tên tham số OpenAPI; tổng 25 và phân trang 20+5.
