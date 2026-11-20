#!/bin/sh
# Sao lưu volume PostgreSQL của bản demo (T17-IMP-2, mục 5e).
#
#   sh backup.sh
#   sh backup.sh -p <tên-project>
#
# Tên project mặc định là iprm-demo, hoặc lấy từ biến môi trường COMPOSE_PROJECT_NAME; tham số -p/--project
# được ưu tiên cao nhất. Tên này được truyền bằng -p cho mọi lệnh compose.
#
# Dùng pg_dump -Fc trong container postgres, ghi ra deploy/backups/iprm_<UTC>.dump.
# Thư mục backups/ nằm trong .gitignore và không được đưa vào image.
# Khôi phục: xem README.md (mục "Sao lưu và khôi phục").
set -eu

here=$(CDPATH= cd -- "$(dirname -- "$0")" && pwd)
cd "$here"

project="${COMPOSE_PROJECT_NAME:-iprm-demo}"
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
            echo "Tham số không hợp lệ: $1" >&2
            exit 2
            ;;
    esac
done

case "$project" in
    ""|*[!a-z0-9_-]*)
        echo "Tên project không hợp lệ: '$project' (chỉ chữ thường, số, dấu - và _)." >&2
        exit 2
        ;;
esac

mkdir -p backups
stamp=$(date -u +%Y%m%dT%H%M%SZ)
target="backups/iprm_${stamp}.dump"
temporary="${target}.tmp"

echo "Đang sao lưu PostgreSQL của project $project vào $target ..."
if ! docker compose -p "$project" -f compose.yaml exec -T postgres pg_dump -U iprm -d iprm -Fc > "$temporary"; then
    rm -f "$temporary"
    echo "Sao lưu thất bại. Kiểm tra dịch vụ postgres của project $project còn chạy không." >&2
    exit 1
fi

if [ ! -s "$temporary" ]; then
    rm -f "$temporary"
    echo "Tệp sao lưu rỗng; không giữ lại." >&2
    exit 1
fi

mv "$temporary" "$target"
size=$(wc -c < "$target" | tr -d ' ')
echo "Đã tạo $target ($size byte)."
echo "Khôi phục: docker compose -p $project -f compose.yaml exec -T postgres pg_restore -U iprm -d iprm --clean --if-exists < $target"
