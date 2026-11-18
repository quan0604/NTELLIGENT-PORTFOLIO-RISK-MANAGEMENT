# Cổng vào duy nhất của bản demo (T17): HTTPS, chuyển tiếp /api và giao diện, chặn tài liệu API.
# Chứng chỉ tự ký được tạo lúc build (yêu cầu T17). Khóa riêng nằm trong layer image: chỉ dùng cho demo cục bộ,
# không dùng cho môi trường thật. Xem docs/tv2/trien-khai.md mục 6.

FROM nginx:1.27-alpine

RUN apk add --no-cache openssl \
 && mkdir -p /etc/nginx/tls \
 && openssl req -x509 -newkey rsa:2048 -sha256 -days 90 -nodes \
      -keyout /etc/nginx/tls/key.pem -out /etc/nginx/tls/cert.pem \
      -subj "/CN=localhost" \
      -addext "subjectAltName=DNS:localhost,IP:127.0.0.1" \
 && chmod 0644 /etc/nginx/tls/cert.pem /etc/nginx/tls/key.pem \
 && apk del openssl

COPY default.conf /etc/nginx/conf.d/default.conf

EXPOSE 80 443
