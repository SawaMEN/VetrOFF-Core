#!/usr/bin/env python3
"""Observe VetrOFF VPN lifecycle on a dedicated Android device over ADB."""

import argparse
from dataclasses import dataclass
import hashlib
import json
from pathlib import Path
import re
import shlex
import subprocess
import sys
import time


PACKAGE = "app.vetroff.client"
APK = "VetrOFF-Adaptive-Android-arm64-debug.apk"
PHYSICAL = {"WIFI", "CELLULAR", "ETHERNET"}


@dataclass(frozen=True)
class Network:
    number: int
    interface: str
    transports: frozenset[str]
    owner: int | None


def parse_connectivity(output):
    default_match = re.search(r"^\s*Active default network:\s*(\d+|none)\s*$", output, re.M)
    _, section, networks_text = output.partition("Current Networks:")
    if not default_match or not section:
        raise ValueError("Unsupported Android connectivity report format")
    networks = {}
    for line in networks_text.lstrip("\r\n").splitlines():
        if not line.strip():
            break
        if not line.lstrip().startswith("NetworkAgentInfo{"):
            continue
        number = re.search(r"\bnetwork\{(\d+)\}", line)
        interface = re.search(r"\bInterfaceName:\s*([\w.-]+)", line)
        transports = re.search(r"\bTransports:\s*([A-Z_]+(?:\|[A-Z_]+)*)", line)
        owner = re.search(r"\bOwnerUid:\s*(\d+)\b", line)
        if not number or not interface or not transports:
            raise ValueError("Unsupported Android network record format")
        number = int(number[1])
        networks[number] = Network(number, interface[1], frozenset(transports[1].split("|")),
                                   int(owner[1]) if owner else None)
    if not networks:
        raise ValueError("Android returned no identifiable networks")
    default_number = default_match[1]
    return networks.get(int(default_number)) if default_number != "none" else None, tuple(networks.values())


def own_vpn(networks, uid):
    candidates = [network for network in networks if "VPN" in network.transports]
    if any(network.owner is None for network in candidates):
        raise ValueError("Android did not identify the owner of a VPN network")
    owned = [network for network in candidates if network.owner == uid]
    if len(owned) > 1:
        raise ValueError("The client has multiple VPN network records")
    if owned and owned[0].interface == "null":
        raise ValueError("Android did not report the client's VPN interface")
    return owned[0] if owned else None


def switched_network(before, after):
    return bool(before and after and before.number != after.number
                and "VPN" not in before.transports and "VPN" not in after.transports
                and before.transports & PHYSICAL and after.transports & PHYSICAL)


def vpn_residue(interfaces, links, routes):
    devices = set(re.findall(r"\bdev\s+(\S+)", routes))
    active = set(re.findall(r"^\d+:\s+([^:@ ]+)(?:@[^: ]+)?:", links, re.M))
    if not active:
        raise ValueError("Android returned no identifiable network interfaces")
    return interfaces & (active | devices)


def read_artifact(path):
    entries = {}
    for line in (path / "SHA256SUMS").read_text(encoding="ascii").splitlines():
        digest, name = line.split()
        entries[name] = digest
    for name in (APK, "app-revision", "overlay-revision"):
        with (path / name).open("rb") as stream:
            if hashlib.file_digest(stream, "sha256").hexdigest() != entries.get(name):
                raise ValueError(f"Checksum mismatch for {name}")
    revisions = [(path / name).read_text(encoding="ascii").strip() for name in ("app-revision", "overlay-revision")]
    if not all(re.fullmatch(r"[0-9a-f]{40}", revision) for revision in revisions):
        raise ValueError("Invalid app or core revision in the artifact")
    return entries[APK], *revisions


def run_check(args):
    apk_hash, app_revision, core_revision = read_artifact(args.artifact)

    def adb(*command):
        result = subprocess.run(["adb", "-s", args.serial, *command], text=True,
                                capture_output=True, timeout=20)
        if result.returncode or re.search(r"^\s*Permission Denial", result.stdout, re.M):
            raise RuntimeError(f"ADB command failed: {' '.join(command[:3])}")
        return result.stdout

    def shell(*command):
        return adb("shell", shlex.join(command))

    def snapshot():
        return parse_connectivity(shell("dumpsys", "connectivity"))

    if not shell("getprop", "ro.product.cpu.abi").strip().startswith("arm64"):
        raise ValueError("Select an Android ARM64 test device")
    package = shell("pm", "list", "packages", "-U", "--user", "current", PACKAGE)
    match = re.search(rf"^package:{re.escape(PACKAGE)}\s+uid:(\d+)\s*$", package, re.M)
    if not match:
        raise ValueError("The VetrOFF client is not installed for the active Android user")
    uid = int(match[1])
    paths = shell("pm", "path", "--user", "current", PACKAGE)
    base = re.search(r"^package:(/data/app/[^\r\n]+/base\.apk)\s*$", paths, re.M)
    if not base or shell("sha256sum", base[1]).split(maxsplit=1)[:1] != [apk_hash]:
        raise ValueError("The installed APK does not match the downloaded artifact")

    print("Use the same owned test endpoint for both traffic checks.")
    input("Start the VPN and check traffic to the owned endpoint, then press Enter. ")
    before, networks = snapshot()
    initial_vpn = own_vpn(networks, uid)
    if not initial_vpn or not before or "VPN" in before.transports or not before.transports & PHYSICAL:
        raise ValueError("Could not verify the initial VetrOFF VPN and a physical default network")
    interfaces = {initial_vpn.interface}
    input("Switch the physical network while the VPN is active, then press Enter. ")
    deadline = time.monotonic() + 30
    while True:
        after, networks = snapshot()
        current_vpn = own_vpn(networks, uid)
        if current_vpn:
            interfaces.add(current_vpn.interface)
        if current_vpn and switched_network(before, after):
            break
        if time.monotonic() >= deadline:
            raise RuntimeError("Did not observe a changed default network with the VetrOFF VPN active")
        time.sleep(1)

    input("Check traffic to the endpoint again, stop the VPN from the client, then press Enter. ")
    deadline = time.monotonic() + 20
    while True:
        _, networks = snapshot()
        current_vpn = own_vpn(networks, uid)
        if current_vpn:
            interfaces.add(current_vpn.interface)
        links = shell("ip", "-o", "link", "show")
        routes = shell("ip", "-4", "route", "show", "table", "all")
        routes += "\n" + shell("ip", "-6", "route", "show", "table", "all")
        if not current_vpn and not vpn_residue(interfaces, links, routes):
            break
        if time.monotonic() >= deadline:
            raise RuntimeError("The VPN network, an observed interface, or its routes are still present")
        time.sleep(1)

    return {
        "version": 1,
        "platform": "android-arm64",
        "androidRelease": shell("getprop", "ro.build.version.release").strip(),
        "appRevision": app_revision,
        "coreRevision": core_revision,
        "networkBefore": sorted(before.transports & PHYSICAL),
        "networkAfter": sorted(after.transports & PHYSICAL),
        "checks": {
            "vpnObservedBeforeAndAfterNetworkChange": True,
            "vpnNetworkRemoved": True,
            "observedVpnInterfacesAndRoutesRemoved": True,
        },
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--serial", required=True, help="ADB serial of the dedicated Android ARM64 test device")
    parser.add_argument("--artifact", required=True, type=Path, help="extracted Adaptive Connect Android APK artifact")
    parser.add_argument("--output", required=True, type=Path, help="new JSON report file")
    args = parser.parse_args()
    if args.output.exists() or args.output.is_symlink():
        parser.error("report already exists")
    try:
        report = run_check(args)
        with args.output.open("x", encoding="utf-8") as output:
            json.dump(report, output, indent=2)
            output.write("\n")
    except (EOFError, OSError, ValueError, RuntimeError, subprocess.SubprocessError) as error:
        print(f"Android VPN lifecycle check incomplete: {error}", file=sys.stderr)
        return 1
    print(f"PASS: Android VPN lifecycle observations saved to {args.output}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
