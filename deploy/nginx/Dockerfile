# Image edge Nginx của bản demo (T17): HTTPS, chuyển tiếp /api và giao diện, chặn tài liệu API.
# Chứng chỉ tự ký KHÔNG được tạo lúc build (T17-IMP-1b, S1). Script 40-generate-tls.sh tạo chứng chỉ khi
# container khởi động, ghi vào volume edge_tls và tái sử dụng khi khởi động lại. Khóa riêng không nằm trong image.
# T17-IMP-2: default.conf.template được image nginx render lúc khởi động (cổng HTTPS, HSTS theo biến môi trường).
# SEC-02: thêm 46-csp.sh và map HSTS theo hostname.
#
# SEC-02 (2026-12-23): nâng base từ nginx 1.27 (đã hết hỗ trợ) lên nginx 1.30 stable
# (Alpine 3.24, còn hỗ trợ) và nâng gói APK có bản vá. Base ghim digest để build lặp lại được;
# digest lấy từ Docker Hub ngày 2026-12-23.

FROM nginx:1.30-alpine@sha256:83cc137be6094da4a311e2882a048eb15d463ff06250f4c05dd611d27468bdce

# SEC-02: định danh image theo revision.
ARG GIT_SHA=unknown
LABEL org.opencontainers.image.revision=$GIT_SHA \
      org.opencontainers.image.source="https://github.com/quan0604/NTELLIGENT-PORTFOLIO-RISK-MANAGEMENT" \
      org.opencontainers.image.title="iprm-edge"

# openssl giữ lại để script khởi động tạo và kiểm tra chứng chỉ.
RUN apk upgrade --no-cache \
 && apk add --no-cache openssl \
 && mkdir -p /etc/nginx/tls /etc/nginx/templates

COPY 40-generate-tls.sh /docker-entrypoint.d/40-generate-tls.sh
COPY 45-hsts.sh /docker-entrypoint.d/45-hsts.sh
COPY 46-csp.sh /docker-entrypoint.d/46-csp.sh
RUN chmod 0755 /docker-entrypoint.d/40-generate-tls.sh /docker-entrypoint.d/45-hsts.sh /docker-entrypoint.d/46-csp.sh

# Template: 20-envsubst-on-templates.sh thay ${EDGE_HTTPS_PORT} rồi ghi ra /etc/nginx/conf.d/default.conf.
COPY default.conf.template /etc/nginx/templates/default.conf.template

# HSTS/CSP tắt cho tới khi 45-hsts.sh/46-csp.sh ghi đè theo biến môi trường. Các tệp này được include
# trong default.conf; hsts-map.inc phải tồn tại vì khai báo map $hsts_value.
RUN printf 'map $host $hsts_value {\n    default "";\n}\n' > /etc/nginx/conf.d/hsts-map.inc \
 && printf '# HSTS tắt (mặc định ban đầu).\nadd_header Strict-Transport-Security $hsts_value always;\n' > /etc/nginx/conf.d/hsts.inc \
 && printf '# CSP tắt (mặc định ban đầu).\n' > /etc/nginx/conf.d/csp.inc

EXPOSE 80 443
