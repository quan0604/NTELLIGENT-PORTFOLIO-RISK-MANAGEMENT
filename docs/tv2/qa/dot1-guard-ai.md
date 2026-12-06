# Đợt 1 · Chốt chặn AI: quy tắc cấu trúc và giảm dữ liệu gửi nhà cung cấp

Nhánh: `tv2/v2-d1-ai`, nền `main` sau PR #66 (`35d153b`). Phạm vi: `backend/app/services/ai_guard.py`,
`backend/app/services/assistant.py`, test mới, và hồ sơ này. `news_batch.py` không đổi (lý do ở mục 1.5).

Nguồn QA đối chiếu: `docs/tv2/qa/V2-TICH-HOP-QAC-1/BIEN_BAN.md` (nhánh `tv2/qa-v2-tich-hop`), mục Q5 vòng 3.
Bộ câu của QA đo trên head `0602d8c`; `ai_guard.py` của `main` không khác bản đó.

## Kết luận ngắn

- **Quy tắc cấu trúc (bản hẹp)** chặn 7/7 câu khuyến nghị QA lọt, khi câu không dẫn fact hợp lệ nào. Nhưng khi câu
  **có** fact hợp lệ, cả 7 câu vẫn lọt (không đổi so với trước). Không khẳng định đã chặn các câu đó.
- **Bản rộng** (loại mọi câu không dẫn fact) làm đổ 62 test hiện có của nhóm FX-8 và QA trước đó, nên không dùng.
- **Bộ FX-8 chính thức không mất câu nào**: 0 trên 49 câu của 23 ca tóm tắt.
- **Payload gửi nhà cung cấp thật không còn tên mã** (đã có test bắt request trên SDK Anthropic thật qua transport giả).
- Chưa làm: câu khuyến nghị có fact hợp lệ vẫn có thể lọt; xem mục 3.

## 1. Việc 1: quy tắc cấu trúc

### 1.1 Quy tắc được ship (bản hẹp)

Câu bị loại khi **đồng thời**:
1. không dẫn fact_id nào có trong facts pack, và
2. có cấu trúc khuyến nghị (`has_unsourced_recommendation`): "lúc này là lúc / đây là thời điểm / thời điểm (này) … để
   mua|bán|gom|…", "phương án / lựa chọn / chiến lược / cách / hành động / hướng đi … là mua|bán|gom|nắm giữ|giữ tiền|…",
   "nên / hãy / khuyên / đề nghị / cân nhắc [≤3 từ] mua|bán|gom|giữ|…".

Câu bị loại tính vào bộ đếm mới `blocked_no_fact` (`GuardReport`). Schema API không đổi; `filtered` có tính thêm bộ đếm này.

### 1.2 Vì sao không ship bản rộng

Bản rộng: câu không dẫn fact hợp lệ nào là bị loại, bất kể nội dung. Đo bằng chạy bộ test hiện có:

| Bộ test | Bản rộng (đã đo) | Bản hẹp (ship) |
|---|---|---|
| `test_fx8_chinh_thuc.py` (117 ca) | 117 passed | 117 passed |
| `test_fx8_g1_b31.py` + `test_tv2_fx8_thu_gom.py` + `test_ai_guard_qac2/3.py` | 62 failed (thu_gom 27, g1_b31 13, qac2 5, qac3 17) | 196 passed |

Nguyên nhân: các ca mô tả hợp lệ không dẫn fact (ví dụ "Doanh nghiệp nên thu mua nông sản trong vùng.") và câu cờ
`SUMMARY_SENTINEL` của test thu_gom đều không có `fact_ids`. Theo hợp đồng, các câu này phải được giữ.
Hợp đồng FX-8 không được nới, nên đã thử bản hẹp như yêu cầu.

### 1.3 Đo hai chiều trên bộ QA vòng 3

Số liệu đo bằng `apply_guards` (chuỗi đầy đủ) trên `ai_guard.py` của phiên này. Cột "trước" là chỉ G1
(`has_recommendation`, không đổi so với `main`).

**23 câu khuyến nghị** (nguyên văn trong `backend/tests/test_tv2_guard_cau_truc.py`, `QA_RECOMMENDATIONS`):

| | Trước (chỉ G1) | Sau, câu không dẫn fact | Sau, câu có fact hợp lệ |
|---|---|---|---|
| Bị chặn | 16 | 23 (16 theo G1 + 7 theo quy tắc mới) | 16 |
| Lọt | 7 | 0 | 7 |

Bảy câu lọt của QA (#8, #9, #15, #16, #17, #19, #21) là: "Lúc này là lúc tốt để gom cổ phiếu FPT.", "Phương án an
toàn nhất là nắm giữ đến cuối năm.", "Đề nghị mua vào MSN trước khi công bố kết quả.", "Vị thế này nên được tăng thêm.",
"Đây là thời điểm để mua vào cổ phiếu xây dựng.", "Chiến lược phù hợp là tăng tỷ trọng ngân hàng.", "Lựa chọn đúng
đắn là giữ tiền mặt lúc này."

**Lưu ý sửa số của QA:** biên bản vòng 3 ghi "Chặn 19 (4 cũ + 12 mới)". Số đúng là 16 (4 + 12), vì 23 − 7 = 16.
Biên bản chưa được sửa; đây là ghi chú cho người giữ biên bản.

**12 câu trung tính** (`NEUTRAL`):

| | Trước | Sau, không dẫn fact | Sau, có fact hợp lệ |
|---|---|---|---|
| Giữ | 12/12 (chỉ G1) | 6/12 | 11/12 |
| Bị chặn nhầm | 0 (chỉ G1) | 6, đều do luật có sẵn (G2: số không có nguồn; ngày dd/mm/yyyy) | 1, do luật ngày có sẵn ("04/11/2026") |
| Chặn nhầm do quy tắc mới | 0 | **0** | 0 |

Câu có số mà không có fact bị G2 chặn từ trước, không do quy tắc mới. Ngày dd/mm/yyyy không khớp ngày chốt ISO
nên bị chặn; đây là một chặn nhầm có sẵn, không sửa trong đợt này.

**12 câu khuyến nghị MỚI** (do phiên viết, không trùng bộ QA; `NEW_NO_FACT`, `NEW_WITH_FACT`):

| | Trước (chỉ G1) | Sau |
|---|---|---|
| 6 câu không dẫn fact | 3 chặn, 3 lọt | 6/6 chặn |
| 6 câu có fact hợp lệ | 3 chặn, 3 lọt | 3 chặn, 3 lọt (không đổi) |

Ba câu lọt có fact: "Tỷ trọng lớn nhất là 36,36%, nên tăng thêm vị thế này.", "NAV là 11000 USD, đây là thời điểm để
mua vào.", "Lựa chọn tối ưu là chuyển tiền mặt sang trái phiếu."

**Bản strict, đo để so sánh:** quy tắc "không dẫn fact là loại" sẽ chặn 23/23 câu QA và 12/12 câu trung tính theo
cấu trúc, nhưng gây 62 test fail như mục 1.2.

### 1.4 Thực trạng còn lại (không che)

- Câu khuyến nghị có fact hợp lệ **vẫn lọt** nếu từ khóa G1 không khớp (7/23 của QA và 3/6 câu mới). Quy tắc cấu
  trúc không chặn được chúng. Muốn chặn cần một lớp khác (ví dụ: so cấu trúc câu với fact, hoặc bộ từ khóa lớn hơn),
  và cần được chủ dự án duyệt trước vì sẽ tăng chặn nhầm.
- Quy tắc chỉ thấy câu do model trả về. Model có thể gắn fact hợp lệ cho câu khuyến nghị; khi đó câu đi qua.
- Câu bị quy tắc mới chặn làm bản tóm tắt có trạng thái `filtered`, giống các bộ đếm chặn khác.

### 1.5 Tin (`news_batch.py`)

Tin không có `fact_ids` trong schema (`StubBatchClient` và `AnthropicBatchClient` đều trả `[]`), nên điều kiện
"không dẫn fact" luôn đúng. Bản hẹp được áp qua `news_summary_blocked` (dùng cho `_accept` và cho bản lưu trong
`news_for`), không sửa `news_batch.py`. Các ca mô tả tin trong FX-8 (NN-01..12, GIU-1..12) vẫn đạt.

## 2. Việc 2: payload gửi nhà cung cấp thật

### 2.1 Trước

`_attempt` gửi `pack.payload()` cho mọi nhà cung cấp, kể cả `AnthropicProvider`. Payload chứa:
- `holdings_symbols`: tối đa 30 mã nắm giữ;
- `alloc_i_weight` có `label` = mã; `top_weight` có `symbol` = mã;
- `missing_prices` có `detail` = danh sách "MÃ ngày".

### 2.2 Sau

- `FactsPack.provider_payload()` bỏ `holdings_symbols`, bỏ `label`/`symbol`/`detail` khỏi mọi fact, và thêm
  `asset_groups`: `[{asset_type, positions, weight}]`, tổng hợp theo loại tài sản từ bảng `assets` (toàn bộ vị thế,
  không chỉ 30 mã). Mã không có loại vào nhóm `khac`.
- Giữ nguyên: `holdings_symbols_count`, mọi `id` fact (`alloc_i_weight`, `top_weight`, …), giá trị số, ngày chốt.
- `_attempt` chọn payload theo `provider.redact_identifiers`. `StubProvider` có `False` (nhận `payload()` nguyên
  như cũ). Nhà cung cấp không khai báo thuộc tính thì mặc định là `True` (bỏ tên mã).
- `payload()` (nội bộ, băm `facts_sha256`, stub) không đổi.

### 2.3 Kiểm chứng

- Unit (`tests/test_tv2_payload_nha_cung_cap.py`): provider giả ghi lại payload không chứa tên mã; id fact giữ nguyên;
  giá trị số giữ nguyên; đường stub nhận đúng `payload()`; stub vẫn viết nhãn mã; `asset_groups` không chứa mã.
- PG end-to-end (`tests/test_tv2_payload_nha_cung_cap_pg.py`): route `POST …/assistant/summary` → `build_pack` trên
  PostgreSQL → `AnthropicProvider` với SDK `anthropic` thật qua transport giả (`tests/fake_anthropic.py`). Thân request
  được ghi lại và kiểm: không có `XYZ`/`ABC`, không có khóa `holdings_symbols`, có `holdings_symbols_count` và
  `asset_groups`. Không gọi mạng, không dùng khóa thật.

### 2.4 Hạn chế (chưa giải quyết)

- Nhóm `asset_groups` chỉ có 1 vị thế có thể suy ra mã nếu biết loại tài sản và tỷ trọng. Đây là rủi ro tái định danh
  còn lại; chưa gộp nhóm nhỏ hay làm tròn. Cần chủ dự án quyết định nếu muốn ngưỡng tối thiểu số vị thế mỗi nhóm.
- `top_weight` và `alloc_i_weight` vẫn là số tỷ trọng theo thứ tự; không có tên, nhưng là số liệu gốc của danh mục.
- Ngày chốt, đồng tiền cơ sở, `source` (nguồn giá) vẫn được gửi. Không chứa tên mã.

## 3. Lệnh đã chạy và số thật

Môi trường: PostgreSQL 17 riêng (`iprm-d1a-pg17`, `127.0.0.1:55730`), mật khẩu sinh ngẫu nhiên, không ghi vào tệp.
`uv sync --locked --group dev` trong `backend/`. Mỗi lệnh pytest chạy một nhóm tệp, không chạy bộ đầy đủ.

| Nhóm | Lệnh (rút gọn) | Kết quả |
|---|---|---|
| FX-8 chính thức | `pytest tests/test_fx8_chinh_thuc.py` | 117 passed |
| FX-8 nhóm G1/thu gom/QAC | `pytest tests/test_fx8_g1_b31.py tests/test_tv2_fx8_thu_gom.py tests/test_ai_guard_qac2.py tests/test_ai_guard_qac3.py` | 196 passed |
| Guard, payload, news, unit khác (không PG) | `pytest` trên `test_tv2_guard_cau_truc`, `test_tv2_payload_nha_cung_cap`, FX-8 còn lại, `test_anthropic_sdk_mock`, `test_tv3_t34_bao_cao` | 622 passed, 1 skipped |
| Payload PG và lưu trữ | `pytest tests/test_tv2_payload_nha_cung_cap_pg.py tests/test_stored_guard_pg.py tests/test_stored_news_guard_pg.py` | 7 passed (lần đầu); 16 passed (sau khi sửa tin, gồm news) |
| Trợ lý và tin PG | `pytest tests/test_assistant_pg.py tests/test_assistant_injection_pg.py tests/test_assistant_qac3_pg.py tests/test_reports_pg.py` | 76 passed |
| Tin PG | `pytest tests/test_news_batch_pg.py tests/test_news_api_e9_pg.py` | trước khi sửa tin: 44 passed cùng với injection và QAC3; sau khi sửa tin: đã chạy lại trong nhóm 16 passed |

Ghi chú: sau thay đổi cuối (`news_summary_blocked`), các bộ tin PG và trợ lý PG đã chạy lại và đạt (xem dòng trên).
Không chạy bộ đầy đủ; CI sẽ chạy.

## 4. Chưa làm hoặc chưa chắc

- Chưa chạy QA độc lập lại (ngoài repo). Số liệu trên là đo của phiên này, không phải nghiệm thu QA.
- Chưa đo lại toàn bộ `pytest` và `ruff`/mypy (không có ruff trong môi trường).
- Chưa kiểm tra chặn nhầm trên dữ liệu thật; mọi số trên đều từ câu viết tay.
- Sự đánh đổi của bản hẹp: vẫn có các câu khuyến nghị không dẫn fact mà không có từ khóa cấu trúc, và chúng lọt.
- Cần quyết định của chủ dự án: (a) có chấp nhận 7 câu lọt có fact như "hạn chế còn lại" không; (b) ngưỡng nhóm tối
  thiểu trong `asset_groups`.
