"""Run the staging Compose preflight with synthetic values, without deploying."""
import argparse
import json
import os
from pathlib import Path
import secrets
import subprocess
import sys
import tempfile

parser = argparse.ArgumentParser()
parser.add_argument("--product-root", required=True, type=Path)
args = parser.parse_args()
root = Path(__file__).resolve().parent / "5e2548f"
project = "sec02-preflight-check"
images = {}
for service in ("backend", "frontend", "edge"):
    item = json.loads((root / f"{service}-evidence.json").read_text(encoding="utf-8"))
    images[service] = item["repository"] + "@" + item["index_digest"]
postgres = subprocess.check_output(
    ["docker", "image", "inspect", "postgres:17", "--format", "{{json .RepoDigests}}"], text=True
)
postgres = next(x for x in json.loads(postgres) if x.startswith("postgres@sha256:"))
keep = ("PATH", "SystemRoot", "SYSTEMROOT", "USERPROFILE", "HOME", "APPDATA", "LOCALAPPDATA",
        "DOCKER_CONFIG", "DOCKER_HOST", "ComSpec", "COMSPEC", "TEMP", "TMP")
env = {key: os.environ[key] for key in keep if key in os.environ}
with tempfile.TemporaryDirectory(prefix="sec02-preflight-") as scratch:
    values = {
        "SECRET_KEY": secrets.token_hex(32), "POSTGRES_PASSWORD": secrets.token_hex(16),
        "IPRM_STAGING_BACKEND_IMAGE": images["backend"],
        "IPRM_STAGING_FRONTEND_IMAGE": images["frontend"],
        "IPRM_STAGING_EDGE_IMAGE": images["edge"],
        "IPRM_STAGING_POSTGRES_IMAGE": postgres,
        "IPRM_STAGING_PUBLIC_BASE_URL": "https://sec02.invalid",
        "IPRM_STAGING_HTTPS_PORT": "19998", "IPRM_STAGING_TLS_DIR": scratch.replace("\\", "/"),
        "IPRM_STAGING_API_SUBNET": "10.254.250.0/24",
        "IPRM_STAGING_DATA_SUBNET": "10.254.251.0/24",
        "IPRM_STAGING_WEB_SUBNET": "10.254.252.0/24",
        "IPRM_STAGING_HSTS_MAX_AGE": "300", "IPRM_STAGING_HSTS_HOSTS": "sec02.invalid",
        "IPRM_STAGING_HSTS_INCLUDE_SUBDOMAINS": "false",
        "IPRM_STAGING_EURUSD_LIVE": "false", "IPRM_STAGING_USD_CALENDAR_LIVE": "false",
    }
    env_file = Path(scratch) / "synthetic.env"
    env_file.write_text("".join(f"{k}={v}\n" for k, v in values.items()), encoding="utf-8", newline="\n")
    command = ["docker", "compose", "--env-file", str(env_file), "-p", project,
               "-f", "compose.yaml", "-f", "compose.v3.yaml", "-f", "compose.v3.staging.yaml",
               "config", "--format", "json"]
    rendered = subprocess.run(command, cwd=args.product_root / "deploy", env=env,
                              capture_output=True, text=True, encoding="utf-8")
    if rendered.returncode:
        raise RuntimeError("Synthetic Compose configuration failed")
    checked = subprocess.run(
        [sys.executable, str(args.product_root / "deploy" / "staging_preflight.py"), "--project", project],
        input=rendered.stdout, capture_output=True, text=True, encoding="utf-8", check=True,
    )
    assert "Staging configuration OK" in checked.stdout
result = {"revision": "5e2548f6bd4433374678e32af13b7121a6430626",
          "synthetic_compose_preflight": "PASS", "deployment": "NOT_RUN",
          "hostname": "synthetic .invalid", "ca_and_edge": "NOT_VERIFIED",
          "hsts_approval": "NOT_VERIFIED", "google_f11": "NOT_VERIFIED",
          "staging_account_pull_deploy": "NOT_VERIFIED", "secret_values_recorded": False}
(root / "synthetic-preflight.json").write_text(
    json.dumps(result, indent=2) + "\n", encoding="utf-8", newline="\n"
)
print("PASS synthetic preflight; deployment not run")
