# QĐ-9 v2 · đo tầng engine (sổ hai tiền, hai sàn)

Nhánh: `tv2/v2-qd9` từ `origin/main` 4262a15. Phạm vi: **chỉ tầng engine**, không HTTP, không DB, không dựng stack Docker.

## Kết luận

- Trung vị engine **2,572191 s**, ngưỡng QĐ-9 ≤ 20,0 s → **đạt ngưỡng trong điều kiện đo**.
- Điều kiện đo: RAM trống 2,05 GB và CPU 12% lúc trước khi đo (không thuộc nhóm "bận": CPU > 50% hoặc RAM trống < 1 GB). Kết luận đạt được ghi có điều kiện như trên, không phải kết luận cho mọi máy.
- Kết quả này không phải so sánh trực tiếp với v1 (xem mục "So với v1").

## Lệnh

Từ `backend/`, `PYTHONPATH=.`, `PYTHONUTF8=1`, chạy tuần tự, không song song:

```
uv sync --locked --group dev
uv run --locked python ../docs/tv3/v2/qd9_multicurrency.py --smoke
uv run --locked python ../docs/tv3/v2/qd9_multicurrency.py --runs 5 --out ../docs/tv3/v2/nghiem-thu/qd9-engine-v2-raw.json
```

Một lượt làm nóng (trong script) + 5 lượt đo trong cùng một tiến trình. Script kiểm mọi lượt cho cùng checkpoint; không có lượt nào bị loại.

## Cỡ tải

Mặc định của script đã là cỡ đầy đủ, không hạ tải:

| Tham số | Giá trị |
|---|---|
| Phiên (ngày làm việc từ 2021-01-04) | 1.260 |
| Giao dịch (1 nạp VND, 1 nạp USD, 498 mua) | 500 |
| Mã | 2 (`VMOCK` sàn XSTC, VND; `UMOCK` sàn XNYS, USD) |
| Tiền tệ / sàn | VND, USD / XSTC, XNYS |
| Tỷ giá | 1 mốc mỗi 5 ngày lịch |
| Đường đo | Với mỗi phiên: `Book.replay` các sự kiện đến phiên đó, rồi `valuate` |

`qd9_bench.py` (đường v1: `calculate_performance` + `calculate_risk_metrics`, 3 mã, 500 giao dịch × 1.260 phiên) cũng ở cỡ đầy đủ; không chạy lại ở đây, vì script này đo đường v1 chứ không đo sổ hai tiền.

## Từng lượt (giây)

| Lượt | Thời gian |
|---|---:|
| Làm nóng | 2,659563 |
| Đo 1 | 2,787025 |
| Đo 2 | 2,678726 |
| Đo 3 | 2,572191 |
| Đo 4 | 2,507499 |
| Đo 5 | 2,555569 |
| **Trung vị (5 lượt đo)** | **2,572191** |
| Ngưỡng | ≤ 20,0 → **đạt** |

Độ phân tán các lượt đo: 2,507 – 2,787 s (chênh khoảng 11%).

Checkpoint (để đối chiếu giữa các lượt và các lần chạy): `nav_close` 3564026833; `twr` 0.018294384604464824401041195; `mdd` 0.03259185057734694209926605630.

## Trạng thái máy

| Mốc | RAM trống | CPU | Tiến trình | Container đang chạy (chỉ tên, không dừng) |
|---|---|---|---|---|
| Trước (ghi lúc 12:03:44 UTC, trước `uv sync`) | 2,05 GB / 15,5 GB | 12% | 350 | iprm-v2s0-pg17, iprm-v2s1a-pg17, iprm-uidemo-pg, iprm-v2b5-pg |
| Sau (ghi lúc 12:04:34 UTC) | 2,14 GB | 9% | 351 | như trên |

Tiến trình lớn nhất theo bộ nhớ lúc chụp: vmmemWSL ~2,9 GB; 11 tiến trình tên chứa "claude" (lớn nhất ~610 MB; sáu tiến trình lớn nhất trong nhóm này từ 133 đến 610 MB); MsMpEng ~469 MB.

**Lưu ý về mốc "trước":** ảnh chụp trước được lấy trước `uv sync`, khoảng một phút trước lượt đo đầu; không chụp ngay sát lúc đo. Trong khoảng đó `uv sync` có ghi đĩa và tải gói. Không có ảnh chụp giữa các lượt đo.

## So với v1

| | v1 (`calculate_performance`, 3 mã) | v2 (`qd9_multicurrency.py`, 2 mã, 2 sàn, 2 tiền) |
|---|---:|---:|
| Trung vị engine | 7,158995 s (hồ sơ IMP) | 2,572191 s |

Hai số đo **không cùng đường tính**: v2 replay sổ và định giá từng phiên; v1 gọi `calculate_performance`. Số 2,57 s không chứng minh v2 nhanh hơn v1 khi cùng tải; nó chỉ cho thấy đường đo này nằm trong ngưỡng 20 s trên máy này.

## Hạn chế

- Chưa đo HTTP (QĐ-9 HTTP chưa được đo cho v2).
- Chưa đo sinh báo cáo.
- Chưa chạy trên bản dựng T38.
- Chỉ một máy, một cấu hình; RAM trống chỉ ~2 GB (cách ngưỡng bận 1 GB khoảng 1 GB).
- Mốc "trước" lấy trước `uv sync`, không ngay sát lúc đo (xem mục Trạng thái máy).
- Không dùng tải song song.

## Tệp thô

- `docs/tv3/v2/nghiem-thu/qd9-engine-v2-raw.json`
- SHA-256 (tệp đã commit, kết thúc dòng LF): `de5e4c9ab48fa589c6028a2abf1fbcb560c63fcafc7bdd48289739ed34c27ae0`
- Ghi chú: script ghi JSON với CRLF trên Windows; tệp được chuyển sang LF trước khi commit để hash trên nhánh khớp với bản đo. Nội dung số liệu không đổi.
