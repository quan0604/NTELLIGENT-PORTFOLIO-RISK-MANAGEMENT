"""Retrieve and verify the OCI index and in-toto provenance from GHCR.

Authentication is held in memory. Redirects to blob storage omit Authorization.
"""
from base64 import b64encode
from hashlib import sha256
import json
from pathlib import Path
import subprocess
from urllib.error import HTTPError, URLError
from urllib.parse import urlencode, urlsplit
from urllib.request import HTTPRedirectHandler, Request, build_opener

root = Path(__file__).resolve().parent / "5e2548f"
accept = ", ".join((
    "application/vnd.oci.image.index.v1+json",
    "application/vnd.oci.image.manifest.v1+json",
    "application/vnd.docker.distribution.manifest.list.v2+json",
    "application/vnd.docker.distribution.manifest.v2+json",
))


class SafeRedirect(HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        redirected = super().redirect_request(req, fp, code, msg, headers, newurl)
        if redirected and urlsplit(req.full_url).netloc != urlsplit(newurl).netloc:
            redirected.remove_header("Authorization")
        return redirected


opener = build_opener(SafeRedirect())


def fetch(url, headers):
    try:
        with opener.open(Request(url, headers=headers), timeout=90) as response:
            return response.read()
    except HTTPError as exc:
        raise RuntimeError(f"Registry HTTP {exc.code}") from None
    except (URLError, TimeoutError):
        raise RuntimeError("Registry connection failed") from None


def checked(raw, digest):
    actual = "sha256:" + sha256(raw).hexdigest()
    if actual != digest:
        raise RuntimeError(f"Digest mismatch for {digest}")
    return raw


credential = subprocess.run(["gh", "auth", "token"], capture_output=True, text=True, check=True).stdout.strip()
if not credential:
    raise RuntimeError("GitHub credential unavailable")
basic = b64encode(("quan0604:" + credential).encode()).decode()
for service in ("backend", "frontend", "edge"):
    evidence = json.loads((root / f"{service}-evidence.json").read_text(encoding="utf-8-sig"))
    repository = evidence["repository"].removeprefix("ghcr.io/")
    query = urlencode({"service": "ghcr.io", "scope": f"repository:{repository}:pull"})
    token = json.loads(fetch("https://ghcr.io/token?" + query, {"Authorization": "Basic " + basic}))["token"]
    headers = {"Authorization": "Bearer " + token, "Accept": accept}
    base = "https://ghcr.io/v2/" + repository
    index_raw = checked(fetch(base + "/manifests/" + evidence["index_digest"], headers), evidence["index_digest"])
    index = json.loads(index_raw)
    platform = evidence["platform_digest"]
    attestation = evidence["attestation_digest"]
    assert any(m["digest"] == platform and m.get("platform") == {"os": "linux", "architecture": "amd64"}
               for m in index["manifests"])
    assert any(m["digest"] == attestation
               and m.get("annotations", {}).get("vnd.docker.reference.digest") == platform
               for m in index["manifests"])
    manifest_raw = checked(fetch(base + "/manifests/" + attestation, headers), attestation)
    manifest = json.loads(manifest_raw)
    layers = [x for x in manifest["layers"]
              if x.get("annotations", {}).get("in-toto.io/predicate-type", "").startswith("https://slsa.dev/provenance/")]
    assert len(layers) == 1, "Expected one SLSA provenance layer"
    layer = layers[0]
    statement_raw = checked(fetch(base + "/blobs/" + layer["digest"], headers), layer["digest"])
    statement = json.loads(statement_raw)
    assert statement["predicateType"].startswith("https://slsa.dev/provenance/")
    assert any(s.get("digest", {}).get("sha256") == platform.removeprefix("sha256:")
               for s in statement["subject"])
    (root / f"{service}-oci-index.json").write_bytes(index_raw)
    (root / f"{service}-attestation-manifest.json").write_bytes(manifest_raw)
    (root / f"{service}-provenance-statement.json").write_bytes(statement_raw)
    print(f"PASS {service}: index, attestation and SLSA subject {platform}")
