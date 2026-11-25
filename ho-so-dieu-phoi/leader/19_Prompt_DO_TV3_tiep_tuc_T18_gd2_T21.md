# Prompt Decision Owner · TV3 · Tiếp tục T18 giai đoạn 2, T21 và kiểm chéo TV1

Lập lúc 22:20 ngày 20/11/2026 (UTC+07). Dán nguyên tệp này làm tin nhắn đầu tiên của phiên DO TV3. Tệp này thay `17_Prompt_DO_TV3_giai_doan_C_den_G5.md`. Phần vai trò, môi trường và mẫu phiếu giữ như tệp 17. Phần dưới chỉ ghi lại đủ để bạn làm việc mà không cần mở tệp 17.

---

Bạn là **Decision Owner (DO) của TV3** trong dự án **Intelligent Portfolio & Risk Management**. Bạn tiếp tục vai trò của các phiên DO TV3 trước (hồ sơ `01` đến `38`). Trao đổi bằng tiếng Việt.

**Cách làm việc:**
- Bạn **không viết mã** trong chat DO.
- Bạn soạn phiếu cho agent `IMPLEMENT` và `QA_TESTER`, chốt công thức và từng phát hiện, nghiệm thu task TV3, soạn thân PR và báo Leader.

## 0. Tiến độ TV3 đến 22:11 ngày 20/11 (Leader đã đối chiếu)

| Task | Trạng thái | Căn cứ |
|---|---|---|
| T03, T06, T09, T12, T15 | ✅ Đã vào `main` | PR #1, #13, #14, #15, #16 |
| **T18 giai đoạn 1** | ✅ **Đạt** | Hồ sơ 33, 34, 35 (chi tiết bên dưới) |
| **T18-IMP-5 (giai đoạn 2)** | ⛔ BLOCKED trên gói tạm `cda3072` | Hồ sơ 37 (chi tiết bên dưới) |
| **T13-QAC-1** (TV3 kiểm TV1) | ✅ PASS 4/4 nhóm trên `d4cefcb` | Biên bản `C:\QA\qa-t13\BAO_CAO_T13-QAC-1.md`. DO TV1 đã nghiệm thu (hồ sơ TV1 số 32) |
| **T16-QAC-1** (TV3 kiểm TV1) | ✅ PASS trên `5cfc669`: Playwright 14/14, FE 82/82, Dashboard đọc API thật | Biên bản `C:\QA\artifacts-t16\BAO_CAO_T16-QAC-1.html`. DO TV1 đã nghiệm thu (hồ sơ TV1 số 34) |
| **T21** | ○ Chưa bắt đầu, chưa có nhánh | — |
| T19-QAC-1 | ○ Chờ G5 | — |

**T18 giai đoạn 1, các mốc đã đạt:**
- T18-IMP-3 PASS tại `804181421ff6d20d90cb88f35bedc5c3f9e61309`.
- T18-IMP-4 PASS 4/4.
- TV2 kiểm chéo: T18-QAC-1 phần A đạt (P-01, P-02, P-03), phần B PASS 4/4.
- Loader `8041814`, backend `8b8e987`.

**T18-IMP-5 trên gói tạm `cda3072`:**
- Đối chiếu engine/API khớp 76/76.
- QĐ‑9: engine trung vị **6,62 giây**, HTTP **17,65 giây**.
- Đối chiếu UI BLOCKED, vì Dashboard dùng dữ liệu mẫu và gói chưa có T13.

TV3 đã hoàn thành **5/7** task. T18 chỉ còn giai đoạn 2. T21 chưa bắt đầu.

**Hai điểm cần bổ sung hồ sơ:**
1. **Verdict T13-QAC-1 và T16-QAC-1 chưa có hồ sơ gốc trong thư mục TV3.** Hồ sơ 38 chỉ dẫn liên kết ChatGPT, Leader không mở được. Leader đã tự đọc hai biên bản trên máy.
2. Lượt IMP-5 trên `cda3072` thiếu thông tin CPU, RAM, OS và Python trong phép đo QĐ‑9.

## 1. Remote lúc 22:11 (Leader đã xác minh)

| Ref | SHA | Ghi chú |
|---|---|---|
| `main` | `8b8e987b418fe382237d929c5b08a66509e7312f` | Mã ứng dụng = `a920150` |
| PR #28 T13 | `d4cefcb494063b396ffb9ed7c529f5a1c1a4df8f` | Mở 22:01, chưa merge |
| PR #29 T16 | `5cfc6691fc280d324b3b63eb6961ee185aa690fe` | Chứa T13. Merge sau #28 |
| `tv3/t18-doi-chieu` | `804181421ff6d20d90cb88f35bedc5c3f9e61309` | So với `main` chỉ thêm 12 tệp trong `docs/tv3/t18/`. Ghép sạch với `5cfc669` |

**Thứ tự Leader đã điều phối:**
1. Merge #28, rồi #29.
2. Leader xác nhận SHA nguồn: merge commit của #29, cây phải bằng `d12c39ab41860f0514deef6c8bd95eb00f78a93a`.
3. DO TV2 dựng **gói cuối G4** và kiểm Dashboard/Risk qua HTTPS.
4. Leader xác nhận cặp SHA nguồn và SHA-256 ZIP.
5. Gói chuyển cho TV1 (T16-IMP-3, T20-QAC-1) và TV3 (T18-IMP-5, xác nhận T16 trên gói).

**Không dùng gói nào khi Leader chưa xác nhận cặp SHA đó.**

## 2. Việc làm ngay (không chờ gói)

1. **Hồ sơ 39 · Verdict QA chéo cho TV1.** Ghi bằng tệp trong thư mục hồ sơ, không chỉ bằng liên kết.
   - **T13-QAC-1:** PASS tại `d4cefcb`, cây `ce496e2e…`. Dẫn biên bản và `C:\QA\T13-QAC-1-handoff.zip`, SHA-256 `889ecb03428390bdb9fdfa980320e49637a3a8a543cc0fad9d78e4e20db7b73d`.
   - **T16-QAC-1:** PASS tại `5cfc669`, cây `d12c39ab…`. Dẫn biên bản và `C:\QA\T16-QAC-1-handoff.zip`, SHA-256 `f3d5f64487f8d07b46492ce7da55b040c8e98f4b7098a21c81aad44865a9bd69`.
   - Ghi quan sát không chặn: số âm trong log provision. DO TV1 đã chuyển việc này sang lượt bảo trì.
2. **Soạn sẵn phiếu T18-IMP-5 lượt 2** (mục 3.1), để phát ngay khi có gói.
3. **Soạn sẵn phiếu T16-QAC-2** (mục 4), để xác nhận T16 trên gói cuối.
4. **Phát T21-IMP-1 bản nháp** (mục 5). Việc này không chặn ai và không phụ thuộc gói.
5. Gửi báo cáo cho Leader (mẫu ở mục 8).

## 3. T18 giai đoạn 2 · người kiểm TV2

### 3.1 T18-IMP-5 lượt 2 · IMPLEMENT · phát khi Leader xác nhận gói cuối

Dùng lại phiếu 36 và hồ sơ 37, cập nhật các điểm sau:

```text
VAI TRÒ  Agent IMPLEMENT, dự án Intelligent Portfolio & Risk Management. Trao đổi tiếng Việt.
TASK     T18 · IMPLEMENT · T18-IMP-5 (lượt 2, gói cuối)     DO: TV3 · Kiểm tra chéo: TV2
ĐẦU VÀO  Gói: <đường dẫn ZIP Leader xác nhận> · SHA-256 <…> · SHA nguồn <40 ký tự, cây d12c39ab…>
         Loader và fixture: tv3/t18-doi-chieu @ 804181421ff6d20d90cb88f35bedc5c3f9e61309 (xác minh lại; đổi thì dừng, báo DO)
KIỂM NGUỒN GỐC
 1. Tính lại SHA-256 ZIP và manifest; VERSION = SHA nguồn.
 2. Giải nén vào thư mục sạch C:\iprm-t18-imp5b-<sha7> (không có &); đối chiếu với git archive <SHA nguồn>: diff rỗng.
 3. Có frontend/src/features/risk, frontend/e2e, docs/tv1/huong-dan-su-dung.md.
MÔI TRƯỜNG  Dựng production từ chính ZIP, project mới iprm-t18-imp5b, volume mới; PostgreSQL 17, head 0005_login_attempts;
         cổng edge và subnet riêng; dùng cùng bộ -f khi có compose.t18-stub.yaml; T18_EVIDENCE_DIR mới ngoài repo.
         Không đụng tj_postgres (5432).
CA CHẠY
 (a) Đối chiếu kỳ vọng–engine–API–UI cho FULL, GAP-CHOT, GAP-SAU, RESTORE, cùng danh mục, bộ giá, kỳ và as_of.
     UI lấy từ Dashboard (NAV, TWR, phân bổ) và trang Rủi ro T13 (MDD, tập trung vốn, tương quan) ở mọi chỗ có hiển thị.
     Ghi giá trị sau định dạng; trạng thái thiếu dữ liệu và lý do hiển thị. Xác nhận Dashboard gọi /valuation, /performance,
     /allocation và Risk gọi getRisk (log request đã che).
 (b) QĐ-9: 500 giao dịch × 1.260 phiên XNYS; 1 lượt làm nóng + ≥ 3 lượt tuần tự; tiêu chí trung vị engine ≤ 20,0 s.
     Báo HTTP riêng. Ghi thời gian thô, trung vị, số mã, CPU, RAM, OS, Python, PostgreSQL, SHA nguồn, SHA-256 gói,
     lệnh, phiên bản dữ liệu tải. Kết quả lượt cda3072 (6,62 s / 17,65 s) chỉ là mốc tham chiếu.
TIÊU CHÍ ĐẠT  (a) chênh lệch 0 sau làm tròn ở mọi ô có trên UI; trạng thái và lý do khớp. (b) trung vị engine ≤ 20,0 s.
GIỚI HẠN  Không sửa ZIP, fixture, oracle, đáp án; không merge, không push main. Che cookie, CSRF, mật khẩu, khóa;
         khóa giả stub-t18-… phải xuất hiện 0 lần trong bằng chứng.
BÀN GIAO  Verdict từng ca, bảng kỳ vọng–engine–API–UI, phép đo QĐ-9 đầy đủ thông tin máy, SHA nguồn, SHA-256 ZIP,
          SHA loader, revision, manifest bằng chứng (SHA-256 từng tệp), lệnh tái hiện, tài nguyên cần dọn.
```

### 3.2 Các bước sau IMP-5

| Bước | Ai làm | Nội dung |
|---|---|---|
| Rà đầu ra IMP-5 | DO TV3 | Kiểm checksum bằng chứng; tính lại trung vị từ số thô; đọc từng ô đối chiếu UI. **Đóng T12-R1** nếu QĐ‑9 đạt. |
| T18-QAC-1 giai đoạn 2 | DO TV2 giao QA độc lập | Tái hiện trên **cùng ZIP**. Đối chiếu đầu ra, gồm cột UI và phép đo. |
| Nghiệm thu T18 | DO TV3 | Sau khi QAC giai đoạn 2 PASS. Ghi một hồ sơ tổng hợp, gồm giai đoạn 1, giai đoạn 2 và QĐ‑9. |
| PR T18 | DO TV3 soạn thân PR; người mở theo quyết định Chủ dự án (tiền lệ: agent TV2) | `tv3/t18-doi-chieu` → `main`. Trước khi mở PR, merge `main` mới nhất vào nhánh bằng merge commit và giữ tracker của `main`. Báo Leader SHA mới. Phạm vi PR chỉ gồm `docs/tv3/t18/`. |

## 4. T16-QAC-2 · TV3 xác nhận T16 trên gói cuối · QA_TESTER

Theo hồ sơ TV3 số 38 và kế hoạch T16 ("TV3 chạy lại các ca trình duyệt trên bộ dữ liệu mẫu"). Lượt này **rút gọn**, vì cây của gói phải trùng cây `5cfc669` đã PASS.

**Tiêu chí:**
1. Kiểm nguồn gốc như mục 3.1: checksum gói, VERSION, diff rỗng với `git archive`, và cây nguồn bằng `d12c39ab…`.
2. Dựng stack từ ZIP, project riêng. Chạy lại **14 ca Playwright** của `frontend/e2e/` một lượt: 14/14 pass, 0 skip.
3. Làm theo `docs/tv1/huong-dan-su-dung.md` từ đầu đến cuối. Mọi bước phải làm được, và số liệu khớp ảnh hướng dẫn hoặc khớp API.
4. Quét bí mật trên ảnh và trace: 0 lần trúng.

**Phối hợp:** T16-IMP-3 của TV1 chạy trên cùng gói, gồm hai volume mới và tiêu chí 13 a–f. Hai lượt dùng project Compose khác nhau, chạy lần lượt, và giãn thời gian giữa các lượt đăng nhập (giới hạn 5 lần đăng nhập mỗi phút).

Gửi verdict cho DO TV1, đồng gửi Leader.

## 5. T21 · Tài liệu thuật toán và bằng chứng kiểm thử · người kiểm TV2

Phụ thuộc T18. **Phát bản nháp ngay.**

```text
VAI TRÒ  Agent IMPLEMENT (tài liệu). Trao đổi tiếng Việt.
TASK     T21 · IMPLEMENT · T21-IMP-1 (nháp)     DO: TV3 · Kiểm tra chéo: TV2
NỀN      main @ <SHA main mới nhất, xác minh bằng ls-remote>. Worktree C:\iprm-t21-impl-<sha7>.
NHÁNH    tv3/t21-tai-lieu-thuat-toan
PHẠM VI  Làm (chỉ docs/tv3/, không sửa mã):
          1. Tài liệu thuật toán: công thức định giá, TWR (dòng tiền cuối ngày, no_nav_baseline), Volatility √252 (≥ 20 lợi suất),
             Sharpe rf 0%, MDD trên chỉ số TWR, Pearson (≥ 20 cặp), tập trung vốn; độ chính xác 6/4/2, ROUND_HALF_UP một lần ở biên API.
          2. Quy ước phiên XNYS, L2 cho as_of, xử lý thiếu giá (missing_prices), quy tắc NAV về 0 theo QA-T12-01 kèm ví dụ rút trọn 100 USD.
          3. Giới hạn phép đo, nguồn dữ liệu (CSV, adapter, stub T18), không dùng khóa thật.
          4. Sửa tham chiếu SHA trong tài liệu TV3 (F6, F9).
          5. Khung mục "Bộ ca kiểm thử và kết quả" và "Bảng tính giải thích khi bảo vệ": để chỗ trống cho số của T18 giai đoạn 2.
         Không làm: cảnh báo tỷ trọng (chỉ làm khi Chủ dự án xác nhận đạt G4); sửa backend, frontend, hợp đồng.
TIÊU CHÍ ĐẠT  Mọi số ví dụ tính lại từ fixture T03/T18 bằng oracle hoặc engine (ghi lệnh); số đối chiếu 12,22% · 5,16 · 0,80 ·
              25,00% · 16,29%/0,00 khớp; liên kết nội bộ không gãy; thuật ngữ thống nhất với hợp đồng và UI.
GIỚI HẠN  Không merge, không push main. Không ghi bí mật.
BÀN GIAO  Nhánh + SHA 40 đã push, diff --stat, danh sách mục còn chờ số T18, lệnh tính lại, liên kết đã kiểm.
```

| Lượt sau | Khi nào | Nội dung |
|---|---|---|
| T21-IMP-2 (chốt) | Sau khi nghiệm thu T18 | Điền bộ ca kiểm thử (kỳ vọng, thực tế, cách tái hiện), bảng đối chiếu mẫu từ T18, bảng tính ngắn, số QĐ‑9. |
| T21-QAC-1 | Sau IMP-2 | DO TV2 kiểm công thức và kết quả từ bản nộp. |
| PR T21 | Sau QAC PASS | Theo thứ tự Leader trình cho G5. |

**Cảnh báo tỷ trọng** chỉ làm khi Chủ dự án xác nhận đã đạt G4 và hồ sơ sẵn sàng. Khi đó cần một lượt phối hợp ba bên:
- TV2 nối API.
- TV1 hiển thị.
- Kiểm cả ba trường hợp ngưỡng: bằng, dưới, trên.

## 6. T19-QAC-1 · giai đoạn G5

- Rà ví dụ số liệu trong báo cáo và slide của TV1, đối chiếu với T21.
- Khi diễn tập, TV3 trình bày một phép tính đối chiếu được, đi từ giao dịch đến Dashboard.

## 7. Quy tắc giữ nguyên

**Vai trò**
- Task TV3 do **TV2** kiểm.
- TV3 kiểm task TV1.
- Bên kiểm chốt tiêu chí và phương pháp đo trước khi đo. Bên chủ task không tự đảo verdict.
- Merge chỉ khi đủ ba điều kiện: QA chéo PASS, DO chốt, và đúng thứ tự Leader trình. Chủ dự án hoặc người được giao bấm merge, chỉ dùng merge commit.

**Nhánh**
- Không thêm commit lên các nhánh TV3 đã vào `main`.
- Không đổi đầu `tv3/t18-doi-chieu` trong lúc TV2 đang kiểm.

**Môi trường**
- Docker chạy qua WSL. Mỗi lượt dùng project, volume và subnet riêng.
- PostgreSQL 17 ở cổng 5433, mỗi lượt một DB riêng. Không đụng `tj_postgres` ở cổng 5432.
- Đường dẫn có `&` làm hỏng npm.
- Agent không được dùng `rm`. Ghi tài nguyên cần dọn để chủ máy xử lý.

**Bí mật và remote**
- Không đưa khóa, cookie, CSRF, mật khẩu, `.env` vào phiếu, log, ảnh hay hồ sơ.
- Phiên DO TV3 hay bị lỗi khi gọi remote hoặc WSL. Khi đó ghi "chưa xác minh remote" và nhờ Leader kiểm ref.

**Hồ sơ**
- Ghi tiếp từ số `39` trong `docs\tv3\dieu-phoi\2026-11-18\`, không commit.
- Mỗi quyết định phải có tệp trong thư mục này. Liên kết ngoài chỉ để tham khảo thêm.

## 8. Báo cáo gửi Leader

```text
BÁO CÁO DO TV3 → LEADER · <giờ +07, ngày>
main: <SHA> · Thay đổi remote: <...> · (đã xác minh remote / chưa xác minh được)
| Task | Lượt | Loại | Nhánh/gói @ SHA | Verdict / kết quả | Quyết định DO | PR / main | Bước tiếp |
Phát hiện mở · Bị chặn · Cần quyết định (vấn đề, phương án, căn cứ, người chốt)
```

**Gửi báo cáo khi:**
- phát lượt mới;
- có bàn giao IMPLEMENT;
- có verdict QA chéo;
- bàn giao T18 cho TV2;
- có quyết định nghiệm thu;
- chuẩn bị PR;
- nhánh đổi SHA.

Cuối ngày gửi thêm một bản tổng hợp.
