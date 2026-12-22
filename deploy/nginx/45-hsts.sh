#!/bin/sh
# Chạy trước khi Nginx khởi động (T17-IMP-2, mục 4; SEC-02 mở rộng).
#
# Sinh hai tệp:
# - hsts-map.inc: map $host -> giá trị header HSTS. Chỉ hostname đã duyệt trong EDGE_HSTS_HOSTS nhận header.
# - hsts.inc:     add_header Strict-Transport-Security $hsts_value always;
#
# EDGE_HSTS_MAX_AGE=0 (mặc định) tắt HSTS. EDGE_HSTS_MAX_AGE>0 mà EDGE_HSTS_HOSTS rỗng thì vẫn tắt: HSTS chỉ
# được bật cho hostname cụ thể đã được duyệt, không áp cho mọi Host header.
# EDGE_HSTS_HOSTS: danh sách phân cách bằng dấu phẩy, ví dụ "iprm.example.vn,*.example.vn" (hỗ trợ tiền tố *.).
# EDGE_HSTS_INCLUDE_SUBDOMAINS=true / EDGE_HSTS_PRELOAD=true thêm chỉ thị tương ứng (cần chủ dự án duyệt riêng).
set -eu

include_dir="${HSTS_INCLUDE_DIR:-/etc/nginx/conf.d}"
max_age="${EDGE_HSTS_MAX_AGE:-0}"
hosts="${EDGE_HSTS_HOSTS:-}"
include_subdomains="${EDGE_HSTS_INCLUDE_SUBDOMAINS:-false}"
preload="${EDGE_HSTS_PRELOAD:-false}"

case "$max_age" in
    ''|*[!0-9]*)
        echo "45-hsts: EDGE_HSTS_MAX_AGE không phải số nguyên không âm; coi như tắt." >&2
        max_age=0
        ;;
esac

# Xây giá trị header một lần; chỉ thêm chỉ thị khi được yêu cầu rõ ràng.
value="max-age=$max_age"
if [ "$include_subdomains" = "true" ]; then value="$value; includeSubDomains"; fi
if [ "$preload" = "true" ]; then value="$value; preload"; fi

{
    echo "# Map HSTS theo hostname (SEC-02). Tệp được 45-hsts.sh sinh khi container khởi động; không sửa tay."
    echo 'map $host $hsts_value {'
    echo '    default "";'
    if [ "$max_age" -gt 0 ] && [ -n "$hosts" ]; then
        printf '%s\n' "$hosts" | tr ',' '\n' | while IFS= read -r host; do
            # Bỏ khoảng trắng quanh mục và chuẩn hóa chữ thường.
            host=$(printf '%s' "$host" | tr -d ' \t\r' | tr 'A-Z' 'a-z')
            [ -n "$host" ] || continue
            # Chỉ nhận hostname tối giản (có thể có tiền tố *.). Từ chối ký tự có thể phá cấu hình Nginx.
            case "$host" in
                \*.*) rest=${host#\*.} ;;
                \**) rest="" ;;
                *) rest=$host ;;
            esac
            case "$rest" in
                ''|.*|*.|*..*|*[!a-z0-9.-]*)
                    echo "45-hsts: bỏ hostname không hợp lệ trong EDGE_HSTS_HOSTS." >&2
                    continue
                    ;;
            esac
            echo "    $host \"$value\";"
        done
    fi
    echo '}'
} > "$include_dir/hsts-map.inc"

cat > "$include_dir/hsts.inc" <<'EOF'
# HSTS theo map hostname (SEC-02): giá trị rỗng thì Nginx không gửi header.
add_header Strict-Transport-Security $hsts_value always;
EOF

accepted_count=$(grep '^    ' "$include_dir/hsts-map.inc" | grep -vc '^    default ' || true)

if [ "$max_age" -gt 0 ] && [ "$accepted_count" -gt 0 ]; then
    echo "45-hsts: bật HSTS (max-age=$max_age, hosts_accepted=$accepted_count, includeSubDomains=$include_subdomains, preload=$preload)."
elif [ "$max_age" -gt 0 ] && [ -n "$hosts" ]; then
    echo "45-hsts: EDGE_HSTS_MAX_AGE>0 nhưng không có hostname hợp lệ trong EDGE_HSTS_HOSTS; tắt HSTS." >&2
elif [ "$max_age" -gt 0 ]; then
    echo "45-hsts: EDGE_HSTS_MAX_AGE>0 nhưng EDGE_HSTS_HOSTS rỗng; tắt HSTS cho tới khi có hostname được duyệt." >&2
else
    echo "45-hsts: tắt HSTS."
fi
