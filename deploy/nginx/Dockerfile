# Cổng vào duy nhất của bản demo (T17): HTTPS, chuyển tiếp /api và giao diện, chặn tài liệu API.
# Chứng chỉ tự ký KHÔNG được tạo lúc build (T17-IMP-1b, S1). Script 40-generate-tls.sh tạo chứng chỉ khi
# container khởi động, ghi vào volume edge_tls và tái sử dụng khi khởi động lại. Khóa riêng không nằm trong image.
# T17-IMP-2: default.conf.template được image nginx render lúc khởi động (cổng HTTPS, HSTS theo biến môi trường).

FROM nginx:1.27-alpine

# openssl giữ lại để script khởi động tạo và kiểm tra chứng chỉ.
RUN apk add --no-cache openssl \
 && mkdir -p /etc/nginx/tls /etc/nginx/templates

COPY 40-generate-tls.sh /docker-entrypoint.d/40-generate-tls.sh
COPY 45-hsts.sh /docker-entrypoint.d/45-hsts.sh
RUN chmod 0755 /docker-entrypoint.d/40-generate-tls.sh /docker-entrypoint.d/45-hsts.sh

# Template: 20-envsubst-on-templates.sh thay ${EDGE_HTTPS_PORT} rồi ghi ra /etc/nginx/conf.d/default.conf.
COPY default.conf.template /etc/nginx/templates/default.conf.template

# HSTS tắt cho tới khi 45-hsts.sh ghi đè (nếu EDGE_HSTS_MAX_AGE > 0). Tệp này được include trong default.conf.
RUN printf '# HSTS tắt (mặc định ban đầu).\n' > /etc/nginx/conf.d/hsts.inc

EXPOSE 80 443
