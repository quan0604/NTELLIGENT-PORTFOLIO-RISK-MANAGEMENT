# IPRM v2 · Fixture và oracle T24

Thư mục này chứa đầu vào, lời giải tay và oracle độc lập cho FX-1 … FX-7. Không chứa mã engine/API.

## Chạy

```powershell
python docs/tv3/v2/oracle.py
python docs/tv3/v2/oracle.py --write   # chỉ sau khi đã rà hand-calculations.md
python docs/tv3/t18/oracle.py          # oracle v1, giữ nguyên
```

`oracle.py` tính lại từ input, so từng trường với `fixtures/answers_v2.json` và thoát 0 khi đúng. Sai lệch in theo mã ca.

## Bộ ca

| Mã | Input | Đáp án chính |
|---|---|---|
| FX-1 | `fx1_fees_tax.json` | cash 86.932.500; realized 1.955.000; NAV 104.932.500; average cost 25.037,5000 |
| FX-2 | `fx2_stock_dividend.json` | qty 1.000; basis 16.024.000; realized 1.480.250 |
| FX-3 | `fx3_nav_fx.json` | NAV D2 271.950.000; TWR 7,07%; D8 missing_fx; `primary`: carry-forward khi sàn nghỉ, missing khi sàn mở thiếu giá; tuổi FX 5 ngày ok, 6 ngày missing_fx |
| FX-4 | `fx4_import.json`, `fx4_import.csv` | 30 dòng; 25 hợp lệ; 5 lỗi; reimport 0 |
| FX-5 | `fx5_benchmark.json` | beta 1,20; TE 0,03549648; IR 0,14198591; flat/short đúng trạng thái |
| FX-6 | `fx6_paper.json` | hạng B → C → A; A/B/C khớp 3/3/4; TWR/MDD dạng tỷ lệ; XSTC cutoff `14:45` (`Asia/Ho_Chi_Minh`), ba ca biên `14:44/14:45/14:46`; B2 150 cổ phiếu bị `invalid_lot_size`; A2 insufficient_cash |
| FX-7 | `fx7_alerts.json` | 8 ca bật; W-OVER lặp 03/11 bị cooldown; 04/11 bật lại |

## Liên kết

- [Đặc tả nghiệp vụ v2](../../../Ke_hoach_v2/02_Dac_ta_nghiep_vu_v2.md)
- [Hồ sơ 16 · Nguồn quy chế HOSE/HNX/UPCoM](ho-so-16-nguon-quy-che.md)
- [Lời giải tay](hand-calculations.md)
- [Đáp án máy đọc](fixtures/answers_v2.json)
- [Manifest bằng chứng](evidence-manifest.json)

## Bằng chứng demo-flow

- `2026-11-23`: **67/67 bước PASS**, exit 0, trên stack `t24imp4` dựng từ candidate `bf582943e9a00b044effbe19e0ca005d52ed5e15`, URL `https://localhost:19444`. Log, SHA-256 log và lệnh tái lập ở [demo-flow-evidence.md](demo-flow-evidence.md).
- Log: [demo-flow-67-bf58294.txt](demo-flow-67-bf58294.txt), SHA-256 `76b3469dbefff83cccb065330affd434710be4b15cad2ad6566145d0a1745851`.
- Commit bàn giao sau đó chỉ cập nhật tài liệu/manifest; `backend/`, `frontend/`, `deploy/` không đổi.

## CA còn mở

- CA-T24-01: TV2 xác nhận tên trường/0 chữ số VND trong T23.
- CA-T24-02: rà QĐ 22/QĐ-HĐTV 16/03/2026 (HOSE/HNX, Điều 29–31) và QĐ 23/QĐ-HĐTV 18/03/2026 (UPCoM, Điều 17–19) tại ngày dựng gói.
- CA-T24-04: T24-QAC-1 độc lập.
