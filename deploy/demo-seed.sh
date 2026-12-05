#!/bin/sh
# Nạp dữ liệu mẫu cho bản demo (T17-IMP-2, mục 1). Chạy sau khi stack đã lên và migrate đã xong.
#
#   sh demo-seed.sh <email-quản-trị>
#   sh demo-seed.sh -p <tên-project> <email-quản-trị>
#
# Tên project mặc định là iprm-demo, hoặc lấy từ biến môi trường COMPOSE_PROJECT_NAME; tham số -p/--project
# được ưu tiên cao nhất. Tên này được truyền bằng -p cho mọi lệnh compose, nên khi chạy hai project song
# song script chỉ tác động lên đúng project được chọn.
#
# - Nạp danh mục tài sản từ app/market_data/data/asset_catalog.json (idempotent).
# - Nạp giá mẫu từ app/market_data/data/price_history_demo.csv với cờ --simulated (idempotent).
# - Nạp lịch và biểu phí demo bằng `python -m app.cli seed-markets` (idempotent): gồm lịch XNAS mô phỏng,
#   phạm vi 2026-01-02 đến 2027-12-31, và lịch VN. Cùng bước này nạp mẫu nhập (IPRM, hai CTCK mô phỏng)
#   và chỉ số mô phỏng VNINDEX, VN30, SPX.
# - Tạo tài khoản quản trị viên. Mật khẩu đọc từ biến môi trường ADMIN_PASSWORD (nếu chưa có thì hỏi,
#   không hiển thị). Không in, không ghi log mật khẩu.
#
# Cả bốn lệnh chạy trong container một lần của image backend, dùng DATABASE_URL của compose.
# Chạy lần hai không lỗi và không nhân đôi dữ liệu.
#
# IPRM_COMPOSE_EXTRA (tùy chọn): tệp compose chồng thêm vào sau compose.yaml, đường dẫn tương đối với deploy/
# (ví dụ compose.mail.yaml). Không đặt thì chỉ dùng compose.yaml, như trước.
set -eu

here=$(CDPATH= cd -- "$(dirname -- "$0")" && pwd)
cd "$here"

project="${COMPOSE_PROJECT_NAME:-iprm-demo}"
email=""
while [ "$#" -gt 0 ]; do
    case "$1" in
        -p|--project)
            if [ "$#" -lt 2 ]; then
                echo "Thiếu tên project sau $1." >&2
                exit 2
            fi
            project="$2"
            shift 2
            ;;
        *)
            if [ -n "$email" ]; then
                echo "Chỉ nhận một email quản trị." >&2
                exit 2
            fi
            email="$1"
            shift
            ;;
    esac
done

case "$project" in
    ""|*[!a-z0-9_-]*)
        echo "Tên project không hợp lệ: '$project' (chỉ chữ thường, số, dấu - và _)." >&2
        exit 2
        ;;
esac

if [ -z "$email" ]; then
    echo "Dùng: sh demo-seed.sh [-p <tên-project>] <email-quản-trị>" >&2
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
    if [ -n "${IPRM_COMPOSE_EXTRA:-}" ]; then
        docker compose -p "$project" -f compose.yaml -f "$IPRM_COMPOSE_EXTRA" "$@"
    else
        docker compose -p "$project" -f compose.yaml "$@"
    fi
}

echo "== Bước 1/5: nạp danh mục tài sản (project $project) =="
compose run --rm --no-deps -T backend \
    python -m app.cli seed-assets --file app/market_data/data/asset_catalog.json

echo "== Bước 2/5: nạp giá mẫu (--simulated) =="
compose run --rm --no-deps -T backend \
    python -m app.cli import-prices --file app/market_data/data/price_history_demo.csv --simulated

echo "== Bước 3/5: nạp lịch và biểu phí demo (seed-markets; lịch XNAS mô phỏng 2026-01-02..2027-12-31) =="
compose run --rm --no-deps -T backend \
    python -m app.cli seed-markets

echo "== Bước 4/5: tạo tài khoản quản trị viên =="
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

echo "== Bước 5/5: seed bộ v2 (tỷ giá USD/VND, danh mục VN, danh mục đa tiền, nhóm lớp, quy tắc cảnh báo; idempotent) =="
compose run --rm --no-deps -T backend python -m app.cli seed-demo-v2 --email "$email"

echo "Đã nạp dữ liệu demo."
