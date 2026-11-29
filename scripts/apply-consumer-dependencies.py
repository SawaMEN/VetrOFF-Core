#!/usr/bin/env python3
"""Replay the exact dependency candidate and verify its source provenance."""
import hashlib
from pathlib import Path
import re
import subprocess
import sys


def require(condition, message):
    if not condition:
        raise SystemExit(message)


def git(core, *args):
    return subprocess.check_output(["git", "-C", str(core), *args], text=True).strip()


def checksum(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def main(core, artifact, lock):
    patch = artifact / "0003-consumer-dependencies.patch"
    base = (artifact / "base-tree").read_text().strip()
    expected = (artifact / "expected-tree").read_text().strip()
    require(all(re.fullmatch(r"[0-9a-f]{40}", sha) for sha in (base, expected)),
            "Invalid source tree hashes")
    require(base != expected, "Empty dependency candidate")
    lock_text = lock.read_text()
    require(lock_text.splitlines().count("CORE_TREE=" + base) == 1,
            "Prepared source lock does not match candidate base")
    require(git(core, "write-tree") == base, "Prepared core tree differs from base")
    require(checksum(patch) + "  " + patch.name ==
            (artifact / "patch.sha256").read_text().strip(), "Patch digest mismatch")
    require(not git(core, "diff", "--ignore-submodules=all", "--name-only"),
            "Unexpected unstaged source edits")
    subprocess.run(["git", "-C", str(core), "apply", "--index", "--check", str(patch.resolve())], check=True)
    subprocess.run(["git", "-C", str(core), "apply", "--index", str(patch.resolve())], check=True)
    changed = set(git(core, "diff", "--cached", "--name-only", base).splitlines())
    require(changed <= {"go.mod", "go.sum"} and changed, "Unexpected candidate paths")
    require(git(core, "write-tree") == expected, "Candidate source tree mismatch")
    lines = (artifact / "module-checksums.txt").read_text().splitlines()
    require(lines == [checksum(core / name) + "  " + name for name in ("go.mod", "go.sum")],
            "Go module checksums mismatch")
    lock.write_text(lock_text.replace("CORE_TREE=" + base + "\n", "CORE_TREE=" + expected + "\n"))
    print("Verified unified dependency candidate:", expected)


if __name__ == "__main__":
    main(*(Path(arg).resolve() for arg in sys.argv[1:]))
