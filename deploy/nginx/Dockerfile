# Cổng vào duy nhất của bản demo (T17): HTTPS, chuyển tiếp /api và giao diện, chặn tài liệu API.
# Chứng chỉ tự ký KHÔNG được tạo lúc build (T17-IMP-1b, S1). Script 40-generate-tls.sh tạo chứng chỉ khi
# container khởi động, ghi vào volume edge_tls và tái sử dụng khi khởi động lại. Khóa riêng không nằm trong image.

FROM nginx:1.27-alpine

# openssl giữ lại để script khởi động tạo và kiểm tra chứng chỉ.
RUN apk add --no-cache openssl \
 && mkdir -p /etc/nginx/tls

COPY 40-generate-tls.sh /docker-entrypoint.d/40-generate-tls.sh
RUN chmod 0755 /docker-entrypoint.d/40-generate-tls.sh

COPY default.conf /etc/nginx/conf.d/default.conf

EXPOSE 80 443
