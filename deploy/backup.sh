#!/bin/sh
# Sao lưu volume PostgreSQL của bản demo (T17-IMP-2, mục 5e).
#
#   sh backup.sh
#
# Dùng pg_dump -Fc trong container postgres, ghi ra deploy/backups/iprm_<UTC>.dump.
# Thư mục backups/ nằm trong .gitignore và không được đưa vào image.
# Khôi phục: xem README.md (mục "Sao lưu và khôi phục").
set -eu

here=$(CDPATH= cd -- "$(dirname -- "$0")" && pwd)
cd "$here"

mkdir -p backups
stamp=$(date -u +%Y%m%dT%H%M%SZ)
target="backups/iprm_${stamp}.dump"
temporary="${target}.tmp"

echo "Đang sao lưu PostgreSQL vào $target ..."
if ! docker compose -f compose.yaml exec -T postgres pg_dump -U iprm -d iprm -Fc > "$temporary"; then
    rm -f "$temporary"
    echo "Sao lưu thất bại. Kiểm tra dịch vụ postgres còn chạy không." >&2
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
echo "Khôi phục: docker compose -f compose.yaml exec -T postgres pg_restore -U iprm -d iprm --clean --if-exists < $target"
