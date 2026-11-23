# Bàn giao T22-IMP-4 · Chốt ma trận theo T23/T24, ca v2 Holdings thiếu FX

**Task:** T22-IMP-4 (IPRM v2, đợt 1) · **Vai:** TV1 · **Nhánh:** `tv1/t22-luong-wireframe-v2`

| Mục | Giá trị |
| --- | --- |
| Mốc IMP-3 (giữ nguyên) | `3d243731fbff955fd98350b171882d133152b502` · cây `c087878dd05e29d3fc11f265593f2f3d96c74660` |
| Ứng viên nội dung IMP-4 | `b3da92e3f981bea854c6e2b78b9cbf613975f4b3` · cây `4836f286edd61ea1c776bdc5224bf173e7db6163` |
| Commit bàn giao | commit chứa tệp này + `manifest-sha256.txt`; SHA 40 lấy bằng `git log -1 --format=%H` |
| T23 đã rà | `485c16079609b4c32ccffe027975fd0245eba070` — ứng viên, **chưa chốt** (DO TV2 đã trả sửa CA-01…06) |
| T24 đã rà | `399fd287b96a363d356cd1b768ac11ae13324ab8` — ứng viên, **chưa chốt** (DO TV3 đã trả sửa) |

## 1. MT-04-04 · nguồn `cash_by_currency` cho Dashboard

Đã kiểm trực tiếp trên `485c160`:

- `Valuation` schema có `cash_by_currency`, `cash_total_base`, `missing_fx`, `unrealized_price_gain_base`,
  `unrealized_fx_gain_base`.
- Ví dụ `getValuation · đa tiền tệ` trả `cash_by_currency=[{USD,500,12700000},{VND,0,0}]`, `cash_total_base=12700000.00`.

→ **Giữ `MT-04-04` ở `GET /valuation` (E5)**, nguồn `T23 485c160 · Valuation.cash_by_currency (schema + ví dụ)`,
trạng thái `khớp sơ bộ`. Không cần chuyển về E3; wireframe SCR-V2-04 vẫn lấy tổng từ `cash_total_base`.

## 2. Rà 34 dòng khớp sơ bộ và 80 dòng chờ

| Trạng thái | Số dòng |
| --- | --- |
| `khớp sơ bộ` (dẫn `T23 485c160` + schema/ví dụ, ghi “sơ bộ”) | **34** |
| `chờ` (chưa có căn cứ hoặc còn lệch) | **80** |
| `v1` / `sửa` | 28 / 3 |
| Tổng dòng trường | **145** |

Nhóm đã khớp sơ bộ: cash + đa tiền tệ (MT-03-01…05, 20, 21, 22), Dashboard E5 (MT-04-04), bật/tắt AI
(MT-07-01/02), nhập sao kê (MT-08-04), theo dõi (MT-10-03…06), chỉ số (MT-12-02…08), cảnh báo
(MT-13-04, MT-14-01…03), xếp hạng (MT-18-01…04), báo cáo/hạn mức (MT-19-05, MT-20-08).

**Bốn ca `holdings.cash`** (mục 6 ma trận, dùng đúng ví dụ T23):

| Ca | Kết quả |
| --- | --- |
| USD v1 rỗng | `cash="0.00"`, `cash_by_currency=[]`, tổng `0.00` → UI `0,00 USD` (không “—”) |
| USD v1 có giao dịch | `cash="498.00"`, `[{USD,498,498}]`, tổng `498.00` → UI `498,00 USD` |
| Đa tiền tệ | `cash="0.00"` nhưng `cash_total_base="37700000.00"` → UI dùng **tổng**, không dùng `cash` (F4-02) |
| Thiếu FX | `[{USD,500,amount_base=null}]`, `cash_total_base="0.00"`, `missing_fx` → USD vẫn đọc được, quy đổi “—”, **tổng chờ DO TV2** (F4-01) |

## 3. Ca v2 “getHoldings · thiếu FX”

- Dùng **nguyên response** T23: `kiem-tra/ca-v2-holdings-thieu-fx.json` (kèm `source.sha`, `operationId`, `example`).
- Checker tự nhận dạng Holdings và kiểm theo schema: `cash` chuỗi Decimal (client v1 đọc được);
  `cash_by_currency[].currency/amount`; `amount_base`/`fx_rate` null phải đi cùng `data_status=missing_fx` **và**
  `missing_fx[]`; `missing_fx[]` có `base/quote/date`; `cash_total_base` là chuỗi Decimal.
- Kết quả: **PASS** — số dư USD `500.00` đọc được, `amount_base=null` → UI “—”, `data_status=missing_fx`.
- **Chênh lệch cần DO TV2 xác nhận:** mẫu trả `cash_total_base="0.00"` cùng `missing_fx`, trong khi T24 FX-3 để
  `nav_d8=null` và quy ước chung là “null, không thay bằng 0”. **F4-01** — trước khi chốt, UI hiển thị tổng là “—”
  (đề xuất) chứ không phải `0,00`.
- Ca sai `ca-sai-holdings.json` (amount_base null nhưng `missing_fx=[]`, `data_status=ok`) → **FAIL 2 lỗi**.

## 4. Câu miễn trừ AI, API bật/tắt AI, mã lỗi, FX-6

| Hạng mục | Kết quả trên ứng viên |
| --- | --- |
| Câu miễn trừ | `AiSummary.disclaimer` vẫn là “Chỉ mô tả, không phải khuyến nghị đầu tư.” — **chưa** đúng nguyên văn `04` 3.5 → **F4-03** (TV2) |
| Bật/tắt AI | Đã có `PATCH /profile` với `assistant_enabled`, `assistant_enabled_at`, mặc định tắt; AI trả **403 `assistant_disabled`** → khớp (MT-07-01/02) |
| Mã lỗi | Có `ai_quota_exceeded` 429, `ai_unavailable` 503, `assistant_disabled` 403, `email_failed`; **chưa có** `base_currency_locked`, giới hạn watchlist, `422 ai_output_rejected` → **F4-04** (TV2) |
| FX-6 | T24 `399fd28` có `calendar: VN`, phiên, giá, phí, lô, kết quả B→C→A nhưng **không có `timezone`/`close_time`** → **F4-05** (TV3) |
| FX-8 | Thuộc **T34/V5**, không có trong T24 (đúng phạm vi, không chặn T22) |

## 5. Kiểm tra

| Lệnh | Mã thoát | Kết quả |
| --- | --- | --- |
| `check_t22.py` (mặc định, ca Risk v1) | 0 | **53 mục PASS, 0 lỗi** |
| `check_t22.py --case-file …ca-v2-holdings-thieu-fx.json` | 0 | PASS — Holdings thiếu FX đúng schema |
| `check_t22.py --case-file …ca-sai-holdings.json` | 1 | 2 lỗi đúng kỳ vọng |
| `check_t22.py --case-file …ca-sai-mau.json` | 1 | 4 lỗi |
| `check_t22.py --case-file …ca-sai-thieu-reason.json` | 1 | 1 lỗi (reason) |
| `git diff --check 3d24373..b3da92e` | 0 | sạch |
| `verify_manifest.py --mode both` | 0 | khớp **byte gốc Git** (worktree chỉ WARN EOL) |

**Manifest:** 12 tệp kỹ thuật (SRS, wireframe, ma trận, 5 script/hướng dẫn, 4 tệp ca), không gồm `ban-giao-*.md` và
chính manifest. Hash tính bằng `git cat-file -p <ref>:docs/tv1/v2/<tệp>` rồi SHA-256.

## 6. Còn chờ

1. SHA T23/T24 **chưa chốt** — khi DO TV2/TV3 bàn giao bản chốt, rà lại 80 dòng `chờ` và chỉ chuyển `đã khớp`
   khi truy được nguồn trên SHA đã chốt.
2. T23 chưa có **Risk missing-data** example; ca Risk v1 vẫn là kiểm tham chiếu.
3. F4-01…F4-05 chờ DO phụ trách trả lời (TV2: F4-01/02/03/04; TV3: F4-05).
4. FX-0 đầy đủ chạy trên CI của ứng viên PR trước merge.
