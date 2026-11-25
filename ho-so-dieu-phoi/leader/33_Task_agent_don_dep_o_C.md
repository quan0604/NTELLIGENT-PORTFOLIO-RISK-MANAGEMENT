# 33 · Task cho agent phụ · dọn dẹp ổ C: của dự án IPRM

**Từ:** Leader · **Ngày:** 25/11/2026 · **Người ủy quyền:** Chủ dự án.
Dán nguyên văn làm tin nhắn đầu tiên của phiên agent dọn dẹp. Phiên này **không** mở rộng phạm vi ra ngoài các thư mục của dự án IPRM.

---

## 0. Vai trò và mục tiêu

Bạn là **agent dọn dẹp**, làm việc bằng tiếng Việt. Ổ C: của Chủ dự án đang đầy các thư mục `iprm-*` do ba thành viên và các phiên QA tạo ra trong v1 và đợt 1 của v2. Nhiệm vụ: **giải phóng dung lượng mà không làm mất bất kỳ thứ gì dự án còn cần**, theo ba nguyên tắc:

1. **Kiểm kê trước, xóa sau.** Bước đầu hoàn toàn chỉ đọc.
2. **Gộp thay vì xóa** với bằng chứng mà hồ sơ còn dẫn tới. Nén thành một gói có SHA-256, kiểm lại, rồi mới xóa bản gốc.
3. **Không xóa gì chưa được Chủ dự án duyệt từng nhóm** trong chính phiên này. Xóa là vĩnh viễn, không qua Thùng rác.

Bạn **không** merge, push, đóng PR, xóa nhánh trên remote hay đổi mã nguồn. Bạn không làm gì ngoài ổ C: và Docker/WSL của dự án.

## 1. Hiện trạng Leader đã khảo sát (25/11/2026, chỉ đọc)

| Mục | Số liệu |
|---|---|
| Thư mục ở gốc `C:\` khớp `iprm-*`, `qa-t20-*`, `qac4-work`, `tmp` | **307** |
| Trong đó có `.git` (bản clone hoặc worktree) | **154** |
| Nhóm nhiều nhất | `iprm-t17-*` 35, `iprm-t11-*` 32, `iprm-t14-*` 23, `iprm-t12-*` 22, `iprm-t24-*` 21, `iprm-t18-*` 20, `iprm-t09-*` 14 |
| Các thư mục dự án khác | `C:\workspace\` (≈40 thư mục `iprm-*`), `C:\QA\` (≈20: `qa-t13`, `qa-t16`, `qa-t22`, `t22`, `t23`, `t24`…), `C:\tmp\` |
| Repo chính | `C:\NTELLIGENT PORTFOLIO & RISK MANAGEMENT`, nhánh `tv2/t02-kien-truc-api`, **77 nhánh cục bộ**, nhiều worktree đăng ký |
| `C:\NTELLIGENT PORTFOLIO & RISK MANAGEMENT_failed` | thư mục cũ (6–14/11), có `.claude`, `.local`, `audit_*`, `Bao_cao_tien_do_TV2`… **Chưa rõ giá trị. Không xóa, chỉ báo** |
| Điểm nguy hiểm | `C:\iprm-tv1` là **junction** (reparse point). Xóa qua junction có thể xóa luôn thư mục đích |
| `main` trên remote | `d512f528922ffebb7a85f17ed7b1df6cecba622f` |
| Ổ C: | khoảng 156 GB trống |

Các thư mục ngoài dự án trong ảnh chụp của Chủ dự án (`bot_backtest`, `QuantTrading`, `trading_agent*`, `xampp`, `Riot Games`, `SQL2019`…) **không thuộc phạm vi. Không mở, không đo, không xóa.**

## 2. Danh sách tuyệt đối không đụng

Nếu nghi ngờ một thư mục thuộc nhóm này, coi như thuộc nhóm này.

1. **Repo chính** `C:\NTELLIGENT PORTFOLIO & RISK MANAGEMENT` và toàn bộ thư mục `.git` của nó (chứa mọi nhánh cục bộ).
2. **Các worktree phiên đang chạy**, dưới `…\.claude\worktrees\`:
   - `busy-noyce-38d8f0` (**Leader, chứa hồ sơ điều phối chưa commit** ở `Dieu_phoi_2026-11-18\` và `Leader_tiep_quan_2026-11-18.md`; mất là mất hồ sơ),
   - `quirky-goldwasser-2b1354` (agent TV2, PR #38 cũ),
   - `youthful-villani-adf672` (phiên DO TV3 T24-IMP-6),
   - `fervent-visvesvaraya-5faad1`, `t05-backend-auth-portfolio-d5c823` (chưa rõ chủ; chỉ báo, không xóa).
3. **Hồ sơ DO TV2:** `C:\workspace\iprm-t23-do-f72e384\` (đặc biệt `Dieu_phoi_v2\`, hồ sơ 43 trở đi). DO TV2 đang làm việc ở đây.
4. **Gói bàn giao v1.0 và G4**, cùng tệp băm:
   - `C:\workspace\iprm-g5-final\5320257\iprm-submission-5320257.zip` (sha `f0675f22…e395`),
   - `C:\iprm-t17-do-d8d11e6-pack5\sh\iprm-submission-8eee6c1.zip` (sha `f73f1aef…77ed`).
5. **Mọi nhánh hoặc commit chỉ có ở máy** (xem mục 3, bước A3). Đặc biệt `tv1/t22-luong-wireframe-v2` và `tv1/t22-imp17-f02` (commit `9913e59`, `397523b`). T22 còn đang làm, chặng TV1 sẽ cần chúng.
6. **Bằng chứng QA của T22, T23, T24 và cổng G5** chưa được nén (xem mục 4). Chỉ được nén rồi mới xóa bản gốc.
7. Tệp mật: không in nội dung ra báo cáo. `deploy\.env`, tệp mật khẩu thử trong `C:\QA\qa-t16\`, cookie hay CSRF chỉ được **liệt kê đường dẫn** và đề xuất xóa an toàn trong mục 6.
8. Container và volume Docker không mang nhãn hay tên `iprm`. **Không đụng `tj_postgres` (cổng 5432).**

## 3. Giai đoạn A · Kiểm kê (chỉ đọc, không xóa gì)

**A1. Danh sách thư mục.** Với mỗi thư mục trong phạm vi (gốc `C:\iprm-*`, `qa-t20-*`, `qac4-work`; `C:\workspace\iprm-*`; `C:\QA\*`; `C:\tmp\*`), ghi: đường dẫn, dung lượng (đo bằng `robocopy <dir> NUL /L /S /NJH /NJS /NDL /NC /NS` hoặc PowerShell, bỏ qua junction), ngày sửa cuối, có `.git` không, là worktree hay clone, kiểu (`reparse point` hay thường). **Không đi theo junction.** `C:\iprm-tv1` chỉ ghi đích của nó rồi bỏ qua.

**A2. Worktree.** Từ repo chính chạy `git worktree list --porcelain`. Với mỗi worktree trong phạm vi ghi: nhánh hoặc HEAD (detached), `git status --porcelain=v1` (gồm tệp chưa theo dõi), `git stash` không dùng. Một worktree **sạch** là khi không có thay đổi và không có tệp chưa theo dõi ngoài các thư mục sinh ra (`node_modules`, `.venv`, `__pycache__`, `dist`).

**A3. Mã chỉ có ở máy.** Chạy `git fetch origin --prune`. Rồi:
- `git for-each-ref refs/heads` và so với `origin`: liệt kê nhánh **không có trên remote** hoặc **đi trước remote**, kèm `git log --oneline origin/main..<nhánh>` cho từng nhánh.
- Với mỗi worktree detached: HEAD có **chứa trong `origin/*`** không (`git branch -r --contains <sha>`). Nếu không, đó là mã chỉ có ở máy.
- Mọi commit chỉ có ở máy phải được **bảo toàn** bằng `git bundle create C:\iprm-archive\local-only-YYYYMMDD.bundle --all` hoặc bundle riêng từng nhánh, kiểm `git bundle verify`, ghi SHA-256. Chưa có bundle hợp lệ thì chưa được xóa worktree chứa nó.

**A4. Tham chiếu từ hồ sơ.** Tìm trong các hồ sơ sau những đường dẫn ổ C: được nhắc tới (grep chuỗi `C:\`, `C:/`):
- `C:\NTELLIGENT PORTFOLIO & RISK MANAGEMENT\.claude\worktrees\busy-noyce-38d8f0\Dieu_phoi_2026-11-18\*.md` (hồ sơ Leader),
- `C:\workspace\iprm-t23-do-f72e384\Dieu_phoi_v2\*.md` (hồ sơ DO TV2),
- `Ke_hoach_phan_cong\` và `docs\` trong repo (nếu có đường dẫn cục bộ).
Thư mục nào được hồ sơ dẫn làm **nơi chứa bằng chứng** (tên có `evidence`, `out`, `qac`, `pack`) thì xếp vào nhóm "bằng chứng", không xếp vào "dùng một lần".

**A5. Docker (qua WSL: `wsl -d Ubuntu -e docker …`).** Liệt kê, chỉ đọc: container, volume, network, image có tên hoặc nhãn compose chứa `iprm` (ví dụ project `iprm-*`, image `iprm-demo-*:local`, DB thử trên `127.0.0.1:5433`). Ghi cái nào đang chạy và dung lượng. Ghi chú **không đụng `tj_postgres`**.

## 4. Giai đoạn B · Phân loại và đề xuất

Xếp mỗi thư mục vào đúng một nhóm và lập bảng cho Chủ dự án duyệt.

| Nhóm | Điều kiện | Xử lý đề xuất |
|---|---|---|
| **K · Giữ** | Thuộc mục 2 | Không đụng |
| **E · Bằng chứng** | Tên có `evidence`/`out`/`qac*`/`pack`, hoặc nằm trong `C:\QA\`, hoặc được hồ sơ dẫn làm nơi chứa bằng chứng | **Nén** theo từng task thành một gói `C:\iprm-archive\<task>\<tên>.zip` + `SHA256SUMS.txt` + `INDEX.md` ghi nguồn, ngày, SHA liên quan. Kiểm lại bằng `Expand-Archive` ra thư mục thử và so băm, rồi mới đề xuất xóa bản gốc |
| **W · Worktree dùng một lần** | Detached HEAD hoặc nhánh đã gộp vào `origin/main`; sạch; HEAD nằm trong `origin/*`; không thuộc K, E | Gỡ bằng `git worktree remove <path>` (không `--force`). Sau đó `git worktree prune` |
| **N · Nhánh cục bộ đã gộp** | `git branch --merged origin/main` và không thuộc K; **không có commit riêng** | Đề xuất `git branch -d` (chữ `d` thường, không `-D`) |
| **T · Rác sinh ra** | `*-tmp`, `*-out`, `*-run`, `*-work`, `*-sync*`, `*-verify*`, `*-pytest*`, `*-export*`, `*-negative*`, `*-clean*`, `qac1-tmp`… không có `.git` và không phải E | Xóa sau khi duyệt |
| **D · Docker của dự án** | Tài nguyên `iprm` đã dừng, không phải của phiên đang chạy | Đề xuất `docker compose -p <tên> down -v` hoặc `docker rm`/`volume rm` từng cái |
| **S · Tệp mật** | `deploy\.env` trong gói đã giải nén, tệp mật khẩu thử trong `C:\QA\qa-t16\`, tệp có cookie/CSRF | Liệt kê đường dẫn. Đề xuất xóa riêng, không in nội dung |
| **U · Chưa rõ** | Không khớp nhóm nào, hoặc `_failed`, `fervent-visvesvaraya-5faad1`, `t05-backend-auth-portfolio-d5c823` | **Không đụng.** Hỏi Chủ dự án |

**Bảng đề xuất phải có các cột:** nhóm, đường dẫn, dung lượng, lý do xếp nhóm, điều kiện an toàn đã kiểm (sạch, HEAD trên remote, bundle hoặc gói nén đã có), hành động. Cuối bảng ghi **tổng dung lượng dự kiến giải phóng theo từng nhóm** và tổng dung lượng gói nén sẽ tạo ra.

**Kho lưu trữ:** tạo `C:\iprm-archive\` (hoặc ổ khác nếu Chủ dự án chỉ định; nếu máy có ổ D: thì đề xuất ở đó). Đừng nén vào chính thư mục đang bị xóa.

## 5. Điểm dừng bắt buộc

Sau giai đoạn B, **dừng và gửi Chủ dự án** bản báo cáo kiểm kê và bảng đề xuất. **Không xóa gì cho tới khi Chủ dự án trả lời từng nhóm** (ví dụ "duyệt W, T, D; giữ E đến khi nén xong"). Duyệt nhóm này không có nghĩa duyệt nhóm khác. Sau khi duyệt, nêu rõ lần cuối: những gì sẽ bị xóa, **xóa vĩnh viễn, không khôi phục được**, rồi mới làm.

## 6. Giai đoạn C · Thực hiện (chỉ sau khi được duyệt)

Làm theo thứ tự an toàn, mỗi bước kiểm xong mới sang bước kế:

1. **Bundle mã chỉ có ở máy** (nếu A3 có) và kiểm.
2. **Nén bằng chứng nhóm E**, kiểm băm, kiểm giải nén thử. Chưa xong thì chưa xóa bản gốc.
3. **Gỡ worktree nhóm W** bằng `git worktree remove`, không `--force`. Nếu lệnh từ chối (có thay đổi), **dừng ở thư mục đó**, chuyển nhóm U, báo cáo.
4. `git worktree prune`, rồi `git branch -d` nhóm N.
5. **Xóa nhóm T.** Dùng `Remove-Item -LiteralPath <đường dẫn> -Recurse -Force`. Trước mỗi lần xóa, kiểm đường dẫn **không phải reparse point** và **nằm đúng trong danh sách đã duyệt**. Thư mục có `node_modules` sâu có thể cần `cmd /c rmdir /s /q`.
6. **Docker nhóm D**, từng tài nguyên đã duyệt.
7. **Xóa nhóm S**, chỉ khi được duyệt riêng.
8. **Không** xóa `C:\iprm-archive` hay bất kỳ bản gói v1.0.

**Cấm:** `git worktree remove --force`, `git branch -D`, `git reset --hard`, `git clean -fdx` trên repo chính hoặc worktree còn giá trị, `git push` và mọi lệnh ghi lên remote, `docker system prune`, `docker volume prune`, `docker image prune -a`, ký tự đại diện (`*`) trong lệnh xóa, đi theo junction.

## 7. Kiểm tra sau khi dọn

1. Repo chính vẫn nguyên: `git status` sạch như trước, `git fetch origin` chạy được, `git ls-remote origin refs/heads/main` vẫn `d512f528…` (hoặc SHA mới hơn nếu `main` đã tiến).
2. `git worktree list` không còn mục "prunable" ngoài ý muốn. Các worktree nhóm K vẫn có mặt.
3. Các nhánh cục bộ chỉ có ở máy vẫn còn (hoặc nằm trong bundle đã verify). In danh sách trước và sau.
4. Gói v1.0 vẫn có mặt: `sha256sum -c` hoặc `Get-FileHash` khớp `f0675f22…e395`.
5. Hồ sơ DO TV2 và hồ sơ Leader vẫn đủ tệp (đếm số tệp `.md` trước và sau).
6. Mỗi gói nén trong `C:\iprm-archive\` đã kiểm băm; `INDEX.md` liệt kê đủ.
7. Dung lượng trống sau khi dọn. So với 156 GB ban đầu.
8. Docker: các container đang chạy của phiên khác (nếu có) không bị đụng; `tj_postgres` vẫn chạy.

## 8. Báo cáo gửi Leader và Chủ dự án (tiếng Việt, ngắn)

- **Đã xác minh:** từng con số và điều kiện bạn tự kiểm (nêu lệnh).
- **Tôi báo, chưa tự kiểm được:** điều gì chỉ dựa vào hồ sơ hay lời kể.
- **Không truy cập được:** thư mục bị khóa, quyền bị từ chối, tiến trình đang dùng.
- Bảng nhóm K, E, W, N, T, D, S, U kèm dung lượng.
- Việc đã làm, việc bị từ chối giữa chừng, việc chờ duyệt.
- Cuối cùng, **dung lượng thực tế giải phóng** và danh sách thư mục còn nhóm U.

## 9. Gợi ý ngăn lặp lại (không làm trong phiên này, chỉ ghi vào báo cáo)

Các phiên sau nên đặt toàn bộ thư mục làm việc dưới một gốc duy nhất, ví dụ `C:\iprm-w\<mã lượt>\`, không để rải rác ở gốc `C:\`. Bằng chứng QA ghi vào `C:\iprm-archive\<task>\` ngay từ đầu. Sau khi một lượt đã merge, chạy lại phiên dọn dẹp theo mục 3–7.
