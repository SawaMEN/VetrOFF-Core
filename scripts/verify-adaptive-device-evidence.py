#!/usr/bin/env python3
"""Verify Android and macOS field evidence for a single Adaptive Connect build."""

import argparse
import json
from pathlib import Path
import re
import sys


MANUAL_CHECKS = (
    "historyOptIn", "historyCleared", "historyIsolatedAfterRestart",
    "ownedTunnelFailover", "networkChange",
)
LIFECYCLE_CHECKS = {
    "android-arm64": (
        "vpnObservedBeforeAndAfterNetworkChange", "vpnNetworkRemoved", "observedVpnInterfacesAndRoutesRemoved",
    ),
    "macos-arm64": ("newTunnelAndRoutesObserved", "observedInterfaceAndRoutesRemoved"),
}


def read_record(path):
    with path.open("rb") as stream:
        raw = stream.read(16385)
    if len(raw) > 16384:
        raise ValueError("Evidence record exceeds 16 KiB")
    record = json.loads(raw)
    if not isinstance(record, dict) or type(record.get("version")) is not int or record["version"] != 1:
        raise ValueError("Expected a version 1 evidence record")
    return record


def validate_device(platform, lifecycle, connectivity, manual, core_revision, app_revision):
    if lifecycle.get("platform") != platform or manual.get("platform") != platform:
        raise ValueError(f"{platform}: evidence platform mismatch")
    if any(item.get("coreRevision") != core_revision or item.get("appRevision") != app_revision
           for item in (lifecycle, manual)):
        raise ValueError(f"{platform}: app or Core revision mismatch")
    for record, checks in ((lifecycle, LIFECYCLE_CHECKS[platform]), (manual, MANUAL_CHECKS)):
        for check in checks:
            if record["checks"].get(check) is not True:
                raise ValueError(f"{platform}: missing passing check {check}")

    def families(key):
        found = connectivity[key]
        if not isinstance(found, list) or not found or any(value not in ("ip4", "ip6") for value in found):
            raise ValueError(f"{platform}: missing successful HTTPS check {key}")
        return sorted(set(found))

    status = connectivity.get("expectedHTTPStatus")
    if type(status) is not int or not 200 <= status <= 599 or connectivity.get("wrongResolverStoppedAtDNS") is not True:
        raise ValueError(f"{platform}: invalid HTTPS or wrong-resolver evidence")
    return {
        "appRevision": app_revision,
        "expectedHTTPStatus": status,
        "reachableBefore": families("reachableBefore"),
        "reachableAfter": families("reachableAfter"),
        "verifiedChecks": [*LIFECYCLE_CHECKS[platform], *MANUAL_CHECKS, "wrongResolverStoppedAtDNS"],
    }


def revision(value):
    if not re.fullmatch(r"[a-f0-9]{40}", value):
        raise argparse.ArgumentTypeError("expected a full lowercase Git commit SHA")
    return value


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--core-revision", required=True, type=revision)
    for platform in ("android", "macos"):
        parser.add_argument(f"--{platform}-app-revision", required=True, type=revision)
        parser.add_argument(f"--{platform}-lifecycle", required=True, type=Path)
        parser.add_argument(f"--{platform}-connectivity", required=True, type=Path)
        parser.add_argument(f"--{platform}-manual", required=True, type=Path)
    args = parser.parse_args()
    result = {"version": 1, "coreRevision": args.core_revision, "devices": {}}
    try:
        for platform in ("android", "macos"):
            records = [read_record(getattr(args, f"{platform}_{kind}"))
                       for kind in ("lifecycle", "connectivity", "manual")]
            result["devices"][f"{platform}-arm64"] = validate_device(
                f"{platform}-arm64", *records, args.core_revision, getattr(args, f"{platform}_app_revision")
            )
    except (OSError, KeyError, TypeError, AttributeError, json.JSONDecodeError):
        print("Device evidence could not be read or is missing required fields.", file=sys.stderr)
        return 1
    except ValueError as error:
        print(error, file=sys.stderr)
        return 1
    print(json.dumps(result, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
