"""Verify SEC-02 registry evidence, image bindings and the 23 OS CVEs."""
from collections import Counter
from hashlib import sha256
import json
from pathlib import Path
import re

root = Path(__file__).resolve().parent / "5e2548f"
revision = "5e2548f6bd4433374678e32af13b7121a6430626"


def read(path):
    return json.loads(path.read_text(encoding="utf-8-sig"))


def checksum(path):
    return sha256(path.read_bytes()).hexdigest()


report = (root.parents[1] / "SEC-02-ban-giao-5e2548f.md").read_text(encoding="utf-8-sig")
listed = set(re.findall(r"\[(CVE-[\d-]+)\]", report))
assert len(listed) == 23, listed
ci = read(root / "ci-51365725913.json")
assert ci["sha"] == revision and ci["conclusion"] == "success"
assert len(ci["jobs"]) == 11 and all(j["conclusion"] == "success" for j in ci["jobs"])

push_ci = read(root / "ci-51376206096.json")
pr_ci = read(root / "ci-51376217905.json")
assert push_ci["sha"] == pr_ci["sha"] == revision
assert push_ci["conclusion"] == pr_ci["conclusion"] == "success"
assert len(push_ci["jobs"]) == 11 and all(j["conclusion"] == "success" for j in push_ci["jobs"])
assert sum(j["conclusion"] == "success" for j in pr_ci["jobs"]) == 9
assert sum(j["conclusion"] == "skipped" for j in pr_ci["jobs"]) == 1
summary = {"revision": revision, "ci_run": push_ci["run_id"], "ci_jobs_success": 11,
           "prior_ci_run": ci["run_id"], "pr_ci_run": pr_ci["run_id"], "images": {}}
for service in ("backend", "frontend", "edge"):
    evidence = read(root / f"{service}-evidence.json")
    index = read(root / f"{service}-index.json")
    sbom_file = root / f"{service}-sbom.cyclonedx.json"
    scan_file = root / f"{service}-grype.json"
    provenance_file = root / f"{service}-buildkit-provenance.json"
    sbom, scan, provenance = map(read, (sbom_file, scan_file, provenance_file))
    assert evidence["revision"] == revision
    assert evidence["platform"] == "linux/amd64"
    assert index["digest"] == evidence["index_digest"]
    platform = evidence["platform_digest"]
    raw_index = root / f"{service}-oci-index.json"
    raw_attestation = root / f"{service}-attestation-manifest.json"
    raw_statement = root / f"{service}-provenance-statement.json"
    assert "sha256:" + checksum(raw_index) == evidence["index_digest"]
    assert "sha256:" + checksum(raw_attestation) == evidence["attestation_digest"]
    assert read(raw_index)["manifests"] == index["manifests"]
    statement = read(raw_statement)
    assert statement["predicateType"] == "https://slsa.dev/provenance/v1"
    assert any(s.get("digest", {}).get("sha256") == platform.removeprefix("sha256:")
               for s in statement["subject"])
    assert statement["predicate"] == provenance["SLSA"]
    layers = read(raw_attestation)["layers"]
    assert any(layer["digest"] == "sha256:" + checksum(raw_statement) for layer in layers)
    assert any(m.get("digest") == platform and m.get("platform") == {"os": "linux", "architecture": "amd64"}
               for m in index["manifests"])
    assert any(m.get("digest") == evidence["attestation_digest"]
               and m.get("annotations", {}).get("vnd.docker.reference.digest") == platform
               for m in index["manifests"])
    assert sbom["metadata"]["component"]["version"] == platform
    target = scan["source"]["target"]
    assert target["manifestDigest"] == platform
    assert target["userInput"] == evidence["repository"] + "@" + platform
    args = provenance["SLSA"]["buildDefinition"]["externalParameters"]["request"]["root"]["request"]["args"]
    assert args["vcs:revision"] == revision
    for path, key in ((sbom_file, "sbom_sha256"), (scan_file, "scan_sha256"),
                      (provenance_file, "provenance_sha256")):
        assert checksum(path) == evidence[key], path.name
    matches = scan["matches"]
    high_os = sorted({m["vulnerability"]["id"] for m in matches
                      if m["artifact"]["type"] == "deb"
                      and m["vulnerability"]["severity"] in ("High", "Critical")})
    if service == "backend":
        assert set(high_os) == listed, (set(high_os) - listed, listed - set(high_os))
    db = scan["descriptor"]["db"]["status"]
    assert db["valid"] is True
    summary["images"][service] = {
        "index_digest": evidence["index_digest"], "platform_digest": platform,
        "attestation_digest": evidence["attestation_digest"],
        "sbom_components": len(sbom.get("components", [])),
        "scan_matches": len(matches),
        "severity_matches": dict(Counter(m["vulnerability"]["severity"] for m in matches)),
        "high_critical_deb_unique": high_os,
        "grype_db_schema": db["schemaVersion"], "grype_db_built": db["built"],
        "binding_and_checksums": "PASS",
    }
assessment_path = root / "libstdc-assessment.json"
assessment = read(assessment_path)
assert assessment["backend_image"] == "ghcr.io/quan0604/iprm-backend@" + summary["images"]["backend"]["index_digest"]
assert len(assessment["native_extensions_checked"]) == 4
assert assessment["summary"]["direct_libstdcxx_consumers"] == ["numpy_fft", "numpy_multiarray", "pandas_window"]
assert all(not item["aligned_operator_new_imports"] and not item["pbds_imports"]
           for item in assessment["native_extensions_checked"].values())
assert assessment["disposition"].startswith("No compatible fixed trixie package identified.")
assert all(cid in report for cid in ("CVE-2026-102010", "CVE-2026-95619"))
summary["libstdc_assessment"] = {
    "sha256": checksum(assessment_path),
    "native_extensions_checked": len(assessment["native_extensions_checked"]),
    "dynamic_vulnerable_api_imports": 0,
    "disposition": "conditional residual High findings",
}
assert report.count("## Bảng rủi ro và trạng thái SEC-02") == 1
assert "cả 17 mục còn áp dụng có điều kiện" in report
assert "Chưa xác minh đầy đủ" not in report
debian = read(root / "debian-upstream.json")
assert set(debian["records"]) == listed
assert all(any(row[-1] == "vulnerable" for row in record["trixie"])
           for record in debian["records"].values())
assert read(root / "runtime-smoke.json")["checks"]["queued_reports_done"] == 2
assert all(r["result"] == "PASS" for r in read(root / "package-verification.json").values())
out = root / "verification.json"
out.write_text(json.dumps(summary, indent=2, ensure_ascii=False) + "\n", encoding="utf-8", newline="\n")
print("PASS", out.name)
