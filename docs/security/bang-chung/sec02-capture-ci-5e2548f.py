"""Capture GitHub Actions job results for the frozen SEC-02 product revision."""
import json
from pathlib import Path
import subprocess
import sys

root = Path(__file__).resolve().parent / "5e2548f"
repo = "quan0604/NTELLIGENT-PORTFOLIO-RISK-MANAGEMENT"
revision = "5e2548f6bd4433374678e32af13b7121a6430626"
for run_id in (list(map(int, sys.argv[1:])) or (51376206096, 51376217905)):
    response = subprocess.run(
        ["gh", "run", "view", str(run_id), "--repo", repo, "--json",
         "databaseId,headSha,event,status,conclusion,url,jobs"],
        capture_output=True, text=True, encoding="utf-8", check=True,
    )
    run = json.loads(response.stdout)
    assert run["headSha"] == revision and run["status"] == "completed", run_id
    document = {"run_id": run_id, "sha": run["headSha"], "event": run["event"],
                "status": run["status"], "conclusion": run["conclusion"],
                "url": run["url"], "jobs": run["jobs"]}
    (root / f"ci-{run_id}.json").write_text(
        json.dumps(document, indent=2, ensure_ascii=False) + "\n", encoding="utf-8", newline="\n"
    )
    print(run_id, run["conclusion"], len(run["jobs"]), "jobs")
