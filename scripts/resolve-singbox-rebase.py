#!/usr/bin/env python3
"""Resolve reviewed equivalent upstream hunks, never discard arbitrary source changes."""
import pathlib
import re
import subprocess
import sys
import tempfile

repo, report = map(pathlib.Path, sys.argv[1:3])

def git(*args):
    return subprocess.check_output(["git", "-C", str(repo), *args])

def read(stage, path):
    return git("show", f":{stage}:{path}").decode("utf-8")

def merge_text(base, upstream, local):
    with tempfile.TemporaryDirectory() as tmp:
        files = [pathlib.Path(tmp) / s for s in ("upstream", "base", "local")]
        for f, data in zip(files, (upstream, base, local)):
            f.write_text(data, encoding="utf-8")
        result = subprocess.run(["git", "merge-file", "-p", *map(str, files)],
                                capture_output=True, text=True)
        return result.stdout if result.returncode == 0 else None

def normalize_inbound(text):
    # The field already exists upstream. The two comments describe the same
    # route-rule lookahead guard. Normalize only the reviewed declarations.
    text = re.sub(r"(?m)^\tRealOutbound\s+string\s*//\s*H$", "\tRealOutbound string // H", text)
    return re.sub(r"(?m)^\tIPv6RouteLookahead\s+bool\s*//\s*H: (?:route rule lookahead guard|set while ipv6_unavailable_via looks ahead at the route rules)$",
                  "\tIPv6RouteLookahead bool // H: route rule lookahead guard", text)

def append_exact(base, upstream, local, addition, key):
    if upstream != base + addition:
        return None
    if key in local:
        return local if addition.strip() in local else None
    return local.rstrip("\n") + ("\n\n" if addition.startswith("\n") else "\n") + addition.lstrip("\n")

def merge_sums(upstream, local):
    entries = {}
    for line in (upstream + "\n" + local).splitlines():
        if not line:
            continue
        parts = line.split()
        if len(parts) != 3:
            return None
        key = tuple(parts[:2])
        if key in entries and entries[key] != parts[2]:
            return None
        entries[key] = parts[2]
    return "\n".join(sorted(" ".join((*k, v)) for k, v in entries.items())) + "\n"

def test_mod(base, upstream, local):
    addition = "\nreplace github.com/sagernet/sing-openvpn => ../replace/sing-openvpn\n"
    old = "\tgoogle.golang.org/grpc v1.85.0 // indirect\n"
    marker = "\tgolang.org/x/net v0.62.0\n"
    direct = "\tgoogle.golang.org/grpc v1.85.0\n"
    if base.count(old) != 1 or base.count(marker) != 1:
        return None
    if upstream != base.replace(old, "").replace(marker, marker + direct) + addition:
        return None
    if "replace github.com/sagernet/sing-openvpn" in local:
        if addition.strip() not in local:
            return None
    else:
        local = local.rstrip("\n") + "\n" + addition
    match = re.findall(r"^\tgoogle\.golang\.org/grpc (\S+)( // indirect)?$", local, re.M)
    if len(match) != 1:
        return None
    version, indirect = match[0]
    if indirect:
        local = local.replace(f"\tgoogle.golang.org/grpc {version} // indirect\n", "")
        first = local.find("require (\n")
        end = local.find("\n)", first) if first >= 0 else -1
        if end < 0:
            return None
        local = local[:end] + f"\n\tgoogle.golang.org/grpc {version}" + local[end:]
    return local

paths = git("diff", "--name-only", "--diff-filter=U", "-z").decode().split("\0")
for path in filter(None, paths):
    if path not in {"adapter/inbound.go", "go.mod", "go.sum", "test/go.mod", "test/go.sum", ".gitmodules"}:
        continue
    try:
        base, upstream, local = (read(i, path) for i in (1, 2, 3))
    except (subprocess.CalledProcessError, UnicodeError):
        continue
    if path == "adapter/inbound.go":
        result = merge_text(*map(normalize_inbound, (base, upstream, local)))
        if result is not None:
            result = result.replace("\tRealOutbound string // H\n\tIPv6RouteLookahead bool", "\tRealOutbound       string // H\n\tIPv6RouteLookahead bool  ")
    elif path.endswith("go.sum"):
        result = merge_sums(upstream, local)
    elif path == "go.mod":
        addition = "\nreplace github.com/sagernet/sing-openvpn => ./replace/sing-openvpn\n"
        result = append_exact(base, upstream, local, addition, "replace github.com/sagernet/sing-openvpn")
    elif path == ".gitmodules":
        addition = '[submodule "replace/sing-openvpn"]\n\tpath = replace/sing-openvpn\n\turl = https://github.com/hiddify/sing-openvpn.git\n\tbranch = main\n'
        result = append_exact(base, upstream, local, addition, '[submodule "replace/sing-openvpn"]')
    else:
        result = test_mod(base, upstream, local)
    if result is None:
        continue
    (repo / path).write_text(result, encoding="utf-8")
    git("add", "--", path)
    with (report / "resolved.txt").open("a", encoding="utf-8") as log:
        log.write(path + ": reconciled reviewed delta\n")
    print("Resolved known equivalent change:", path)
