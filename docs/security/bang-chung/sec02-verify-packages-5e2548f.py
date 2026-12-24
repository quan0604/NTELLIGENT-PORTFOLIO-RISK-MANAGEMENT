"""Compare each SBOM's OS/Python package inventory with the pulled image."""
import argparse
import json
from pathlib import Path
import subprocess
import sys

parser = argparse.ArgumentParser()
parser.add_argument("--product-root", required=True, type=Path)
args = parser.parse_args()
root = Path(__file__).resolve().parent / "5e2548f"
tool = args.product_root / "security" / "sbom_provenance.py"
results = {}
for service in ("backend", "frontend", "edge"):
    evidence = json.loads((root / f"{service}-evidence.json").read_text(encoding="utf-8-sig"))
    image = evidence["repository"] + "@" + evidence["index_digest"]
    result = subprocess.run(
        [sys.executable, str(tool), "verify-packages", "--image", image,
         "--sbom", str(root / f"{service}-sbom.cyclonedx.json")],
        capture_output=True, text=True, encoding="utf-8", check=True, timeout=600,
    )
    assert "PASS verify-packages" in result.stdout
    results[service] = {"image": image, "result": "PASS",
                        "ecosystems": [line.strip() for line in result.stdout.splitlines() if "=> PASS" in line]}
(root / "package-verification.json").write_text(json.dumps(results, indent=2) + "\n", encoding="utf-8", newline="\n")
print("PASS package verification for 3 images")
