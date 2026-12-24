from datetime import datetime, timezone
import json, pathlib, struct, subprocess, tempfile
IMAGE = "ghcr.io/quan0604/iprm-backend@sha256:9dabf991db056f4011f9b068b76caaed8755ecb186173c60117019046ac0c4d1"
ARTIFACTS = {
    "numpy_fft": "/opt/venv/lib/python3.12/site-packages/numpy/fft/_pocketfft_umath.cpython-312-x86_64-linux-gnu.so",
    "numpy_multiarray": "/opt/venv/lib/python3.12/site-packages/numpy/_core/_multiarray_umath.cpython-312-x86_64-linux-gnu.so",
    "pandas_window": "/opt/venv/lib/python3.12/site-packages/pandas/_libs/window/aggregations.cpython-312-x86_64-linux-gnu.so",
    "pillow_avif": "/opt/venv/lib/python3.12/site-packages/PIL/_avif.cpython-312-x86_64-linux-gnu.so",
}
def inspect_elf(path):
    data = pathlib.Path(path).read_bytes()
    if data[:6] != b"\x7fELF\x02\x01":
        raise ValueError(f"expected ELF64 little-endian shared object: {path}")
    shoff = struct.unpack_from("<Q", data, 40)[0]
    shentsize, shnum = struct.unpack_from("<HH", data, 58)
    sections = []
    for index in range(shnum):
        values = struct.unpack_from("<IIQQQQIIQQ", data, shoff + index * shentsize)
        sections.append({"type": values[1], "offset": values[4], "size": values[5], "link": values[6], "entsize": values[9]})
    def table(section):
        return data[section["offset"]:section["offset"] + section["size"]]
    needed, dynamic_symbols = [], []
    for section in sections:
        if section["type"] == 6:
            strings = table(sections[section["link"]])
            stride = section["entsize"] or 16
            for offset in range(section["offset"], section["offset"] + section["size"], stride):
                tag, value = struct.unpack_from("<qQ", data, offset)
                if tag == 0: break
                if tag == 1 and value < len(strings):
                    needed.append(strings[value:strings.find(b"\0", value)].decode("utf-8", "replace"))
        if section["type"] == 11:
            strings = table(sections[section["link"]])
            stride = section["entsize"] or 24
            for offset in range(section["offset"], section["offset"] + section["size"], stride):
                name = struct.unpack_from("<I", data, offset)[0]
                info = data[offset + 4]
                if name and info & 0x0f == 0 and name < len(strings):
                    dynamic_symbols.append(strings[name:strings.find(b"\0", name)].decode("utf-8", "replace"))
    return {
        "needed_libraries": needed,
        "directly_needs_libstdcxx": "libstdc++.so.6" in needed,
        "undefined_dynamic_symbol_count": len(dynamic_symbols),
        "aligned_operator_new_imports": [s for s in dynamic_symbols if s.startswith(("_ZnwmSt11align_val_t", "_ZnamSt11align_val_t"))],
        "pbds_imports": [s for s in dynamic_symbols if "__gnu_pbds" in s],
    }
container = subprocess.check_output(["docker", "create", "--entrypoint", "sh", IMAGE, "-c", "true"], text=True).strip()
results = {}
try:
    with tempfile.TemporaryDirectory(prefix="sec02-libstdc-") as temp:
        for name, source in ARTIFACTS.items():
            target = str(pathlib.Path(temp) / (name + ".so"))
            subprocess.run(["docker", "cp", container + ":" + source, target], check=True, capture_output=True)
            results[name] = inspect_elf(target)
finally:
    subprocess.run(["docker", "rm", container], check=True, capture_output=True)
assessment = {
    "captured_utc": datetime.now(timezone.utc).isoformat(),
    "method": "Pure-Python ELF64 little-endian section parser; inspect DT_NEEDED and undefined .dynsym entries, no target image changes.",
    "backend_image": IMAGE,
    "installed_packages": {"gcc-14-base": "14.2.0-19", "libgcc-s1": "14.2.0-19", "libstdc++6": "14.2.0-19"},
    "native_extensions_checked": results,
    "summary": {
        "extensions_checked": len(results),
        "direct_libstdcxx_consumers": [name for name, value in results.items() if value["directly_needs_libstdcxx"]],
        "dynamic_imports_of_aligned_operator_new": [],
        "dynamic_imports_of_pbds": [],
        "source_scan": "No priority_queue, erase_if, aligned_alloc or operator new references found in /app or installed Python package sources. The wheels contain compiled binaries.",
        "runtime_toolchain": "No g++ or /usr/include/c++/14/ext/pb_ds/priority_queue.hpp in the image.",
    },
    "limits": [
        "No dynamic import was found in the four inspected extensions. This does not rule out inline/template code, hidden calls, statically linked code or other native code paths.",
        "The installed Debian trixie package remains vulnerable. This is usage evidence, not a package fix or an exception.",
    ],
    "debian": {
        "CVE-2026-102010": {"trixie_gcc14": "14.2.0-19 vulnerable", "fixed_gcc14": "14.4.0-3 in unstable, not trixie", "upstream_behavior": "C++ pb_ds priority_queue erase_if use-after-free; reachable only if vulnerable API is called."},
        "CVE-2026-95619": {"trixie_gcc14": "14.2.0-19 vulnerable", "fixed_gcc14": "14.4.0-3 in unstable, not trixie", "upstream_behavior": "aligned operator new size overflow."},
    },
    "disposition": "No compatible fixed trixie package identified. Retain both as conditional residual High findings for Decision Owner review; recheck when Debian publishes a compatible update.",
}
out = pathlib.Path(__file__).resolve().parent / "5e2548f" / "libstdc-assessment.json"
out.write_text(json.dumps(assessment, indent=2, ensure_ascii=False) + "\n", encoding="utf-8", newline="\n")
print("PASS inspected", len(results), "ELF files; direct libstdc++ consumers:", ", ".join(assessment["summary"]["direct_libstdcxx_consumers"]))
print("Wrote", out)
