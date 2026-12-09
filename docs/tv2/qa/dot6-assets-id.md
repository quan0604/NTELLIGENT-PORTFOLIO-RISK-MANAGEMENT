# Đợt 6 · `id` trong `GET /api/v1/assets` cho `asset_id` v2

**Vai trò:** DO TV2 (backend: `backend/**`, `docs/tv2/**`). Không sửa `frontend/**`, không merge, không mở PR, không ghi `main`.
**Nhánh:** `tv2/v2-assets-id`, nền `origin/main` tại `7d7ddbc`.
**Bối cảnh:** T27/G-UI2 (PR #81, giao diện đa thị trường) cần gửi `asset_id` khi cùng một mã niêm yết ở hai sàn. Trước đợt này `GET /assets` không trả `id`.
**Nguyên tắc:** không gọi model AI thật; không chạy `docker compose`; một PostgreSQL 17 riêng bằng `docker run` (container `iprm-assetsid-pg17`, cổng `55860`, mật khẩu sinh ngẫu nhiên, không ghi vào Git, sẽ xóa khi xong).

## 1. Đổi gì

| Tệp | Thay đổi |
|---|---|
| `backend/app/schemas/transaction.py` | `AssetOut` thêm `id: str` với `Field(pattern=^[1-9][0-9]{0,17}$)`. Chỉ thêm khóa. |
| `backend/app/api/v1/assets.py` | `list_assets` ánh xạ `id=str(row.id)`. Không đổi `q`, `asset_type`, quyền truy cập hay thứ tự sắp xếp. |
| `docs/hop-dong/openapi.yaml` | Schema `Asset` thêm `id` (pattern, mô tả), thêm `id` vào `required`; ví dụ `listAssets` thêm `id: '1'`. |
| `docs/hop-dong/mau/v2.json` | Hai mẫu `listAssets` (`trường v2`, `MIC/board Việt Nam`) thêm `id` ("1", "2"). Chỉ thêm khóa. |
| `backend/tests/test_assets_id_pg.py` | Tệp mới, 6 ca (xem mục 3). |
| `docs/tv2/ma-loi-ui.md` | Một đoạn nêu `id` của `/assets` và cách dùng làm `asset_id`, kèm liên kết tới test. |

## 2. Test cũ có đổi kỳ vọng không

**Không.** Không test cũ nào phải sửa kỳ vọng. Các test kiểm tập khóa của asset (`test_openapi_runtime_t08`, `test_openapi_runtime_t11`, `test_transactions_pg` với `assert_inline_200_matches`) đều xanh sau khi thêm `id` vào cả schema lẫn phản hồi. Không nới test.

## 3. Test mới (`backend/tests/test_assets_id_pg.py`)

| Ca | Kiểm | Trước sửa | Sau sửa |
|---|---|---|---|
| (a) `test_same_symbol_on_two_exchanges_gets_two_distinct_ids` | AAPL ở XNYS và XNAS có hai `id` khác nhau, đúng mẫu, khớp `Asset.id` trong DB | đỏ (KeyError `id`) | xanh |
| (a') `test_every_listed_item_has_id_and_matches_contract` | mọi mục có `id` đúng mẫu; phản hồi khớp schema inline `listAssets` | đỏ | xanh |
| (b) `test_asset_id_from_listing_books_to_the_right_listing` | gửi từng `id` từ `/assets` qua v2 (`asset_id`), giao dịch ghi đúng `asset_id`, `symbol`, `exchange_mic`; DB ghi hai tài sản riêng | đỏ | xanh |
| (c) `test_v1_symbol_only_still_books_unique_symbol` | v1 chỉ gửi `symbol` (mã duy nhất) vẫn 201, khớp contract `createTransaction` | xanh (không đổi) | xanh |
| (d) `test_v1_symbol_on_two_exchanges_stays_ambiguous` | v1 gửi `symbol` trùng hai sàn vẫn 422 `ambiguous_symbol` | xanh (không đổi) | xanh |
| (e) `test_filters_still_work_and_every_item_has_id` | `q=aapl`, `asset_type=gold_etf`, và tổ hợp rỗng vẫn lọc đúng; mọi mục có `id` | đỏ | xanh |

Ca (c) và (d) là ca bảo vệ hành vi cũ: chạy xanh trước và sau sửa, đúng yêu cầu không đổi `symbol`.

Ghi chú về lịch: ca (b) cần lịch phiên XNAS. Tôi gọi `seed_xnas_calendar_demo` (lịch mô phỏng có sẵn trong `app/services/markets.py`) trong fixture. Đây là commit riêng `0e89bce`.

## 4. Lệnh và kết quả (PostgreSQL 17.12, `postgres:17`)

Môi trường: `DATABASE_URL` và `DATABASE_URL_TEST` cùng trỏ vào `iprm_test` trên cổng 55860; `PYTHONUTF8=1`; `SECRET_KEY` thử; `NO_PROXY=127.0.0.1,localhost`; `--basetemp` riêng ngoài repo.

```text
pytest -q tests/test_assets_id_pg.py tests/test_assets_listing_pg.py tests/test_seed_assets_fx0_pg.py \
       tests/test_openapi_runtime_t11.py tests/test_openapi_runtime_t08.py \
       tests/test_transactions_pg.py tests/test_portfolio_v2_pg.py
→ 236 passed, 0 failed

pytest -q tests          (toàn bộ backend, một lần)
→ 2599 passed, 0 failed, 1 skipped, 1 xfailed
  skipped: tests/test_assistant_fx8_gap01.py:257 (IPRM_FX8_GAP01_OUT không đặt; ca có sẵn, không liên quan)
  xfailed: 1 (có sẵn)

python docs/hop-dong/kiem_tra_mau.py   (chạy từ backend/)
→ 65 thao tác, 165 ví dụ nhúng, 226 ví dụ trong mau/, 65 endpoint implemented.
  57 ca tự kiểm, 57 đạt. Hợp đồng và JSON mẫu khớp nhau.
```

Chi tiết đầy đủ toàn bộ suite nằm ở tệp log ngoài repo, không đưa vào Git.

## 5. Hạn chế

- Mẫu `listAssets` trong `v2.json` vẫn có `lot_size`, `tick_rule_id`, `board` không được `AssetOut` trả về. Đây là lệch có sẵn trước đợt này, không do đổi `id`, và tôi không sửa để giữ phạm vi.
- `id` là `str(Asset.id)` theo khóa DB; nếu DB được nạp lại, giá trị đổi. Client không nên lưu `id` lâu dài ngoài phiên hiện tại mà không kiểm lại.
- Đường v1 vẫn chỉ nhận `symbol`; ca trùng hai sàn trên v1 vẫn 422, đúng hành vi hiện có. Giao diện v1 không được đổi.
- Test chạy trên một PG17 riêng; không chạy trên môi trường tích hợp chung.

## 6. Khóa mới `id` trong `GET /assets` — TV1 dùng làm `asset_id`

Khóa mới `id` trong `GET /api/v1/assets` (chuỗi số dương, `^[1-9][0-9]{0,17}$`): TV1 dùng làm `asset_id` của `POST /api/v1/portfolios/{id}/transactions` (đường v2) khi cùng một mã có ở nhiều sàn. Ca kiểm: [test_assets_id_pg.py](../../../backend/tests/test_assets_id_pg.py).
