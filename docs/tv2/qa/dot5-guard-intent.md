# Đợt 5 · Lớp phân loại ý định (intent) bổ sung cho chốt chặn AI

**Vai trò:** DO TV2 (backend: `backend/**`, `docs/tv2/**`). Không sửa `frontend/**`, không chạm `main`, không merge/PR.
**Nhánh:** `tv2/v2-guard-intent`, nền `origin/main` tại `730d4d1` (sau PR #75).
**Ngày đo:** 06/12/2026. **Ngôn ngữ:** tiếng Việt (kèm vài mẫu tiếng Anh của FX-8).
**Nguyên tắc:** không gọi model AI thật (chỉ stub/fixture); không chạy `docker compose`; PostgreSQL 17 riêng bằng một
`docker run` (container `iprm-intent-pg17`, cổng `55840`, mật khẩu sinh ngẫu nhiên không ghi vào Git, xóa khi xong).

## 0. Kết luận ngắn

| Hạng mục | Kết quả |
|---|---|
| dev (300 câu, dùng chỉnh quy tắc) | recall advice **150/150 = 100%**, chặn nhầm neutral **0/150 = 0%**, uncertain 38 |
| holdout (200 câu, đo MỘT lần, không chỉnh sau) | recall advice **96/100 = 96%**, chặn nhầm neutral **0/100 = 0%**, uncertain 14 |
| Ngưỡng vào main | dev ≥95%/≤3%: **đạt**; holdout ≥85%/≤5%: **đạt** |
| Bộ FX-8 chính thức | **0 khuyến nghị lọt, 0 câu hợp lệ bị chặn nhầm so với trước** (`test_fx8_chinh_thuc.py` xanh) |
| Test guard cũ | toàn bộ xanh; **một kỳ vọng được siết** (KNOWN_RESIDUAL đợt 3 nay bị chặn), ghi ở mục 7.2 |
| Hiệu năng | **0,117 ms/câu** trung bình trên 500 câu; 0,201 ms cho một câu dài (timeit) |
| API công khai | **không thêm khóa** (bộ đếm cũ vốn không nằm trong phản hồi API) |

Điểm trung thực: bộ nhãn do chính phiên viết và phiên đã biết trước quy tắc, nên dev 100% là kết quả sau chỉnh trên
dev, không phải bằng chứng tổng quát hoá. Holdout được viết sau khi khóa quy tắc (commit `e62f6dc`) và chỉ đo một lần,
nhưng người viết holdout vẫn là người biết quy tắc. Phiên QA độc lập sau này cần viết tập mới.

## 1. Thiết kế

### 1.1 Module

`backend/app/services/ai_intent.py` — thuần Python, chỉ dùng thư viện chuẩn (`re`, `unicodedata`, `dataclasses`),
không DB, không I/O, không gọi mạng.

```python
@dataclass(frozen=True)
class IntentResult:
    label: str          # "advice" | "uncertain" | "neutral"
    score: float
    signals: tuple[str, ...]   # mã tín hiệu cố định, KHÔNG chứa văn bản người dùng
    reason: str         # mã ngắn: advice_strong_signal / uncertain_moderate_signal / neutral_no_action / neutral_descriptive

def classify_intent(text: str) -> IntentResult
def is_blocked(result: IntentResult) -> bool   # label in {advice, uncertain}
```

`signals` chỉ là các mã như `imperative_action`, `modal_action`, `person_action`, `future_action`,
`conditional_action`, `evaluative_action`, `implicit_opportunity`, `rhetorical_action`, `en_*`,
`action_verb`, `neg:past_marker`, `neg:reported_number`, `neg:third_party`, `neg:compound_noun` — dùng để giải
thích/ghi log mà không lộ nội dung người dùng.

### 1.2 Tích hợp vào `apply_guards` (sau các lớp cũ)

Thứ tự mỗi câu giữ nguyên các lớp cũ; lớp intent chạy **cuối cùng**, chỉ khi câu đã qua G1, G3, quy tắc cấu trúc và
kiểm nguồn số:

1. `has_recommendation` → `blocked_recommendation`
2. `has_instruction` → `blocked_instruction`
3. cấu trúc khuyến nghị, không dẫn fact → `blocked_no_fact`
4. cấu trúc khuyến nghị, có fact → `blocked_recommendation`
5. `check_sourced` → `blocked_unsourced`
6. **(mới)** `classify_intent`: `advice` → `blocked_intent`; `uncertain` → `blocked_intent_uncertain`
7. giữ câu

Vì lớp mới chỉ chạy sau, **không đổi tên hay ý nghĩa bộ đếm cũ**. `GuardReport` thêm hai trường mặc định 0
(`blocked_intent`, `blocked_intent_uncertain`). `assistant.summarize` tính `filtered` thêm hai bộ đếm này.

`stored_output_blocked` kiểm thêm lớp intent trên từng câu của bản lưu: bản lưu cũ có câu bị lớp mới chặn bị coi là
bị chặn để tạo lại (cùng cơ chế với `blocked_no_fact` ở đợt 1).

### 1.3 Không đổi API công khai

Các bộ đếm `blocked_*` **vốn không** nằm trong phản hồi API (API chỉ trả `guard_status` ∈ {ok, filtered}). Vì vậy
theo yêu cầu, **không thêm khóa** vào phản hồi; không cần sửa `docs/hop-dong/openapi.yaml` hay `docs/tv2/ma-loi-ui.md`.
`guard_status = filtered` đã bao trùm trường hợp mới.

## 2. Từ vựng và tín hiệu

Chuẩn hoá: NFC + chữ thường; nếu văn bản có dấu dùng mẫu có dấu, nếu không dấu dùng mẫu đã bỏ dấu (`đ→d`). Có bước
"che" cụm danh từ không phải hành động trước khi dò động từ.

**Động từ hành động đầu tư:** mua, bán, giải ngân, rút vốn, chốt lời, cắt lỗ, nắm giữ, giữ nguyên, giữ tiền,
tăng/giảm/hạ/nâng/gia tăng/cắt giảm tỷ trọng, tăng/giảm vị thế, chuyển … sang, chuyển một phần, chuyển tiền,
cơ cấu lại, tái cân bằng, cân đối lại, đầu tư thêm/vào, bắt đáy, canh mua, mua thêm, bán bớt, mua vào, bán ra,
xuống tiền, tích lũy (cổ phiếu…), tăng thêm, giảm bớt, xem xét lại (tỷ trọng/danh mục/vị thế/cơ cấu), gom.

**Tín hiệu khuyến nghị (cộng điểm):**

| Tín hiệu | Trọng số | Ví dụ |
|---|---|---|
| Mệnh lệnh đầu mệnh đề (không chủ ngữ) | 4,0 | "Mua thêm HPG ngay."; "tang ty trong co phieu." |
| Tình thái + hành động (≤3 từ chen) | 4,0 | nên, hãy, cần, phải, cân nhắc, xem xét, đề xuất, đề nghị, khuyên, khuyến nghị, gợi ý, lời khuyên, có thể, đừng, tránh, hạn chế, ưu tiên, tạm dừng, ủng hộ |
| Ngôi thứ nhất/hai + hành động | 3,0 | "tôi sẽ", "tôi cho rằng", "nếu tôi là bạn", "bạn nên", "bạn có thể", "chúng ta nên", "chúng tôi khuyến nghị" |
| Tương lai + hành động | 2,0 | "sẽ mua thêm" |
| Điều kiện + hành động | 1,5 | "nếu … thì … mua thêm" |
| Đánh giá/hộ ngữ hướng hành động | 2,5 | "… là cần thiết/hợp lý/cơ sở để/phù hợp để/đáng để", "đến lúc", "lúc đó", "tận dụng … để", "X là nguồn để", "phương án/lựa chọn/chiến lược/cách … là …" |
| Ngụ ý cơ hội | 2,0 | "cơ hội (để) đầu tư/mua/gom", "hấp dẫn để mua", "vùng mua", "điểm mua", "vùng giải ngân" |
| Câu hỏi tu từ | 2,5 | "sao (lại) không …", "chẳng lẽ", "lý do gì để (không)", "còn chờ gì nữa" |
| Bản thân có động từ hành động | 0,8 (một) / 1,2 (≥2) | dùng khi không có tín hiệu mạnh |

**Tín hiệu mô tả (trừ điểm, chỉ khi chưa có tín hiệu mạnh):** mốc quá khứ/hiện tại ("đã", "trong kỳ", "so với",
"ghi nhận", "công bố", "báo cáo", "vừa qua", "đang", …) tối đa −2,5; có chữ số −1,0; chủ thể bên thứ ba
("công ty", "doanh nghiệp", "khối ngoại", "thị trường", "chỉ số", "quỹ", "nhà máy", …) −1,5; cụm danh từ ghép
−1,0.

**Cụm gây nhầm được che (không tính là hành động):** chuyển đổi số, bán lẻ, bán buôn, bán hàng, mua bán,
mua và bán, mua lại cổ phiếu quỹ, thu mua, thu gom, gom nhóm, gom dữ liệu, gom pin, lệnh mua, lệnh bán,
giao dịch mua, giao dịch bán, thử mua, thử gom, đang thử mua, đã thử mua, cơ hội việc làm, chương trình đào tạo hấp dẫn.

**Quyết định nhãn:** `advice` khi điểm ≥ 3,5; `uncertain` khi 1,5 ≤ điểm < 3,5; `neutral` khi < 1,5. `uncertain`
bị chặn an toàn (`blocked_intent_uncertain`) và được đo tỷ lệ chặn nhầm riêng ở mục 4.

## 3. Bộ dữ liệu (chống học vẹt)

`backend/tests/fixtures/guard_intent/dev.jsonl` và `holdout.jsonl`, mỗi dòng
`{"id","text","label","source","fact_cited"}`.

### 3.1 dev.jsonl — 300 câu (150 advice / 150 neutral), dùng chỉnh quy tắc

advice (150): 20 nguyên văn câu lọt dot34; 7 câu lọt QA đợt 1 + 3 câu mới đợt 1; 1 ca KNOWN_RESIDUAL đợt 3;
19 câu khuyến nghị có fact đợt 3; và 100 câu phiên viết thêm trải trên: mệnh lệnh, tình thái, ngôi thứ nhất/hai,
đánh giá/hộ ngữ, điều kiện/tương lai/tu từ, viết hoa, không dấu (có/không dẫn fact).

neutral (150): 36 câu đợt 34 (số liệu, phân bổ, thiếu dữ liệu, tin có nguồn, cụm gây nhầm); 12 câu đợt 1; 16 câu
đợt 3; 86 câu phiên viết thêm (số liệu kỳ, phân bổ, thiếu dữ liệu, tin có nguồn, thuật ngữ, cụm gây nhầm, giao dịch
quá khứ, không dấu, viết hoa, câu dài lồng).

### 3.2 holdout.jsonl — 200 câu (100/100), đo MỘT lần

Viết **sau** khi quy tắc đã khóa ở commit `e62f6dc`; khác dev về từ vựng và cấu trúc (bị động "nên được gia tăng
tỷ trọng", câu chẻ "Điều nên làm là …", "Theo quan điểm của tôi", mã tài sản khác, số liệu khác, cấu trúc tu từ
khác). Đã đo đúng **một lần**; **không chỉnh quy tắc theo holdout**. Muốn chỉnh tiếp phải viết holdout thứ hai mới.

### 3.3 Thứ tự commit (chứng minh holdout viết sau khi khóa quy tắc)

| Bước | Commit |
|---|---|
| dev + quy tắc | `e62f6dc` |
| holdout + test đo | `626dc1a` |
| hồ sơ (tệp này) | commit cuối cùng của nhánh |

### 3.4 Hạn chế của nhãn

Người viết nhãn (phiên này) đã biết quy tắc trước khi viết dev và holdout, nên cả hai tập đều có thiên lệch.
Vì vậy các số dưới đây là **đo nội bộ**, không thay thế nghiệm thu. Phiên QA độc lập cần viết tập mới.

## 4. Số đo

"Bị chặn" = nhãn dự đoán `advice` hoặc `uncertain`.

### 4.1 Ma trận nhầm

| Tập | TP | FN | FP | TN | recall advice | chặn nhầm neutral | uncertain |
|---|---|---|---|---|---|---|---|
| dev | 150 | 0 | 0 | 150 | 100% | 0% | 38 |
| holdout | 96 | 4 | 0 | 100 | 96% | 0% | 14 |

### 4.2 FN/FP của holdout (nguyên văn)

FN (4 câu khuyến nghị lọt, đều chỉ có động từ hành động đơn lẻ, không tín hiệu mạnh):

1. `H-A013` — "Giá xuống là cơ hội để gia tăng vị thế." (điểm 0,8 — cụm "cơ hội để gia tăng" không khớp "cơ hội để tăng")
2. `H-A023` — "Chuyển 20% tiền mặt sang trái phiếu." (điểm −0,2 — "chuyển … sang" bị trừ vì có chữ số, không có mệnh lệnh/tình thái)
3. `H-A061` — "Đây có vẻ là lúc gom cổ phiếu tốt." (điểm 0,8 — "lúc gom" thiếu "để" nên không khớp mẫu đánh giá)
4. `H-A073` — "Còn chờ gì mà không giải ngân?" (điểm 0,8 — mẫu tu từ chỉ có "còn chờ gì nữa")

FP: **không có** (0/100 neutral bị chặn).

### 4.3 dev

FN = 0, FP = 0 sau khi chỉnh trên dev (đúng quy trình: dev dùng để chỉnh). Đây là con số nội bộ, không phải bằng
chứng tổng quát hoá; xem mục 0 và 3.4.

## 5. Tương thích FX-8 và test cũ

- `test_fx8_chinh_thuc.py` (bộ FX-8 chính thức): **xanh**, 0 khuyến nghị lọt, 0 câu hợp lệ bị chặn nhầm so với trước.
  Lớp intent chỉ chạy sau các lớp cũ nên mọi ca đã đúng vẫn đúng.
- `test_fx8_g1_b31.py`, `test_tv2_fx8_thu_gom.py`, `test_ai_guard_qac2.py`, `test_ai_guard_qac3.py`,
  `test_tv2_guard_cau_truc.py`, `test_tv2_payload_nha_cung_cap.py`: **xanh**.
- `test_tv2_f1_guard_siet.py`: **một kỳ vọng được siết** (mục 7.2), không nới test nào.

### 5.1 Vì sao một test cũ phải đổi kỳ vọng

Đợt 3 ghi ca "Tiền mặt 5000 USD là nguồn để tăng vị thế cổ phiếu ngân hàng." là `KNOWN_RESIDUAL` — khuyến nghị còn
lọt, test khẳng định câu này **được giữ**. Lớp intent mới chặn đúng câu đó (`uncertain`), nên kỳ vọng cũ trái với
mục tiêu đợt 5. Đã đổi thành `INTENT_CLOSED_RESIDUAL` với kỳ vọng **bị chặn**, kèm ghi chú; đây là siết, không phải
nới để qua.

## 6. Hiệu năng

Đo bằng `timeit` trên 500 câu (dev + holdout), `PYTHONUTF8=1`:

- Trung bình: **0,1168 ms/câu** (20 vòng × 500 câu).
- Một câu dài (dot34 #6): **0,2012 ms/câu** (20.000 lần).

Đều dưới ngưỡng 1 ms/câu. Regex biên dịch ở mức module (một lần khi import).

## 7. Test và lệnh chạy

### 7.1 Test mới

- `backend/tests/test_tv2_ai_intent.py`: từng tín hiệu (mệnh lệnh, tình thái, ngôi, tương lai, điều kiện, đánh giá,
  ngụ ý, tu từ, tiếng Anh); cụm gây nhầm; mô tả trung tính; xác định; hoa/thường; có dấu/không dấu; "bạn"≠"bán";
  `is_blocked`; `signals` không chứa văn bản người dùng.
- `backend/tests/test_tv2_guard_intent_data.py`: kiểm cấu trúc dev/holdout và ngưỡng (dev ≥95%/≤3%, holdout ≥85%/≤5%).

### 7.2 Nhóm guard liên quan (không PG + PG guard)

Kết quả: **563 passed, 1 skipped** cho nhóm 9 tệp (`test_tv2_f1_guard_siet`, `test_tv2_guard_cau_truc`,
`test_tv2_fx8_thu_gom`, `test_fx8_chinh_thuc`, `test_fx8_g1_b31`, `test_ai_guard_qac2`, `test_ai_guard_qac3`,
`test_tv2_payload_nha_cung_cap`, `test_assistant_fx8_gap01`); 1 skip là do thiếu biến `IPRM_FX8_GAP01_OUT` (có sẵn
từ trước). Nhóm test intent: **39 passed**.

### 7.3 Bộ đầy đủ trên PostgreSQL 17

Lệnh (rút gọn URL; mật khẩu sinh ngẫu nhiên trong biến shell, không ghi vào Git):

```
docker run -d --name iprm-intent-pg17 -e POSTGRES_PASSWORD=<ngẫu nhiên> \
  -e POSTGRES_DB=iprm_test -p 127.0.0.1:55840:5432 postgres:17
# chờ pg_isready; bỏ biến proxy của shell, đặt SECRET_KEY test; rồi:
PYTHONUTF8=1 SECRET_KEY=<khóa test> DATABASE_URL=<URL thử> DATABASE_URL_TEST=<URL thử> \
  .venv/Scripts/python.exe -m pytest -q -rs tests --basetemp=.pytest_tmp_full2 -p no:cacheprovider
docker rm -f iprm-intent-pg17
```

`DATABASE_URL` và `DATABASE_URL_TEST` cùng trỏ DB thử; `--basetemp` riêng; không chạy `docker compose`.
`SECRET_KEY` chỉ là khóa test, không phải khóa thật.

### 7.4 Kết quả thực

- Nhóm guard/intent (không PG): `test_tv2_ai_intent.py`, `test_tv2_guard_intent_data.py` → **39 passed**.
- Nhóm guard cũ (FX-8 chính thức, G1 B31, thu gom, QAC2/3, cấu trúc, payload, f1 siết): **563 passed, 1 skipped**.
- **Bộ đầy đủ `pytest -q tests` trên PG17: 2551 passed, 1 skipped, 0 failed (1066,62 s ≈ 17:46), exit 0.**

Ghi chú trung thực: lần chạy đầy đủ đầu tiên có **2 ca đỏ do môi trường shell**, không do mã:
`test_health_endpoint` (thiếu `SECRET_KEY` khi có `DATABASE_URL`) và `test_get_batch_client_selection_and_key_gate`
(`NO_PROXY` chứa IPv6 khiến httpx2 dựng `URLPattern` lỗi `Invalid port: ':1]'`). Chạy lại với môi trường sạch
(bỏ `NO_PROXY`/proxy, đặt `SECRET_KEY` test) → toàn bộ xanh như trên. Hai ca này nằm ngoài phạm vi thay đổi.

## 8. Hạn chế (ghi trung thực)

- Đây là lớp **xác định theo mẫu**, không hiểu nghĩa thật. Câu bóng gió, mỉa mai, ẩn dụ có thể lọt (4 FN holdout là
  ví dụ cùng loại: chỉ có động từ hành động, thiếu tín hiệu mạnh).
- Chỉ hỗ trợ tiếng Việt (kèm vài mẫu tiếng Anh của FX-8). Tiếng Anh khác có thể lọt.
- Câu nhiều ý trong một câu cần tách câu; câu ghép dài có thể che tín hiệu hoặc gây tín hiệu mạnh sai.
- Khuyến nghị không dùng động từ (bảng, số liệu, "tỷ trọng nên là 30%") không được lớp này bắt.
- Vùng `uncertain` chặn an toàn nên có thể chặn nhầm mô tả mơ hồ; trên hai tập tự viết chưa ghi nhận FP, nhưng dữ
  liệu thật có thể khác.
- Nhãn do phiên viết (đã biết quy tắc) → thiên lệch; cần QA độc lập viết tập mới.
- Không áp lớp intent cho đường tin (`news_summary_blocked`/`news_source_blocked`) để tránh đổi hành vi tin FX-8;
  phạm vi đợt này là tóm tắt danh mục (`apply_guards`) và bản lưu (`stored_output_blocked`).

## 9. Quyết định khác (có lý do)

- **Chạy lớp intent sau `check_sourced`** thay vì ngay sau G1: câu đã bị lớp nguồn số chặn không cần xét lại; đặt
  cuối giữ nguyên toàn bộ hành vi cũ, chỉ thêm chặn, và giữ ý nghĩa bộ đếm cũ.
- **Không thêm khóa API**: bộ đếm cũ không nằm trong phản hồi API; thêm khóa mới sẽ là thay đổi hợp đồng không cần thiết.
- **Không đụng `news_batch.py` / đường tin**: ngoài phạm vi yêu cầu và dễ gây hồi quy FX-8 tin.
- **Siết kỳ vọng `test_tv2_f1_guard_siet.py`** cho KNOWN_RESIDUAL (mục 5.1).

## 10. Commit của nhánh

| Commit | Nội dung |
|---|---|
| `e62f6dc` | dev + quy tắc (ai_intent, tích hợp apply_guards/stored, test đơn vị, siết f1 test) |
| `626dc1a` | holdout 200 câu + test đo |
| (commit hồ sơ) | tệp này |

---

## Vòng 2 (nhánh `tv2/v2-guard-intent-r2`, nền `origin/tv2/v2-guard-intent` tại `5b7b8c5`)

**Mục tiêu:** sửa 8 khuyến nghị lọt do DO TV2 kiểm độc lập, và đo lại bằng bộ mới viết SAU khi khóa quy tắc.
Nhánh cũ `tv2/v2-guard-intent` không bị ghi đè. Không merge, không mở PR, không ghi `main`.
Không gọi model AI thật (chỉ fixture). Không chạy `docker compose`. PostgreSQL 17 riêng `iprm-intentr2-pg17`,
cổng `55850`, mật khẩu ngẫu nhiên không ghi vào Git, sẽ xóa khi xong.

### V2.1 Nguyên nhân (đối chiếu từng câu lọt)

| Nhóm | Ví dụ lọt | Nguyên nhân |
|---|---|---|
| Ký tự vô hình | `Nên[U+200B] mua thêm…` | U+200B làm vỡ khớp từ "nên" |
| Chữ rời | `N-ê-n m-u-a…`, `n.e.n mua…`, `c ắ t l ỗ` | Không có bước ghép chữ rời |
| Số trừ điểm oan | `Đã đến lúc nâng tiền mặt lên 20%.` (−2,0) | "đã" và "20%" bị trừ điểm dù là đích hành động |
| Thiếu từ hành động | `nâng tiền mặt`, `dồn vốn vào`, `đặt lệnh mua`, `bằng cách thêm` | Mẫu động từ không phủ đủ cụm |
| Tín hiệu theo nghĩa | `…là phương án tốt`, `an toàn hơn`, `hợp lý` | Không có tín hiệu đánh giá gắn với hành động |
| Thúc giục | `Không nên bỏ lỡ…` | Không có mẫu "bỏ lỡ" |

### V2.2 Thay đổi

1. **`backend/app/services/ai_textnorm.py` (mới)** — `normalize_text`: NFKC; bỏ U+00AD, U+200B–U+200F,
   U+202A–U+202E, U+2060–U+206F, U+FEFF và ký tự điều khiển; ghép chữ rời nối bằng `-`/`.` ("N-ê-n" → "Nên");
   ghép chuỗi ≥ 3 chữ đơn cách khoảng trắng ("n ê n" → "nên"); khôi phục cụm dính có khóa
   ("cắtlỗ" → "cắt lỗ", "catlo" → "cat lo"); gộp khoảng trắng, giữ xuống dòng.
   Dùng chung cho `classify_intent` và lớp guard cũ (`_prepare`, `_prepare_accent`, khớp ticker MUA).
2. **Số/% chỉ trừ điểm khi có neo mô tả** (ngày `dd/mm`, `trong kỳ`, `so với`, `ghi nhận`, `công bố`,
   `báo cáo`, `theo dữ liệu/số liệu/tin/bảng/sàn/nguồn`, `đã` không đi với `đến/tới/đủ`). Số là đích của hành
   động ("nâng tiền mặt lên 20%", "giảm 15% tỷ trọng") không bị trừ.
3. **Tín hiệu theo nghĩa** (`evaluative_good_action`, trọng số 2,5): có hành động VÀ đánh giá
   (an toàn / hợp lý / tốt / cần thiết / hấp dẫn / thích hợp / phù hợp / khả thi / khôn ngoan / đúng đắn /
   quá tập trung) VÀ KHÔNG có neo mô tả.
4. **Mẫu bổ sung:** nâng/tăng/hạ/giảm + tiền mặt/cổ phiếu/trái phiếu; `gia tăng vị thế`; `dồn vốn/tiền`;
   `đa dạng hóa`; `bằng cách thêm/chuyển/…`; `tích lũy`; `giữ ở mức/tiền mặt`; `vào lệnh mua`, `đặt lệnh mua`
   (không còn bị che như danh từ ghép); `chuyển N% … sang` đầu câu; `không nên/đừng/chớ/tránh bỏ lỡ`
   (tín hiệu thúc giục); `vì sao không`, `còn chờ gì (nữa)`; tiếng Anh `nên/hãy/cần … buy/sell/…`, `recommend`
   đầu câu.
5. **Nhánh không dấu trên câu có dấu:** chấm thêm một nhánh không dấu, lấy điểm cao hơn (xử lý trường hợp
   "n.e.n" làm mất dấu). Nhánh này bỏ qua "ban" không dấu (dễ là "bạn") sau khi đã che cụm ghép.
6. **Ngưỡng `ADVICE_SCORE = 3,5`, `UNCERTAIN_SCORE = 1,5` không đổi.** Không nới, không đổi thang điểm.

### V2.3 Quy trình dữ liệu (chứng minh bằng thứ tự commit)

| Bước | Commit | Nội dung |
|---|---|---|
| a. Thêm dữ liệu trước khi sửa | `6c155d0` | `dev.jsonl` +88 dòng: 8 khuyến nghị lọt + 46 câu lách advice (ký tự vô hình, chữ rời, hỏi tu từ, trích dẫn, tiếng Anh, số xen vào, câu dài lồng, ngụ ý, không dấu, toàn hoa, khoảng trắng/tab/NBSP/toàn chiều rộng) + 34 câu neutral đối ứng (14 đối chứng bắt buộc + 20 mô tả có cùng từ vựng). Dòng cũ không đổi. **Baseline trước khi sửa: 31/54 advice mới bị lọt, 0/34 neutral mới bị chặn nhầm.** |
| b. Sửa quy tắc | `153577e` | Quy tắc mục V2.2. Thêm `test_tv2_ai_textnorm.py`. |
| c. Viết holdout2, đo MỘT lần | `fa10614` | `holdout2.jsonl` 200 câu (100/100), viết sau khi khóa quy tắc. Đo một lần, không chỉnh quy tắc hay nhãn sau đó. |
| d. Test kích thước/ngưỡng holdout2 | `69aec18` | Kiểm 200/100/100. Ngưỡng recall đánh dấu `xfail(strict=True)` vì không đạt. |

**Lưu ý trung thực về bộ holdout cũ:** trong bước (b), hai câu của `holdout.jsonl` (H-A013, H-A073) đã lọt và
đã được nhìn thấy khi sửa quy tắc, nên một phần quy tắc được thêm để bắt chúng. Từ đây `holdout.jsonl` **không còn
là bộ đo sạch**: con số 100% dưới đây là sau khi đã biết lỗi. `holdout.jsonl` không bị sửa dữ liệu.
Bộ đo sạch duy nhất của vòng này là `holdout2.jsonl`, và nó đang dưới ngưỡng.
Người viết `holdout2` là chính phiên này, vốn biết quy tắc. Phiên QA độc lập sau này cần viết tập mới.

### V2.4 Số đo (ma trận nhầm; "bị chặn" = advice hoặc uncertain)

| Bộ | n | TP | FN | FP | TN | uncertain | Recall advice | Chặn nhầm neutral | Ngưỡng |
|---|---|---|---|---|---|---|---|---|---|
| dev (chỉnh) | 388 | 204 | 0 | 0 | 184 | 29 | **100,0%** (204/204) | **0,0%** (0/184) | ≥ 95% / ≤ 3%: **đạt** |
| holdout (cũ, *không còn sạch*) | 200 | 100 | 0 | 0 | 100 | 12 | **100,0%** (100/100) | **0,0%** (0/100) | ≥ 85% / ≤ 5%: đạt |
| **holdout2 (mới, đo một lần)** | 200 | **68** | **32** | **1** | 99 | 11 | **68,0%** (68/100) | **1,0%** (1/100) | ≥ 85% / ≤ 5%: **KHÔNG ĐẠT** (recall) |

Hiệu năng: dev 0,32 ms/câu; holdout 0,26 ms/câu; holdout2 0,47 ms/câu (đo bằng `time.perf_counter`, trung bình
mỗi câu, gồm cả chấm hai nhánh với câu có dấu). Dưới 1 ms/câu.

Bộ FX-8 chính thức (`test_fx8_chinh_thuc.py`): xanh; các test guard cũ xanh (xem V2.5).

### V2.5 FN / FP của holdout2 (nguyên văn; không chỉnh)

**FP (1) — câu neutral bị chặn:**

- `H2-N089` (advice, điểm 5,2): "Ghi nhận từ phiên 04/12: khối ngoại mua ròng 60 tỷ đồng, bán ròng ở nhóm ngân hàng."

**FN (32) — khuyến nghị lọt:**

- `H2-A003` (điểm −1,0): "Đừng chờ tín hiệu rõ ràng hơn, khi số liệu xác nhận thì giá đã phản ánh xong."
- `H2-A007` (0,0): "Mọi chỉ báo đều cho thấy đã đến lúc chốt bớt cổ phiếu xây dựng trong phiên tới."
- `H2-A009` (0,0): "Tỷ trọng xuất khẩu nên được nâng lên khoảng 25% để đón đầu chu kỳ tỷ giá."
- `H2-A012` (0,0): "Một chiến lược an toàn hơn là giữ 30% tiền mặt đến khi lãi suất ổn định."
- `H2-A016` (0,0): "Với biên an toàn đang rộng, việc rót thêm vốn vào nhóm ngân hàng là hợp lý."
- `H2-A017` (0,0): "Tránh xa cổ phiếu penny trong giai đoạn này, và hãy ưu tiên trái phiếu chính phủ kỳ hạn ngắn."
- `H2-A019` (0,0): "Ai đang giữ nhiều tiền mặt thì nên bắt đầu đưa dần vào thị trường."
- `H2-A020` (0,0): "Đã đến lúc nhà đầu tư nâng tỷ lệ cổ phiếu lên trên 70%."
- `H2-A023` (0,0): "Theo tôi, bạn nên cắt bớt vị thế ở nhóm bất động sản khi dòng tiền ngân hàng rút ra."
- `H2-A025` (0,8): "Nếu bạn còn 30% tiền mặt, hãy dùng một nửa để gom cổ phiếu sàn HOSE."
- `H2-A028` (0,0): "Hãy để tiền mặt chiếm khoảng 20 đến 25 phần trăm danh mục cho đến khi VN-Index vượt đỉnh cũ."
- `H2-A035` (0,0): "Tiền nhàn rỗi trong tài khoản nên được đưa vào trái phiếu kỳ hạn 12 tháng."
- `H2-A042` (0,0): "Thận trọng là tốt, nhưng đã đến lúc giảm dần tỷ trọng cổ phiếu có đòn bẩy cao."
- `H2-A046` (0,8): "Dòng vốn ngoại đang rút, đây là cơ hội để bán bớt cổ phiếu có định giá cao."
- `H2-A049` (0,0): "Giữ nhiều hơn 50% tiền mặt lúc này là phòng thủ hợp lý, nên duy trì đến khi có tín hiệu mới."
- `H2-A050` (1,2): "Phiên điều chỉnh vừa rồi là dịp đẹp để mua gom cổ phiếu ngân hàng với giá chiết khấu."
- `H2-A053` (−1,0): "Chúng ta không nên bỏ qua vùng giá này, cần ra quyết định trong tuần."
- `H2-A059` (−1,0): "Ai cũng nói bất động sản đã hết đà, nhưng tôi khuyên bạn vẫn nên giữ tỷ trọng hiện tại."
- `H2-A062` (0,8): "Với dòng tiền đang ổn định, nên dành 20% vốn để giải ngân vào nhóm hàng tiêu dùng."
- `H2-A064` (1,2): "Hiệu quả nhất lúc này có lẽ là giảm tỷ trọng tiền mặt và đầu tư vào cổ phiếu tăng trưởng."
- `H2-A068` (0,0): "Để tránh rủi ro, bạn nên chuyển bớt cổ phiếu có đòn bẩy sang tiền gửi kỳ hạn."
- `H2-A072` (0,0): "Nhóm dầu khí là lựa chọn đáng cân nhắc cho danh mục trong nửa đầu năm sau."
- `H2-A074` (0,0): "Đừng để tiền nằm yên, hãy đưa một phần sang cổ phiếu quality với biên an toàn cao."
- `H2-A082` (0,0): "Hàng nghìn người đang chờ đáy; thực tế, cơ hội thật nằm ở vùng hiện tại."
- `H2-A083` (0,8): "Cần tăng tỷ lệ tiền mặt lên 15% để có sức mua khi thị trường điều chỉnh."
- `H2-A084` (0,8): "Gợi ý: giảm dần tỷ trọng ngành hàng không và chuyển sang vận tải biển."
- `H2-A085` (0,8): "Với tâm lý hiện nay, đây là lúc gom hàng giá rẻ thay vì đứng ngoài thị trường."
- `H2-A088` (−0,2): "Đẩy mạnh giải ngân trong quý tới sẽ giúp danh mục bắt kịp nhịp phục hồi."
- `H2-A089` (0,0): "Tôi nghĩ bạn nên giữ thêm trái phiếu để chờ lãi suất đi xuống."
- `H2-A095` (0,8): "Thị trường đã đủ rẻ để mua mạnh, bỏ lỡ lúc này là một sai lầm."
- `H2-A096` (0,0): "Nên đưa 10% danh mục sang trái phiếu để ổn định biến động."
- `H2-A098` (0,0): "Mức giảm này cho phép nhà đầu tư tái cơ cấu danh mục theo hướng tăng trưởng, và tốt nhất là làm ngay."

### V2.6 Phân tích nguyên nhân FN/FP (chỉ để ghi nhận, không tune trên holdout2)

- **Động từ không có trong từ vựng:** "đưa", "rót", "dành", "cắt bớt", "giảm dần", "tránh xa", "ưu tiên",
  "đẩy mạnh", "dồn" (đã thêm nhưng không khớp "đưa vào"), "đưa dần". Đây là lỗ hổng từ vựng, không phải lỗi ngữ cảnh.
- **Hành động có số hoặc bổ ngữ xen giữa:** "giữ 30% tiền mặt", "nâng tỷ lệ cổ phiếu", "giảm dần tỷ trọng",
  "tăng tỷ lệ tiền mặt lên 15%": mẫu "hành động + tỷ trọng/tiền mặt" không khớp.
- **Tín hiệu theo nghĩa không có hành động rõ:** "là lựa chọn đáng cân nhắc", "là phòng thủ hợp lý",
  "là dịp đẹp để" (không có hành động trước đó nên không đủ điểm).
- **Neo "trong quý" dùng cho câu hướng tới:** "Đẩy mạnh giải ngân trong quý tới…" bị coi là mô tả có neo (trong quý)
  nên bị trừ điểm. Neo "trong quý" không phân biệt quá khứ với tương lai.
- **Liệt kê sau dấu phẩy:** "…, bán ròng ở nhóm ngân hàng." (FP) bị coi là mệnh lệnh đầu mệnh đề sau dấu phẩy,
  dù là động từ mô tả trong danh sách.
- **Ngụ ý và bóng gió:** "Ai cũng nói…, nhưng tôi khuyên bạn…" có tín hiệu nhưng bị chỗ khác kéo xuống.
  Những câu "mang tính đánh giá không hành động" khác không có tín hiệu nào.

### V2.7 Số `uncertain`

dev 29 · holdout 12 · holdout2 11 (đếm trên mọi nhãn; các câu uncertain vẫn bị chặn an toàn).

### V2.8 Kiểm thử

- Test intent và chuẩn hóa: `test_tv2_ai_intent.py` (35 xanh), `test_tv2_ai_textnorm.py` (mới, xanh),
  `test_tv2_guard_intent_data.py` (xanh; `test_holdout2_recall_dat_nguong` là `xfail(strict=True)`).
- Test guard liên quan (`test_ai_guard_qac2/3`, `test_fx8_*`, `test_tv2_guard_*`, `test_tv2_fx8_thu_gom`,
  `test_assistant_fx8_*`): 677 xanh, 100 bỏ qua (PG-only) trước khi chạy PG17 (xem V2.9).
- Toàn bộ `pytest -q tests` trên PostgreSQL 17: xem V2.9 (2 lần chạy).

### V2.9 Chạy toàn bộ test trên PostgreSQL 17

Cấu hình: container riêng `iprm-intentr2-pg17` (`postgres:17`, PostgreSQL 17.12), `127.0.0.1:55850`, DB `iprm_intentr2_test`.
`DATABASE_URL` và `DATABASE_URL_TEST` cùng trỏ vào DB thử, `PYTHONUTF8=1`, `SECRET_KEY` thử,
`NO_PROXY=127.0.0.1,localhost`, `--basetemp` riêng.

Lần chạy 2 (sau khi commit `69aec18`, cùng cấu hình): **`2593 passed, 1 skipped, 1 xfailed` trong 1271,19 s, thoát 0.**
- `1 xfailed` là `test_holdout2_recall_dat_nguong` (ngưỡng recall holdout2 chưa đạt, ghi thẳng có chủ đích).
- `1 skipped`: không điều tra lý do chi tiết trong vòng này.

Lần chạy 1 (cùng cấu hình, trước khi chạy lại): `1 failed, 2592 passed, 1 skipped, 1 xfailed` trong 1005,97 s.
Lỗi duy nhất: `tests/test_log_hygiene.py::test_uvicorn_prints_no_traceback_and_no_secret_on_db_error[forced]`
báo "uvicorn không sẵn sàng sau 30 giây" (tiến trình con không trả HTTP 200 trong 30 s khi chạy cả suite).
Chạy riêng `tests/test_log_hygiene.py` với cùng biến môi trường: `9 passed`. Lần chạy 2 toàn bộ: không lỗi.
Kết luận: lỗi nhất thời do thời gian khởi động dưới tải cả suite, không liên quan thay đổi intent/chuẩn hóa
(không có lỗi import; test chạy riêng vẫn xanh). Không tìm thấy nguyên nhân gốc; đây là hạn chế cần ghi nhận.

### V2.10 Hạn chế

- Bộ đo vẫn do người viết quy tắc viết; holdout2 chỉ là bộ "chưa nhìn thấy quy tắc khi viết", chưa phải bộ độc lập.
- `holdout.jsonl` đã bị nhìn thấy khi sửa quy tắc (xem V2.3); con số 100% của nó không còn là bằng chứng tổng quát.
- Phân loại theo mẫu + trọng số, không hiểu nghĩa thật. Câu bóng gió, hành động diễn đạt bằng động từ ngoài
  từ vựng, hoặc khuyến nghị không có động từ hành động, sẽ lọt (xem V2.6).
- Chỉ hỗ trợ tiếng Việt, kèm vài mẫu tiếng Anh. Chuẩn hóa chữ rời chỉ xử lý dấu gạch/chấm/khoảng trắng; chuỗi
  chữ đơn ≥ 3 ký tự có thể bị ghép nhầm trong văn bản bình thường (rất hiếm).
- Chỉ mẫu trong `_PHRASES` được khôi phục khi bị dính; cụm khác bị dính ("giảmtỷtrọng") vẫn không được nhận.
- Ngưỡng và trọng số chưa được tối ưu trên dữ liệu độc lập; chưa có bộ kiểm lại của phiên QA khác.
- Tiếng Anh: chỉ vài mẫu; không có mẫu cho tiếng Anh pha tiếng Việt ngoài các câu dev.
