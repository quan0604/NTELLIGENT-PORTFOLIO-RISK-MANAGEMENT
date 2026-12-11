# Giao diện production (T17). Giai đoạn 1: build Vite trong stage Node, rồi phục vụ file tĩnh bằng Nginx không root.
# Giao diện gọi API bằng đường dẫn tương đối /api, nên Nginx biên (deploy/nginx) chuyển tiếp /api sang backend.

FROM node:22-bookworm-slim AS build
WORKDIR /src
COPY package.json package-lock.json ./
RUN npm ci --no-audit --no-fund
COPY . .
# Giao diện v2 là mặc định từ bản 2.0. Dựng giao diện v1 bằng VITE_UI_V2=false.
ARG VITE_UI_V2=true
ENV VITE_UI_V2=${VITE_UI_V2}
RUN npm run build

FROM nginxinc/nginx-unprivileged:1.27-alpine
COPY nginx-static.conf /etc/nginx/conf.d/default.conf
COPY --from=build /src/dist /usr/share/nginx/html
EXPOSE 8080
