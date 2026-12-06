"""Bố cục PDF của báo cáo (V2 đợt 3, không cần PostgreSQL): độ rộng bảng giao dịch và tiêu đề không bị tách khỏi bảng."""

from __future__ import annotations

from io import BytesIO

import pytest
from pypdf import PdfReader

from app.services import reports
from app.services.reports import ReportDoc, ReportSection, ReportTable

CONTENT_WIDTH = 510


def test_transaction_table_widths_fit_the_content_width() -> None:
    # Bảng giao dịch có 8 cột; tổng độ rộng không được vượt 510 pt như đặc tả của ReportTable.
    widths = reports.TXN_COL_WIDTHS
    assert len(widths) == len(["Ngày", "Loại", "Mã", "Số lượng", "Giá", "Số tiền", "Phí", "Thuế"])
    assert sum(widths) <= CONTENT_WIDTH, sum(widths)


def _pages(data: bytes) -> list[str]:
    return [page.extract_text() or "" for page in PdfReader(BytesIO(data)).pages]


@pytest.mark.parametrize("filler", range(1, 130))
def test_heading_stays_on_the_same_page_as_its_table(filler: int) -> None:
    # Đệm nhiều dòng để tiêu đề bảng rơi vào cuối trang ở một số độ dài; tiêu đề phải đi cùng dòng đầu của bảng.
    doc = ReportDoc(
        title="Kiểm bố cục",
        meta=[("Danh mục", "Thử")],
        sections=[
            ReportSection("Phần đệm", [(f"Dòng đệm {i}", "1") for i in range(filler)]),
            ReportSection("Phần đích", [("Mục", "1")]),
        ],
        tables=[ReportTable("Phân bổ theo mã", ["Mã", "Giá trị"], [["AAA", "1"]])],
    )
    pages = _pages(reports.render_pdf(doc))
    heading_page = next(i for i, text in enumerate(pages) if "Phân bổ theo mã" in text)
    assert "Mã" in pages[heading_page], f"tiêu đề nằm cuối trang {heading_page + 1}, bảng sang trang sau"
