"""SEC-02: gắn SBOM với đúng image cục bộ, kiểm lại và đối chiếu gói trong image.

Vì sao không dùng hash tệp tar `docker save`: tar chứa timestamp/thứ tự tệp nên hash thay đổi
giữa các lần xuất dù cùng image; hash tar không phải định danh image.

Định danh ở đây là định danh **image store cục bộ** do Docker trả về:
- `image_id`: Docker local image ID do `docker image inspect .Id` trả về (trong store buildx/containerd
  này là digest OCI image index của bản build cục bộ), ghi rõ là cục bộ, KHÔNG phải registry/manifest
  digest lấy từ registry từ xa;
- `revision`: label `org.opencontainers.image.revision` (đầy đủ);
- `rootfs_layers`: danh sách diff_id các lớp rootfs;
- tag/reference, source, title, architecture, os, created.
Registry digest chỉ được ghi khi có giá trị registry thật do người vận hành cung cấp tường minh
(`--registry-digest`); công cụ từ chối nếu giá trị đó trùng image ID cục bộ. Khi chưa có
registry/quyền push, `registry_digest` là null và trạng thái BLOCKED.

    python security/sbom_provenance.py identity --image iprm-sec02-backend:<sha>
    python security/sbom_provenance.py bind --image iprm-sec02-backend:<sha> \
        --sbom sbom-backend-image.cyclonedx.json \
        --provenance sbom-backend-image.provenance.json \
        --generator "syft 1.58.0 (docker-archive)" --expected-revision <sha>
    python security/sbom_provenance.py verify --image iprm-sec02-backend:<sha> \
        --sbom sbom-backend-image.cyclonedx.json \
        --provenance sbom-backend-image.provenance.json --expected-revision <sha>
    python security/sbom_provenance.py verify-packages --image iprm-sec02-backend:<sha> \
        --sbom sbom-backend-image.cyclonedx.json

Không in giá trị bí mật; chỉ in định danh image, hash SBOM và tên/count gói.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import re
import subprocess
import sys
from datetime import UTC, datetime
from pathlib import Path

SCHEMA_VERSION = 2
IDENTITY_SCOPE = "local-docker-image-store"
REGISTRY_DIGEST_RE = re.compile(r"^sha256:[0-9a-f]{64}$")
LOCAL_ID_KIND = "local-docker-image-inspect-id"
LOCAL_ID_NOTE = (
    "Docker local image ID from image inspect .Id (local OCI index digest in this buildx/containerd store); "
    "NOT a registry manifest digest obtained from a remote registry"
)

PY_DISTRIBUTIONS_SCRIPT = (
    "import json, importlib.metadata as m\n"
    "print(json.dumps({d.metadata['Name']: d.version for d in m.distributions() "
    "if d.metadata.get('Name')}))\n"
)


def _inspect(image: str) -> dict:
    raw = subprocess.run(
        ["docker", "image", "inspect", image],
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        check=False,
    )
    if raw.returncode != 0:
        raise SystemExit(f"Không đọc được image {image}: {raw.stderr.strip()}")
    try:
        data = json.loads(raw.stdout)[0]
    except (IndexError, json.JSONDecodeError) as exc:
        raise SystemExit(f"Không đọc được JSON inspect của {image}: {exc}") from exc
    config = data.get("Config") or {}
    labels = config.get("Labels") or {}
    rootfs = (data.get("RootFS") or {}).get("Layers") or []
    image_id = data.get("Id")
    if not image_id or not str(image_id).startswith("sha256:"):
        raise SystemExit(f"Image {image} không có image ID hợp lệ")
    reference = image
    repository = reference.rsplit(":", 1)[0] if ":" in reference else reference
    tag = reference.rsplit(":", 1)[1] if ":" in reference else ""
    return {
        "reference": reference,
        "repository": repository,
        "tag": tag,
        "image_id": image_id,
        "image_id_kind": LOCAL_ID_KIND,
        "image_id_note": LOCAL_ID_NOTE,
        "revision": labels.get("org.opencontainers.image.revision"),
        "source": labels.get("org.opencontainers.image.source"),
        "title": labels.get("org.opencontainers.image.title"),
        "architecture": data.get("Architecture"),
        "os": data.get("Os"),
        "created": data.get("Created"),
        "rootfs_layers": list(rootfs),
        "rootfs_layer_count": len(rootfs),
    }


def _check_revision(info: dict, expected_revision: str | None) -> None:
    if expected_revision and info.get("revision") != expected_revision:
        raise SystemExit(
            f"FAIL revision label khác ({info.get('revision')} != {expected_revision}) cho {info['reference']}"
        )


def _validate_registry_digest(registry_digest: str | None, image_id: str) -> str | None:
    if registry_digest is None:
        return None
    if not REGISTRY_DIGEST_RE.fullmatch(registry_digest):
        raise SystemExit("--registry-digest phải có dạng sha256:<64 hex chữ thường>")
    if registry_digest == image_id:
        raise SystemExit(
            "Từ chối: --registry-digest trùng image ID cục bộ; image ID cục bộ không phải registry digest"
        )
    return registry_digest


def _sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def _hex(value: str) -> str:
    return value.split(":", 1)[1] if ":" in value else value


def _write_json(path: Path, document: dict) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(document, ensure_ascii=False, indent=2) + "\n", encoding="utf-8", newline="\n")


def _component_properties(info: dict, generator: str, registry_digest: str | None) -> list[dict[str, str]]:
    properties = [
        {"name": "iprm:image:reference", "value": info["reference"]},
        {"name": "iprm:image:repository", "value": info["repository"]},
        {"name": "iprm:image:tag", "value": info["tag"]},
        {"name": "iprm:image:id", "value": info["image_id"]},
        {"name": "iprm:image:id-kind", "value": LOCAL_ID_KIND},
        {"name": "iprm:image:identity-scope", "value": IDENTITY_SCOPE},
        {"name": "iprm:image:id-note", "value": LOCAL_ID_NOTE},
        {"name": "iprm:image:revision", "value": info.get("revision") or ""},
        {"name": "iprm:image:architecture", "value": info.get("architecture") or ""},
        {"name": "iprm:image:os", "value": info.get("os") or ""},
        {"name": "iprm:image:created", "value": info.get("created") or ""},
        {"name": "iprm:image:rootfs-layer-count", "value": str(info["rootfs_layer_count"])},
        {"name": "iprm:sbom:generator", "value": generator},
    ]
    for index, layer in enumerate(info["rootfs_layers"]):
        properties.append({"name": f"iprm:image:rootfs-layer:{index}", "value": layer})
    for key in ("source", "title"):
        if info.get(key):
            properties.append({"name": f"iprm:image:{key}", "value": info[key]})
    if registry_digest:
        properties.append({"name": "iprm:image:registry-digest", "value": registry_digest})
    return properties


def command_identity(args: argparse.Namespace) -> int:
    info = _inspect(args.image)
    _check_revision(info, args.expected_revision)
    if args.out:
        _write_json(Path(args.out), info)
    print(
        f"IDENTITY {info['reference']} image_id={info['image_id']} (local image ID, not registry digest) "
        f"revision={info.get('revision')} layers={info['rootfs_layer_count']} "
        f"arch={info.get('architecture')} os={info.get('os')}"
    )
    return 0


def command_bind(args: argparse.Namespace) -> int:
    info = _inspect(args.image)
    _check_revision(info, args.expected_revision)
    registry_digest = _validate_registry_digest(args.registry_digest, info["image_id"])
    sbom_path = Path(args.sbom)
    document = json.loads(sbom_path.read_text(encoding="utf-8-sig"))
    metadata = document.setdefault("metadata", {})
    component = metadata.setdefault("component", {})
    component.update(
        {
            "type": "container",
            "bom-ref": f"local-image:{info['image_id']}",
            "name": info["repository"],
            "version": info["tag"] or info["image_id"],
            "hashes": [{"alg": "SHA-256", "content": _hex(info["image_id"])}],
        }
    )
    # Thay các property iprm:* cũ nếu gắn lại; giữ property của syft.
    old_properties = component.get("properties") or []
    component["properties"] = [
        item for item in old_properties if not str(item.get("name", "")).startswith("iprm:")
    ] + _component_properties(info, args.generator, registry_digest)
    sbom_path.write_text(json.dumps(document, ensure_ascii=False, indent=2) + "\n", encoding="utf-8", newline="\n")
    sbom_sha = _sha256(sbom_path)
    provenance = {
        "schema_version": SCHEMA_VERSION,
        "bound_at": datetime.now(UTC).isoformat(),
        "identity_scope": IDENTITY_SCOPE,
        "image": info,
        "sbom": {
            "file": sbom_path.name,
            "format": "CycloneDX JSON",
            "generator": args.generator,
            "sha256": sbom_sha,
            "size_bytes": sbom_path.stat().st_size,
        },
        "registry_digest": registry_digest,
        "registry_digest_status": (
            "PRESENT_OPERATOR_SUPPLIED (not verified against a registry by this tool)"
            if registry_digest
            else "BLOCKED: no target registry/push permission; local image ID is not a registry digest"
        ),
        "registry_digest_source": "--registry-digest operator-supplied" if registry_digest else None,
        "method": (
            "SBOM gắn với image cục bộ bằng tag + Docker local image ID (inspect .Id) + revision label "
            "+ rootfs layers + SHA-256 SBOM; KHÔNG dùng hash tar docker save. "
            "Registry digest chỉ có khi được cung cấp tường minh, không suy từ RepoDigests của local store."
        ),
    }
    _write_json(Path(args.provenance), provenance)
    print(
        f"BOUND {info['reference']} image_id={info['image_id']} (local only) "
        f"revision={info.get('revision')} sbom_sha256={sbom_sha} registry_digest=BLOCKED"
        if not registry_digest
        else f"BOUND {info['reference']} image_id={info['image_id']} sbom_sha256={sbom_sha} "
        f"registry_digest={registry_digest} (operator-supplied)"
    )
    return 0


def command_verify(args: argparse.Namespace) -> int:
    info = _inspect(args.image)
    _check_revision(info, args.expected_revision)
    provenance_path = Path(args.provenance)
    sbom_path = Path(args.sbom)
    provenance = json.loads(provenance_path.read_text(encoding="utf-8-sig"))
    document = json.loads(sbom_path.read_text(encoding="utf-8-sig"))
    expected = provenance.get("image") or {}
    component = ((document.get("metadata") or {}).get("component")) or {}
    properties_list = component.get("properties") or []
    properties = {str(item.get("name")): str(item.get("value")) for item in properties_list}
    hashes = {item.get("alg"): item.get("content") for item in component.get("hashes") or []}
    problems: list[str] = []

    if provenance.get("schema_version") != SCHEMA_VERSION:
        problems.append("schema_version provenance khác")
    if provenance.get("identity_scope") != IDENTITY_SCOPE:
        problems.append("identity_scope provenance khác")
    registry_digest = provenance.get("registry_digest")
    if registry_digest is not None:
        if not isinstance(registry_digest, str) or not REGISTRY_DIGEST_RE.fullmatch(registry_digest):
            problems.append("registry_digest provenance không hợp lệ")
        elif registry_digest == info["image_id"]:
            problems.append("registry_digest trùng image ID cục bộ (không phải registry digest)")
        if properties.get("iprm:image:registry-digest") != registry_digest:
            problems.append("SBOM property registry digest không khớp provenance")
        if not str(provenance.get("registry_digest_status", "")).startswith("PRESENT_OPERATOR_SUPPLIED"):
            problems.append("registry_digest_status không khớp")
    else:
        if provenance.get("registry_digest_status") != (
            "BLOCKED: no target registry/push permission; local image ID is not a registry digest"
        ):
            problems.append("registry_digest_status không phải BLOCKED")
        if "iprm:image:registry-digest" in properties:
            problems.append("SBOM có property registry digest dù provenance không có")

    for field in ("reference", "image_id", "revision", "architecture", "os", "rootfs_layers"):
        if info.get(field) != expected.get(field):
            problems.append(f"{field} khác (image hiện tại != provenance)")

    actual_sbom_sha = _sha256(sbom_path)
    if actual_sbom_sha != (provenance.get("sbom") or {}).get("sha256"):
        problems.append(f"SBOM SHA-256 khác ({actual_sbom_sha} != {(provenance.get('sbom') or {}).get('sha256')})")
    if component.get("bom-ref") != f"local-image:{info['image_id']}":
        problems.append("metadata.component.bom-ref không khớp local image ID")
    if component.get("name") != info["repository"]:
        problems.append("metadata.component.name không khớp repository")
    if component.get("version") != (info["tag"] or info["image_id"]):
        problems.append("metadata.component.version không khớp tag")
    if hashes.get("SHA-256") != _hex(info["image_id"]):
        problems.append("metadata.component.hashes không khớp local image ID")
    for key, expected_value in {
        "iprm:image:id": info["image_id"],
        "iprm:image:id-kind": LOCAL_ID_KIND,
        "iprm:image:identity-scope": IDENTITY_SCOPE,
        "iprm:image:reference": info["reference"],
        "iprm:image:repository": info["repository"],
        "iprm:image:tag": info["tag"],
        "iprm:image:revision": info.get("revision") or "",
        "iprm:image:rootfs-layer-count": str(info["rootfs_layer_count"]),
    }.items():
        if properties.get(key) != expected_value:
            problems.append(f"property {key} không khớp")
    for index, layer in enumerate(info["rootfs_layers"]):
        if properties.get(f"iprm:image:rootfs-layer:{index}") != layer:
            problems.append(f"property rootfs-layer:{index} không khớp")
    if problems:
        for problem in problems:
            print(f"FAIL {problem}", file=sys.stderr)
        return 1
    print(
        f"PASS verify {info['reference']} image_id={info['image_id']} (local only) "
        f"revision={info.get('revision')} layers={info['rootfs_layer_count']} "
        f"sbom_sha256={actual_sbom_sha} registry_digest={registry_digest or 'BLOCKED'}"
    )
    return 0


def _docker_output(args: list[str], *, input_text: str | None = None) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        ["docker", "run", "--rm", "-i", *args],
        input=input_text,
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        check=False,
        timeout=300,
    )


def _normalize(name: str) -> str:
    return name.strip().lower().replace("_", "-")


def _image_packages(image: str, ecosystem: str) -> dict[str, str]:
    if ecosystem == "pypi":
        merged: dict[str, str] = {}
        # Image backend có venv /opt/venv (python) và base image (/usr/local/bin/python).
        for interpreter in ("python", "/usr/local/bin/python"):
            result = _docker_output(
                ["--entrypoint", "sh", image, "-c", f"{interpreter} -"],
                input_text=PY_DISTRIBUTIONS_SCRIPT,
            )
            if result.returncode != 0 or not result.stdout.strip():
                continue
            try:
                data = json.loads(result.stdout)
            except json.JSONDecodeError:
                continue
            for name, version in data.items():
                merged[_normalize(str(name))] = str(version)
        return merged
    if ecosystem == "deb":
        result = _docker_output(
            [
                "--entrypoint",
                "sh",
                image,
                "-c",
                "dpkg-query -W -f='${Package} ${Version}\\n' 2>/dev/null",
            ]
        )
        packages: dict[str, str] = {}
        for line in result.stdout.splitlines():
            if " " in line:
                name, version = line.split(" ", 1)
                packages[_normalize(name)] = version.strip()
        return packages
    if ecosystem == "apk":
        result = _docker_output(["--entrypoint", "sh", image, "-c", "apk info -v 2>/dev/null"])
        packages = {}
        for line in result.stdout.splitlines():
            line = line.strip()
            parts = line.rsplit("-", 2)
            if len(parts) == 3 and parts[1] and parts[1][0].isdigit():
                packages[_normalize("-".join(parts[:-2]))] = f"{parts[1]}-{parts[2]}"
        return packages
    raise SystemExit(f"Ecosystem không hỗ trợ: {ecosystem}")


def _sbom_packages(document: dict, ecosystem: str) -> tuple[int, dict[str, set[str]]]:
    entries = 0
    packages: dict[str, set[str]] = {}
    prefix = f"pkg:{ecosystem}/"
    for component in document.get("components", []):
        if not str(component.get("purl", "")).startswith(prefix):
            continue
        entries += 1
        name = _normalize(str(component.get("name", "")))
        version = str(component.get("version", ""))
        if name:
            packages.setdefault(name, set()).add(version)
    return entries, packages


def command_verify_packages(args: argparse.Namespace) -> int:
    info = _inspect(args.image)
    document = json.loads(Path(args.sbom).read_text(encoding="utf-8-sig"))
    ecosystems = [
        ecosystem
        for ecosystem in ("pypi", "deb", "apk")
        if _sbom_packages(document, ecosystem)[0] > 0
    ]
    if not ecosystems:
        print("FAIL không tìm thấy ecosystem gói hỗ trợ trong SBOM", file=sys.stderr)
        return 1
    failed = False
    lines = [f"PACKAGES {info['reference']} image_id={info['image_id']} (local only)"]
    for ecosystem in ecosystems:
        entries, sbom_packages = _sbom_packages(document, ecosystem)
        actual = _image_packages(info["reference"], ecosystem)
        sbom_flat = {name: sorted(versions) for name, versions in sbom_packages.items()}
        matched = 0
        mismatched: list[str] = []
        missing_in_image: list[str] = []
        for name, versions in sorted(sbom_flat.items()):
            if name not in actual:
                missing_in_image.append(name)
                continue
            if actual[name] in versions:
                matched += 1
            else:
                mismatched.append(name)
        extra_in_image = sorted(name for name in actual if name not in sbom_flat)
        status = "PASS" if not mismatched and not missing_in_image and not extra_in_image else "FAIL"
        if status == "FAIL":
            failed = True
        lines.append(
            f"  {ecosystem}: components={entries} unique={len(sbom_flat)} image={len(actual)} "
            f"matched={matched} mismatched={len(mismatched)} missing_in_image={len(missing_in_image)} "
            f"extra_in_image={len(extra_in_image)} => {status}"
        )
        if mismatched:
            lines.append("    mismatched: " + ", ".join(mismatched[:20]))
        if missing_in_image:
            lines.append("    missing_in_image: " + ", ".join(missing_in_image[:20]))
        if extra_in_image:
            lines.append("    extra_in_image: " + ", ".join(extra_in_image[:20]))
    for line in lines:
        print(line)
    if failed:
        print("FAIL verify-packages: danh sách gói không khớp hoàn toàn", file=sys.stderr)
        return 1
    print("PASS verify-packages: mọi gói SBOM khớp image hiện tại")
    return 0


def main(argv: list[str] | None = None) -> int:
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(encoding="utf-8")
    parser = argparse.ArgumentParser(description="Gắn/kiểm SBOM với định danh image cục bộ (không nhầm registry digest).")
    commands = parser.add_subparsers(dest="command", required=True)

    identity_cmd = commands.add_parser("identity", help="In định danh image cục bộ.")
    identity_cmd.add_argument("--image", required=True)
    identity_cmd.add_argument("--expected-revision")
    identity_cmd.add_argument("--out", type=Path)
    identity_cmd.set_defaults(func=command_identity)

    bind_cmd = commands.add_parser("bind", help="Gắn SBOM với image và tạo provenance.")
    bind_cmd.add_argument("--image", required=True)
    bind_cmd.add_argument("--sbom", required=True)
    bind_cmd.add_argument("--provenance", required=True)
    bind_cmd.add_argument("--generator", default="unknown")
    bind_cmd.add_argument("--expected-revision")
    bind_cmd.add_argument("--registry-digest")
    bind_cmd.set_defaults(func=command_bind)

    verify_cmd = commands.add_parser("verify", help="Kiểm SBOM/provenance có đúng image hiện tại.")
    verify_cmd.add_argument("--image", required=True)
    verify_cmd.add_argument("--sbom", required=True)
    verify_cmd.add_argument("--provenance", required=True)
    verify_cmd.add_argument("--expected-revision")
    verify_cmd.set_defaults(func=command_verify)

    packages_cmd = commands.add_parser("verify-packages", help="Đối chiếu danh sách gói trong SBOM và image.")
    packages_cmd.add_argument("--image", required=True)
    packages_cmd.add_argument("--sbom", required=True)
    packages_cmd.set_defaults(func=command_verify_packages)

    args = parser.parse_args(argv)
    return int(args.func(args))


if __name__ == "__main__":
    sys.exit(main())
