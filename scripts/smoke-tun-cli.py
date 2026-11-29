#!/usr/bin/env python3
"""Verify Linux TUN routing and cleanup in a disposable network namespace."""
import argparse
from contextlib import contextmanager
import json
import os
from pathlib import Path
import select
import socket
import socketserver
import subprocess
import sys
import tempfile
import threading
import time

INTERFACE = "vetroff-test"
DESTINATION = "198.18.0.2"
ECHO_ADDRESS = "198.19.0.1"
ECHO_PORT = 17391


class TCPEcho(socketserver.StreamRequestHandler):
    def handle(self):
        payload = self.rfile.readline(256)
        self.wfile.write(self.client_address[0].encode() + b" " + payload)


class UDPEcho(socketserver.BaseRequestHandler):
    def handle(self):
        payload, sock = self.request
        sock.sendto(self.client_address[0].encode() + b" " + payload, self.client_address)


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


def stop_process(proc):
    if proc.poll() is None:
        proc.terminate()
        try:
            proc.wait(timeout=10)
        except subprocess.TimeoutExpired:
            proc.kill()
            proc.wait(timeout=5)
            raise RuntimeError("Process did not stop after SIGTERM")


def read_peer_status(peer, expected):
    ready, _, _ = select.select([peer.stdout], [], [], 10)
    if not ready or peer.stdout.readline().strip() != expected:
        raise RuntimeError(f"Echo peer did not report {expected}")


def run_echo_peer():
    print("namespace-ready", flush=True)
    if sys.stdin.readline().strip() != "start":
        return
    with socketserver.TCPServer((ECHO_ADDRESS, ECHO_PORT), TCPEcho) as tcp, \
            socketserver.UDPServer((ECHO_ADDRESS, ECHO_PORT), UDPEcho) as udp:
        servers = (tcp, udp)
        threads = [threading.Thread(target=server.serve_forever, daemon=True)
                   for server in servers]
        for thread in threads:
            thread.start()
        print("echo-ready", flush=True)
        sys.stdin.read()


@contextmanager
def echo_peer():
    command = [
        "unshare", "--net", "--", sys.executable, "-c",
        "import runpy, sys; runpy.run_path(sys.argv[1])['run_echo_peer']()",
        str(Path(__file__).resolve()),
    ]
    with subprocess.Popen(command, stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                          text=True) as peer:
        try:
            read_peer_status(peer, "namespace-ready")

            def peer_ip(*args):
                subprocess.run(
                    ["nsenter", "--target", str(peer.pid), "--net", "--", "ip", *args],
                    timeout=3, check=True,
                )

            peer_ip("link", "set", "lo", "up")
            peer_ip("addr", "add", f"{ECHO_ADDRESS}/32", "dev", "lo")
            for index in (1, 2):
                uplink = f"uplink{index}"
                remote = f"peer{index}"
                ip("link", "add", uplink, "type", "veth", "peer", "name", remote)
                ip("link", "set", remote, "netns", str(peer.pid))
                ip("addr", "add", f"10.77.{index}.2/24", "dev", uplink)
                ip("link", "set", uplink, "up")
                peer_ip("addr", "add", f"10.77.{index}.1/24", "dev", remote)
                peer_ip("link", "set", remote, "up")

            peer.stdin.write("start\n")
            peer.stdin.flush()
            read_peer_status(peer, "echo-ready")
            yield
        finally:
            stop_process(peer)


def verify_echo(core, interface_index):
    address = f"10.77.{interface_index}.2".encode()
    tcp_payload = b"vetroff-tun-tcp\n"
    udp_payload = b"vetroff-tun-udp"
    deadline = time.monotonic() + 15
    while time.monotonic() < deadline:
        if core.poll() is not None:
            raise RuntimeError(f"Core exited during traffic verification: {core.returncode}")
        try:
            with socket.create_connection((DESTINATION, ECHO_PORT), timeout=2) as tcp:
                tcp.sendall(tcp_payload)
                with tcp.makefile("rb") as reply:
                    tcp_echo = reply.readline(256)
            with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as udp:
                udp.settimeout(2)
                udp.connect((DESTINATION, ECHO_PORT))
                udp.send(udp_payload)
                udp_echo = udp.recv(256)
        except OSError:
            time.sleep(0.1)
            continue
        if tcp_echo == address + b" " + tcp_payload and udp_echo == address + b" " + udp_payload:
            print(f"PASS: TUN forwarded TCP and UDP through uplink{interface_index}", flush=True)
            return
        time.sleep(0.1)
    raise RuntimeError(f"TUN traffic did not reach the echo peer through uplink{interface_index}")


def exercise_tun(binary, root):
    config = root / "tun.json"
    config.write_text(json.dumps({
        "inbounds": [{
            "type": "tun", "tag": "tun", "interface_name": INTERFACE,
            "address": ["172.19.0.1/30"], "stack": "gvisor",
            "auto_route": True, "route_address": [f"{DESTINATION}/32"],
        }],
        "outbounds": [{"type": "direct", "tag": "direct"}],
        "route": {"auto_detect_interface": True, "rules": [{
            "inbound": ["tun"], "ip_cidr": [f"{DESTINATION}/32"],
            "action": "route", "outbound": "direct", "override_address": ECHO_ADDRESS,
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
                verify_echo(core, 1)
                ip("route", "replace", "default", "via", "10.77.2.1", "dev", "uplink2")
                ip("link", "set", "uplink1", "down")
                verify_echo(core, 2)
                print("PASS: the same Core process forwarded new flows after an uplink switch", flush=True)
            finally:
                stop_process(core)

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

    with echo_peer(), tempfile.TemporaryDirectory(prefix="vetroff-tun-") as work:
        ip("route", "replace", "default", "via", "10.77.1.1", "dev", "uplink1")
        exercise_tun(binary, Path(work))


if __name__ == "__main__":
    main()
