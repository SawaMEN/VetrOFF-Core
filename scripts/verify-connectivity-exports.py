#!/usr/bin/env python3
"""Verify exported v1 tunnel reports without printing endpoint identifiers."""

import argparse
from datetime import datetime
import json
from pathlib import Path


def load_report(path):
    with path.open("rb") as stream:
        raw = stream.read(65537)
    if len(raw) > 65536:
        raise ValueError("report exceeds 64 KiB")
    report = json.loads(raw)
    if not isinstance(report, dict) or (
        report.get("version"), report.get("kind"), report.get("scope"), report.get("complete")
    ) != (1, "connectivity", "client-tunnel", True):
        raise ValueError("expected a complete v1 tunnel connectivity report")
    if not isinstance(report["host"], str) or not report["host"]:
        raise ValueError("missing test hostname")
    families = report["families"]
    if [family["family"] for family in families] != ["ip4", "ip6"]:
        raise ValueError("expected IPv4 and IPv6 records")
    checked_at = datetime.fromisoformat(report["checkedAt"])
    if checked_at.utcoffset() is None:
        raise ValueError("checkedAt must include a timezone")
    return report["host"], checked_at, families


def reachable_families(families, status):
    reached = []
    for family in families:
        if family["dns"]["outcome"] != "ok":
            continue
        for address in family["addresses"]:
            if address.get("httpStatus") == status and all(
                address[stage]["outcome"] == "ok" for stage in ("tcp", "tls", "http")
            ):
                reached.append(family["family"])
                break
    return reached


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--before", required=True, type=Path)
    parser.add_argument("--after", required=True, type=Path)
    parser.add_argument("--wrong-resolver", required=True, type=Path)
    parser.add_argument("--http-status", default=204, type=int)
    args = parser.parse_args()
    if not 200 <= args.http_status <= 599:
        parser.error("--http-status must be between 200 and 599")

    try:
        before_host, before_time, before = load_report(args.before)
        after_host, after_time, after = load_report(args.after)
        wrong_host, wrong_time, wrong = load_report(args.wrong_resolver)
        if before_host != after_host or before_host != wrong_host:
            parser.exit(1, "The reports do not use the same test hostname.\n")
        if not before_time < after_time < wrong_time:
            parser.exit(1, "Export three separate checks in order: before, after, wrong resolver.\n")
        before_reached = reachable_families(before, args.http_status)
        after_reached = reachable_families(after, args.http_status)
        if not before_reached or not after_reached:
            parser.exit(1, "The expected HTTPS response is missing before or after the switch.\n")
        if any(family["dns"]["outcome"] != "error" or family["resolved"] != 0 or family["addresses"]
               for family in wrong):
            parser.exit(1, "The wrong-resolver report did not stop at DNS for both address families.\n")
    except (OSError, ValueError, KeyError, TypeError):
        # Exceptions from user files can contain hostnames or local paths.
        parser.exit(1, "Unable to validate the connectivity reports.\n")

    print(json.dumps({
        "version": 1,
        "expectedHTTPStatus": args.http_status,
        "reachableBefore": before_reached,
        "reachableAfter": after_reached,
        "wrongResolverStoppedAtDNS": True,
    }, indent=2))


if __name__ == "__main__":
    main()
