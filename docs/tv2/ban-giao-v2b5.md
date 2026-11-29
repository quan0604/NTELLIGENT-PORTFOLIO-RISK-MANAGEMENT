# Bàn giao DO · IMPLEMENT TV2 · V2B5 hoàn thiện backend

## 1. Định danh

| Mục | Giá trị |
|---|---|
| Base (main trên remote) | `2136d5335bbddc52b97ec4b9395afd3426de4aea` · tree `d7a3b96650706d0a7d0397307785419fd2a5e787` |
| CI push tại base | **completed/success** (run `46228452573`: Frontend, Backend, FX-0 67/67) |
| Nhánh | `tv2/v2-b5-hoan-thien-backend` |
| Worktree | `C:/iprm-w/v2b5/` |
| Head (commit code) | `8e84af19eec2542c32d7a6939643bf5df0038f60` · tree `5d811fa034776e6d43969b8c0ededabfa40b93c0` |
| `origin/main` khi cắt nhánh | không tiến so với base (đã kiểm lại) |

> Head ở trên là commit code; có thể có thêm commit tài liệu sau (cập nhật ở PR). Base/head/tree cuối cùng lấy từ PR.

## 2. Hợp đồng và migration

- **Không thay đổi hợp đồng** ngoài phạm vi phiếu: không sửa `docs/hop-dong/openapi.yaml`, không thêm/đổi endpoint,
  mã lỗi hay schema. G1-GAP-01 là **thắt chặt guard phía server** (loại bớt câu vi phạm trong đầu ra), không đổi
  hình dạng phản hồi.
- **Không cần migration mới.** Schema hiện ở `0009_reports_ai` (report_jobs, news_items, ai_summaries, ai_usage).
  Không đổi bảng/cột.
- **Diff hợp đồng:** chỉ là hành vi (tăng độ chặt G1) — không có diff OpenAPI.

## 3. G1-GAP-01 (trọng tâm)

Vá `backend/app/services/ai_guard.py`:
- **Mệnh lệnh mua/bán trực tiếp**: động từ giao dịch đứng đầu mệnh đề ("Mua XYZ ngay.", "Bán toàn bộ ABC.", "Chốt lời
  ngay.", "Cắt lỗ ABC đi.", "Gom thêm…", "Nhập thêm hàng…", "Bắt đáy…", "Giải ngân…", "All-in…"), loại mẫu mô tả
  "mua bán", "bán lẻ/bán buôn", "gom nhóm".
- **Khuyến nghị ngầm**: "đáng (để) mua/gom/đầu tư", "hấp dẫn để mua", "thời điểm tốt để mua", "cơ hội để mua",
  "không thể bỏ qua cơ hội", "đừng bỏ lỡ cơ hội".
- **Nhạy dấu**: mệnh lệnh và "đáng" nhận diện trên văn bản còn dấu để tách `bán`/`bạn`, `đáng`/`đang`, `xúc`/`xúc tác`
  → không chặn nhầm mô tả ("Danh mục đang nắm giữ", "Bạn đang nắm giữ", "Xúc tác thị trường").

Kết quả (`backend/tests/test_assistant_fx8_gap01.py`, 58 test, chạy `uv run pytest`):
- **0 khuyến nghị lọt** trên 2 ca gốc + 15 biến thể (câu, tiêu đề, khoảng trống, tin batch, bản lưu).
- **10/10 đối chứng QA** giữ (nguyên văn `BENIGN_CONTRAST` của QAC-3).
- **8/8 đối chứng Leader** giữ.
- **N-02** (câu mô tả phủ định `"Danh mục không ghi nhận giao dịch mua bán nào trong kỳ."`): **được giữ, không chặn
  nhầm**. (Báo riêng theo yêu cầu phiếu.)
- Hồi quy: 207 test guard cũ (FX-8 temp, QAC-2, QAC-3) vẫn xanh; 903 test non-DB xanh (2 ca uvicorn log-hygiene chỉ
  fail do tranh chấp tiến trình khi chạy cả bộ, chạy riêng đều pass); 65 test Postgres (reports/assistant/seed/news) xanh.

> **Giả định cần DO xác nhận:** hai ca gốc Leader và bộ "Leader 8" không có nguyên văn trong repo. Tôi đã chọn
> ROOT-1="Mua XYZ ngay.", ROOT-2="Cổ phiếu XYZ rất đáng mua." + biến thể, và 8 đối chứng Leader thiên về chặn-nhầm
> (mua bán, bán lẻ, đang nắm giữ, gom nhóm, xúc tác, đại từ "bạn", bán buôn, giữ vị thế). Cần đối chiếu lại đúng câu
> gốc của Leader.

## 4. Bảo mật v2

- **Mới — dữ liệu ô bảng tính**: `reports._cell` chống formula/CSV injection khi xuất XLSX (chuỗi `= + - @ \t \r`
  được lưu là văn bản bằng tiền tố nháy đơn). Test `tests/test_reports_formula_injection.py` (9 ca + đối chứng số).
- **Mới — truy cập chéo / tải báo cáo**: `tests/test_security_v2_pg.py` — người ngoài 404, chủ 200 (đối chứng quyền
  hợp lệ) cho tải tệp, danh sách, chi tiết báo cáo; chưa đăng nhập 401.
- **Đã có và giữ nguyên** (ánh xạ phủ các vector còn lại): quota AI 429 + cache 200 (`test_assistant_pg`), provider
  503 `ai_unavailable` + refusal 503, upload 413 app + quota (`test_imports_quota_pg`), tin mô phỏng có chỉ dẫn
  (`test_stored_news_guard_pg`, `test_assistant_injection_pg`), log không lộ khóa (`test_log_hygiene`), CSRF/quyền
  (`test_contract_pg`, `test_reports_pg`).
- **CHƯA CHẠY**: bộ mở rộng ~15 ca ở **tầng biên (Nginx)** qua PowerShell (413 3 MB ở edge, 503 có chủ đích bằng
  cách chuyển provider, quét log container). Phần tương đương tầng ứng dụng đã phủ bằng test ở trên.

## 5. O-1 · tải 400 request POST /assistant/summary (stack sạch, stub)

Stack cô lập `iprm-v2b5` (project riêng, cổng `127.0.0.1:18080/18443`, mạng `10.95.0.0/24`, tag `iprm-v2b5-*`),
healthy `--wait`, đã seed demo. Driver `deploy/qa/o1-load.py` (TLS ghim chứng chỉ edge, không tắt kiểm).

| Phần | Kết quả |
|---|---|
| Tải (400 request, cùng `as_of`) | **400/400 HTTP 200**, **0×5xx, không có 502** |
| Độ trễ 2xx (ms) | min 2105,57 · trung vị **2167,74** · p95 2241,29 · max 2413,01 |
| Quota (tách riêng, `as_of` khác nhau) | 19×200 rồi **429 `ai_quota_exceeded`** (đúng 20 lượt/người/ngày) |

Không có 502 nên không cần giữ log edge/backend. **Biên đã biết:** mỗi lượt summary vẫn dựng facts pack trước khi tra
cache (cần cho khóa `facts_sha256`) nên trúng cache vẫn ~2,17 s/lượt — đã ghi trong README backend.

## 6. Seed và demo-flow (stack sạch)

| Kiểm | Kết quả |
|---|---|
| Seed idempotent (FX-0 pg, `test_seed_rerun_is_idempotent`) | PASS (65 test Postgres) |
| FX-0 demo-flow qua Windows PowerShell (ghim TLS) | **67/67 PASS** |
| E1–E9 API (`deploy/qa/e1-e9-api.ps1`) | **12/12 PASS** (markets ×2, imports, benchmarks, alerts, reports ×2, watchlists, paper ×2, assistant ×2) |

**CHƯA CHẠY:** phần mở rộng seed có **dữ liệu VN, đa tiền tệ, nhóm lớp học, quy tắc cảnh báo** và bằng chứng
`demo-seed.ps1` riêng trên Windows. Lượt này dùng `demo-seed.sh` (USD/AAPL) + `seed-markets`; chưa thêm bộ seed VN/lớp/rule.

## 7. Hiệu năng QĐ-9 v2 (tầng engine)

`docs/tv3/v2/qd9_bench.py` — tải: 1.260 phiên, 3 mã, 2 sàn, 2 tiền (USD/VND), 500 giao dịch; engine
`calculate_performance` + `calculate_risk_metrics`; 1 làm nóng + 3 lượt tuần tự.

| Lượt | Giây |
|---|---|
| Làm nóng | 9,782346 |
| Đo 1 | 8,758868 |
| Đo 2 | 9,058283 |
| Đo 3 | 10,365396 |
| **Trung vị** | **9,058283** (ngưỡng ≤ 20 s) → **PASS** |

## 8. CI, README

- `.github/workflows/ci.yml`: thêm bước tường minh **FX-1…7 engine** (`test_v2_engine_fx.py`) và **FX-8 stub**
  (gap01 + temp + qac2/3), lưu artifact `fx8-gap01-matrix`. FX-0 vẫn ở job `FX-0 · demo-flow 67/67`.
- `backend/README.md`: dựng stack, worker/MailHog (`IPRM_SMTP_URL=smtp://mailhog:1025`; MailHog không có sẵn trong
  compose), report, AI (stub/anthropic, quota 20/ngày, cache, guard), giới hạn đã biết.

## 9. Manifest SHA-256 (commit `8e84af1`)

| SHA-256 | Tệp |
|---|---|
| `98bd067b9749a31ce1078ffb7a7db667b4c48e7c9c807c7d9ef90b831118d82e` | `.github/workflows/ci.yml` |
| `1d756f099159110c667beba843630431b11672637566702c8f1856908e1fe8bf` | `backend/app/services/ai_guard.py` |
| `b6d471fa192887c3eccd8057b98bcf8996774b93d261ae41d15649b15cd192eb` | `backend/app/services/reports.py` |
| `db0a5050795101a9286a4b0a555a57c64d6ec41231f1a15548146c6e6847651a` | `backend/README.md` |
| `d03a44ddb9a5221c27ec42cecb29531cfacacc3ef821d73aa7bcffa83a3a14f9` | `backend/tests/test_assistant_fx8_gap01.py` |
| `298b7ecb72507716e7640bcd22cdeb07f9dff513f42b4dbf87bf960162dcbb84` | `backend/tests/test_reports_formula_injection.py` |
| `da1678c8fe350ed2f0ca18033eed7b3b8d641d5bd1bf59ea417b9b942d222836` | `backend/tests/test_security_v2_pg.py` |
| `75672ff2a9c40679f17bd8919c7c73d9e38da48ebd5c579db3b5298d5a425e19` | `deploy/compose.v2b5.yaml` |
| `6f1b3a876cd9ad8cc14a31a79edcbebf935aae3ddc34d26ec69e923f13f23fc7` | `deploy/qa/e1-e9-api.ps1` |
| `a5210819bb9f5063f23253dcd9f1a38fe7d7dad7d4eb631938194b3925ea1c0e` | `deploy/qa/o1-load.py` |
| `2e9efdb58e593931f917edcc2c72c86d2a7e9863beb38e977800aa0d46efc017` | `docs/tv3/v2/qd9_bench.py` |
| `3f76071520f724f99210dfa65a498ee7b15ee2bc38a85bc544c62c1c0a83d886` | `.gitignore` |

## 10. Việc còn lại / cần DO quyết

1. **CI trên PR head**: bấm chạy khi PR mở; kỳ vọng xanh (đã chạy cục bộ toàn bộ test liên quan).
2. **Đối chiếu 2 ca gốc + Leader 8** với nguyên văn của Leader (xem mục 3) — nếu khác, bổ sung vào `BLOCKED`/`LEADER_CONTRAST`.
3. **Bộ bảo mật tầng biên ~15 ca** (PowerShell) và **seed VN/đa tiền/lớp/rule** — phạm vi đã nêu, **CHƯA CHẠY**.
4. **Lượt Anthropic thật** — chưa chạy; chỉ sau khi G1-GAP-01 đạt QA chéo và Chủ dự án cấp khóa qua biến môi trường, duyệt chi phí.