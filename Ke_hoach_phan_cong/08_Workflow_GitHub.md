# Làm việc trên workspace và GitHub

Dùng repo [quan0604/NTELLIGENT-PORTFOLIO-RISK-MANAGEMENT](https://github.com/quan0604/NTELLIGENT-PORTFOLIO-RISK-MANAGEMENT). Mỗi TV dùng một bản clone riêng hoặc một worktree riêng trong Codex để tránh thay đổi nhánh đang làm của thành viên khác.

## Đưa sườn lên nhánh nền

Kiểm tra trang repo bằng tài khoản có quyền truy cập. Nếu repo đã có nhánh, clone nhánh mặc định, chép sườn cần dùng vào một nhánh riêng và mở pull request để hợp nhất với cấu trúc hiện có. Nếu repo vẫn trống, người phụ trách repo có thể tạo commit khởi tạo từ thư mục chứa sườn.

```powershell
git init -b main
git remote add origin https://github.com/quan0604/NTELLIGENT-PORTFOLIO-RISK-MANAGEMENT.git
git add -- .gitignore .github README.md frontend backend docs Ke_hoach_phan_cong Tom_tat_do_an_Intelligent_Portfolio_Risk_Management.docx
git diff --cached --stat
git commit -m "chore: bootstrap portfolio risk workspace"
git push -u origin main
```

Sau khi nhánh nền xuất hiện trên GitHub, mỗi TV clone repo hoặc tạo worktree từ nhánh nền. Ví dụ dưới đây dùng `main`. Nếu repo có nhánh mặc định khác, dùng tên nhánh đó.

## Nhánh đầu tiên của từng TV

| TV | Nhánh | Task | Người kiểm tra |
|---|---|---|---|
| TV1 | `tv1/t01-srs-wireframe` | T01 | TV3 |
| TV2 | `tv2/t02-kien-truc-api` | T02 | TV1 |
| TV3 | `tv3/t03-quy-uoc-tinh` | T03 | TV2 |

Ví dụ TV1 tạo nhánh từ nhánh nền mới nhất.

```powershell
git fetch origin
git switch -c tv1/t01-srs-wireframe origin/main
```

Sau khi thực hiện task, kiểm tra danh sách thay đổi và stage các file thuộc task. Ví dụ với T01 sau khi đã tạo thư mục tài liệu.

```powershell
git status --short
git add -- docs/tv1/
git diff --cached --stat
git commit -m "docs(tv1): define T01 user flows and wireframes"
git push -u origin tv1/t01-srs-wireframe
```

Mở pull request vào nhánh mặc định. Dùng mã task trong tiêu đề, ghi đầu ra, thay đổi hợp đồng nếu có, lệnh kiểm tra và minh chứng. Mời người kiểm tra theo bảng phân công. Cập nhật [bảng tiến độ](04_Theo_doi_tien_do.md) sau khi có link pull request và sau khi người kiểm tra xác nhận. Với đợt sau, tạo nhánh từ phiên bản mới nhất của nhánh nền.
