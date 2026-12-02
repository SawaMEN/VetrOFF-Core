#!/usr/bin/env python3
"""Resolve only the eight conflicts reviewed in Actions run 46934551311.
A different input blob or conflict shape requires a fresh review.
"""
import pathlib
import re
import subprocess
import sys

repo, report = map(pathlib.Path, sys.argv[1:3])
reviewed = {
    "docs/hiddify/app_considerations.md": ("70b3c1147777bb3ae82a06c3a736968d28644724", "a902477b541dce946b2a7a580bd04b812f518920", "3a240af9bc65593a9595bf2ccf9567eaf4f31626"),
    "go.mod": ("92e82bce4f7825e13e8a24478dbe5ced3e0f1f37", "8baaafe0f7cb35887618b64ef40f1f28d14e13cc", "64ccc11b459c474b145364a9291de3e3dae68448"),
    "protocol/group/balancer/consistent_hashing.go": ("1693296906c6f8047bde00f9474863b30f08be07", "7cf477131e6c6503f318a8021d64422968bbf3c7", "7998e7c30edc57da784f91283b609be5741b3e7e"),
    "protocol/masque/outbound.go": ("59b6993d5bb8fa1157605f800e00a27741796f11", "9cb087ea2c629ddc50065fbafebe06d0b8b34c87", "9ada780085cf3747df994f7a7d2a06d6f9ccdfdd"),
    "protocol/openvpn/server.go": ("1026579f567a34dbcb21f0ba99dfc4e34983a27c", "f24f1bbb6a4eeb60c14e1383eb6c183818cf2f91", "5b7ab4e3df9750da1c9409c6523ecd2ecf77eb3e"),
    "protocol/warp/h_last_way.go": (None, "9ae7e0866f97aee27eeba9bbcae092d3b884c6cd", "fe0f7977dc1bfd702ea77d757e2cd55cd3347846"),
    "test/go.mod": ("17e47ce515726c10a4f1c7aa82dcbe5bacee8b31", "4965fa34792a399c680f457508c19c26eb86da5f", "85be700f6e6cc3810fefa5bf684f2f4c1ca20b36"),
    "transport/masque/h_connect.go": ("92cf8da8767029700a2291930db03c1b971d02ec", "9145af6cbb38af340e899f185cbef166bdee8dea", "cd640a9a149923ab683f5b752ac3d50d4d423b10"),
}

def git(*args):
    return subprocess.check_output(["git", "-C", str(repo), *args]).decode()

# Support both diff3 and zdiff3 markers, including add/add conflicts.
marker = re.compile(r"^<<<<<<<[^\n]*\n(.*?)(?:^\|\|\|\|\|\|\|[^\n]*\n(.*?))?^=======\n(.*?)^>>>>>>>[^\n]*\n", re.M | re.S)

def hunks(text, choices):
    count = 0
    def resolve(m):
        nonlocal count
        if count >= len(choices):
            raise ValueError("unexpected extra conflict")
        choice = choices[count]
        count += 1
        upstream, base, local = m.groups()
        if choice == "upstream":
            return upstream
        if choice == "local":
            return local
        if choice == "both":
            return local + upstream
        if choice == "stable-hash":
            old = "key := s.hash.Hash(getKey(&metadata))"
            if local.count(old) != 1 or "hashKey(getKey(&metadata))" not in upstream:
                raise ValueError("unexpected hashing conflict")
            return local.replace(old, "key := hashKey(getKey(&metadata))")
        raise ValueError("unknown choice")
    result = marker.sub(resolve, text)
    if count != len(choices) or re.search(r"^(<<<<<<<|=======|>>>>>>>|\|\|\|\|\|\|\|)", result, re.M):
        raise ValueError("unexpected conflict layout")
    return result

def module(local, test):
    old = "replace github.com/sagernet/sing-openvpn => github.com/sagernet/sing-openvpn v0.0.0-20260903200517-e060dda5b1f1"
    new = "replace github.com/sagernet/sing-openvpn => " + ("../" if test else "./") + "replace/sing-openvpn"
    if local.count(old) != 1:
        raise ValueError("unexpected OpenVPN replacement")
    local = local.replace(old, new)
    if test:
        grpc = re.findall(r"^\tgoogle\.golang\.org/grpc (\S+)( // indirect)?$", local, re.M)
        if len(grpc) != 1:
            raise ValueError("unexpected grpc requirement")
        version, indirect = grpc[0]
        if indirect:
            local = local.replace(f"\tgoogle.golang.org/grpc {version} // indirect\n", "")
            first = local.index("require (\n")
            end = local.index("\n)", first)
            local = local[:end] + f"\n\tgoogle.golang.org/grpc {version}" + local[end:]
    return local

choices = {
    "docs/hiddify/app_considerations.md": ["upstream"],
    "protocol/group/balancer/consistent_hashing.go": ["stable-hash"],
    "protocol/masque/outbound.go": ["local", "local"],
    "protocol/openvpn/server.go": ["both"],
    "protocol/warp/h_last_way.go": ["local"],
    "transport/masque/h_connect.go": ["local", "local", "local", "local"],
}

for path, hashes in reviewed.items():
    stages = {}
    for line in git("ls-files", "-u", "--", path).splitlines():
        metadata, name = line.split("\t", 1)
        mode, sha, stage = metadata.split()
        if name != path or mode != "100644":
            raise ValueError("unexpected stage path or mode")
        stages[int(stage)] = sha
    if not stages:
        continue
    if tuple(stages.get(i) for i in (1, 2, 3)) != hashes:
        print("Unreviewed conflict inputs:", path)
        continue
    local = git("show", f":3:{path}")
    if path in ("go.mod", "test/go.mod"):
        result = module(local, path.startswith("test/"))
    else:
        result = hunks((repo / path).read_text(), choices[path])
    (repo / path).write_text(result, encoding="utf-8")
    git("add", "--", path)
    with (report / "resolved.txt").open("a", encoding="utf-8") as log:
        log.write(path + ": reconciled exact reviewed stage blobs\n")
    print("Resolved reviewed conflict:", path)
