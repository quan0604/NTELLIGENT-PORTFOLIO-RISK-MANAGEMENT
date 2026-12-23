"""Read-only package and runtime inventory for the SEC-02 backend image."""

import _sqlite3
import json
import os
import shutil
import sqlite3
import ssl
import subprocess
import sys

PACKAGES = (
    "perl-base bash ncurses-base ncurses-bin util-linux mount bsdutils login passwd "
    "libtinfo6 libncursesw6 libreadline8t64 readline-common libmount1 libblkid1 "
    "libsmartcols1 liblastlog2-2 libuuid1 libsqlite3-0 openssl openssl-provider-legacy "
    "libacl1 libc6 libssl3t64 libstdc++6 libgcc-s1"
).split()
COMMANDS = "perl infocmp mount nsenter openssl setfacl getfacl sqlite3".split()
MODULES = ("Module::Load", "CPAN::Meta::YAML", "Archive::Tar", "Pod::Text")


def run(*args: str) -> subprocess.CompletedProcess[str]:
    return subprocess.run(args, text=True, capture_output=True, check=False)


packages = {}
for name in PACKAGES:
    result = run("dpkg-query", "-W", "-f=${Version}\t${Essential}\t${Protected}\t${Depends}", name)
    packages[name] = result.stdout.strip() if result.returncode == 0 else None

modules = {}
inc_dirs = run("perl", "-e", 'print join("\\n", @INC)').stdout.splitlines()
for name in MODULES:
    result = run("perl", f"-M{name}", "-e", "1")
    relative = name.replace("::", "/") + ".pm"
    modules[name] = {
        "load_ok": result.returncode == 0,
        "file_found": any(os.path.isfile(os.path.join(directory, relative)) for directory in inc_dirs),
    }

with sqlite3.connect(":memory:") as db:
    sqlite_options = [row[0] for row in db.execute("PRAGMA compile_options")]

with open("/proc/self/status", encoding="utf-8") as status:
    capabilities = [line.strip() for line in status if line.startswith("Cap")]

fstab_entries = 0
if os.path.isfile("/etc/fstab"):
    with open("/etc/fstab", encoding="utf-8") as fstab:
        fstab_entries = sum(bool(line.strip()) and not line.lstrip().startswith("#") for line in fstab)

print(json.dumps({
    "uid": os.geteuid(),
    "python": sys.version.split()[0],
    "sqlite": sqlite3.sqlite_version,
    "sqlite_compile_options": sqlite_options,
    "sqlite_extension": _sqlite3.__file__,
    "sqlite_linkage": run("ldd", _sqlite3.__file__).stdout.splitlines(),
    "openssl": ssl.OPENSSL_VERSION,
    "packages_version_essential_protected_depends": packages,
    "commands": {name: shutil.which(name) for name in COMMANDS},
    "command_setuid": {name: bool(path and os.stat(path).st_mode & 0o4000)
                       for name in COMMANDS if (path := shutil.which(name))},
    "locales": run("locale", "-a").stdout.splitlines(),
    "fstab_active_entries": fstab_entries,
    "perl_module_load_succeeded": modules,
    "capabilities": capabilities,
}, indent=2))
