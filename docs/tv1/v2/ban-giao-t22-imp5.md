# Bàn giao T22-IMP-5 · Tổng tiền mặt thiếu FX hiển thị “—”

**Task:** T22-IMP-5 (IPRM v2, đợt 1) · **Vai:** TV1 · **Nhánh:** `tv1/t22-luong-wireframe-v2`

| Mục | Giá trị |
| --- | --- |
| Mốc IMP-4 (giữ nguyên) | `c67bdf6062802688473e77ee78ce8b8f21f563c9` · cây `5ab6252bf17ea74048ab4e4c913bbfa3461afa9a` |
| Ứng viên nội dung IMP-5 | `0da81ba8ad5b634757d9340ecf3b82bcc7b5e569` · cây `51821ec570d5d85d77c166907b56ed2d76802fc5` |
| Commit bàn giao | commit chứa tệp này + `manifest-sha256.txt`; SHA 40 lấy bằng `git log -1 --format=%H` |
| T23 đã rà | `485c16079609b4c32ccffe027975fd0245eba070` — bản đã được DO TV2 trả sửa; **T23-IMP-3 chưa bàn giao** |
| T24 đã rà | `52f90f02b0f536a9b25aac1990217f2888685570` — T24-IMP-3 |

## 1. Áp dụng quyết định của DO TV2

- Thiếu FX: **số dư từng loại tiền còn đọc được vẫn hiển thị**; ô quy đổi bị thiếu và **tổng tiền mặt quy đổi
  hiển thị “—”**, kèm cảnh báo thiếu tỷ giá; không thay bằng 0.
- Ca số dư thực bằng 0 (`data_status=ok`, `cash_total_base="0.00"`) vẫn hiển thị `0,00` — 0 là số thật.
- `cash` giữ chuỗi Decimal cho client v1; ngữ nghĩa `cash` với danh mục đa tiền tệ vẫn chờ T23-IMP-3
  (ví dụ hiện trả `cash="0.00"` dù `cash_total_base=37.700.000` — F5-02).

Đã cập nhật: SRS mục 1.1 (bảng 4 ca + quyết định), wireframe SCR-V2-03, ma trận `MT-03-04/21/22`,
`MT-04-04/05`, mục 6 và mục 8.

## 2. Checker và bộ ca Holdings

| Ca | Tệp | Kỳ vọng | Exit |
| --- | --- | --- | --- |
| Thiếu FX, tổng null (hợp đồng đã chốt) | `ca-v2-holdings-thieu-fx-dung.json` | PASS — USD `500,00` đọc được, `amount_base` “—”, tổng “—” | **0** |
| Số dư thực bằng 0 | `ca-v2-holdings-so-du-0.json` | PASS — hiện `0,00`, không “—” | **0** |
| Thiếu FX nhưng tổng `0.00` (trái quyết định) | `ca-v2-holdings-thieu-fx-sai-tong.json` | **FAIL đúng 1 lỗi** | **1** |
| Null quy đổi nhưng `missing_fx` rỗng | `ca-sai-holdings.json` | FAIL 2 lỗi | **1** |
| Risk sai (null/status ok; thiếu reason) | `ca-sai-mau.json`, `ca-sai-thieu-reason.json` | FAIL 4 / 1 lỗi | **1** |
| Risk mặc định (fixture v1) | `ca-thieu-du-lieu-risk.json` | PASS | **0** |

Checker sửa: khi `data_status=missing_fx`, **`cash_total_base` bắt buộc `null`** (chấp nhận tổng null hợp lệ,
từ chối `0.00`); giữ ràng buộc `amount_base`/`fx_rate` null ↔ `missing_fx[]`.

`ca-v2-holdings-thieu-fx-dung.json` dựng từ response `getHoldings · thiếu FX` của `485c160`, đổi
`cash_total_base` thành `null` theo quyết định; **sẽ thay bằng response nguyên bản của T23-IMP-3** khi bàn giao.

## 3. Rà lại 35 dòng khớp sơ bộ và 79 dòng chờ

| Trạng thái | Số dòng |
| --- | --- |
| `khớp sơ bộ` | **35** (thêm `MT-04-05` theo `Valuation.cash_total_base`) |
| `chờ` | **79** |
| `v1` / `sửa` | 28 / 3 |
| Tổng | **145** |

- `MT-04-04` giữ `GET /valuation` (E5): schema `Valuation` và ví dụ đa tiền tệ có `cash_by_currency`,
  `cash_total_base`, `missing_fx`.
- T24 `52f90f0` xác nhận FX-3 D8: `nav_d8=null`, `d8_status=missing_fx` — khớp quyết định “—” cho tổng.
- Câu miễn trừ AI: `AiSummary.disclaimer` vẫn là câu ngắn, **chưa** đúng nguyên văn `04` 3.5 (F5-03).
- Mã lỗi: có 429/503/403 `assistant_disabled`, `email_failed`; **thiếu** `base_currency_locked`, giới hạn
  watchlist, `422 ai_output_rejected` (F5-04).
- FX-6: T24 `52f90f0` vẫn **không có `timezone`/`close_time`** (F5-05).

## 4. Phát hiện còn mở

| Mã | Nội dung | Bằng chứng | Ảnh hưởng | DO |
| --- | --- | --- | --- | --- |
| F5-01 | T23-IMP-3 **chưa bàn giao** | nhánh T23 dừng ở `485c160` | Hình dạng cuối `cash`/ca Holdings chưa chốt | TV2 |
| F5-02 | `cash` đa tiền tệ = `0.00` dù tổng 37,7 triệu | ví dụ `getHoldings · đa tiền tệ` | Ngữ nghĩa `cash` client v1 | TV2 |
| F5-03 | Disclaimer chưa nguyên văn | ví dụ `createAiSummary` | Câu miễn trừ UI/PDF | TV2 |
| F5-04 | Thiếu mã lỗi | openapi `485c160` | Thông báo lỗi UI | TV2 |
| F5-05 | FX-6 thiếu `timezone`/`close_time` | `fx6_paper.json` `52f90f0` | Quy tắc sau giờ đóng cửa | TV3 |
| F5-06 | Không có Risk missing-data example | 60 ví dụ T23 | Ca Risk dùng fixture v1 | TV2 |
| F5-07 | FX-8 thuộc T34/V5 | T24 | Đánh giá AI (không chặn T22) | TV3 |

## 5. Kiểm tra

| Lệnh | Exit | Kết quả |
| --- | --- | --- |
| `check_t22.py` | 0 | **53 mục PASS, 0 lỗi** |
| `--case-file …ca-v2-holdings-thieu-fx-dung.json` | 0 | PASS |
| `--case-file …ca-v2-holdings-so-du-0.json` | 0 | PASS |
| `--case-file …ca-v2-holdings-thieu-fx-sai-tong.json` | 1 | 1 lỗi (tổng phải null) |
| `--case-file …ca-sai-holdings.json` | 1 | 2 lỗi |
| `--case-file …ca-sai-mau.json` / `…ca-sai-thieu-reason.json` | 1 | 4 / 1 lỗi |
| `git diff --check c67bdf6..0da81ba` | 0 | sạch |
| `verify_manifest.py --mode both` | 0 | khớp **byte gốc Git** (worktree chỉ WARN EOL) |

**Manifest:** 14 tệp kỹ thuật (SRS, wireframe, ma trận, 5 script/hướng dẫn, 6 tệp ca), không gồm `ban-giao-*.md`
và chính manifest. Hash tính bằng `git cat-file -p <ref>:docs/tv1/v2/<tệp>`.

## 6. Còn chờ

1. T23-IMP-3 SHA do DO TV2 xác nhận → thay response nguyên bản cho ca Holdings thiếu FX và rà lại 79 dòng `chờ`.
2. T23 bổ sung **Risk** missing-data example.
3. F5-01…F5-07 chờ DO phụ trách.
4. FX-0 đầy đủ chạy CI trên ứng viên PR trước merge.
