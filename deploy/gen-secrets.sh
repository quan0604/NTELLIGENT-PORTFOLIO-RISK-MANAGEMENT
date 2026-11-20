#!/bin/sh
# Tạo deploy/.env với SECRET_KEY và POSTGRES_PASSWORD ngẫu nhiên (T17, mục 2).
# Không ghi đè file .env có sẵn trừ khi có cờ --force. Không in giá trị bí mật ra màn hình.
# Chạy trong WSL hoặc Linux từ thư mục deploy/: sh gen-secrets.sh [--force]

set -eu

force=0
for arg in "$@"; do
    case "$arg" in
        --force) force=1 ;;
        *)
            echo "Tham số không hợp lệ: $arg. Dùng: sh gen-secrets.sh [--force]" >&2
            exit 2
            ;;
    esac
done

here=$(CDPATH= cd -- "$(dirname -- "$0")" && pwd)
target="$here/.env"

if [ -e "$target" ] && [ "$force" -ne 1 ]; then
    echo "Đã có $target. Không ghi đè. Dùng --force nếu chắc chắn muốn tạo lại (sẽ mất mật khẩu cơ sở dữ liệu cũ)." >&2
    exit 1
fi

secret_key=$(openssl rand -hex 32)
pg_password=$(openssl rand -hex 24)

umask 077
cat > "$target" <<ENV
# Tạo bởi gen-secrets.sh. Không commit file này.
SECRET_KEY=$secret_key
POSTGRES_PASSWORD=$pg_password
ENV
chmod 600 "$target"
if [ "$force" -eq 1 ]; then
    echo "Đã tạo lại $target (quyền 600) bằng --force. Giá trị bí mật không được hiển thị."
else
    echo "Đã tạo $target (quyền 600). Giá trị bí mật không được hiển thị."
fi
