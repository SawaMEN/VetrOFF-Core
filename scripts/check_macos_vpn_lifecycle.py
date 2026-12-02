#!/usr/bin/env python3
"""Observe an isolated VetrOFF VPN start and route cleanup on macOS ARM64."""

import argparse
import json
from pathlib import Path
import platform
import plistlib
import re
import subprocess
import sys
import time


BUNDLE_ID = "app.vetroff.client.macos"


def build_revisions(app):
    extension = app / "Contents/PlugIns/PacketTunnel.appex"
    revisions = []
    for bundle, identifier in ((app, BUNDLE_ID), (extension, BUNDLE_ID + ".PacketTunnel")):
        with (bundle / "Contents/Info.plist").open("rb") as stream:
            info = plistlib.load(stream)
        if info.get("CFBundleIdentifier") != identifier:
            raise ValueError("Unexpected VetrOFF bundle identifier")
        pair = tuple(info.get(key) for key in ("VetrOFFAppRevision", "VetrOFFCoreRevision"))
        if not all(isinstance(value, str) and re.fullmatch(r"[a-f0-9]{40}", value) for value in pair):
            raise ValueError("Missing or invalid build revision in the app or PacketTunnel")
        revisions.append(pair)
    if revisions[0] != revisions[1]:
        raise ValueError("The app and PacketTunnel revisions do not match")
    return revisions[0]


def tunnel_interfaces(names):
    return {name for name in names.split() if re.fullmatch(r"utun\d+", name)}


def tunnel_routes(table):
    interfaces = set()
    interface_column = None
    for line in table.splitlines():
        fields = line.split()
        if not fields or line.endswith(":"):
            continue
        if fields[0] == "Destination" and "Netif" in fields:
            interface_column = fields.index("Netif")
            continue
        if interface_column is not None:
            if len(fields) <= interface_column:
                raise ValueError("Unrecognized macOS route row")
            interfaces.update(tunnel_interfaces(fields[interface_column]))
    if interface_column is None:
        raise ValueError("Unrecognized macOS route table")
    return interfaces


def added_vpn_interface(baseline, interfaces, routes):
    added = interfaces - baseline
    if len(added) > 1:
        raise ValueError("Multiple new tunnel interfaces. Repeat with other VPN activity paused.")
    if len(added) == 1 and added <= routes:
        return next(iter(added))
    return None


def observe():
    def run(*command):
        return subprocess.check_output(command, text=True, timeout=5)

    links = tunnel_interfaces(run("/sbin/ifconfig", "-l"))
    ipv4 = tunnel_routes(run("/usr/sbin/netstat", "-rn", "-f", "inet"))
    ipv6 = tunnel_routes(run("/usr/sbin/netstat", "-rn", "-f", "inet6"))
    return links, ipv4 | ipv6


def wait_for(check, reason):
    deadline = time.monotonic() + 30
    while time.monotonic() < deadline:
        result = check(*observe())
        if result:
            return result
        time.sleep(1)
    raise RuntimeError(reason)


def run_check(app):
    signature = subprocess.run(
        ["/usr/bin/codesign", "--verify", "--deep", "--strict", str(app.resolve())],
        capture_output=True, timeout=15,
    )
    if signature.returncode:
        raise ValueError("The selected app or PacketTunnel has an invalid signature")
    app_revision, core_revision = build_revisions(app)
    input("Disconnect VetrOFF and leave any existing system tunnels unchanged, then press Enter. ")
    links, routes = observe()
    baseline = links | routes
    input("Connect VetrOFF, confirm traffic to your test endpoint, then press Enter. ")
    interface = wait_for(lambda links, routes: added_vpn_interface(baseline, links, routes),
                         "Did not observe one new tunnel interface with routes")
    input("Disconnect VetrOFF in the app, then press Enter. ")
    wait_for(lambda links, routes: interface not in links and interface not in routes,
             "The observed tunnel interface or its IPv4/IPv6 routes are still present")
    return {
        "version": 1,
        "platform": "macos-arm64",
        "macOSRelease": platform.mac_ver()[0],
        "appRevision": app_revision,
        "coreRevision": core_revision,
        "checks": {
            "newTunnelAndRoutesObserved": True,
            "observedInterfaceAndRoutesRemoved": True,
        },
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--app", required=True, type=Path, help="installed, signed VetrOFF.app under test")
    parser.add_argument("--output", required=True, type=Path, help="new JSON report file")
    args = parser.parse_args()
    if sys.platform != "darwin" or platform.machine() != "arm64":
        parser.error("run this check on macOS ARM64")
    if args.output.exists() or args.output.is_symlink():
        parser.error("report already exists")
    try:
        report = run_check(args.app)
        with args.output.open("x", encoding="utf-8") as output:
            json.dump(report, output, indent=2)
            output.write("\n")
    except (EOFError, OSError, ValueError, RuntimeError, subprocess.SubprocessError) as error:
        print(f"macOS VPN lifecycle check incomplete: {error}", file=sys.stderr)
        return 1
    print("PASS: new tunnel interface and its routes disappeared after disconnect")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
