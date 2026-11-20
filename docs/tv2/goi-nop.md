# Gói bản nộp (T20-IMP-2)

Gói bản nộp là một tệp ZIP tạo từ một commit của `main` bằng `git archive`. Gói không có lịch sử Git, không chứa bí mật, và việc tạo gói không tạo tag, release hay push nào. Người chạy tự quyết định gói được gửi đi đâu.

Công cụ: [`deploy/make-package.ps1`](../../deploy/make-package.ps1) (PowerShell 5.1) và [`deploy/make-package.sh`](../../deploy/make-package.sh) (sh, chạy trong WSL hoặc Git Bash).

## 1. Nội dung gói

Gói chứa mọi tệp đã theo dõi trong commit, trừ hai thư mục sau:

| Bị loại trừ | Lý do |
|---|---|
| `Ke_hoach_phan_cong/` | Kế hoạch phân công nội bộ của nhóm, không thuộc bản nộp. |
| `.github/` | Cấu hình quy trình GitHub (mẫu PR), không cần để dựng hay chạy. |

Gói giữ lại `README.md`, `Tom_tat_do_an_Intelligent_Portfolio_Risk_Management.docx`, `backend/`, `frontend/`, `deploy/`, `compose.dev.yaml`, `docs/` (kể cả chính tài liệu này) và `VERSION`.

Gói không chứa `deploy/.env`, `node_modules/`, `.venv/`, `deploy/backups/` vì các mục này không được Git theo dõi (xem `.gitignore`). `deploy/.env.example` có trong gói, chỉ chứa tên biến và giá trị mẫu.

## 2. Tạo gói

Chạy `git fetch origin` trước để `origin/main` là commit mới nhất. Mặc định công cụ lấy `origin/main`; có thể truyền tên nhánh, tag hoặc SHA làm `ref`.

```powershell
cd deploy
.\make-package.ps1 -OutDir C:\ban-nop
```

```sh
sh deploy/make-package.sh -o /mnt/c/ban-nop
```

Tham số: `-OutDir` / `-o` là thư mục đầu ra, bắt buộc, phải nằm ngoài repo. `-Name` / `-n` là tên gói, không cần đuôi `.zip`; mặc định là `iprm-submission-<7 ký tự SHA>`. Tham số cuối cùng là `ref`.

Lệnh tạo ba tệp trong thư mục đầu ra:

- `<tên>.zip`: gói. Mọi tệp nằm dưới thư mục gốc `iprm-submission-<7 ký tự SHA>/`.
- `MANIFEST.txt`: danh sách đường dẫn tệp trong gói, tương đối với thư mục gốc, sắp xếp theo byte.
- `SHA256SUMS`: dòng `<hash>  <tên tệp>` cho gói và `MANIFEST.txt`, cùng định dạng với `sha256sum`.

Mỗi gói nên dùng một thư mục đầu ra riêng, vì `MANIFEST.txt` và `SHA256SUMS` được ghi đè ở mỗi lần chạy. Nếu có lỗi, lệnh thoát khác 0 và xóa tệp tạm; không để lại gói dở dang.

## 3. Kiểm SHA-256 và danh sách tệp

```powershell
Get-FileHash C:\ban-nop\<tên>.zip -Algorithm SHA256
Get-Content C:\ban-nop\SHA256SUMS
```

Hoặc kiểm cả hai tệp cùng lúc trong WSL hoặc Git Bash, khi đứng trong thư mục đầu ra:

```sh
sha256sum -c SHA256SUMS
```

Cùng một commit cho cùng SHA-256 ở mọi clone và mọi lần chạy, nên so sánh được với gói đã gửi (xem mục 4 về nội dung `VERSION`).

`MANIFEST.txt` là nguồn để so danh sách tệp: mỗi dòng là một đường dẫn trong gói.

## 4. Mã phiên bản trong `VERSION`

Gói có tệp `VERSION` ở thư mục gốc, với hai dòng:

```text
commit: <SHA 40 ký tự của commit>
date: <ngày commit, ISO 8601>
```

Trong repo, hai dòng này vẫn là `$Format:...$` vì Git chỉ thay chúng khi `git archive` chạy (thuộc tính `export-subst` trong `.gitattributes`). Gói không ghi tên ref, nên cùng một commit luôn cho cùng SHA-256 ở mọi clone.

## 5. Dựng từ gói

Giải nén gói vào một thư mục đường dẫn không chứa ký tự `&`, ví dụ `C:\iprm-submission\`. Thư mục gốc của gói là `iprm-submission-<7 ký tự SHA>`.

Sau đó làm theo [README mục 2](../../README.md#2-chạy-bản-demo-từ-đầu), thay `<thư-mục-dự-án>` bằng thư mục gói đã giải nén (ví dụ `/mnt/c/iprm-submission/iprm-submission-<7 ký tự SHA>`). Gói không có `.git`, nên các lệnh dùng `git` không chạy được trong thư mục đã giải nén.

Thư mục gốc dự án sau khi giải nén là `iprm-submission-<7 ký tự SHA>\` bên trong thư mục giải nén. Trước khi chạy, đọc khối "Trước khi chạy" ở đầu [README mục 2](../../README.md#2-chạy-bản-demo-từ-đầu). Khi máy đã có stack khác đang chạy, dùng `-p` và `-ProjectName` như README đã nêu (mục 2 và 3.2).

## 6. Bí mật

Gói không được chứa `.env` hay bí mật. Giá trị `SECRET_KEY`, `POSTGRES_PASSWORD`, `ADMIN_PASSWORD` chỉ nằm trong `deploy/.env` trên máy chạy, không nằm trong gói và không nằm trong thư mục đầu ra. Trước khi gửi gói, kiểm tra không có tệp `.env` (ngoài `.env.example`) trong `MANIFEST.txt`.
