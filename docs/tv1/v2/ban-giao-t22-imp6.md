# Bàn giao T22-IMP-6 · Chốt theo T23-IMP-3, kiểm response Holdings bằng OpenAPI

**Task:** T22-IMP-6 (IPRM v2, đợt 1) · **Vai:** TV1 · **Nhánh:** `tv1/t22-luong-wireframe-v2`

| Mục | Giá trị |
| --- | --- |
| Mốc IMP-5 (giữ nguyên) | `422eaedfb4f16c73cfd20cdb63aebb116300774d` · cây `22746a05dfc8c960587683c1c261832df2f4a271` |
| Ứng viên nội dung IMP-6 | `6e289fe2fc2d2e6464d3e8e3aa1eb39dc9c56a3f` · cây `467c0d80652171b57bad0d9c40f74a69dab19662` |
| Commit bàn giao | commit chứa tệp này + `manifest-sha256.txt`; SHA 40 lấy bằng `git log -1 --format=%H` |
| T23 dùng để chốt | `afa70aabdd80c3c0b4309c508d3b8e14a5274a75` (T23-IMP-3) |
| T24 dùng để chốt | `52f90f02b0f536a9b25aac1990217f2888685570` (T24-IMP-3) |
| Nguồn response | `docs/hop-dong/mau/v2.json` @ `afa70aa`, ví dụ `getHoldings · thiếu FX` (nguyên văn, không sửa) |

## 1. Kiểm response Holdings theo OpenAPI cùng SHA

- Fixture `kiem-tra/ca-v2-holdings-thieu-fx-dung.json` giữ **nguyên response** T23-IMP-3, ghi
  `source.sha = afa70aa`.
- `kiem-tra/check_holdings_openapi.py` đọc trực tiếp `openapi.yaml` cùng SHA (không cần thư viện YAML) và kiểm
  schema `Holdings`, `CashByCurrency`, `Position`, `Decimal`, `MoneyOrNull`, `missing_fx[]`:
  **33 mục PASS, 0 lỗi** — gồm `cash` chuỗi Decimal, `cash_by_currency[].amount`, `cash_total_base=null` hợp lệ
  theo `MoneyOrNull`, `amount_base=null`, `missing_fx[]` đủ `base/quote/date`.
- `check_t22.py` trên cùng fixture: **PASS**.
- Đối chiếu wireframe SCR-V2-03: số dư gốc USD `500,00` **vẫn hiển thị**; ô quy đổi `null` → **“—”**;
  `cash_total_base=null` → **tổng “—”** kèm cảnh báo thiếu tỷ giá (`missing_fx` USD/VND 2026-10-15).
- Ca số dư thực `0.00` (`data_status=ok`, `cash_total_base="0.00"`) → hiện `0,00`, **không** “—”.
- Ca sai hồi quy `ca-v2-holdings-thieu-fx-sai-tong.json` (thiếu FX nhưng tổng `0.00`, lấy từ `485c160`) → **FAIL 1 lỗi**.

## 2. Rà 39 dòng đã khớp / 75 dòng chờ

| Trạng thái | Số dòng |
| --- | --- |
| `đã khớp` (dẫn `T23 afa70aa`, schema/ví dụ cụ thể) | **39** |
| `chờ` | **75** |
| `v1` / `sửa` | 28 / 3 |
| Tổng | **145** |

Đã chốt bằng T23-IMP-3: ngữ nghĩa `holdings.cash` (kế thừa v1, đa tiền tệ **không** phải tổng, số dư 0 vẫn
`"0.00"`), thiếu FX → `cash_total_base=null`; `Valuation` có `cash_by_currency`/`cash_total_base` (MT-04-04/05 giữ
E5); `updatePortfolio` 422 `base_currency_locked` (hợp đồng); watchlist 422 `watchlist_limit_reached` /
`watchlist_symbol_limit_reached`; `AiSummary.disclaimer` **nguyên văn** 04 §3.5; `AiUsage` 20/19; 422
`ai_output_rejected` + 429/503/403; quote, benchmark, alert-event, leaderboard, report, import; Risk
`missing_fx` và `getRisk · thiếu dữ liệu` (`no_data`/`no_transactions`).

**Còn mở:**

| Mã | Nội dung | Bằng chứng | Ảnh hưởng | DO |
| --- | --- | --- | --- | --- |
| F6-01 | FX-6 thiếu `timezone`/`close_time` | `fx6_paper.json` @ `52f90f0` chỉ có `calendar: VN` | Quy tắc “sau giờ đóng cửa” | TV3 |
| F6-02 | **Bằng chứng demo-flow T24 chưa có tệp log** | README T24 ghi 67/67 trên stack `t24imp3` (candidate `e0dfe2d`) nhưng không kèm log/SHA tệp | Leader cần bằng chứng thô cho V6 | TV3 |
| F6-03 | FX-8 thuộc T34/V5 | T24 | Đánh giá AI (không chặn T22) | TV3 |
| F6-04 | `base_currency_locked` mới ở hợp đồng, runtime v1 chưa chặn | `updatePortfolio` mô tả | Hành vi thực tế khác hợp đồng | TV2 |
| F6-05 | Khi DO giao SHA mới | — | Kiểm lại phần thay đổi trước khi chốt | TV1 |

## 3. VND, ví dụ FX, leaderboard (T23-IMP-3 / T24-IMP-3)

- T23-IMP-3 thêm `createPortfolio · bỏ base_currency` (client v1 → mặc định USD), `getValuation · đa tiền tệ`,
  `getHoldings · đa tiền tệ/thiếu FX`, `createAiSummary · output bị chặn`, watchlist limit; T24-IMP-3 thêm
  `calendar_primary_cases` (union/primary, carry-forward, `primary_exchange_required`) và FX-3 D8 `nav=null`.
- Các dòng liên quan VND/FX/leaderboard đã đối chiếu: `MT-12-02…08` (benchmark), `MT-18-01…04` (leaderboard),
  `MT-03-*` (đa tiền tệ) ở trạng thái `đã khớp`; phần chưa có đầu vào chốt vẫn `chờ` (FX-6 giờ, FX-8).

## 4. Kiểm tra

| Lệnh | Exit | Kết quả |
| --- | --- | --- |
| `check_t22.py` | 0 | **53 mục PASS, 0 lỗi** |
| `check_holdings_openapi.py --openapi <afa70aa> --example ca-v2-holdings-thieu-fx-dung.json` | 0 | **33 mục PASS** |
| `--case-file ca-v2-holdings-thieu-fx-dung.json` / `ca-v2-risk-thieu-du-lieu.json` / `ca-v2-holdings-so-du-0.json` | 0 | PASS |
| `--case-file ca-v2-holdings-thieu-fx-sai-tong.json` | 1 | 1 lỗi (tổng phải null) |
| `--case-file ca-sai-mau.json` / `ca-sai-thieu-reason.json` | 1 | 4 / 1 lỗi |
| `git diff --check 422eaed..6e289fe` | 0 | sạch |
| `verify_manifest.py --mode both` | 0 | khớp **byte gốc Git** (worktree chỉ WARN EOL) |

**Manifest:** các tệp kỹ thuật T22 (SRS, wireframe, ma trận, 6 script/hướng dẫn, 8 tệp ca), không gồm
`ban-giao-*.md` và chính manifest. Hash tính bằng `git cat-file -p <ref>:docs/tv1/v2/<tệp>`.

## 5. Còn chờ

1. DO TV2/TV3 giao SHA mới (nếu có) → kiểm lại phần thay đổi trước khi chốt hồ sơ.
2. F6-01 (FX-6 giờ/múi giờ), F6-02 (log demo-flow T24), F6-03 (FX-8 T34/V5), F6-04 (runtime `base_currency_locked`).
3. FX-0 đầy đủ chạy CI trên ứng viên PR trước merge; sau đó Leader giao TV3 T22-QAC-1.
