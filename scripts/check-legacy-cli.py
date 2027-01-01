"""Validate 0.1.2 inputs on the unpacked CLI without opening any listeners."""
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile


def main():
    binary = Path(sys.argv[1]).resolve()
    env = dict(os.environ, LD_LIBRARY_PATH=str(binary.parent))
    with tempfile.TemporaryDirectory() as work:
        path = Path(work) / "config.json"

        def check(name, config, reject=None):
            path.write_text(json.dumps(config), encoding="utf-8")
            result = subprocess.run(
                [str(binary), "check", "-c", str(path)], cwd=work, env=env,
                capture_output=True, text=True, timeout=15,
            )
            logs = result.stdout + result.stderr
            if reject is None:
                if result.returncode:
                    raise SystemExit(f"{name} rejected: {logs}")
            elif result.returncode <= 0 or reject not in logs:
                raise SystemExit(f"{name} did not fail as expected: {logs}")
            print(f"PASS {name}")

        for name in ("chrome_133", "chrome_155", "firefox_148", "safari_26_3", "randomizednoalpn"):
            check(name, {"outbounds": [{
                "type": "vless", "server": "127.0.0.1", "server_port": 443,
                "uuid": "11111111-1111-4111-8111-111111111111",
                "tls": {"enabled": True, "server_name": "example.org",
                        "utls": {"enabled": True, "fingerprint": name}},
            }]})
        check("TUN mark", {"inbounds": [{
            "type": "tun", "address": ["172.19.0.1/30"], "auto_route": True,
            "auto_redirect_tproxy_mark": "0x2026",
        }]})
        check("Conduit", {"outbounds": [{"type": "psiphon", "conduit_pairing_id": ""}]})
        check("Tor directory", {"outbounds": [{"type": "tor", "data_directory": "./tor-data"}]})
        if (Path(work) / "tor-data").exists():
            raise SystemExit("The external Tor service owns the data directory")
        for field, value in (("executable_path", "/test/tor"), ("extra_args", ["--help"]),
                             ("torrc", {"SocksPort": "9051"}), ("detour", "remote"),
                             ("data_directory", "../outside")):
            check(f"reject Tor {field}", {"outbounds": [{"type": "tor", field: value}]}, "Tor")
        for mode in ("auto", "h2", "h3"):
            check(f"WARP {mode}", {
                "endpoints": [{"type": "warp", "tag": "warp-sites", "mode": "masque",
                               "profile": {"recreate": False},
                               "masque": {"enabled": True, "vhttp": mode, "use_ipv6": False}}],
                "experimental": {"cache_file": {"enabled": True, "store_warp_config": True}},
                "outbounds": [{"type": "direct", "tag": "direct"}],
                "route": {"final": "direct", "rules": [
                    {"action": "sniff", "port": [80, 443], "sniffer": ["http", "tls", "quic"]},
                    {"action": "route", "domain_suffix": ["gemini.google.com", "aistudio.google.com"],
                     "outbound": "warp-sites"},
                ]},
            })


if __name__ == "__main__":
    main()
