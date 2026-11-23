"""Ghi nguồn T23/T24 cụ thể cho từng dòng 'chờ' trong ma trận trường T22.

Chạy: python docs/tv1/v2/kiem-tra/fill_t23_sources.py
Sửa tại chỗ ma trận: cột Nguồn của dòng TT=chờ → "<chờ T23|T24> · <operation> + <ví dụ/fixture>".

Bản đồ dưới đây là *nguồn cần nhận*, không phải nguồn đã có: T23 (OpenAPI 2.0.0 + mau/*.json) do TV2,
T24 (đặc tả + fixture FX-n) do TV3. Khi các DO bàn giao, đối chiếu và đổi "chờ" thành "đã khớp".
"""

from __future__ import annotations

import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[4]
MATRIX = ROOT / "docs" / "tv1" / "v2" / "ma-tran-truong-ui-api.md"

SOURCES = {
    "E1": "chờ T23 · getPortfolios + mau/danh-muc.json",
    "E2": "chờ T23 · createPortfolio + mau/danh-muc.json",
    "E3": "chờ T23 · getHoldings + mau/holdings.json",
    "E4": "chờ T23 · postTransaction + mau/giao-dich.json",
    "E5": "chờ T23 · getValuation + mau/dinh-gia.json",
    "E6": "chờ T23 · getPerformance + mau/hieu-suat.json",
    "E7": "chờ T23 · getAllocation + mau/phan-bo.json",
    "E8": "chờ T23 · getRisk + mau/rui-ro.json",
    "E9": "chờ T23 · getExchanges + mau/exchanges.json",
    "E10": "chờ T23 · getFeeSchedules + T24 FX-1",
    "E11": "chờ T23 · getFxRates + T24 FX-3",
    "E12": "chờ T23 · getImportTemplates",
    "E13": "chờ T23 · createImport + mau/import-preview.json + T24 FX-4",
    "E14": "chờ T23 · commitImport + mau/import-commit.json + T24 FX-4",
    "E15": "chờ T23 · listImports",
    "E16": "chờ T23 · getBenchmarks",
    "E17": "chờ T23 · getBenchmark + T24 FX-5",
    "E18": "chờ T23 · createWatchlist",
    "E19": "chờ T23 · addWatchlistItem",
    "E20": "chờ T23 · getWatchlistQuotes + mau/watchlist-quotes.json",
    "E21": "chờ T23 · screenAssets",
    "E22": "chờ T23 · createAlertRule + T24 FX-7",
    "E23": "chờ T23 · listAlertEvents + mau/alert-events.json",
    "E24": "chờ T23 · listNotifications",
    "E25": "chờ T23 · createPaperGroup + T24 FX-6",
    "E26": "chờ T23 · createPaperOrder + T24 FX-6",
    "E27": "chờ T23 · getLeaderboard + T24 FX-6",
    "E28": "chờ T23 · createReport + mau/report-job.json",
    "E29": "chờ T23 · getReport + mau/report-job.json",
    "E30": "chờ T23 · createAiSummary + mau/ai-summary.json + T34/V5 FX-8",
    "E31": "chờ T23 · getAssistantNews + mau/ai-news.json + T34/V5 FX-8",
    "E32": "chờ T23 · getAssistantUsage + mau/ai-usage.json",
    "E33": "chờ T23 · THIẾU endpoint bật/tắt AI — DO TV2 bổ sung",
}


def main() -> int:
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    raw = MATRIX.read_text(encoding="utf-8")
    newline = "\r\n" if "\r\n" in raw else "\n"
    lines = raw.split(newline)
    changed = 0
    unchanged_unknown = 0
    for index, line in enumerate(lines):
        if not line.startswith("| MT-"):
            continue
        cells = [cell.strip() for cell in line.strip().strip("|").split("|")]
        if len(cells) != 9:
            continue
        if cells[8] != "chờ":
            continue
        match = re.search(r"E\d+", cells[1])
        if not match:
            continue
        source = SOURCES.get(match.group(0))
        if not source:
            unchanged_unknown += 1
            continue
        if cells[7] != source:
            cells[7] = source
            lines[index] = "| " + " | ".join(cells) + " |"
            changed += 1
    MATRIX.write_text(newline.join(lines), encoding="utf-8")
    print(f"Đã ghi nguồn T23/T24 cho {changed} dòng 'chờ' (không rõ nguồn: {unchanged_unknown})")
    return 0


if __name__ == "__main__":
    sys.exit(main())
