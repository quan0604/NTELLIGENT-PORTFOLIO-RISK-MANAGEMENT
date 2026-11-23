# T22-IMP-12 · TV1 tái kiểm T23-02 (Allocation tham số)

**Ứng viên T23:** checkout `C:\workspace\iprm-t23-v1-candidate-a` (nền `5b8a9ec683cc1ecda3b6d224071d90f5eecf2201`,
cây `bf4adc90007561a8cac1d573559b9f0d20ba1cec`, có bản vá T23-IMP-7).
**Bản vá:** `T23-IMP-7-contract.patch`, SHA-256
`fb28a950adc54ea0680f8dfcd0a0e6390b5f5df46e0a079580d551c2f0fd1d2`.
**Trạng thái SHA:** chưa đóng băng (chưa commit/push) — kết quả dưới là **tái kiểm trên ứng viên**.

## Lệnh và kết quả

```powershell
python docs/tv1/v2/kiem-tra/check_t23_allocation.py `
  --openapi C:\workspace\iprm-t23-v1-candidate-a\docs\hop-dong\openapi.yaml `
  --examples C:\workspace\iprm-t23-v1-candidate-a\docs\hop-dong\mau\v2.json
```

| Ca | Đầu vào | Kỳ vọng | Exit | Kết quả |
| --- | --- | --- | --- | --- |
| Chuẩn | `mau/v2.json` của ứng viên | PASS | **0** | `dimension=exchange`, `dimension=currency` đều khớp |
| Âm 1 | bỏ `tham_so` của ví dụ `exchange` | FAIL | **1** | “thiếu tham_so.dimension” |
| Âm 2 | `tham_so.dimension=symbol` nhưng response `exchange` | FAIL | **1** | “lệch response.dimension” |
| Âm 3 | `dimension=region` (ngoài enum) | FAIL | **1** | “ngoài enum ['symbol','asset_type','sector','exchange','currency']” |

**Enum query sau bản vá:** `symbol, asset_type, sector, exchange, currency`; `exchange`/`currency` là hợp đồng v2
`planned`, runtime v1 giữ ba dimension cũ (ghi trong OpenAPI `x-v2: true`).

## Ghi chú

- Đây là tái kiểm độc lập của TV1 trên **cùng ứng viên** TV2 đã tự kiểm (`T23-IMP-7-retest.txt`: 3 ca PASS,
  checker âm exit 1). Chưa thay verdict chính thức cho tới khi có SHA/tree và CI đúng head.
- **T23-04: BLOCKED** — chưa có SHA đóng băng, chưa có run CI/FX-0 đúng head; cần ủy quyền push/PR để lấy run.
- Khi TV2 đóng băng ứng viên: chạy lại đúng lệnh trên SHA mới, ghi SHA/tree, manifest và kết quả CI/FX-0.
