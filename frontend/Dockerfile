# Giao diện production (T17). Giai đoạn 1: build Vite trong stage Node, rồi phục vụ file tĩnh bằng Nginx không root.
# Giao diện gọi API bằng đường dẫn tương đối /api, nên Nginx biên (deploy/nginx) chuyển tiếp /api sang backend.
#
# SEC-02 (2026-12-23): Node 24 LTS cho stage build; runtime nâng lên nginx-unprivileged 1.30
# (Alpine 3.24, còn hỗ trợ) và cập nhật toàn bộ gói APK trong image runtime. Base ghim digest
# để build lặp lại được; digest lấy từ Docker Hub ngày 2026-12-23.

FROM node:24-bookworm-slim@sha256:57701ab7c5e907b8a28c043c4ae5dad66156fc2016bc05602f07d688cf2c0202 AS build
WORKDIR /src
COPY package.json package-lock.json ./
RUN npm ci --no-audit --no-fund
COPY . .
# Compose hiện tại truyền VITE_UI_V2=true; nhánh cũ vẫn chọn đúng giao diện v2.
ARG VITE_UI=v3
ARG VITE_UI_V2
RUN if [ "$VITE_UI_V2" = "true" ]; then VITE_UI=v2 npm run build; \
    elif [ "$VITE_UI_V2" = "false" ]; then VITE_UI=v1 npm run build; \
    else VITE_UI="$VITE_UI" npm run build; fi

FROM nginxinc/nginx-unprivileged:1.30-alpine@sha256:f5116ed4606f3eb015dd4a8e28cb9b351476dc0ad4bc6e9f93b19cec130cdf03 AS runtime
# Base unprivileged chạy bằng uid 101; tạm về root để nâng gói APK có bản vá rồi trả lại user nginx.
# Frontend chỉ phục vụ tệp tĩnh nên bỏ các nginx-module không dùng (geoip/image-filter/njs/xslt);
# chúng kéo theo nhiều thư viện C (libxml2, libpng, ...) và làm tăng bề mặt tấn công.
USER root
RUN apk update \
 && apk upgrade --no-cache \
 && apk del nginx-module-geoip nginx-module-image-filter nginx-module-njs nginx-module-xslt \
 && apk add --no-cache nginx=1.30.9-r0 \
 && rm -rf /var/cache/apk/*
USER nginx
# SEC-02: định danh image theo revision.
ARG GIT_SHA=unknown
LABEL org.opencontainers.image.revision=$GIT_SHA \
      org.opencontainers.image.source="https://github.com/quan0604/NTELLIGENT-PORTFOLIO-RISK-MANAGEMENT" \
      org.opencontainers.image.title="iprm-frontend"
COPY nginx-static.conf /etc/nginx/conf.d/default.conf
COPY --from=build /src/dist /usr/share/nginx/html
EXPOSE 8080
