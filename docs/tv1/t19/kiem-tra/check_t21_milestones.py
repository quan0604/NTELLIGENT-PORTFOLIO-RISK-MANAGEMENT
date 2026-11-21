"""Kiểm hai mốc T21 trong Markdown, DOCX, PPTX và PDF dự thảo (T19-IMP-2 chốt bản xuất).

- Markdown: cả bốn tài liệu.
- DOCX/PPTX: trích toàn bộ text (đoạn, bảng, notes).
- PDF: thử giải nén luồng nội dung để tìm chuỗi; nếu font nhúng mã hóa thì ghi rõ và
  dựa vào ảnh render do lệnh riêng cung cấp.
"""

from __future__ import annotations

import re
import sys
import zlib
from pathlib import Path

from docx import Document
from pptx import Presentation

ROOT = Path(__file__).resolve().parents[4]
DOCS = ROOT / "docs/tv1/t19"
EXPORTS = DOCS / "ban-xuat"
T21_SOURCE = "326265dac9c0e3f7a8587090cb8570a950cbce6c"
T21_QA = "c53b20fda39c3604eff403772ff39a0bacc26f8b"
errors: list[str] = []


def check(label: str, text: str, *, label_scope: str = "") -> None:
    for name, sha in (("T21 nguồn", T21_SOURCE), ("T21-QAC-1 PASS", T21_QA)):
        ok = sha in text
        print(f"{'PASS' if ok else 'FAIL'}  {label}{label_scope} · {name} {sha[:12]}…")
        if not ok:
            errors.append(f"{label}{label_scope}: thiếu {name}")


def main() -> int:
    for name in ("srs-va-so-do.md", "phu-luc-so-do-ky-thuat.md", "khung-bao-cao-va-slide.md", "kich-ban-bao-ve.md"):
        check(f"markdown {name}", (DOCS / name).read_text(encoding="utf-8"))

    docx_path = EXPORTS / "T19-BAO-CAO-du-thao.docx"
    doc = Document(docx_path)
    parts = [p.text for p in doc.paragraphs]
    for table in doc.tables:
        for row in table.rows:
            for cell in row.cells:
                parts.append(cell.text)
    check("DOCX báo cáo (toàn văn)", "\n".join(parts))
    check("DOCX bìa", "\n".join(p.text for p in doc.paragraphs[:6]))

    pptx_path = EXPORTS / "T19-SLIDE-12-du-thao.pptx"
    prs = Presentation(pptx_path)
    slide1 = []
    all_text = []
    for index, slide in enumerate(prs.slides, start=1):
        for shape in slide.shapes:
            if shape.has_text_frame:
                text = shape.text_frame.text
                all_text.append(text)
                if index == 1:
                    slide1.append(text)
        all_text.append(slide.notes_slide.notes_text_frame.text)
    check("PPTX (toàn bộ)", "\n".join(all_text))
    check("PPTX slide 1", "\n".join(slide1))

    for pdf_name in ("T19-BAO-CAO-du-thao.pdf", "T19-SLIDE-12-du-thao.pdf"):
        pdf = EXPORTS / pdf_name
        data = pdf.read_bytes()
        found = {"source": False, "qa": False}
        for match in re.finditer(rb"stream\r?\n", data):
            start = match.end()
            end = data.find(b"endstream", start)
            if end == -1:
                continue
            try:
                decoded = zlib.decompress(data[start:end])
            except zlib.error:
                continue
            if T21_SOURCE.encode() in decoded:
                found["source"] = True
            if T21_QA.encode() in decoded:
                found["qa"] = True
        state = "đọc được chuỗi trong luồng PDF" if all(found.values()) else "không trích được chuỗi (font nhúng mã hóa); xác nhận bằng ảnh render"
        print(f"INFO  {pdf_name}: {state} · nguồn={found['source']} · QA={found['qa']}")

    if errors:
        print(f"\nLỖI ({len(errors)}):")
        for error in errors:
            print("  -", error)
        return 1
    print("\nKhông lỗi: hai mốc T21 có trong Markdown, DOCX và PPTX.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
