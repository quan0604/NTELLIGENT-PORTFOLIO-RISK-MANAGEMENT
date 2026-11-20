# Giao diện production (T17). Giai đoạn 1: build Vite trong stage Node, rồi phục vụ file tĩnh bằng Nginx không root.
# Giao diện gọi API bằng đường dẫn tương đối /api, nên Nginx biên (deploy/nginx) chuyển tiếp /api sang backend.

FROM node:22-bookworm-slim AS build
WORKDIR /src
COPY package.json package-lock.json ./
RUN npm ci --no-audit --no-fund
COPY . .
RUN npm run build

FROM nginxinc/nginx-unprivileged:1.27-alpine
COPY nginx-static.conf /etc/nginx/conf.d/default.conf
COPY --from=build /src/dist /usr/share/nginx/html
EXPOSE 8080
