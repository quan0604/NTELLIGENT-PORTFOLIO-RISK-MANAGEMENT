# Bằng chứng demo-flow · T24-IMP-4

## Lượt chạy

| Trường | Giá trị |
|---|---|
| Mốc đối chiếu QAC-1 | `52f90f02b0f536a9b25aac1990217f2888685570` / tree `d6f27f40b47dc05319c6347f8d0856e471c2a789` |
| SHA dùng để dựng | `bf582943e9a00b044effbe19e0ca005d52ed5e15` |
| Tree dùng để dựng | `c8408fe8d3e06b4b69fa99c97c6d274423f27124` |
| Stack / DB | `t24imp4`, PostgreSQL 17 trong volume `t24imp4_iprm_demo_pgdata`, subnet `10.95.0.0/24` |
| URL | `https://localhost:19444` |
| Lệnh | `deploy/demo-flow.ps1 -BaseUrl https://localhost:19444 -Email qa.t24.imp4@example.com` |
| Kết quả | **67/67 bước PASS** |
| Exit code | **0** |
| Log | [demo-flow-67-bf58294.txt](demo-flow-67-bf58294.txt) |
| SHA-256 log | `76b3469dbefff83cccb065330affd434710be4b15cad2ad6566145d0a1745851` |
| Kích thước log | `2.277` byte |
| Số dòng log | `71` |
| Định dạng log | UTF-8, LF (không CRLF) |

## Che bí mật

Log chỉ chứa kết quả PASS/FAIL và email tài khoản QA `qa.t24.imp4@example.com`. Không có mật khẩu, cookie, giá trị CSRF token, API key hay `SECRET_KEY`. Chuỗi `csrf_token` chỉ xuất hiện trong tên bước kiểm tra, không kèm giá trị.

## Quan hệ với SHA bàn giao

Lượt chạy dùng candidate `bf58294`. Commit bàn giao sau đó chỉ thêm log, metadata và cập nhật manifest; không đổi `backend/`, `frontend/` hay `deploy/`. Vì vậy phần runtime của SHA bàn giao giữ nguyên; kiểm tra bằng:

```powershell
git diff --quiet bf582943e9a00b044effbe19e0ca005d52ed5e15..HEAD -- backend frontend deploy
# exit 0
```

## Tái lập

```powershell
# từ root repo
cd deploy
docker compose -p t24imp4 -f compose.yaml up -d --build
docker compose -p t24imp4 -f compose.yaml run --rm --no-deps -T backend python -m app.cli seed-assets --file app/market_data/data/asset_catalog.json
docker compose -p t24imp4 -f compose.yaml run --rm --no-deps -T backend python -m app.cli import-prices --file app/market_data/data/price_history_demo.csv --simulated
.\demo-flow.ps1 -BaseUrl https://localhost:19444 -Email qa.t24.imp4@example.com
# exit 0, 67/67 PASS
```
