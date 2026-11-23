# Bàn giao T22-IMP-10 · MT-04-13 về chờ, F7-03 chuyển DO TV2

**Task:** T22-IMP-10 (IPRM v2, đợt 1) · **Vai:** TV1 · **Nhánh:** `tv1/t22-luong-wireframe-v2`

| Mục | Giá trị |
| --- | --- |
| Mốc IMP-9 | `4dbac6982bb6db322612396cb75e4addbb7ad78d` · cây `ffbf49740660dc7207d6f997678a22fa08fae148` |
| Ứng viên nội dung IMP-10 | `9ccc15d2b65373db2909c55b88cd05e8acb3698b` · cây `87ae048defc70abf0aafb880df112afc50559168` |
| Commit bàn giao | commit chứa tệp này + `manifest-sha256.txt`; SHA 40 lấy bằng `git log -1 --format=%H` |
| T23 dùng để rà | `cacef6db1c0746c7174e29c5915e5adba0a6e6ff` — **chờ DO TV2 xác nhận** |
| T24 dùng để rà | `1117aa60f74bda3733d65076c94ecb87a343a25d` — **chờ DO TV3 xác nhận** |

## 1. Truy vết F7-03 cho MT-04-13 và MT-04-14

Tại `cacef6d`, với `GET /portfolios/{id}/allocation`:

| Thành phần | Giá trị |
| --- | --- |
| Query | `dimension` enum chỉ `symbol`, `asset_type`, `sector` — **không có** `exchange`, `currency` |
| Response | `AllocationItem` gồm `key`, `label`, `value`, `weight`; ví dụ `getAllocation · dimension exchange` có `dimension: "exchange"` |
| JSON path | `items[].key`, `items[].label`, `items[].value`, `items[].weight.value` |
| Kết luận | Ví dụ có nhưng **query chưa gọi được** `dimension=exchange/currency` |

Đã đưa **MT-04-13 (Sàn) về `chờ`**, **MT-04-14 (Tiền) giữ `chờ`**; nguồn ghi
`chờ T23 cacef6d · getAllocation: query dimension chưa có … (F7-03)`.

**Số dòng:** 145 dòng — `đã khớp` **71**, `khớp sơ bộ` **0**, `chờ` **43**, `v1` 28, `sửa` 3.
Danh sách 43 dòng chờ khớp từng ID với ma trận (checker kiểm).

## 2. Chuyển F7-03 cho DO TV2

Chỉ đóng `MT-04-13/14` khi hợp đồng có **query** `dimension=exchange|currency` **và** mẫu phản hồi tương ứng.
Căn cứ đã ghi: method `GET`, path `/portfolios/{id}/allocation`, query `dimension`, JSON path
`items[].key/label/value/weight`, SHA `cacef6d`.

## 3. Diff T23 `796f4dc..cacef6d`

- Chỉ `docs/hop-dong/openapi.yaml` đổi: `MoneyV2`/`MoneyV2OrNull` từ `anyOf` sang `type: string` với pattern
  `^-?[0-9]+(\.[0-9]{2})?$` (USD 2 chữ số thập phân hoặc VND 0 chữ số).
- Ví dụ/fixture **không đổi** → ca Holdings/Risk giữ nguyên nội dung, chỉ cập nhật `source.sha` sang `cacef6d`.
- Các dòng tiền (`MT-03-04/14/21/22`, `MT-04-04/05`) cập nhật nguồn sang `T23 cacef6d`.

## 4. Kiểm tra

| Lệnh | Exit | Kết quả |
| --- | --- | --- |
| `check_t22.py` | 0 | **54 mục PASS, 0 lỗi** |
| `check_holdings_openapi.py --openapi <cacef6d>` | 0 | **33 mục PASS** |
| 4 ca đúng (holdings thiếu FX, risk `no_data`, số dư 0, risk v1) | 0 | PASS |
| 3 ca sai (tổng `0.00`, null/status ok, thiếu reason) | 1 | 1 / 4 / 1 lỗi |
| `git diff --check 4dbac69..9ccc15d` | 0 | sạch |
| `verify_manifest.py --mode both` | 0 | khớp **byte gốc Git** (worktree chỉ WARN EOL) |

**Manifest:** 17 tệp kỹ thuật (SRS, wireframe, ma trận, 6 script/hướng dẫn, 8 tệp ca, danh sách dòng chờ).

## 5. Còn chờ

- DO TV2 xác nhận query allocation `exchange/currency` (F7-03) trước khi đóng MT-04-13/14.
- DO TV2/TV3 xác nhận SHA T23 `cacef6d` / T24 `1117aa6`.
- F7-01/02/04/05/06/07/09/10 giữ nguyên (ma trận mục 7).
- FX-0 đầy đủ chạy CI trên PR trước merge; T22-QAC-1 chờ bộ SHA.
