#!/bin/sh
# SEC-02: sinh csp.inc (Content-Security-Policy hoặc Content-Security-Policy-Report-Only) trước khi Nginx khởi động.
#
# EDGE_CSP_MODE:
#   off     - không gửi header (mặc định của bản demo localhost).
#   report  - gửi Content-Security-Policy-Report-Only để thu vi phạm mà không chặn.
#   enforce - gửi Content-Security-Policy và chặn.
#
# Chính sách mặc định được xây từ tài nguyên V3 thực tế: JS/CSS tự phục vụ, style inline do React
# style prop và Tailwind, favicon data:, API/SSE cùng origin. Không có script inline, font ngoài,
# ảnh ngoài hay WebSocket từ trình duyệt. EDGE_CSP_POLICY có thể ghi đè toàn bộ (đã kiểm ký tự).
set -eu

include_dir="${CSP_INCLUDE_DIR:-/etc/nginx/conf.d}"
mode="${EDGE_CSP_MODE:-off}"
policy="${EDGE_CSP_POLICY:-}"

if [ -z "$policy" ]; then
    policy="default-src 'self'; script-src 'self'; style-src 'self' 'unsafe-inline'; img-src 'self' data:; font-src 'self' data:; connect-src 'self'; media-src 'none'; object-src 'none'; base-uri 'none'; form-action 'self'; frame-ancestors 'none'; worker-src 'none'; manifest-src 'self'"
fi

# Không cho ký tự có thể thoát khỏi chuỗi cấu hình Nginx hoặc chèn biến.
case "$policy" in
    *'"'*|*'\'*|*'$'*|*'
'*)
        echo "46-csp: EDGE_CSP_POLICY chứa ký tự không được phép; dùng chính sách mặc định." >&2
        policy="default-src 'self'; script-src 'self'; style-src 'self' 'unsafe-inline'; img-src 'self' data:; font-src 'self' data:; connect-src 'self'; object-src 'none'; base-uri 'none'; form-action 'self'; frame-ancestors 'none'"
        ;;
esac

case "$mode" in
    off)
        cat > "$include_dir/csp.inc" <<'EOF'
# CSP tắt (EDGE_CSP_MODE=off).
EOF
        echo "46-csp: tắt CSP."
        ;;
    report)
        cat > "$include_dir/csp.inc" <<EOF
# CSP chế độ Report-Only (SEC-02).
add_header Content-Security-Policy-Report-Only "$policy" always;
EOF
        echo "46-csp: bật CSP Report-Only."
        ;;
    enforce)
        cat > "$include_dir/csp.inc" <<EOF
# CSP chế độ enforce (SEC-02).
add_header Content-Security-Policy "$policy" always;
EOF
        echo "46-csp: bật CSP enforce."
        ;;
    *)
        echo "46-csp: EDGE_CSP_MODE không hợp lệ ($mode); dùng report." >&2
        cat > "$include_dir/csp.inc" <<EOF
# CSP chế độ Report-Only (SEC-02, mode không hợp lệ).
add_header Content-Security-Policy-Report-Only "$policy" always;
EOF
        ;;
esac
