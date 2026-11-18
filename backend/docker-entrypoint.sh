#!/bin/sh
# Điểm vào chung cho các container backend (api, migrate, maintenance). T17, mục 5c.
#
# Từ chối khởi động khi SECRET_KEY thiếu, quá ngắn, bắt đầu bằng dev-only, hoặc chứa một mẫu giá trị
# thường gặp khi copy file mẫu mà chưa đổi. Kiểm tra ở đây, không ở config.py, để mọi tiến trình trong
# image đều bị chặn, kể cả lệnh migrate và maintenance. Thông báo không in giá trị khóa.
#
# Mã thoát 78 (EX_CONFIG) khi từ chối, để compose và người vận hành phân biệt với lỗi ứng dụng.

set -eu

fail() {
    echo "Từ chối khởi động: $1 Xem docs/tv2/trien-khai.md mục 2 để tạo SECRET_KEY mới." >&2
    exit 78
}

key="${SECRET_KEY:-}"

if [ -z "$key" ]; then
    fail "thiếu SECRET_KEY."
fi

# wc -c đếm byte; khóa ngẫu nhiên do deploy/gen-secrets chỉ có ký tự ASCII nên khớp số ký tự.
length=$(printf '%s' "$key" | wc -c | tr -d ' ')
if [ "$length" -lt 32 ]; then
    fail "SECRET_KEY phải có ít nhất 32 ký tự."
fi

case "$key" in
    dev-only*)
        fail "SECRET_KEY bắt đầu bằng tiền tố dev-only (giá trị phát triển)."
        ;;
esac

lowered=$(printf '%s' "$key" | tr '[:upper:]' '[:lower:]')
case "$lowered" in
    *change-me*|*changeme*|*change_me*|*replace*|*thay-bang*|*placeholder*|*example*|*your-secret*|*secret-key-here*)
        fail "SECRET_KEY là một giá trị mẫu, chưa được thay."
        ;;
esac

exec "$@"
