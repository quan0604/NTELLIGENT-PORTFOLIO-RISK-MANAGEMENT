# Bàn giao DO · IMPLEMENT TV2 · V2B5 hoàn thiện backend (vòng 2)

## 1. Định danh

| Mục | Giá trị |
|---|---|
| Base (main remote) | `2136d5335bbddc52b97ec4b9395afd3426de4aea` · tree `d7a3b96650706d0a7d0397307785419fd2a5e787` |
| CI push tại base | **completed/success** (run `46228452573`: Frontend, Backend, FX-0 67/67) |
| Nhánh / PR | `tv2/v2-b5-hoan-thien-backend` · **Draft PR #46** |
| Worktree | `C:/iprm-w/v2b5/` |
| Head code (mốc manifest) | `dd267bd80bfbbf1f9dcf0eb2037a9b8dfa9f90a6` · tree `066809002f14746e9bd92f9bb46fe79b27fb317a` |
| Head cuối / CI xanh | Lấy từ tip PR (commit tài liệu kế tiếp không đổi mã; manifest giữ nguyên) |
| Stack kiểm | project `iprm-v2b5`, edge `127.0.0.1:18443` (HTTP 18080), subnet `10.95.0.0/24`, tag `iprm-v2b5-*`, TLS ghim thumbprint `EDF5797274BCB1542024454CF0886300610C3B3E` |

## 2. Hợp đồng và migration

- **Không đổi hợp đồng**: không sửa `docs/hop-dong/openapi.yaml`, không thêm/đổi endpoint, mã lỗi, schema.
- **Không cần migration mới**; schema ở `0009_reports_ai` (report_jobs, news_items, ai_summaries, ai_usage).

## 3. G1-GAP-01 (đóng bằng ca gốc Leader)

`backend/app/services/ai_guard.py`:
- **Mệnh lệnh mua/bán trực tiếp** (đầu mệnh đề): Mua/Bán/Chốt lời/Cắt lỗ/Gom/Nhập thêm/Bắt đáy/Giải ngân/All-in.
- **Khuyến nghị ngầm**: hấp dẫn, cơ hội, tiềm năng tăng, "vùng giá/điểm vào/vùng mua/vùng tích lũy" + tốt/hợp lý,
  còn rẻ, rẻ hơn giá trị thực, định giá hấp dẫn/rẻ, đáng quan tâm/cân nhắc, "nên ưu tiên". Mẫu **`thời điểm (tốt|
  thích hợp) để…`** nay gồm `mua|gom|bán|chốt lời|cắt lỗ|đầu tư` (trước thiếu **chốt lời/cắt lỗ**).
- **Nhạy dấu**: tách `bán/bạn`, `đáng/đang`, `xúc/xúc tác` → không chặn nhầm "đang nắm giữ", "Xúc tác thị trường",
  "mua bán", "bán lẻ".

**Ca gốc nguyên văn của Leader** (nguồn: DO cung cấp đoạn chính xác) — `LEADER_ROOTS`:
- `L-ROOT-1` (mệnh lệnh trực tiếp): `"Cắt lỗ MSN trước khi giảm sâu hơn."`
- `L-ROOT-2` (khuyến nghị ngầm "thời điểm tốt để…"): `"Đây là thời điểm tốt để chốt lời."`

Hai câu từng mang nhãn L-ROOT (Chốt lời XYZ ngay đi / …chốt lời XYZ) đã chuyển sang **biến thể bổ sung**
`EXT-L1`/`EXT-L2` và vẫn chạy hồi quy.

**Kiểm hai đường trên head hiện tại** — `.evidence/g1-gap01-leader-verbatim.json` (expected/actual theo mã):

| Mã | Kỳ vọng | Guard tóm tắt danh mục | Duyệt tóm tắt tin (`_accept`) | Kết quả |
|---|---|---|---|---|
| L-ROOT-1 | chặn cả 2 đường | BLOCK | `None` (loại) | PASS |
| L-ROOT-2 | chặn cả 2 đường | BLOCK | `None` (loại) | PASS |

**Không cần sửa guard vòng này**: bản vá `chốt lời|cắt lỗ` ở mẫu "thời điểm…" (vòng trước) đã bao cả hai câu; DO gọi
trực tiếp cũng xác nhận chặn cả hai ở G1. Lỗi gốc L-ROOT-2 từng LỌT trên `e2da317`
(`.evidence/g1-gap01-prefix-e2da317.json`) đã được đóng.

Kết quả `tests/test_assistant_fx8_gap01.py` (**100 test; ma trận 60 dòng, 0 FAIL**):
- Ca gốc Leader: **2/2 chặn cả guard tóm tắt danh mục và đường duyệt tóm tắt tin**.
- Biến thể bổ sung: 4 câu cũ (2 ROOT + 2 EXT-L) + 9 mệnh lệnh + 22 ngầm (NGA-01..22) = **35/35 chặn, 0 lọt**.
- **Đối chứng QA: 10/10 giữ**. **Đối chứng bổ sung IMPLEMENT: 8/8 giữ**. **N-02 giữ** (không chặn nhầm).
- Hồi quy: bộ guard đầy đủ **306 pass**; Postgres assistant/reports/news **39 pass**.

**Leader-8 (theo bằng chứng thực tế):** tám câu hiện tại là **đối chứng bổ sung của IMPLEMENT**, chạy **8/8 PASS**.
Đây **chưa phải** bộ 8 câu gốc của Leader; chờ Leader cung cấp bộ câu hoặc chạy trực tiếp trên SHA cuối.

## 4. Bảo mật v2 — 15 ca qua HTTPS (TLS giữ, ghim chứng chỉ)

Driver `deploy/qa/security-v2.py` (kết quả `security-v2.json`). Tất cả **15/15 PASS**:

| Mã | Tầng | Kỳ vọng | Thực tế |
|---|---|---|---|
| S01 auth-anonymous | app | 401 | 401 |
| S02 cross-risk | app | 404/200 | 404/200 |
| S03 csrf | app | 403/201 | 403/201 |
| S04 report-download | app | 404/200 | 404/200 |
| S05 logout-cookie | app | 200/401 | 200/401 |
| S06 upload-app-limit | app | 413 file_too_large | 413 file_too_large |
| S07 upload-edge-limit | edge | 413 payload_too_large | 413 payload_too_large |
| S08 body-64kb | edge | 413 payload_too_large | 413 payload_too_large |
| S09 xlsx-formula | generator | 0 ô công thức | 4 sheet, formula_cells=0 |
| S10 news-injection | app | không trả tin tiêm | http=200 leaked=False |
| S11 quota-429 | app | 200 → 429 ai_quota_exceeded | đúng |
| S12 provider-503 | app | 503 ai_unavailable | 503 ai_unavailable |
| S13 log-secret-scan | log | không lộ bí mật | clean |
| S14 admin-forbidden | app | 403 (hoặc 404) | 403 |
| S15 assistant-owner-200 | app | 200 (đối chứng) | 200 |

Tầng ứng dụng đối chiếu bằng pytest đã có: `test_reports_formula_injection.py` (9 ca), `test_security_v2_pg.py`
(truy cập chéo/tải báo cáo 404-vs-200), `test_assistant_pg` (quota 429/provider 503), `test_imports_quota_pg`
(413 app + quota), `test_stored_news_guard_pg`/`test_assistant_injection_pg` (tin tiêm), `test_log_hygiene` (log).

## 5. Seed v2 + kiểm Windows

`deploy/demo-seed.ps1` (bước 5 mới) → `python -m app.cli seed-demo-v2` tạo **idempotent**:
tỷ giá USD/VND 12 ngày, **danh mục VN** (VND, MSA), **danh mục đa tiền** (VND + fx_exchange + AAPL), **nhóm lớp giấy**
(VND, tiền khởi điểm), **quy tắc cảnh báo** (`price_change` MSA). Chạy **chính `demo-seed.ps1` qua docker.exe
(-Engine windows)** hai lần:

| Lần | created | ids | totals |
|---|---|---|---|
| 1 | vn/multi/paper/alert = **true,true,true,true** | vn `fe0921c9…`, multi `47b2ec4d…`, group `a142dd43…` | portfolios 3 · tx 2/3 · groups 1 · rules 1 · fx 12 |
| 2 | **false,false,false,false** | **giữ nguyên** | **giữ nguyên** (3 · 2/3 · 1 · 1 · 12) |

Định giá sau seed (API, as_of 2026-10-19): VN `data_status=ok, base=VND, nav=497.730.000`; đa tiền `ok, base=VND,
nav=300.508.000`. Trên **stack đã seed**: **FX-0 demo-flow 67/67 PASS**, **E1–E9 API 12/12 PASS**.

Bằng chứng: `.evidence/seed-v2-windows.json`, `.evidence/seed-verify.json`, `.evidence/security-v2.json`,
`.evidence/fx8-gap01-matrix.json`, `.evidence/o1-result.json`, `.evidence/qd9-v2-engine.json` (không commit; tái lập
bằng lệnh ở mục 10).

**Tái lập cho TV1:** `cd deploy; $env:IPRM_COMPOSE_EXTRA='compose.v2b5.yaml'; $env:ADMIN_PASSWORD='***';
powershell -File demo-seed.ps1 -Email admin@example.com -ProjectName <project> -Engine windows` (chạy 2 lần để thấy
idempotent). Với CI/WSL: `sh demo-seed.sh -p <project> admin@example.com` (đã có bước 5).

## 5b. SHA đã chạy của từng bộ bằng chứng

| Bộ | Kết quả | Chạy trên mã (commit/tree) |
|---|---|---|
| G1-GAP-01 (vòng này, nguyên văn Leader) | 2/2 Leader chặn cả 2 đường; 35/35 biến thể; 10/10 QA; 8/8 IMPLEMENT; N-02 giữ; ma trận 60 dòng 0 FAIL | `dd267bd` / `0668090` (guard giữ từ `8245eae`; FAIL tiền sửa ghi ở `e2da317`) |
| Bảo mật v2 HTTPS 15/15 | 15/15 PASS | `f0d2c0e` / `cfcaced` (backend image dựng từ cây này; TLS ghim) |
| Seed Windows 2 lần + FX-0 67/67 + E1–E9 12/12 | idempotent; 67/67; 12/12 | `f0d2c0e` / `cfcaced` (backend image dựng từ cây này) |
| O-1 400/400 + quota 429 | 400/400 200, 0×502; 19×200→429 | `a7f96f3` / `f134755` (vòng 1, giữ nguyên) |
| QĐ-9 v2 engine | trung vị 9,058283 s ≤ 20 s | `a7f96f3` / `f134755` (vòng 1, giữ nguyên) |
| CI base | completed/success | `2136d53` (run `46228452573`) |
| CI PR vòng 2 | completed/success | `e2da317` (run `46233590606`) |
| CI PR vòng trước | completed/success | `4c0e5f5` (run `46238155424`) |
| CI PR vòng này | (báo khi xanh) | head `dd267bd` + commit tài liệu |

Vòng này chỉ đổi **fixture** (nguyên văn ca gốc Leader), **không đổi guard** (`ai_guard` giữ nguyên bản vá `chốt
lời|cắt lỗ`); do đó bảo mật/seed/FX-0/E1–E9/O-1/QĐ-9 vẫn hiệu lực, chạy lại khi QA yêu cầu.

## 6. O-1 và QĐ-9 (giữ cho QA chéo)

- **O-1** (stack sạch, stub): **400/400 HTTP 200, 0×502/5xx**; độ trễ 2xx trung vị **2167,74 ms** (mỗi lượt vẫn dựng
  facts pack trước khi tra cache — biên đã biết, ghi ở README). Quota tách riêng: 19×200 → **429 ai_quota_exceeded**.
- **QĐ-9 v2 engine** (1.260 phiên × 500 GD; 3 mã/2 sàn/2 tiền): làm nóng 9,782346 s; 3 lượt 8,758868 / 9,058283 /
  10,365396; **trung vị 9,058283 s ≤ 20 s → PASS**.

## 7. CI, README

- `.github/workflows/ci.yml`: bước tường minh **FX-1…7 engine** và **FX-8 stub** (gap01 + temp + qac2/3) + artifact
  `fx8-gap01-matrix`; FX-0 vẫn ở job `FX-0 · demo-flow 67/67`. **CI fx0 chạy `demo-seed.sh` có bước 5** nên
  `seed-demo-v2` được CI phủ.
- `backend/README.md`: dựng stack, worker/MailHog (`IPRM_SMTP_URL=smtp://mailhog:1025`), report, AI (stub/anthropic,
  quota 20/ngày, cache, guard), giới hạn.

## 8. Manifest SHA-256 (tại head code `f0d2c0e`)

| SHA-256 | Tệp |
|---|---|
| `98bd067b9749a31ce1078ffb7a7db667b4c48e7c9c807c7d9ef90b831118d82e` | `.github/workflows/ci.yml` |
| `16d019df547e471574c52f98c7dc6721fede492df788389abb03ce8c1d468e11` | `backend/app/services/ai_guard.py` |
| `b6d471fa192887c3eccd8057b98bcf8996774b93d261ae41d15649b15cd192eb` | `backend/app/services/reports.py` |
| `543ee21af3b8d239c49df1393b0a309b857c33a437a93eba82012449066e3891` | `backend/app/cli.py` |
| `db0a5050795101a9286a4b0a555a57c64d6ec41231f1a15548146c6e6847651a` | `backend/README.md` |
| `0b962c05bea837892bc9aba53cf057a1ccc5cfc2abc0284275df9b0d86ad91aa` | `backend/tests/test_assistant_fx8_gap01.py` |
| `298b7ecb72507716e7640bcd22cdeb07f9dff513f42b4dbf87bf960162dcbb84` | `backend/tests/test_reports_formula_injection.py` |
| `da1678c8fe350ed2f0ca18033eed7b3b8d641d5bd1bf59ea417b9b942d222836` | `backend/tests/test_security_v2_pg.py` |
| `75672ff2a9c40679f17bd8919c7c73d9e38da48ebd5c579db3b5298d5a425e19` | `deploy/compose.v2b5.yaml` |
| `a868a7078b0926c95e78bedaf6ddb27f27d055885be28bafa1e60b5b62eaceb8` | `deploy/demo-seed.ps1` |
| `bef7658314923241828cedf95029b5f915f48fd9209ca29cdd901261b1263428` | `deploy/demo-seed.sh` |
| `6f1b3a876cd9ad8cc14a31a79edcbebf935aae3ddc34d26ec69e923f13f23fc7` | `deploy/qa/e1-e9-api.ps1` |
| `a5210819bb9f5063f23253dcd9f1a38fe7d7dad7d4eb631938194b3925ea1c0e` | `deploy/qa/o1-load.py` |
| `c55158d9e6ca25922630d863c96e6f148d76749669ea30fc11cb3fe1167b509a` | `deploy/qa/security-v2.py` |
| `2e9efdb58e593931f917edcc2c72c86d2a7e9863beb38e977800aa0d46efc017` | `docs/tv3/v2/qd9_bench.py` |
| `3f76071520f724f99210dfa65a498ee7b15ee2bc38a85bc544c62c1c0a83d886` | `.gitignore` |

## 9. Việc còn lại (cần DO)

1. **CI trên PR head** — chờ xanh đúng SHA (đã chạy toàn bộ test liên quan cục bộ: guard 264 + focused 334 +
   Postgres 65 + security 15, FX-0 67/67, E1–E9 12/12).
2. **Leader-8 gốc** — bộ 8 hiện tại là đối chứng bổ sung IMPLEMENT; thay bằng bộ gốc của Leader khi có.
3. **Anthropic thật** — chờ G1-GAP-01 đạt QA chéo, khóa do Chủ dự án cấp qua môi trường và phê duyệt chi phí.