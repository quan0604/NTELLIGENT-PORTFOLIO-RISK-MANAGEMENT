#!/bin/sh
# Chạy trước khi Nginx khởi động (T17-IMP-2, mục 4). Tạo /etc/nginx/conf.d/hsts.inc theo EDGE_HSTS_MAX_AGE:
# - 0 (mặc định): không gửi Strict-Transport-Security, giữ quyết định cho bản demo localhost.
# - > 0: gửi Strict-Transport-Security với max-age tương ứng. Chỉ bật khi có tên miền và chứng chỉ tin cậy.
# Tệp hsts.inc được include ở cấp server và ở hai khối lỗi có add_header riêng của default.conf.
set -eu

# Thư mục ghi hsts.inc; đổi được để kiểm thử (mặc định thư mục conf.d của Nginx).
include_dir="${HSTS_INCLUDE_DIR:-/etc/nginx/conf.d}"
max_age="${EDGE_HSTS_MAX_AGE:-0}"

case "$max_age" in
    ''|*[!0-9]*)
        echo "45-hsts: EDGE_HSTS_MAX_AGE không phải số nguyên không âm; coi như tắt." >&2
        max_age=0
        ;;
esac

if [ "$max_age" -gt 0 ]; then
    cat > "$include_dir/hsts.inc" <<EOF
add_header Strict-Transport-Security "max-age=$max_age" always;
EOF
    echo "45-hsts: bật HSTS (max-age=$max_age)."
else
    cat > "$include_dir/hsts.inc" <<'EOF'
# HSTS tắt (EDGE_HSTS_MAX_AGE=0): bản demo localhost không gửi Strict-Transport-Security.
EOF
    echo "45-hsts: tắt HSTS."
fi
