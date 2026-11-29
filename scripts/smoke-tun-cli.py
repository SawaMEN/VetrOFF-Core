#!/usr/bin/env python3
"""Verify Linux TUN routing and cleanup in a disposable network namespace."""
import argparse
import json
import os
from pathlib import Path
import socket
import socketserver
import subprocess
import tempfile
import threading
import time

INTERFACE = "vetroff-test"
DESTINATION = "198.18.0.2"


class TCPEcho(socketserver.StreamRequestHandler):
    def handle(self):
        self.wfile.write(self.rfile.readline(256))


class UDPEcho(socketserver.BaseRequestHandler):
    def handle(self):
        payload, sock = self.request
        sock.sendto(payload, self.client_address)


def ip(*args, check=True):
    return subprocess.run(
        ["ip", *args], check=check, capture_output=True, text=True, timeout=3,
    )


def wait_for_route(core):
    deadline = time.monotonic() + 15
    while time.monotonic() < deadline:
        if core.poll() is not None:
            raise RuntimeError(f"Core exited during TUN startup with status {core.returncode}")
        route = ip("-j", "-4", "route", "get", DESTINATION, check=False)
        if route.returncode == 0 and json.loads(route.stdout)[0].get("dev") == INTERFACE:
            return
        time.sleep(0.1)
    raise RuntimeError(f"Auto-route to {DESTINATION} through {INTERFACE} was not installed")


def exercise_tun(binary, root, port):
    config = root / "tun.json"
    config.write_text(json.dumps({
        "inbounds": [{
            "type": "tun", "tag": "tun", "interface_name": INTERFACE,
            "address": ["172.19.0.1/30"], "stack": "gvisor",
            "auto_route": True, "route_address": [f"{DESTINATION}/32"],
        }],
        "outbounds": [{"type": "direct", "tag": "direct"}],
        "route": {"rules": [{
            "inbound": ["tun"], "ip_cidr": [f"{DESTINATION}/32"],
            "action": "route", "outbound": "direct", "override_address": "127.0.0.1",
        }]},
    }), encoding="utf-8")

    original_rules = json.loads(ip("-j", "-4", "rule", "show").stdout)
    log = root / "core.log"
    try:
        with log.open("wb") as output:
            core = subprocess.Popen(
                [str(binary), "srun", "-c", str(config)],
                cwd=root, stdout=output, stderr=subprocess.STDOUT,
                env={**os.environ, "XDG_CACHE_HOME": str(root)},
            )
            try:
                wait_for_route(core)
                with socket.create_connection((DESTINATION, port), timeout=5) as tcp:
                    payload = b"vetroff-tun-tcp\n"
                    tcp.sendall(payload)
                    with tcp.makefile("rb") as reply:
                        if reply.readline(256) != payload:
                            raise RuntimeError("TCP echo through TUN did not match")
                print("PASS: TCP through the automatically routed TUN", flush=True)

                with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as udp:
                    udp.settimeout(5)
                    udp.connect((DESTINATION, port))
                    payload = b"vetroff-tun-udp"
                    udp.send(payload)
                    if udp.recv(256) != payload:
                        raise RuntimeError("UDP echo through TUN did not match")
                print("PASS: UDP through the automatically routed TUN", flush=True)
            finally:
                if core.poll() is None:
                    core.terminate()
                    try:
                        core.wait(timeout=10)
                    except subprocess.TimeoutExpired:
                        core.kill()
                        core.wait(timeout=5)
                        raise RuntimeError("Core did not stop after SIGTERM")

        if core.returncode != 0:
            raise RuntimeError(f"Core shutdown exited with status {core.returncode}")
        if ip("link", "show", "dev", INTERFACE, check=False).returncode == 0:
            raise RuntimeError("TUN interface was left behind")
        if json.loads(ip("-j", "-4", "rule", "show").stdout) != original_rules:
            raise RuntimeError("TUN policy routing rules were not restored")
        print("PASS: graceful shutdown removed TUN and restored IPv4 routing rules", flush=True)
    except Exception:
        print(log.read_text(errors="replace"))
        raise


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("binary", type=Path)
    binary = parser.parse_args().binary.resolve(strict=True)
    if os.path.samefile("/proc/self/ns/net", "/proc/1/ns/net"):
        parser.error("run with sudo unshare --net so TUN routes stay in a disposable namespace")
    ip("link", "set", "lo", "up")

    with tempfile.TemporaryDirectory(prefix="vetroff-tun-") as work, \
            socketserver.TCPServer(("127.0.0.1", 0), TCPEcho) as tcp:
        port = tcp.server_address[1]
        with socketserver.UDPServer(("127.0.0.1", port), UDPEcho) as udp:
            servers = (tcp, udp)
            threads = [threading.Thread(target=server.serve_forever, daemon=True)
                       for server in servers]
            for thread in threads:
                thread.start()
            try:
                exercise_tun(binary, Path(work), port)
            finally:
                for server in servers:
                    server.shutdown()
                for thread in threads:
                    thread.join(timeout=5)


if __name__ == "__main__":
    main()
