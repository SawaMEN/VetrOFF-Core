"""Merge adjacent edits to different Go modules during upstream checks only."""
from pathlib import Path
import re
import subprocess
import sys


def git(*args):
    return subprocess.check_output(["git", *args], text=True)


def entries(block, filename):
    modules = {}
    for line in block.splitlines(keepends=True):
        fields = line.split()
        if len(fields) < 2 or not fields[0].startswith("github.com/") or not fields[1].startswith("v"):
            sys.exit(f"Unexpected conflict in {filename}: {line}")
        modules.setdefault(fields[0], []).append(line)
    return modules


def merge(match, filename):
    upstream, base, overlay = (entries(block, filename) for block in match.groups())
    result = []
    for module in sorted(upstream.keys() | base.keys() | overlay.keys()):
        old, left, right = (side.get(module, []) for side in (base, upstream, overlay))
        if left != old and right != old and left != right:
            sys.exit(f"Competing changes to {module} in {filename}")
        result.extend(right if left == old else left)
    return "".join(result)


def main():
    conflicts = git("diff", "--name-only", "--diff-filter=U").splitlines()
    if not conflicts or set(conflicts) - {"go.mod", "go.sum"}:
        sys.exit("Expected only go.mod or go.sum conflicts")
    git("checkout", "--conflict=diff3", "--", *conflicts)
    pattern = re.compile(r"^<<<<<<< ours\n(.*?)^\|{7} base\n(.*?)^=======\n(.*?)^>>>>>>> theirs\n", re.M | re.S)
    for filename in conflicts:
        path = Path(filename)
        merged, count = pattern.subn(lambda m: merge(m, filename), path.read_text())
        if not count or re.search(r"^(<{7}|>{7}|={7}|\|{7})", merged, re.M):
            sys.exit(f"Unresolved conflict in {filename}")
        path.write_text(merged)
    git("add", "--", *conflicts)


if __name__ == "__main__":
    main()
