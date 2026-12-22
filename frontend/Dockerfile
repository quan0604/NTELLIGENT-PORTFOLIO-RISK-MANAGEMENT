# Giao diện production (T17). Giai đoạn 1: build Vite trong stage Node, rồi phục vụ file tĩnh bằng Nginx không root.
# Giao diện gọi API bằng đường dẫn tương đối /api, nên Nginx biên (deploy/nginx) chuyển tiếp /api sang backend.

FROM node:22-bookworm-slim AS build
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

FROM nginxinc/nginx-unprivileged:1.27-alpine
# SEC-02: định danh image theo revision.
ARG GIT_SHA=unknown
LABEL org.opencontainers.image.revision=$GIT_SHA \
      org.opencontainers.image.source="https://github.com/quan0604/NTELLIGENT-PORTFOLIO-RISK-MANAGEMENT" \
      org.opencontainers.image.title="iprm-frontend"
COPY nginx-static.conf /etc/nginx/conf.d/default.conf
COPY --from=build /src/dist /usr/share/nginx/html
EXPOSE 8080
