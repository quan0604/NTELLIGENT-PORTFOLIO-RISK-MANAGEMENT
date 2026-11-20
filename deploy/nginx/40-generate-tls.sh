#!/bin/sh
# Chạy trước khi Nginx khởi động (thư mục /docker-entrypoint.d của image nginx chính thức). T17-IMP-1b, S1.
#
# - Nếu volume /etc/nginx/tls đã có chứng chỉ còn hạn, khớp khóa riêng, có SAN localhost và 127.0.0.1: giữ nguyên.
# - Ngược lại: tạo chứng chỉ tự ký mới, RSA 2048, hiệu lực 90 ngày, SAN localhost và 127.0.0.1.
# Khóa riêng chỉ tồn tại trong volume, không bao giờ được COPY hay RUN vào image.
set -eu

TLS_DIR=/etc/nginx/tls
CERT="$TLS_DIR/cert.pem"
KEY="$TLS_DIR/key.pem"
DAYS=90
SAN="subjectAltName=DNS:localhost,IP:127.0.0.1"

mkdir -p "$TLS_DIR"

is_reusable() {
    [ -s "$CERT" ] && [ -s "$KEY" ] || return 1
    openssl x509 -checkend 0 -noout -in "$CERT" >/dev/null 2>&1 || return 1
    san=$(openssl x509 -noout -ext subjectAltName -in "$CERT" 2>/dev/null) || return 1
    printf '%s' "$san" | grep -q 'DNS:localhost' || return 1
    printf '%s' "$san" | grep -q 'IP Address:127.0.0.1' || return 1
    openssl x509 -in "$CERT" -noout -pubkey > /tmp/tls-cert-pub.pem 2>/dev/null || return 1
    openssl pkey -in "$KEY" -pubout > /tmp/tls-key-pub.pem 2>/dev/null || return 1
    cmp -s /tmp/tls-cert-pub.pem /tmp/tls-key-pub.pem
}

if is_reusable; then
    echo "40-generate-tls: giữ chứng chỉ hiện có trong volume (còn hạn, khớp khóa, đúng SAN)."
else
    echo "40-generate-tls: tạo chứng chỉ tự ký mới (hiệu lực ${DAYS} ngày)."
    umask 077
    openssl req -x509 -newkey rsa:2048 -sha256 -days "$DAYS" -nodes \
        -keyout "$KEY.tmp" -out "$CERT.tmp" \
        -subj "/CN=localhost" -addext "$SAN" >/dev/null 2>&1
    chmod 0600 "$KEY.tmp"
    chmod 0644 "$CERT.tmp"
    mv "$KEY.tmp" "$KEY"
    mv "$CERT.tmp" "$CERT"
fi
rm -f /tmp/tls-cert-pub.pem /tmp/tls-key-pub.pem
