"""Record CNA version ranges for Python binary matches in the final Grype scan."""
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
import json
from pathlib import Path
import requests

root = Path(__file__).resolve().parent / "5e2548f"
scan = json.loads((root / "backend-grype.json").read_text(encoding="utf-8-sig"))
matches = [m for m in scan["matches"] if m["artifact"]["type"] == "binary"
           and m["artifact"]["name"] == "python"]
assert len(matches) == 15 and all(m["artifact"]["version"] == "3.12.16" for m in matches)
ids = sorted({m["vulnerability"]["id"] for m in matches})


def get(cve):
    url = "https://cveawg.mitre.org/api/cve/" + cve
    response = requests.get(url, timeout=40)
    response.raise_for_status()
    record = response.json()["containers"]["cna"]
    return cve, {
        "url": url,
        "provider": record["providerMetadata"]["shortName"],
        "affected": record.get("affected", []),
        "references": [r["url"] for r in record.get("references", [])],
    }


with ThreadPoolExecutor(max_workers=3) as pool:
    records = dict(pool.map(get, ids))
output = {"captured_utc": datetime.now(timezone.utc).isoformat(),
          "image_python_version": "3.12.16", "records": records}
(root / "python-cna.json").write_text(json.dumps(output, indent=2, ensure_ascii=False) + "\n", encoding="utf-8", newline="\n")
print("PASS", len(records), "Python CNA records")
