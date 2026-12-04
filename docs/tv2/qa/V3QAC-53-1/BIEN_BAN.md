# Biên bản QA chéo · V3QAC-53-1

**Verdict: BLOCKED** cho PR #53 tại SHA đóng băng dưới đây. Các tiêu chí đo được đều đạt. Hai tiêu chí chưa đo được: demo-flow 67/67 và seed trên stack compose.

| Mục | Giá trị |
| --- | --- |
| Vai | QA_TESTER TV2, kiểm chéo PR của TV3 (không phải tác giả) |
| PR / nhánh | #53 · `tv3/v3s2-chuoi-chi-so` (Draft) |
| SHA / tree | `63cc21b416b0a5b1e98264d398c48d4f129951ce` · `61c73667d45a9d81cc76ea84c3f7c66e600fb34e` |
| Base | `60343686d43a4b484e78bc46a4ff409c8a407334` (origin/main khi đo) |
| Checkout | Detached, sạch (0 thay đổi). `uv sync --locked --group dev` |
| CSDL | PostgreSQL 17 riêng, container `iprm-v2s0-pg17`, cổng 55517. DB `qa_tv3_53` (seed) và `qa_tv3_53t` (pytest) |
| Môi trường | Windows 11, `PYTHONUTF8=1`, Python 3.12 do uv quản lý |
| Đối chiếu DO TV3 | **Chưa xác nhận.** Phiên QA không liên hệ được DO TV3 để xác nhận SHA đã đóng băng |

## Tiêu chí (chốt trước khi đo)

- **C1** Seed luồng demo hai lần (thực tế ba lần) không nhân đôi dữ liệu.
- **C2** Chỉ số trên "Danh mục so sánh chỉ số mẫu 2026", kỳ 1M, ngày 23/10/2026 trả `ok` với ≥ 20 cặp.
- **C3** Chuỗi tất định: JSON giữa các lượt giống nhau.
- **C4** Ba chỉ số không lọt vào danh sách mã giao dịch.
- **C5** FX-0 demo-flow 67/67 không đổi.
- **C6** `seed-markets` và `seed-demo-v2` chạy được trên stack compose.

## Kết quả

| Tiêu chí | Kết quả | Bằng chứng |
| --- | --- | --- |
| C1 | ĐẠT | Số dòng sau lượt 2 và lượt 3 giống hệt. Lượt 1 đến lượt 3 đều exit 0. Bảng: `counts-after-run2.txt`, `counts-after-run3.txt` |
| C2, C3, C4 | ĐẠT | `tests/test_tv3_v3s2b_benchmark_demo.py`: **1 passed** (exit 0). Ca này kiểm API 200, `status=ok`, số quan sát ≥ 20, và so JSON theo lượt |
| C5 | **CHƯA ĐO** | Không chạy demo-flow 67/67 trên stack compose trong phiên này |
| C6 | **CHƯA ĐO** | Chỉ chạy `app.cli` trên PostgreSQL, không chạy qua compose |

Số liệu seed trên DB QA: `VNINDEX`, `VN30`, `SPX` mỗi mã 501 giá. Bảng `price_history` 1718 dòng, `benchmarks` 3, `portfolios` 4, `transactions` 8.

Chạy trên DB sạch: migrate `head` (0009), `create-admin`, `seed-assets`, `seed-markets`, `seed-demo-v2`, sau đó thêm hai lượt `seed-markets` và `seed-demo-v2`. Log: `C:\iprm-w\v2s\evidence-Q\bt53\seed-run2.log`, `seed-run3-*.log`.

## Chưa xác minh

- Đối chiếu SHA đóng băng với DO TV3.
- Demo-flow 67/67 và seed trên stack compose (C5, C6).
- Chưa chạy bộ đầy đủ `pytest`. Chỉ chạy file acceptance của PR.

## Điều kiện để chuyển sang PASS

1. DO TV3 xác nhận SHA đóng băng là `63cc21b`.
2. Chạy demo-flow 67/67 và seed trên stack compose trên đúng SHA này.
