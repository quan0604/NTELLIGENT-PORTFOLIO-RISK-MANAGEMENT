#!/bin/sh
# Nạp dữ liệu mẫu cho bản demo (T17-IMP-2, mục 1). Chạy sau khi stack đã lên và migrate đã xong.
#
#   sh demo-seed.sh <email-quản-trị>
#
# - Nạp danh mục tài sản từ app/market_data/data/asset_catalog.json (idempotent).
# - Nạp giá mẫu từ app/market_data/data/price_history_demo.csv với cờ --simulated (idempotent).
# - Tạo tài khoản quản trị viên. Mật khẩu đọc từ biến môi trường ADMIN_PASSWORD (nếu chưa có thì hỏi,
#   không hiển thị). Không in, không ghi log mật khẩu.
#
# Cả ba lệnh chạy trong container một lần của image backend, dùng DATABASE_URL của compose.
# Chạy lần hai không lỗi và không nhân đôi dữ liệu.
set -eu

here=$(CDPATH= cd -- "$(dirname -- "$0")" && pwd)
cd "$here"

email="${1:-}"
if [ -z "$email" ]; then
    echo "Dùng: sh demo-seed.sh <email-quản-trị>" >&2
    exit 2
fi

if [ -z "${ADMIN_PASSWORD:-}" ]; then
    printf 'Mật khẩu quản trị viên (không hiển thị): ' >&2
    stty -echo 2>/dev/null || true
    IFS= read -r ADMIN_PASSWORD
    stty echo 2>/dev/null || true
    printf '\n' >&2
    export ADMIN_PASSWORD
fi

if [ -z "$ADMIN_PASSWORD" ]; then
    echo "Mật khẩu rỗng. Đặt ADMIN_PASSWORD hoặc nhập khi được hỏi." >&2
    exit 2
fi

compose() {
    docker compose -f compose.yaml "$@"
}

echo "== Bước 1/3: nạp danh mục tài sản =="
compose run --rm --no-deps -T backend \
    python -m app.cli seed-assets --file app/market_data/data/asset_catalog.json

echo "== Bước 2/3: nạp giá mẫu (--simulated) =="
compose run --rm --no-deps -T backend \
    python -m app.cli import-prices --file app/market_data/data/price_history_demo.csv --simulated

echo "== Bước 3/3: tạo tài khoản quản trị viên =="
set +e
output=$(compose run --rm --no-deps -T -e ADMIN_PASSWORD backend \
    python -m app.cli create-admin --email "$email" 2>&1)
status=$?
set -e
printf '%s\n' "$output"
if [ "$status" -ne 0 ]; then
    if printf '%s' "$output" | grep -q 'đã có tài khoản'; then
        echo "Tài khoản quản trị đã tồn tại; giữ nguyên (idempotent)."
    else
        echo "Tạo tài khoản quản trị thất bại (mã $status)." >&2
        exit "$status"
    fi
fi

echo "Đã nạp dữ liệu demo."
