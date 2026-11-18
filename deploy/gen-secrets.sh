#!/bin/sh
# Tạo deploy/.env với SECRET_KEY và POSTGRES_PASSWORD ngẫu nhiên (T17, mục 2).
# Không ghi đè file .env có sẵn. Không in giá trị bí mật ra màn hình.
# Chạy trong WSL hoặc Linux từ thư mục deploy/: sh gen-secrets.sh

set -eu

here=$(CDPATH= cd -- "$(dirname -- "$0")" && pwd)
target="$here/.env"

if [ -e "$target" ]; then
    echo "Đã có $target. Không ghi đè. Xóa file đó nếu muốn tạo lại (sẽ mất mật khẩu cơ sở dữ liệu cũ)." >&2
    exit 1
fi

secret_key=$(openssl rand -hex 32)
pg_password=$(openssl rand -hex 24)

umask 077
cat > "$target" <<ENV
# Tạo bởi gen-secrets.sh. Không commit file này.
SECRET_KEY=$secret_key
POSTGRES_PASSWORD=$pg_password
ALLOWED_ORIGINS=https://localhost:8443
ENV
chmod 600 "$target"
echo "Đã tạo $target (quyền 600). Giá trị bí mật không được hiển thị."
