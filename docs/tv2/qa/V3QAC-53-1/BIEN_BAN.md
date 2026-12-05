# Biên bản QA chéo · V3QAC-53-1 (bản R2)

**Verdict: PASS** cho PR #53 tại SHA đóng băng dưới đây, kèm giới hạn ở mục "Chưa kiểm". C5 và C6 dựa trên log CI của đúng cây này, không phải lượt compose do QA tự chạy.

Bản R1 (BLOCKED, commit `97d2704` trên nhánh này) thiếu hai việc: xác nhận SHA từ DO TV3 và bằng chứng C5, C6. Bản này bổ sung cả hai. C1 đến C4 giữ kết quả R1, không đo lại.

| Mục | Giá trị |
| --- | --- |
| Vai | QA_TESTER TV2, kiểm chéo PR của TV3 (không phải tác giả) |
| PR / nhánh | #53 · `tv3/v3s2-chuoi-chi-so` (Draft) |
| SHA / tree | `63cc21b416b0a5b1e98264d398c48d4f129951ce` · `61c73667d45a9d81cc76ea84c3f7c66e600fb34e` |
| Base khi kiểm R2 | `origin/main` = `597c658fce917b080091957a9feeed83fe755a67` |
| Giờ đo R2 | 05/12/2026, 08:46 đến 08:52 (UTC+7) |
| Đối chiếu DO TV3 | **Đã xác nhận** trên PR #53, bình luận lúc 2026-12-05T01:32:01Z: đóng băng `63cc21b`, tree `61c73667…`. DO TV3 tự ghi `merge-tree` với `main` sạch, tree `7093c81b…` |

## Tiêu chí (giữ nguyên từ R1)

- **C1** Seed luồng demo hai lần không nhân đôi dữ liệu.
- **C2** Chỉ số trên "Danh mục so sánh chỉ số mẫu 2026", kỳ 1M, ngày 23/10/2026 trả `ok` với ≥ 20 cặp.
- **C3** Chuỗi tất định: JSON giữa các lượt giống nhau.
- **C4** Ba chỉ số không lọt vào danh sách mã giao dịch.
- **C5** FX-0 demo-flow 67/67 không đổi.
- **C6** `seed-markets` và `seed-demo-v2` chạy được trên stack compose.

## Kết quả

| Tiêu chí | Kết quả | Bằng chứng |
| --- | --- | --- |
| C1 | ĐẠT (từ R1) | Số dòng sau lượt 2 và lượt 3 giống hệt, exit 0 cả ba lượt |
| C2, C3, C4 | ĐẠT (từ R1) | `tests/test_tv3_v3s2b_benchmark_demo.py`: 1 passed |
| C5 | **ĐẠT** (log CI) | Dòng `Tổng hợp: 67/67 bước PASS.` trong job `FX-0 · demo-flow 67/67` |
| C6 | **ĐẠT** (log CI) | Bước `demo-seed.sh` qua compose: `seed-markets` ghi `chỉ số mô phỏng 3 thêm mới, 1503 giá chỉ số thêm mới`; `seed-demo-v2` ghi `benchmark_portfolio: true` và `Đã nạp dữ liệu demo.` |

## Bằng chứng C5, C6: cây đã chạy

- Run [47342339695](https://github.com/quan0604/NTELLIGENT-PORTFOLIO-RISK-MANAGEMENT/actions/runs/47342339695), attempt 1, sự kiện `pull_request`, `head_sha` `63cc21b…`, kết luận success. Job FX-0: [145079185019](https://github.com/quan0604/NTELLIGENT-PORTFOLIO-RISK-MANAGEMENT/actions/runs/47342339695/job/145079185019), chạy 2026-12-04T13:28:29Z đến 13:30:20Z.
- Checkout của job: `HEAD is now at 71ce1d5 Merge 63cc21b… into 60343686…` (dòng 119 của log).
- Đối chiếu qua API GitHub: commit `71ce1d5` có cha `60343686d43a4b484e78bc46a4ff409c8a407334` và `63cc21b…`, **tree `61c73667d45a9d81cc76ea84c3f7c66e600fb34e`**, trùng tree của `63cc21b`. Nghĩa là cây CI đã chạy đúng bằng cây của SHA đóng băng. Khác biệt duy nhất so với `main` hiện tại là các PR #52, #54, #55, #56 đã vào sau nền `60343686`.
- Dòng bằng chứng (số dòng của log job 145079185019):
  - 128: `docker compose -p iprm-ci -f compose.yaml build`
  - 768: `Container iprm-ci-worker-1 Healthy`
  - 771 đến 797: `demo-seed.sh` chạy năm bước, bước 3 là `seed-markets` (dòng 788), bước 5 là `seed-demo-v2` (dòng 794 đến 797), kết thúc `Đã nạp dữ liệu demo.`
  - 830 đến 897: 67 dòng `PASS`
  - 898: `Tổng hợp: 67/67 bước PASS.`
- Job Backend của run này: `1834 passed, 1 skipped`. Hai job còn lại cùng run: Frontend và Backend đều success.

## Kiểm bổ sung R2

- `git merge-tree --write-tree origin/main 63cc21b`: exit 0, tree `7093c81b17178f06d8c9ce174afd356654f65728`, trùng giá trị DO TV3 ghi.
- Phạm vi diff so với `origin/main`: 5 tệp. `backend/app/cli.py`, `backend/app/market_data/data/vn_benchmark_calendar_2024_2025.json`, `backend/app/services/demo_benchmark_seed.py`, `backend/tests/test_tv3_v3s2b_benchmark_demo.py`, `docs/tv3/v2/nghiem-thu/t28-du-lieu-chi-so.md`. Không có tệp ngoài phạm vi dữ liệu và seed của task V3S2B.

## Chưa kiểm

- **Chưa tự dựng stack compose** cho SHA này trong phiên QA. C5, C6 dựa trên log CI nêu trên. Nếu Leader cần lượt compose độc lập, QA chạy lại trên stack riêng.
- **Chưa chạy lại C5, C6 trên nền `597c658`**. CI của PR chạy trên nền `60343686`. CI `main` sau khi merge sẽ là bằng chứng trên nền mới.
- Chưa chạy bộ `pytest` đầy đủ trong phiên QA; dùng kết quả job Backend của CI (1834 passed, 1 skipped).
- Chưa đối chiếu với phiếu giao việc V3S2B xem việc sửa `backend/app/cli.py` có nằm trong phạm vi được giao hay không.

## Điều kiện còn lại

Không còn điều kiện chặn. Leader tích hợp #53 theo thứ tự đã định (trước Gói D).
