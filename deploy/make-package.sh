#!/bin/sh
# Tạo gói bản nộp ZIP từ một commit của repo bằng git archive (T20-IMP-2).
#
#   sh make-package.sh -o /mnt/c/ban-nop
#   sh make-package.sh -o /mnt/c/ban-nop -n ban-nop-demo 3f2a9c1
#
# Tham số:
#   -o, --out-dir DIR   thư mục đầu ra (bắt buộc); không được nằm trong repo
#   -n, --name NAME     tên gói, không cần đuôi .zip (mặc định iprm-submission-<7 ký tự SHA>)
#   ref                 tên nhánh, tag hoặc SHA; mặc định origin/main
#
# Ghi ra DIR: <tên>.zip, MANIFEST.txt và SHA256SUMS. Trong gói, mọi tệp nằm dưới iprm-submission-<7 ký tự SHA>/.
# Loại khỏi gói: Ke_hoach_phan_cong/ và .github/. Mọi tệp khác đã theo dõi trong commit đều có mặt.
# Cùng một commit cho cùng SHA-256 khi tạo lại; mã VERSION đọc từ commit (xem docs/tv2/goi-nop.md).
# Không ghi vào repo, không tạo tag, không push, không đọc mật khẩu, không chạm Docker.
# Mỗi gói nên dùng một thư mục đầu ra: MANIFEST.txt và SHA256SUMS được ghi đè theo mỗi lần chạy.
set -eu
LC_ALL=C
export LC_ALL

here=$(CDPATH= cd -- "$(dirname -- "$0")" && pwd)
repo=$(CDPATH= cd -- "$(git -C "$here" rev-parse --show-toplevel)" && pwd)

out_dir=""
name=""
ref="origin/main"
seen_ref=0
while [ "$#" -gt 0 ]; do
    case "$1" in
        -o|--out-dir)
            if [ "$#" -lt 2 ]; then
                echo "Thiếu thư mục sau $1." >&2
                exit 2
            fi
            out_dir="$2"
            shift 2
            ;;
        -n|--name)
            if [ "$#" -lt 2 ]; then
                echo "Thiếu tên gói sau $1." >&2
                exit 2
            fi
            name="$2"
            shift 2
            ;;
        -*)
            echo "Tham số không hỗ trợ: $1" >&2
            exit 2
            ;;
        *)
            if [ "$seen_ref" -eq 1 ]; then
                echo "Chỉ nhận một ref." >&2
                exit 2
            fi
            ref="$1"
            seen_ref=1
            shift
            ;;
    esac
done

if [ -z "$out_dir" ]; then
    echo "Thiếu -o <thư-mục-đầu-ra>. Thư mục này phải nằm ngoài repo." >&2
    exit 2
fi

if ! sha=$(git -C "$repo" rev-parse --verify --quiet "$ref^{commit}"); then
    echo "Ref '$ref' không phân giải được thành commit." >&2
    exit 1
fi

short=$(printf '%s' "$sha" | cut -c1-7)
prefix="iprm-submission-$short"
if [ -z "$name" ]; then
    name="$prefix"
fi
name=${name%.zip}
case "$name" in
    ""|.*|*[!A-Za-z0-9._-]*)
        echo "Tên gói không hợp lệ: '$name' (chỉ chữ, số, dấu . _ -; không bắt đầu bằng dấu chấm)." >&2
        exit 2
        ;;
esac

mkdir -p -- "$out_dir"
out=$(CDPATH= cd -- "$out_dir" && pwd)
case "$out/" in
    "$repo/"*)
        echo "Thư mục đầu ra nằm trong repo ($out). Chọn thư mục ngoài repo." >&2
        exit 2
        ;;
esac

work=$(mktemp -d "$out/.make-package.XXXXXX")
trap 'rm -rf -- "$work"' EXIT INT TERM HUP

git -C "$repo" -c core.autocrlf=false -c core.quotepath=off archive --format=zip \
    --prefix="$prefix/" --output="$work/$name.zip" "$sha" \
    -- . ':(exclude)Ke_hoach_phan_cong' ':(exclude).github'

git -C "$repo" -c core.quotepath=off ls-tree -r --name-only "$sha" \
    | grep -v -e '^Ke_hoach_phan_cong/' -e '^\.github/' \
    | sort > "$work/MANIFEST.txt"

zip_hash=$(sha256sum "$work/$name.zip" | cut -d' ' -f1)
manifest_hash=$(sha256sum "$work/MANIFEST.txt" | cut -d' ' -f1)
printf '%s  %s\n%s  %s\n' "$zip_hash" "$name.zip" "$manifest_hash" "MANIFEST.txt" > "$work/SHA256SUMS"

size=$(wc -c < "$work/$name.zip" | tr -d ' ')
count=$(wc -l < "$work/MANIFEST.txt" | tr -d ' ')

mv -f -- "$work/$name.zip" "$out/$name.zip"
mv -f -- "$work/MANIFEST.txt" "$out/MANIFEST.txt"
mv -f -- "$work/SHA256SUMS" "$out/SHA256SUMS"

echo "Commit: $sha"
echo "Gói: $out/$name.zip"
echo "Kích thước: $size byte"
echo "SHA-256 gói: $zip_hash"
echo "Số tệp: $count (xem $out/MANIFEST.txt)"
echo "SHA256SUMS: $out/SHA256SUMS"
