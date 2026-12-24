"""Record Debian source-package status and upstream references for SEC-02 CVEs."""
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
from html.parser import HTMLParser
import json
from pathlib import Path
import re
import time
import requests

root = Path(__file__).resolve().parent / "5e2548f"
report = root.parents[1] / "SEC-02-ban-giao-5e2548f.md"
ids = sorted(set(re.findall(r"\[(CVE-[\d-]+)\]", report.read_text(encoding="utf-8-sig"))))
assert len(ids) == 23


class TrackerParser(HTMLParser):
    def __init__(self):
        super().__init__()
        self.tables = []
        self.table = self.row = self.cell = None
        self.in_pre = False
        self.notes = []
        self.links = []

    def handle_starttag(self, tag, attrs):
        if tag == "table":
            self.table = []
            self.tables.append(self.table)
        elif tag == "tr" and self.table is not None:
            self.row = []
            self.table.append(self.row)
        elif tag in ("td", "th") and self.row is not None:
            self.cell = []
            self.row.append(self.cell)
        elif tag == "pre":
            self.in_pre = True
        elif tag == "br" and self.in_pre:
            self.notes.append("\n")
        elif tag == "a" and self.in_pre:
            href = dict(attrs).get("href", "")
            if href.startswith("https://"):
                self.links.append(href)

    def handle_endtag(self, tag):
        if tag == "table":
            self.table = self.row = self.cell = None
        elif tag == "tr":
            self.row = self.cell = None
        elif tag in ("td", "th"):
            self.cell = None
        elif tag == "pre":
            self.in_pre = False

    def handle_data(self, data):
        if self.cell is not None:
            self.cell.append(data)
        if self.in_pre:
            self.notes.append(data)

    def rows(self, index):
        return [[" ".join("".join(cell).split()) for cell in row] for row in self.tables[index]]


def collect(cve):
    url = "https://security-tracker.debian.org/tracker/" + cve
    for attempt in range(3):
        try:
            response = requests.get(url, timeout=40)
            response.raise_for_status()
            break
        except requests.RequestException:
            if attempt == 2:
                raise
            time.sleep(2 ** attempt)
    parser = TrackerParser()
    parser.feed(response.text)
    tables = parser.tables
    index = next(i for i, table in enumerate(tables) if table and
                 ["".join(c).strip() for c in table[0]] == ["Source Package", "Release", "Version", "Status"])
    source_rows = parser.rows(index)
    fixed_rows = parser.rows(index + 1) if len(tables) > index + 1 else []
    trixie = [row for row in source_rows[1:] if any(r.strip() in ("trixie", "trixie (security)") for r in row[1].split(","))]
    assert trixie, cve
    return {"url": url, "trixie": trixie, "fixed_versions": fixed_rows[1:],
            "notes": "".join(parser.notes).strip(), "upstream_references": list(dict.fromkeys(parser.links))}


with ThreadPoolExecutor(max_workers=3) as pool:
    records = dict(zip(ids, pool.map(collect, ids)))
result = {"captured_utc": datetime.now(timezone.utc).isoformat(), "source": "Debian Security Tracker",
          "records": records}
(root / "debian-upstream.json").write_text(json.dumps(result, indent=2, ensure_ascii=False) + "\n", encoding="utf-8", newline="\n")
print("PASS", len(records), "Debian tracker records")
