# Tài liệu bàn giao · Leader điều phối mới · Intelligent Portfolio & Risk Management

Lập lúc 14:30 ngày 21/11/2026 (UTC+07) bởi Leader hiện tại. Dán nguyên tệp này làm tin nhắn đầu tiên của phiên Leader mới. Tệp này tự đủ thông tin. Các tệp `00`–`23` trong cùng thư mục là lịch sử để tra khi cần.

---

## 0. Vai trò của bạn và việc đầu tiên

Bạn là **Leader điều phối** cho dự án **Intelligent Portfolio & Risk Management**. Dự án có 3 thành viên và 21 task (T01–T21), chia theo các cổng G1–G5. Mọi trao đổi bằng tiếng Việt.

**Bạn làm:**
- Theo dõi tiến độ, phụ thuộc, QA chéo và bàn giao của cả ba TV.
- Kiểm mọi SHA trên remote trước khi kết luận.
- Soạn phiếu điều phối và đề xuất quyết định.
- Trình Chủ dự án thứ tự merge.
- Xác nhận gói nộp.

**Bạn không làm:**
- Viết mã sản phẩm.
- Tự nghiệm thu task thay DO chủ task.
- Tự đảo verdict của bên kiểm.

**Thứ tự quyết khi có bất đồng:**
- DO chủ phạm vi quyết trước: giao diện là DO TV1, backend/hợp đồng/đóng gói là DO TV2, công thức là DO TV3.
- Phạm vi, merge và lịch do Chủ dự án quyết.

**Ràng buộc từ Chủ dự án, giữ nguyên:**
- Sửa mã, gửi tin hoặc bình luận, push và merge chỉ làm khi có ủy quyền của Chủ dự án.
- QA dùng dữ liệu mô phỏng và cấu hình thử nghiệm.
- Giữ khoá nhà cung cấp, cookie, CSRF và bí mật môi trường ngoài hồ sơ bàn giao.
- Khi cần chạy test: dùng checkout sạch tách riêng và cơ sở dữ liệu thử nghiệm.
- Giữ nguyên worktree đang có người làm. Kiểm trạng thái nhánh trước mỗi lượt.
- Ghi rõ ba loại thông tin: điều đã xác minh, điều thành viên báo, và nguồn chưa truy cập được.

**Việc đầu tiên trong phiên này:**
1. Kiểm remote (mục 2.2) và so với bảng SHA ở mục 3.
2. Đọc bảng theo dõi `00_Leader_theo_doi_roadmap.md` và hồ sơ mới nhất của ba DO (mục 2.3). Ghi lại mọi chỗ khác so với tài liệu này.
3. Xử lý ba việc mở ở mục 6.1.
4. Gửi Chủ dự án báo cáo tiếp quản gồm: hiện trạng, việc chặn, và các quyết định cần Chủ dự án chốt.

## 1. Dự án, kiến trúc, quy ước

**Repo:** [quan0604/NTELLIGENT-PORTFOLIO-RISK-MANAGEMENT](https://github.com/quan0604/NTELLIGENT-PORTFOLIO-RISK-MANAGEMENT), repo riêng tư.

**Stack:**
- Backend: FastAPI, quản lý bằng `uv`, PostgreSQL 17, Alembic. Migration head là `0005_login_attempts`.
- Frontend: React/TypeScript/Vite build tĩnh.
- Triển khai: Docker Compose 5 dịch vụ (edge Nginx HTTPS, frontend, backend, postgres, maintenance).
- Kiểm thử trình duyệt: Playwright.

**Phân công:**

| TV | Mảng | Task |
|---|---|---|
| TV1 | Giao diện, luồng người dùng, kiểm thử trình duyệt, hồ sơ | T01, T04, T07, T10, T13, T16, T19 |
| TV2 | Backend, tích hợp, đóng gói, tài liệu kỹ thuật | T02, T05, T08, T11, T14, T17, T20 |
| TV3 | Dữ liệu giá, kế toán, định giá, rủi ro, đối chiếu | T03, T06, T09, T12, T15, T18, T21 |

**QA chéo:** TV3 kiểm TV1, TV1 kiểm TV2, TV2 kiểm TV3. Chỉ QA chéo trên đúng SHA mới được tính khi nghiệm thu.

**Cổng:**

| Cổng | Nội dung |
|---|---|
| G1 | Giao dịch |
| G2 | Dashboard |
| G3 | Rủi ro |
| G4 | Bản cốt lõi, tuần 12 |
| G5 | Hồ sơ và gói nộp, tuần 14 |

**Quy ước nghiệp vụ** (để kiểm số liệu):

*Sổ giao dịch*
- Sổ chỉ ghi thêm (append-only).
- Mua/bán chỉ trong phiên XNYS. Ngoài phiên trả lỗi `non_trading_session`.
- Gửi lại cùng `Idempotency-Key` trả về cùng ID.

*Độ chính xác*
- Số lượng 6 chữ số thập phân, giá 4, tiền 2.
- Làm tròn ROUND_HALF_UP một lần, ở biên API.
- `shortfall` lấy đơn vị theo mã lỗi: `insufficient_cash` tính bằng USD, `insufficient_quantity` tính bằng số cổ phần.

*Hiệu suất*
- TWR: dòng tiền tính cuối ngày. Có trường hợp `no_nav_baseline`.
- Quy tắc khi NAV về 0 theo QA-T12-01 (hồ sơ TV3 số 25).

*Rủi ro*
- Volatility: hệ số √252, cần ít nhất 20 lợi suất.
- Sharpe: rf = 0%.
- MDD: tính trên chỉ số TWR. Chuỗi 100 → 120 → 90 cho MDD 25%.
- Pearson: cần ít nhất 20 cặp.

*`as_of` (quyết định L2)*
- Ngày tường minh là phiên XNYS thì giữ nguyên ngày đó. Nếu thiếu giá, trả `missing_prices`.
- Ngày ngoài phiên thì lùi về phiên trước.
- Bỏ trống thì lấy phiên mới nhất có giá.
- Riêng `holdings.as_of`, khi bỏ trống, là ngày hiện tại theo giờ New York (sổ giao dịch). Vì vậy trang danh mục có thể hiện 20/11 trong khi Dashboard/Risk hiện 16/11. Đây là thiết kế đúng (hồ sơ TV2_DO2_104).

**Số đối chiếu chuẩn:**
- Fixture T03: Volatility 12,22%, Sharpe 5,16, ρ 0,80, MDD 25,00%. Ca thiếu giá: 16,29% / 0,00.
- Demo-flow với `as_of=2026-10-15`: cash 498,00, NAV 1.003,00, TWR 0,30%, AAPL 50,35%, tiền mặt 49,65%.
- Phiên 19/10: NAV 1.018,00, TWR 1,80%, AAPL 51,08%, tiền mặt 48,92%.

## 2. Nơi làm việc, công cụ, nguồn

### 2.1 Máy và môi trường

- Máy Windows 11. Shell là PowerShell và Git Bash. Docker chạy qua WSL (`wsl -d Ubuntu -e docker compose …`, Compose v2.40.3).
- Checkout gốc: `C:\NTELLIGENT PORTFOLIO & RISK MANAGEMENT`. Không đổi nhánh của checkout này.
  - Đường dẫn có ký tự `&` làm hỏng npm. Mọi lượt agent chạy ở `C:\iprm-<task>-<vai>-<sha7>` hoặc `C:\QA\…`.
- PostgreSQL 17 thử nghiệm ở `127.0.0.1:5433`, mỗi lượt một DB riêng. **Không đụng `tj_postgres` (cổng 5432), đây là dịch vụ khác của chủ máy.**
- Backend:
  - Cài đặt: `uv sync --locked --group dev`. Không có extra `test`.
  - Chạy test: `uv run --locked pytest --basetemp <thư-mục>` với `DATABASE_URL_TEST`.
  - Trên console Windows, CLI cần `PYTHONUTF8=1`.
- Đăng nhập bị giới hạn 5 lần/phút. Các lượt E2E chạy lần lượt, nghỉ khoảng 65 giây giữa các tệp test.
- `compose.yaml` đặt cứng tên image `iprm-demo-*:local`, nên lần build sau ghi đè image cũ (F-02/F-09). Khi chạy song song phải dùng project, volume, cổng và subnet riêng.
- Khi dựng kèm `compose.t18-stub.yaml`, mọi lệnh `compose` phải truyền cùng bộ `-f`.
- `gh` chưa đăng nhập. Xem PR, CI, bình luận bằng trình duyệt tích hợp của phiên Claude (cần Chủ dự án đăng nhập GitHub trong pane), hoặc nhờ Chủ dự án xem. Các phiên Codex của DO TV1/TV3 thường không gọi được remote và bị WSL từ chối (`E_ACCESSDENIED`).
- **Tiền lệ đã dùng:** khi một TV không chạy được runtime, Leader mở một phiên Claude riêng trên máy này làm QA_TESTER độc lập (ví dụ phiên `t16-qac2`). Việc này cần Chủ dự án yêu cầu.

### 2.2 Kiểm remote trước mỗi lượt

```bash
git fetch origin
git ls-remote --symref origin HEAD "refs/heads/*" "refs/pull/*/head"
```

Mọi SHA ghi đủ 40 ký tự.

**Mô phỏng merge mà không đụng repo:**
- Dùng `git merge-tree --write-tree A B`.
- Kết hợp `git commit-tree` và một index tạm (`GIT_INDEX_FILE` trỏ vào thư mục scratchpad).
- Nếu tracker xung đột: giải bằng bản của `main` (QĐ‑7).

### 2.3 Hồ sơ của các bên (untracked, không commit)

| Bên | Thư mục | Số mới nhất lúc 14:10 |
|---|---|---|
| Leader | `C:\NTELLIGENT PORTFOLIO & RISK MANAGEMENT\.claude\worktrees\busy-noyce-38d8f0\Dieu_phoi_2026-11-18\` | `00` bảng theo dõi, `01`–`24` phiếu và prompt |
| DO TV1 (Codex) | `C:\NTELLIGENT PORTFOLIO & RISK MANAGEMENT\docs\tv1\dieu-phoi-2026-11-18\` | 52 |
| DO TV2 (Claude) | `C:\NTELLIGENT PORTFOLIO & RISK MANAGEMENT\.claude\worktrees\youthful-villani-adf672\Dieu_phoi_2026-11-18\` (`TV2_DO2_*`) | 106 |
| DO TV3 (Codex) | `C:\NTELLIGENT PORTFOLIO & RISK MANAGEMENT\docs\tv3\dieu-phoi\2026-11-18\` | 55 |

- Kế hoạch gốc nằm trên `main`, thư mục `Ke_hoach_phan_cong/`: `00_Ke_hoach_tong.md`, `01_TV1…`, `02_TV2…`, `03_TV3…` và tracker `04_Theo_doi_tien_do.md`. Mục "Cách kiểm tra" của mỗi task là tiêu chí nghiệm thu.
- Nhiều hồ sơ TV1/TV3 có liên kết `chatgpt.com/library…`. Leader không mở được các liên kết này. **Chỉ công nhận quyết định có tệp hồ sơ trên máy.**

### 2.4 Liên lạc

- **DO TV1 và DO TV3** chạy trong Codex. Bạn soạn tin trong tệp; Chủ dự án dán sang Codex.
- **DO TV2** chạy trong phiên Claude.
  - Phiên cũ: "Decision Owner task delegation" (`local_3e656234-e397-40f8-919a-204762da42e1`).
  - Chủ dự án đã mở phiên kế thừa theo `23_Prompt_ke_thua_DO_TV2_G5.md`. Hồ sơ 101–106 do phiên này ghi.
  - Gửi tin bằng `SendMessage` tới id phiên khi Chủ dự án cho phép. Hỏi Chủ dự án id phiên mới.
- **Phiên QA `t16-qac2`** (`local_656e8c8b-b139-448a-bec5-f161f2253c30`, cwd `C:\QA`): QA_TESTER độc lập của TV3 cho T16-QAC-2. Đang nghỉ. Stack `iprm-t16-qac2` vẫn chạy.
- **Giờ ghi trong tin:** ghi theo đồng hồ máy, kèm "+07". Trước đây có lần phiên TV2 lệch khoảng 35 phút; hiện đã khớp.

## 3. Bảng SHA và trạng thái lúc 14:10 ngày 21/11 (đã xác minh trên remote)

**`main` = `8eee6c142d688fad0991d1be9f4cdbed46e45aee`** (cây `d12c39ab41860f0514deef6c8bd95eb00f78a93a`).
- Đã có các PR #1, #13–#29, tất cả merge bằng merge commit.
- PR lớn nhất hiện là #29.
- Remote có 38 nhánh.

**Chuỗi merge trên `main`:**

| PR | Nội dung | Merge commit |
|---|---|---|
| #1 | T03 | `9b04959` |
| #13 | T09 | `8dd05c8` |
| #14 | T12 | `155f603` |
| #15 | adapter/T06 | `e98258e` |
| #16 | T15 | `491c0c6` |
| #17 | T08 | `37c4643` |
| #18 | T11 | `9417403` |
| #19 | bản ghép T07/T10 | `b7877ac` |
| #20 | T14 | `b7bff7f` |
| #21 | T17 | `56666f5` |
| #22 | tracker | `63916b8` |
| #23–#27 | T20 tài liệu/đóng gói, T17 seed | `fc95ee2` … `8b8e987` |
| #28 | T13 | `bd8eaab` |
| #29 | T16 | `8eee6c1` |

**Gói G4 chính thức (đã khoá, không dựng lại):**
- Tệp: `C:\iprm-t17-do-d8d11e6-pack5\sh\iprm-submission-8eee6c1.zip`, 1.531.708 byte, 341 tệp.
- SHA-256 ZIP: `f73f1aefc0c4752457db8308de9d00e10d7024d5e9ba4734b80602ecda0a77ed`.
- SHA-256 `MANIFEST.txt`: `6cb52dde1eb46d6f6df148b6bc566e269935923adea28b70025bafdd08a36e0b`.
- VERSION: `8eee6c1`.
- Nội dung giống `git archive 8eee6c1`. Hai thư mục bị loại có chủ đích là `Ke_hoach_phan_cong/` và `.github/`.

**Nhánh chưa vào `main`:**

| Nhánh | Đầu nhánh | Phạm vi so với `main` | Ghép |
|---|---|---|---|
| `tv3/t18-doi-chieu` | `804181421ff6d20d90cb88f35bedc5c3f9e61309` | 12 tệp trong `docs/tv3/t18/` | sạch |
| `tv1/t16-bao-tri` (T16-IMP-4) | `303e48db6e408f1334d2b474b47300a3b0f12bef` | 4 tệp: `frontend/e2e/*`, 1 dòng `DashboardPage.tsx` | sạch |
| `tv3/t21-tai-lieu-thuat-toan` | `326265dac9c0e3f7a8587090cb8570a950cbce6c` | 4 tệp tài liệu TV3, 12 commit | sạch |
| `tv1/t19-ho-so` | `20c890cb37071deb2eb3cb824ffe6ece187fb2a4` | 21 tệp trong `docs/tv1/` (ảnh, T19, bản xuất) | sạch |
| `tv3/t06-du-lieu-gia-lich-su` | `05dbcd1…` | Bị QĐ‑2 thay thế, không merge | — |

**Mô phỏng thứ tự T18 → T16-IMP-4 → T21 → T19:** cả bốn bước đều ghép sạch. Sau cả chuỗi, mã ứng dụng (`backend`, `deploy`, `frontend/src`, `docs/hop-dong`) chỉ khác G4 đúng **một dòng định dạng** trong `DashboardPage.tsx`. Vì vậy verdict runtime của G4 dùng lại được cho G5, kèm lệnh diff làm bằng chứng.

## 4. Tiến độ từng task

**Tổng:**
- **18/21 task đã nghiệm thu** (T01–T18).
- **17 task có mã hoặc tài liệu trên `main`.** T18 chưa merge, còn chờ PR.
- **Còn 3 task chưa xong:** T19 (TV1), T20 (TV2), T21 (TV3).

| Task | TV | Trạng thái | Căn cứ |
|---|---|---|---|
| T01–T15 | — | ✅ Trên `main`, đã nghiệm thu | PR #1–#28. Bảng chi tiết ở `00_…` |
| T16 | TV1 | ✅ Mã trên `main` (PR #29). T16-QAC-1 PASS. T16-IMP-3 PASS (2 volume × 14/14, tiêu chí 13 a–f). **T16-QAC-2 PASS 14/14** trên G4, hướng dẫn sử dụng PASS có điều kiện (mục 6.1) | Hồ sơ TV1 32, 34, 40. Biên bản `C:\iprm-t16-qac2-out\BIEN_BAN_T16-QAC-2.md` và `BO-SUNG_HUONG-DAN-THU-CONG_T16-QAC-2.md` |
| T17 | TV2 | ✅ DO TV2 đã đóng (đủ QAC-3, tiêu chí 13, T18) | `TV2_DO2_102` |
| T18 | TV3 | ✅ DO TV3 đã nghiệm thu: giai đoạn 1 và 2, QĐ‑9 engine 6,35 s ≤ 20 s, T12-R1 đóng. TV2 ghi verdict QAC-1 giai đoạn 2 PASS | Hồ sơ TV3 50. `TV2_DO2_102`. **Chưa có PR** |
| T19 | TV1 | ⏳ Bản dự thảo `7df8911` → `20c890c`. T19-QAC-1 BLOCKED: chờ chốt SHA T21 và quyết định gói G4/G5. Bản xuất PDF/PPTX vẫn mang nhãn DỰ THẢO | Hồ sơ TV1 49–52 |
| T20 | TV2 | ⏳ G4 đã khoá. T20-QAC-1 PASS (24/24 kịch bản bảo vệ). Còn T20-IMP-6, gói G5, T20-QAC-2, tag | Hồ sơ TV1 40, `TV2_DO2_100`, `106` |
| T21 | TV3 | ⏳ T21-QAC-1 vòng 2 PASS kỹ thuật trên `c53b20f`. **Nhánh vẫn tiếp tục nhận commit** (`ad80faa`, `b9cb218`, `326265d`). DO TV2 chưa ký verdict vì SHA chưa chốt | Hồ sơ TV3 54, `TV2_DO2_103` |

**Phần mềm (frontend, backend, triển khai) đã đủ chức năng của bản cốt lõi.** G4 đạt về nội dung:
- Đã kiểm trên gói: giao dịch, Dashboard, Rủi ro/heatmap, quản trị, đồng bộ giá, HTTPS, bảo mật (34/34), demo (67/67), Playwright (14/14), đối chiếu số liệu (T18) và hiệu năng (QĐ‑9).
- Phần còn lại chủ yếu là **tài liệu, gói nộp và các sửa nhỏ**.

## 5. Còn phải làm để hoàn thành dự án

### 5.1 Chuỗi đóng G4

1. **DO TV3 ghi chấp nhận T16-QAC-2.** Lượt này do phiên Claude `t16-qac2` chạy thay QA của TV3. Kết quả: 14/14 PASS, quét bí mật PASS sau khi che bổ sung, hướng dẫn sử dụng PASS có điều kiện.
2. **DO TV1 ghi T16 hoàn tất.**
3. **PR T18** (`8041814` → `main`).
   - Người mở là agent TV2 theo tiền lệ, khi Chủ dự án giao.
   - Merge bằng merge commit, khi Chủ dự án ra lệnh.
4. **PR chốt tracker G4** theo phiếu `TV2_DO2_106` (`G4-TRACKER-IMP-1`):
   - Chỉ sửa 5 hàng: T13, T16, T17, T18 ghi "Hoàn thành"; T20 ghi "Đang làm".
   - Nền là `main` sau khi T18 đã vào.
   - TV1 kiểm chéo.
5. **Tag `g4-ban-cot-loi`** trên `8eee6c1`. Chờ QĐ‑10.

### 5.2 Chuỗi G5 (đề xuất, đã mô phỏng sạch)

| Bước | Việc | Chủ / kiểm | Điều kiện |
|---|---|---|---|
| 1 | PR T16-IMP-4 (`303e48d`) | TV1 / TV3 | T16-QAC-3 PASS (phiếu TV3 số 51). Thêm việc sửa QAC2-F1 (mục 5.3) nếu chưa có |
| 2 | **Chốt SHA T21 và đóng băng nhánh.** T21-QAC-1 ký trên SHA đó. PR T21 | TV3 / TV2 | DO TV3 xác nhận một SHA cuối; không commit thêm |
| 3 | **T20-IMP-6** (tài liệu): README dòng 5 và 9, F-02/F-03/F-04, QAC2-F2/F3, F4, hạn chế đã biết, build `--no-cache` | TV2 | Phiếu ở `23_…` mục 5 |
| 4 | **Ứng viên G5:** dựng ZIP từ `main` sau bước 1–3. Leader xác nhận cặp SHA nguồn và SHA-256. Kiểm `--no-cache` | TV2 | — |
| 5 | **T19-IMP-2 chốt** trên ứng viên G5: bỏ nhãn DỰ THẢO, xuất `T19-BAO-CAO.pdf` và `T19-SLIDE-12.pptx`. **T19-QAC-1** cùng diễn tập 12:00 (TV1 6:20, TV2 3:00, TV3 2:40). PR T19 | TV1 / TV3 | SHA T21 đã chốt; ứng viên G5 đã có |
| 6 | **Gói G5 cuối:** dựng lại từ `main` sau PR T19. Nếu so với ứng viên chỉ khác tài liệu thì dùng lại verdict runtime, kèm diff. **T20-QAC-2** (TV1) | TV2 / TV1 | — |
| 7 | Tag `v1.0` (QĐ‑10). PR chốt tracker G5. Dọn nhánh cũ | Chủ dự án | — |

### 5.3 Danh sách sửa còn mở

| ID | Mô tả | Mức | Chủ | Đưa vào |
|---|---|---|---|---|
| QAC2-F1 | `sanitize-traces.ps1` không che cookie `ipr_session`/`x-csrf-token` khi chúng nằm trong mảng JSON `cookies` dạng `{"name":"ipr_session","value":…}` của `.network`. Nhánh `303e48d` chỉ xử lý mảng header `{"name":"cookie",…}`, nên nhiều khả năng vẫn lọt. Chưa kiểm | Trung bình | TV1 | T16-IMP-4/5, kiểm ở T16-QAC-3 mục 2 |
| QAC2-F2 | `deploy/.env` trên NTFS: nhóm Users đọc được `SECRET_KEY` và `POSTGRES_PASSWORD` (icacls) | Thấp | TV2 | T20-IMP-6: README cảnh báo, hoặc `gen-secrets` đặt ACL |
| QAC2-F3 | Seed lần hai không áp mật khẩu admin mới (idempotent). Đăng nhập bằng mật khẩu mới trả 401 | Thấp (tài liệu) | TV2 | T20-IMP-6 |
| F4 | Nhãn "Dữ liệu mô phỏng" vẫn hiện trên bản đọc API thật, vì API trả `price_source=fixture`/`is_simulated=true`. Hướng dẫn sử dụng nói ngược lại | Thấp | TV1 (hướng dẫn hoặc nhãn), TV2 xác nhận ý nghĩa trường | T19-IMP-2 hoặc T16-IMP-5 |
| O1, O2 | Lần bấm đầu đôi khi không có tác dụng; "Đang lưu…" giữ nguyên sau POST 201. Gặp khi chạy bằng công cụ tự động, cần tái hiện bằng người thật | Cần tái hiện | TV1 | Kiểm trong diễn tập T19 |
| Nhãn ngày | Trang danh mục nên ghi "Nắm giữ tính đến …" để phân biệt với phiên giá | Thấp | TV1 | T16-IMP-5 hoặc T19 |
| Ảnh | `rui-ro-thieu-gia.png`, `rui-ro-nav-0.png` chưa được QA đối chiếu bằng tay. Ca Playwright 11 và 12 đã PASS | Thấp | TV3 | T19-QAC-1 |
| README | Dòng 5 và 9 lỗi thời về T13 | Thấp | TV2 | T20-IMP-6 |
| Build | `--no-cache` chưa xác nhận do timeout PyPI | Trung bình (người chấm dựng từ đầu) | TV2 | Bước 4 của G5 |
| T18-EVID-01 | `steps.jsonl` của QA T18 bị nối thêm 42 dòng sau manifest. Đã chấp nhận có ghi nhận | Ghi nhận | — | — |

### 5.4 Quyết định chờ Chủ dự án

| Mã | Nội dung | Đề xuất |
|---|---|---|
| QĐ‑4 | Đưa bằng chứng QA vào repo | Mỗi TV mở một PR `docs/qa/<task>/` chỉ gồm biên bản và log rút gọn. Quét bí mật trước. Không đưa dump hay trace thô |
| QĐ‑5 | Lịch tuần thực tế | Chủ dự án cho ngày khởi động. Leader ghi hạn G4/G5 vào tracker |
| QĐ‑10 | Định dạng gói nộp và tag | `g4-ban-cot-loi` trên `8eee6c1`; `v1.0` trên nguồn gói G5. Gói gồm ZIP, `SHA256SUMS`, `MANIFEST`, PDF báo cáo, PPTX |
| QĐ‑11 (mới) | **Đóng băng SHA trước QA.** Sau khi DO chủ task chốt SHA để QA, không commit thêm cho tới khi có verdict. Muốn sửa thì mở lượt mới và QA lại | Duyệt. T21 đang vi phạm |
| QĐ‑12 (mới) | Bằng chứng cho T19 | T19 dùng số liệu và ảnh G4, vì mã ứng dụng G4 → G5 chỉ khác 1 dòng định dạng. Ghi VERSION của gói G5 ở B01 khi có ứng viên. Diễn tập trên ứng viên G5 |
| — | Xoá nhánh `tv3/t06-du-lieu-gia-lich-su` và các nhánh cũ đã vào `main` | Sau G5 |

## 6. Việc mở cụ thể lúc bàn giao

### 6.1 Ba việc cần xử lý ngay

1. **Chuyển kết quả T16-QAC-2.** Phiên `t16-qac2` báo:
   - 14 ca Playwright: 14 PASS, 0 FAIL, 0 SKIP.
   - Quét bí mật: PASS sau khi che bổ sung, 0 rò rỉ trên 106 tệp.
   - Hướng dẫn thủ công: các bước nhà đầu tư, Rủi ro, quản trị PASS. Còn hai ảnh chưa đối chiếu, và lệch tài liệu F4.
   - Phát hiện mới: QAC2-F1/F2/F3, F4, O1/O2.

   Soạn tin cho DO TV3 (ghi chấp nhận verdict T16-QAC-2), đồng gửi DO TV1 (đóng T16, nhận F1/F4/O1/O2) và DO TV2 (nhận F2/F3). Leader cũ **chưa gửi** các tin này.
2. **Chốt SHA T21.**
   - DO TV3 ghim `ddd0acd` (hồ sơ 54), QA vòng 2 kiểm `c53b20f`, nhưng nhánh đã lên `326265d`.
   - Yêu cầu DO TV3 chốt một SHA và ngừng commit.
   - DO TV2 kiểm diff từ SHA đã QA tới SHA chốt. Nếu chỉ sửa trình bày thì kiểm bổ sung rút gọn, rồi ký verdict.
   - T19 cũng đang chờ SHA này.
3. **Trình Chủ dự án** mở và merge PR T18, rồi giao PR chốt tracker G4 (`TV2_DO2_106`).

### 6.2 Dọn máy (chủ máy làm, sau khi đủ verdict)

**Stack và volume**
- `iprm-t16-qac2`
- `iprm-t18qac1g2-*`
- `iprm-t18-imp5b-*`
- `iprm-t16-imp3-v1/v2_*`
- `iprm-t16-qac1*`
- `iprm-t18-*`

**Tệp chứa bí mật**
- `C:\iprm-t18-run\…\deploy\.env`, và `deploy/.env` trong mọi thư mục giải nén gói: chứa khoá do script sinh ra.
- `C:\QA\qa-t16\*-password.txt`: mật khẩu thử.

**Thư mục tạm cũ**
- `C:\iprm-t03-imp-fce1c14`
- Các worktree `C:\iprm-*`, sau khi bằng chứng đã được lưu theo QĐ‑4.

**Image**
- Ba image `iprm-demo-*:local`.

## 7. Quy tắc điều phối đã áp dụng

1. **Kiểm trước khi kết luận.** Mỗi báo cáo của DO đều được đối chiếu với `ls-remote`, `merge-base --is-ancestor`, cây (`rev-parse <sha>^{tree}`) và checksum gói.
2. **Merge.**
   - Chỉ merge khi QA chéo PASS, DO chủ task đã có hồ sơ trên máy, và đúng thứ tự đã trình.
   - Chỉ dùng merge commit.
   - Chủ dự án bấm merge, hoặc ra lệnh trực tiếp cho DO TV2 bấm. Đã làm như vậy với #22, #27, #28, #29.
   - Sau mỗi lần merge, kiểm cây `main` bằng cây đã QA.
   - #20 và #21 từng được merge trước khi có hồ sơ của DO TV1. Không để lặp lại.
3. **QA nội bộ và QA chéo.**
   - QA do chủ task tự giao chỉ là QA nội bộ (QAN).
   - Bên kiểm chốt tiêu chí trước khi đo.
   - Bên chủ task không tự đảo verdict.
4. **Tracker.** Không sửa tracker trong PR task. Chỉ sửa bằng PR chốt riêng. Khi xung đột, giữ bản của `main` (QĐ‑7).
5. **Dùng lại verdict.** Được phép, nhưng phải kèm lệnh diff chứng minh phần thay đổi nằm ngoài phạm vi đã kiểm.
6. **Gói nộp.**
   - Chỉ dựng từ SHA trên `main`.
   - Leader xác nhận cặp "SHA nguồn + SHA-256 ZIP" trước khi giao cho các TV.
   - Kiểm bằng cách so thư mục giải nén với `git archive`. Dùng `-c core.autocrlf=false` để tránh lệch CRLF.
7. **Gửi tin và push.**
   - Gửi tin vào phiên DO TV2, hoặc push nhánh thay một TV, chỉ khi Chủ dự án cho phép.
   - Đã push thay TV1 một lần: `tv1/t16-bao-tri`. Push nhánh mới, không force.
8. **Báo cáo cho Chủ dự án.** Mở đầu bằng kết luận. Nêu rõ điều đã xác minh và điều chưa. Tách tin cần dán sang Codex vào tệp riêng.

## 8. Lịch sử quyết định

| Mã | Nội dung | Trạng thái |
|---|---|---|
| QĐ‑1 | Fixture QA T10 | DO TV1 đã chốt |
| QĐ‑2 | Chọn dòng T06 trong `44939be` | DO TV3 chốt 19/11 |
| QĐ‑3 / 3a / 3b / 3c | Thứ tự merge G1–G4 | Đã duyệt và thực hiện |
| QĐ‑6 | Push hợp đồng T14 | Xong |
| QĐ‑7 | Tracker xung đột thì giữ bản `main` | Đã duyệt |
| QĐ‑8 | T07/T10 vào qua PR bản ghép | Xong (#19) |
| QĐ‑9 | Hiệu năng trung vị ≤ 20 s | DO TV3 chốt. Đạt 6,35–7,16 s |
| L2 | Phân giải `as_of` | Đã duyệt |
| QĐ‑4, 5, 10, 11, 12 | — | Chờ (mục 5.4) |

## 9. Mẫu báo cáo

**DO → Leader**

```text
BÁO CÁO DO TVx → LEADER · <giờ +07, ngày>
main: <SHA> · Thay đổi remote: <...> · (đã xác minh / chưa xác minh)
| Task | Lượt | Loại | Nhánh/gói @ SHA | Verdict / kết quả | Quyết định DO | PR / main | Bước tiếp |
Phát hiện mở · Bị chặn · Cần quyết định (vấn đề, phương án, căn cứ, người chốt)
```

**Leader → Chủ dự án**, mỗi lượt gồm:
1. Kết luận một câu.
2. Đã xác minh gì: SHA, checksum, mô phỏng.
3. Chưa xác minh gì.
4. Việc cần Chủ dự án làm hoặc quyết.
5. Tệp tin nhắn cần dán.
