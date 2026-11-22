"""Kiểm SHA-256 của hồ sơ T22 trên **byte gốc trong Git** (tránh lệch do LF/CRLF).

Chạy:
    python docs/tv1/v2/kiem-tra/verify_manifest.py                 # so với HEAD
    python docs/tv1/v2/kiem-tra/verify_manifest.py --ref <sha>     # so với commit cụ thể
    python docs/tv1/v2/kiem-tra/verify_manifest.py --mode both     # thêm so bản working tree

Vì sao cần: `.gitattributes` của repo chuyển EOL khi checkout, nên SHA-256 trên đĩa có thể khác SHA-256 của
blob trong Git. Manifest được tính trên nội dung blob (byte gốc), nên phải đọc bằng `git cat-file -p`.
Chế độ worktree chỉ để phát hiện lệch EOL, không dùng làm nguồn chấp nhận.
"""

from __future__ import annotations

import argparse
import hashlib
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[4]
PREFIX = "docs/tv1/v2/"
DEFAULT_MANIFEST = ROOT / PREFIX / "manifest-sha256.txt"

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8")


def git_blob(ref: str, relpath: str) -> bytes:
    result = subprocess.run(
        ["git", "-C", str(ROOT), "cat-file", "-p", f"{ref}:{PREFIX}{relpath}"],
        capture_output=True,
        check=False,
    )
    if result.returncode != 0:
        raise FileNotFoundError(result.stderr.decode("utf-8", "replace").strip())
    return result.stdout


def sha256(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--ref", default="HEAD")
    parser.add_argument("--manifest", default=str(DEFAULT_MANIFEST))
    parser.add_argument("--mode", choices=["git", "worktree", "both"], default="git")
    args = parser.parse_args()

    manifest_path = Path(args.manifest)
    if not manifest_path.is_absolute():
        manifest_path = (ROOT / manifest_path).resolve()
    if not manifest_path.is_file():
        print(f"FAIL  không thấy manifest: {manifest_path}")
        return 1

    entries = []
    for line in manifest_path.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if not line:
            continue
        digest, relpath = line.split("  ", 1)
        entries.append((digest.strip(), relpath.strip()))
    print(f"Manifest: {manifest_path.relative_to(ROOT)} · {len(entries)} tệp · ref {args.ref}")

    failures = 0
    for digest, relpath in entries:
        blob_ok = True
        try:
            blob_digest = sha256(git_blob(args.ref, relpath))
        except FileNotFoundError as exc:
            blob_digest = f"<thiếu>: {exc}"
            blob_ok = False
        blob_match = blob_digest == digest
        if not blob_match:
            failures += 1
        status = "PASS" if blob_match else "FAIL"
        print(f"{status}  git    {relpath}  {digest[:12]}…")

        if args.mode in {"worktree", "both"}:
            file_path = ROOT / PREFIX / relpath
            work_digest = sha256(file_path.read_bytes()) if file_path.is_file() else "<thiếu>"
            work_match = work_digest == digest
            eol_note = ""
            if not work_match and file_path.is_file():
                normalized = file_path.read_bytes().replace(b"\r\n", b"\n")
                eol_note = " (khác EOL — bỏ qua khi kiểm byte gốc Git)" if sha256(normalized) == digest else " (nội dung khác)"
            print(f"{'PASS' if work_match else 'WARN'}  worktree {relpath}{eol_note}")

    print()
    print(f"Kết quả: {len(entries) - failures}/{len(entries)} tệp khớp byte gốc Git")
    print("KẾT LUẬN: PASS" if failures == 0 else "KẾT LUẬN: FAIL")
    return 0 if failures == 0 else 1


if __name__ == "__main__":
    sys.exit(main())
