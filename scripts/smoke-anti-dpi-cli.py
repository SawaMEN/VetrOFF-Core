#!/usr/bin/env python3
"""Exercise a built Linux CLI using services bound to localhost."""
import argparse
import base64
from contextlib import contextmanager, ExitStack
import http.client
import http.server
import json
import os
from pathlib import Path
import socket
import socketserver
import ssl
import struct
import subprocess
import tempfile
import threading
import time
import uuid


class LocalHandler(http.server.BaseHTTPRequestHandler):
    def do_GET(self):
        if self.path != "/health":
            self.send_error(404)
            return
        self.send_response(204)
        self.end_headers()

    def log_message(self, *_args):
        pass


def free_port():
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as sock:
        sock.bind(("127.0.0.1", 0))
        return sock.getsockname()[1]


def write_json(path, data):
    path.write_text(json.dumps(data), encoding="utf-8")
    path.chmod(0o600)


def request_through_proxy(port, endpoint):
    conn = http.client.HTTPConnection("127.0.0.1", port, timeout=1)
    try:
        conn.request("GET", endpoint)
        response = conn.getresponse()
        response.read()
        if response.status != 204:
            raise RuntimeError(f"unexpected local proxy status {response.status}")
    finally:
        conn.close()


def wait_for_proxy(proc, port, endpoint):
    deadline = time.monotonic() + 15
    while time.monotonic() < deadline:
        if proc.poll() is not None:
            raise RuntimeError(f"candidate exited during startup: {proc.returncode}")
        try:
            request_through_proxy(port, endpoint)
            return
        except (OSError, http.client.HTTPException):
            time.sleep(0.1)
    raise RuntimeError("local proxy did not become ready")


def stop_process(proc):
    if proc.poll() is None:
        proc.terminate()
        try:
            proc.wait(timeout=10)
        except subprocess.TimeoutExpired:
            proc.kill()
            proc.wait(timeout=5)
            raise RuntimeError("candidate did not stop after SIGTERM")


def successful_run(binary, root, env, config, port, endpoint, name, flags):
    log = root / (name + ".log")
    with log.open("wb") as stream:
        proc = subprocess.Popen(
            [str(binary), "srun", "-c", str(config), *flags],
            cwd=root, env=env, stdout=stream, stderr=subprocess.STDOUT,
        )
        try:
            wait_for_proxy(proc, port, endpoint)
        except Exception:
            print(log.read_text(errors="replace"))
            raise
        finally:
            stop_process(proc)
    if proc.returncode != 0:
        raise RuntimeError(f"{name}: shutdown exit {proc.returncode}: {log.read_text(errors='replace')}")
    print(f"PASS: {name}: local HTTP proxy and graceful shutdown", flush=True)


def rejected_run(binary, root, env, config, name, flags, expected):
    try:
        proc = subprocess.run(
            [str(binary), "srun", "-c", str(config), *flags],
            cwd=root, env=env, capture_output=True, text=True, timeout=15,
        )
    except subprocess.TimeoutExpired as exc:
        raise RuntimeError(f"{name}: invalid configuration did not exit") from exc
    output = proc.stdout + proc.stderr
    if proc.returncode == 0 or expected not in output:
        raise RuntimeError(f"{name}: unexpected result {proc.returncode}: {output}")
    print(f"PASS: {name}: rejected without starting adaptive probes", flush=True)



def wait_for_listener(proc, port):
    deadline = time.monotonic() + 15
    while time.monotonic() < deadline:
        if proc.poll() is not None:
            raise RuntimeError(f"test server exited during startup: {proc.returncode}")
        try:
            with socket.create_connection(("127.0.0.1", port), timeout=1):
                return
        except OSError:
            time.sleep(0.1)
    raise RuntimeError("test server did not start listening")


def shadowsocks_round_trip(binary, root, env, endpoint):
    password = base64.b64encode(os.urandom(16)).decode("ascii")
    transport = {"type": "shadowsocks", "method": "2022-blake3-aes-128-gcm",
                 "password": password, "network": "tcp"}
    server_port = free_port()
    server_config = root / "shadowsocks-server.json"
    write_json(server_config, {
        "inbounds": [{**transport, "listen": "127.0.0.1", "listen_port": server_port}],
        "outbounds": [{"type": "direct", "tag": "direct"}],
        "route": {"final": "direct"},
    })
    server_log = root / "shadowsocks-server.log"
    try:
        with server_log.open("wb") as stream:
            server = subprocess.Popen(
                [str(binary), "srun", "-c", str(server_config)],
                cwd=root, env=env, stdout=stream, stderr=subprocess.STDOUT,
            )
            try:
                wait_for_listener(server, server_port)
                client_port = free_port()
                client_config = root / "shadowsocks-client.json"
                write_json(client_config, {
                    "inbounds": [{"type": "mixed", "listen": "127.0.0.1", "listen_port": client_port}],
                    "outbounds": [{**transport, "tag": "encrypted",
                                   "server": "127.0.0.1", "server_port": server_port}],
                    "route": {"final": "encrypted"},
                })
                successful_run(binary, root, env, client_config, client_port, endpoint,
                               "Shadowsocks-client", [])
            finally:
                stop_process(server)
            if server.returncode != 0:
                raise RuntimeError(f"Shadowsocks server shutdown exit: {server.returncode}")
    except Exception:
        print(server_log.read_text(errors="replace"))
        raise
    print("PASS: Shadowsocks 2022 TCP round trip and server shutdown", flush=True)



class RouteHandler(LocalHandler):
    def do_GET(self):
        if self.path != "/route":
            self.send_error(404)
            return
        self.send_response(200)
        self.end_headers()
        self.wfile.write(self.server.route_marker)


@contextmanager
def serve(server):
    with server:
        worker = threading.Thread(target=server.serve_forever, daemon=True)
        worker.start()
        try:
            yield server
        finally:
            server.shutdown()
            worker.join(timeout=5)


@contextmanager
def run_fixture_core(binary, root, env, config, name, flags=()):
    log = root / f"{name}.log"
    with log.open("wb") as output:
        proc = subprocess.Popen(
            [str(binary), "srun", "-c", str(config), *flags],
            cwd=root, env=env, stdout=output, stderr=subprocess.STDOUT,
        )
        try:
            yield proc
        finally:
            stop_process(proc)
            if proc.returncode != 0:
                raise RuntimeError(f"{name} exited with {proc.returncode}: {log.read_text(errors='replace')}")


def wait_for_marker(proc, proxy_port, marker, timeout):
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        if proc.poll() is not None:
            raise RuntimeError(f"adaptive CLI exited with {proc.returncode}")
        conn = http.client.HTTPConnection("127.0.0.1", proxy_port, timeout=2)
        try:
            conn.request("GET", "http://198.18.0.2/route")
            response = conn.getresponse()
            if response.status == 200 and response.read(128) == marker:
                return
        except (OSError, http.client.HTTPException):
            pass
        finally:
            conn.close()
        time.sleep(0.2)
    raise RuntimeError(f"did not receive response from {marker.decode()} tunnel")


@contextmanager
def local_https_probe(root, env, handler=LocalHandler, names=()):
    cert = root / "probe.pem"
    key = root / "probe.key"
    san = ",".join(["IP:127.0.0.1", *(f"DNS:{name}" for name in names)])
    subprocess.run([
        "openssl", "req", "-x509", "-newkey", "rsa:2048", "-nodes", "-days", "1",
        "-subj", "/CN=127.0.0.1", "-addext", f"subjectAltName={san}",
        "-keyout", str(key), "-out", str(cert),
    ], check=True, capture_output=True, timeout=10)
    context = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
    context.load_cert_chain(cert, key)
    probe = http.server.ThreadingHTTPServer(("127.0.0.1", 443), handler)
    probe.socket = context.wrap_socket(probe.socket, server_side=True)
    probe.allow_probe = threading.Event()
    env["SSL_CERT_FILE"] = str(cert)
    with serve(probe):
        yield probe


def adaptive_failover(binary, root, env):
    transport = {"type": "shadowsocks", "method": "2022-blake3-aes-128-gcm",
                 "password": base64.b64encode(os.urandom(16)).decode("ascii"), "network": "tcp"}
    try:
        with local_https_probe(root, env), ExitStack() as fixtures:
            outbounds = []
            servers = {}
            for tag in ("primary", "backup"):
                origin = fixtures.enter_context(serve(
                    http.server.ThreadingHTTPServer(("127.0.0.1", 0), RouteHandler)
                ))
                origin.route_marker = tag.encode()
                port = free_port()
                config = root / f"{tag}.json"
                write_json(config, {
                    "inbounds": [{**transport, "listen": "127.0.0.1", "listen_port": port}],
                    "outbounds": [{"type": "direct", "tag": "direct"}],
                    "route": {"final": "direct", "rules": [{
                        "ip_cidr": ["198.18.0.2/32"], "action": "route", "outbound": "direct",
                        "override_address": "127.0.0.1", "override_port": origin.server_port,
                    }]},
                })
                servers[tag] = fixtures.enter_context(run_fixture_core(binary, root, env, config, tag))
                wait_for_listener(servers[tag], port)
                outbounds.append({**transport, "tag": tag, "server": "127.0.0.1", "server_port": port})

            config = root / "selector.json"
            policy = root / "policy.json"
            proxy_port = free_port()
            write_json(config, {
                "inbounds": [{"type": "mixed", "listen": "127.0.0.1", "listen_port": proxy_port}],
                "outbounds": [*outbounds, {"type": "selector", "tag": "adaptive",
                                          "outbounds": ["primary", "backup"], "default": "primary"}],
                "route": {"final": "adaptive"},
            })
            write_json(policy, {
                "version": 1, "enabled": True, "failureThreshold": 2, "recoveryThreshold": 1,
                "cooldownSeconds": 0, "maxAgeSeconds": 90, "failback": False,
            })
            flags = [
                "--anti-dpi-policy", str(policy), "--anti-dpi-selector", "adaptive",
                "--anti-dpi-probe-url", "https://127.0.0.1/health", "--anti-dpi-interval", "15s",
                "--anti-dpi-history", "--anti-dpi-pool",
            ]
            with run_fixture_core(binary, root, env, config, "selector", flags) as client:
                wait_for_marker(client, proxy_port, b"primary", 15)
                print("PASS: opted-in selector forwarded through the primary tunnel", flush=True)
                stop_process(servers["primary"])
                wait_for_marker(client, proxy_port, b"backup", 65)
                print("PASS: the same selector recovered through a verified backup tunnel", flush=True)
        print("PASS: adaptive failover fixture stopped all Core processes", flush=True)
    except Exception:
        for log in sorted(root.glob("*.log")):
            print(log.name)
            print(log.read_text(errors="replace"))
        raise



class MuxProbeHandler(LocalHandler):
    def do_GET(self):
        if not self.server.allow_probe.is_set():
            self.send_error(503)
            return
        super().do_GET()


def wait_for_selector(proc, port, tag):
    deadline = time.monotonic() + 40
    while time.monotonic() < deadline:
        if proc.poll() is not None:
            raise RuntimeError(f"adaptive CLI exited with {proc.returncode}")
        conn = http.client.HTTPConnection("127.0.0.1", port, timeout=2)
        try:
            conn.request("GET", "/proxies/adaptive")
            response = conn.getresponse()
            if response.status == 200 and json.loads(response.read(8192)).get("now") == tag:
                return
        except (OSError, http.client.HTTPException):
            pass
        finally:
            conn.close()
        time.sleep(0.2)
    raise RuntimeError(f"adaptive selector did not select {tag}")


def adaptive_mux(binary, root, env, protocol, mux_protocol, budget=False):
    with ExitStack() as sockets:
        ports = []
        for _ in range(3):
            sock = sockets.enter_context(socket.socket())
            sock.bind(("127.0.0.1", 0))
            ports.append(sock.getsockname()[1])
    server_port, proxy_port, api_port = ports
    server_config, client_config, policy = (root / name for name in
                                            ("server.json", "client.json", "policy.json"))
    with local_https_probe(root, env, MuxProbeHandler) as probe, serve(
        http.server.ThreadingHTTPServer(("127.0.0.1", 0), BudgetRouteHandler if budget else RouteHandler)
    ) as origin:
        origin.route_marker = f"{protocol}-echo".encode()
        user_id = str(uuid.uuid4())
        user = {"uuid": user_id}
        server_options = {}
        client_options = {"network": "tcp"}
        if protocol == "trojan":
            user = {"password": user_id}
            server_options["tls"] = {
                "enabled": True, "certificate_path": str(root / "probe.pem"),
                "key_path": str(root / "probe.key"),
            }
            client_options["tls"] = {
                "enabled": True, "server_name": "127.0.0.1",
                "certificate_path": str(root / "probe.pem"),
            }
        write_json(server_config, {
            "inbounds": [{"type": protocol, "listen": "127.0.0.1", "listen_port": server_port,
                          "users": [user], "multiplex": {"enabled": True}, **server_options}],
            "outbounds": [{"type": "direct", "tag": "direct"}],
            "route": {"final": "direct", "rules": [{
                "ip_cidr": ["198.18.0.2/32"], "action": "route", "outbound": "direct",
                "override_address": "127.0.0.1", "override_port": origin.server_port,
            }]},
        })
        path = {"type": protocol, "server": "127.0.0.1", "server_port": server_port,
                **user, **client_options}
        alternate = {**path, "tag": "backup" if budget else "mux"}
        if not budget:
            alternate["multiplex"] = {"enabled": True, "protocol": mux_protocol}
        write_json(client_config, {
            "inbounds": [{"type": "mixed", "listen": "127.0.0.1", "listen_port": proxy_port}],
            "outbounds": [
                {**path, "tag": "plain"},
                alternate,
                {"type": "selector", "tag": "adaptive", "outbounds": ["plain", alternate["tag"]], "default": "plain"},
            ],
            "experimental": {"clash_api": {"external_controller": f"127.0.0.1:{api_port}"}},
            "route": {"final": "adaptive", "rules": [
                {"ip_cidr": ["198.18.0.2/32"], "action": "route", "outbound": "adaptive"},
            ]} if budget else {"final": "adaptive"},
        })
        write_json(policy, {
            "version": 1, "enabled": True, "failureThreshold": 2, "recoveryThreshold": 1,
            "cooldownSeconds": 0, "maxAgeSeconds": 90, "failback": not budget,
        })
        flags = ["--anti-dpi-policy", str(policy), "--anti-dpi-selector", "adaptive",
                 "--anti-dpi-probe-url", "https://127.0.0.1/health", "--anti-dpi-interval", "15s"]
        if budget:
            flags.append("--anti-dpi-pool")
        else:
            flags.extend(("--anti-dpi-mux", "--anti-dpi-mux-prefer"))
        with run_fixture_core(binary, root, env, server_config, protocol) as server:
            wait_for_listener(server, server_port)
            with run_fixture_core(binary, root, env, client_config, "adaptive-client", flags) as client:
                wait_for_selector(client, api_port, "plain")
                if budget:
                    verify_budget(proxy_port, server_port, origin.route_marker, root / "adaptive-client.log")
                    return
                wait_for_marker(client, proxy_port, origin.route_marker, 10)
                print(f"PASS: {protocol} server forwarded traffic with the plain profile", flush=True)
                probe.allow_probe.set()
                wait_for_selector(client, api_port, "mux")
                wait_for_marker(client, proxy_port, origin.route_marker, 10)
                wait_for_marker(client, proxy_port, origin.route_marker, 10)
                print(f"PASS: adaptive selector verified and used {protocol} {mux_protocol}", flush=True)


class BudgetRouteHandler(RouteHandler):
    protocol_version = "HTTP/1.1"

    def do_GET(self):
        if self.path != "/route":
            self.send_error(404)
            return
        self.send_response(200)
        self.send_header("Content-Length", str(len(self.server.route_marker)))
        self.end_headers()
        self.wfile.write(self.server.route_marker)


def check_budget_stream(conn, marker):
    conn.sendall(b"GET /route HTTP/1.1\r\nHost: 198.18.0.2\r\n\r\n")
    with http.client.HTTPResponse(conn) as response:
        response.begin()
        if response.status != 200 or response.read(len(marker) + 1) != marker:
            raise RuntimeError("unexpected response on the retained TCP stream")


def open_budget_stream(sockets, proxy_port, marker):
    conn = sockets.enter_context(socket.create_connection(("127.0.0.1", proxy_port), timeout=2))
    conn.sendall(b"CONNECT 198.18.0.2:80 HTTP/1.1\r\nHost: 198.18.0.2:80\r\n\r\n")
    with http.client.HTTPResponse(conn, method="CONNECT") as response:
        response.begin()
        if response.status != 200:
            raise ConnectionError(f"CONNECT rejected: HTTP {response.status}")
    check_budget_stream(conn, marker)
    return conn


def tunnel_socket_count(server_port):
    result = subprocess.run(
        ["ss", "-Htn", "state", "established", f"dport = :{server_port}"],
        check=True, capture_output=True, text=True, timeout=3,
    )
    return len(result.stdout.splitlines())


def verify_budget(proxy_port, server_port, marker, client_log):
    # Keep all per-profile reservations active at once. Each connection has
    # already received its own origin response before opening the next one.
    with ExitStack() as sockets:
        held = [open_budget_stream(sockets, proxy_port, marker) for _ in range(32)]
        peak = tunnel_socket_count(server_port)
        if peak < len(held):
            raise RuntimeError(f"only {peak} transport sockets for {len(held)} retained plain TCP streams")
        with ExitStack() as extra:
            try:
                open_budget_stream(extra, proxy_port, marker)
            except (ConnectionError, http.client.RemoteDisconnected):
                pass
            else:
                raise RuntimeError("per-profile budget admitted the 33rd TCP connection")
        deadline = time.monotonic() + 5
        while "connection budget exhausted" not in client_log.read_text(errors="replace"):
            if time.monotonic() >= deadline:
                raise RuntimeError("TCP rejection did not report budget exhaustion")
            time.sleep(0.1)
        check_budget_stream(held[-1], marker)
        held[0].close()
        deadline = time.monotonic() + 5
        while True:
            with ExitStack() as retry:
                try:
                    open_budget_stream(retry, proxy_port, marker)
                except (ConnectionError, http.client.RemoteDisconnected):
                    if time.monotonic() >= deadline:
                        raise RuntimeError("closing a stream did not release its TCP reservation")
                else:
                    break
            time.sleep(0.1)
        check_budget_stream(held[-1], marker)
    deadline = time.monotonic() + 5
    while tunnel_socket_count(server_port):
        if time.monotonic() >= deadline:
            raise RuntimeError("transport sockets remained established after all streams closed")
        time.sleep(0.1)
    print(f"PASS: observed {peak} established transport sockets at saturation and zero after close", flush=True)
    print("PASS: the 33rd TCP stream was rejected, and closing one stream restored capacity", flush=True)


DIAGNOSTIC_HOSTS = ("target.example.com", "control.example.com")
DIAGNOSTIC_RESOLVER = "resolver.example.com"
DIAGNOSTIC_IPV6 = "2606:4700:4700::1111"
CONNECTIVITY_SCENARIOS = (
    "connectivity", "connectivity-dual-stack", "connectivity-wrong-resolver", "connectivity-wrong-origin",
)


class DiagnosticHTTPSHandler(LocalHandler):
    def do_HEAD(self):
        if self.path != "/" or self.headers.get("Host") != DIAGNOSTIC_HOSTS[0]:
            self.send_error(404)
            return
        self.send_response(204)
        self.end_headers()


class DiagnosticDNSHandler(socketserver.StreamRequestHandler):
    def handle(self):
        self.request.settimeout(3)
        length = self.rfile.read(2)
        if len(length) != 2:
            return
        question = self.rfile.read(struct.unpack("!H", length)[0])

        # This fixture only serves A/AAAA for its two certified names. A DNS
        # request may include EDNS data, which we omit from the reply.
        for host in DIAGNOSTIC_HOSTS:
            qname = b"".join(bytes([len(label)]) + label.encode("ascii") for label in host.split("."))
            qname += b"\x00"
            end = 12 + len(qname)
            if question[12:end].lower() == qname and len(question) >= end + 4:
                record_type, record_class = struct.unpack_from("!HH", question, end)
                if record_class != 1 or record_type not in (1, 28):
                    return
                answer = b""
                if record_type == 1:
                    answer = struct.pack("!HHHIH", 0xC00C, 1, 1, 60, 4) + socket.inet_aton("1.0.0.1")
                elif self.server.dual_stack:
                    answer = struct.pack("!HHHIH", 0xC00C, 28, 1, 60, 16)
                    answer += socket.inet_pton(socket.AF_INET6, DIAGNOSTIC_IPV6)
                response = question[:2] + struct.pack("!HHHHH", 0x8180, 1, bool(answer), 0, 0)
                response += question[12:end + 4] + answer
                self.wfile.write(struct.pack("!H", len(response)) + response)
                return


def verify_diagnostic_report(report, scenario):
    if report.get("version") != 1 or report.get("scope") != "client-tunnel":
        raise RuntimeError(f"unexpected diagnostic report version or scope: {report}")
    if scenario in CONNECTIVITY_SCENARIOS:
        if report.get("kind") != "connectivity" or not report.get("complete"):
            raise RuntimeError(f"missing completed connectivity report: {report}")
        ipv4, ipv6 = report["families"]
        if (ipv4["family"], ipv6["family"]) != ("ip4", "ip6"):
            raise RuntimeError(f"unexpected DNS families: {report['families']}")
        if scenario == "connectivity-wrong-resolver":
            for family in (ipv4, ipv6):
                if (family["dns"]["outcome"], family["resolved"], family["addresses"]) != ("error", 0, []):
                    raise RuntimeError(f"wrong resolver certificate did not stop the diagnostic: {family}")
            return
        expected = [(ipv4, "1.0.0.1")]
        if scenario == "connectivity-dual-stack":
            expected.append((ipv6, DIAGNOSTIC_IPV6))
        elif (ipv6["dns"]["outcome"], ipv6["addresses"]) != ("no-address", []):
            raise RuntimeError(f"unexpected empty DNS AAAA result: {ipv6}")
        for family, ip in expected:
            if (family["dns"]["outcome"], family["resolved"]) != ("ok", 1):
                raise RuntimeError(f"unexpected DNS result: {family}")
            address, = family["addresses"]
            if scenario == "connectivity-wrong-origin":
                outcomes = tuple(address[stage]["outcome"] for stage in ("tcp", "tls", "http"))
                if address["ip"] != ip or outcomes != ("ok", "certificate-error", "not-tested") or "httpStatus" in address:
                    raise RuntimeError(f"wrong origin certificate did not stop HTTPS: {address}")
                continue
            if address["ip"] != ip or address.get("httpStatus") != 204:
                raise RuntimeError(f"unexpected pinned HTTPS response: {address}")
            if any(address[stage]["outcome"] != "ok" for stage in ("tcp", "tls", "http")):
                raise RuntimeError(f"failed to reach the local HTTPS origin through the tunnel: {address}")
        return
    if (report.get("fingerprint"), report.get("evidence"), report.get("ip")) != (scenario, "no-signal", "1.0.0.1"):
        raise RuntimeError(f"unexpected TLS diagnostic result: {report}")
    baseline, burst, control = report["baseline"], report["burst"], report["control"]
    if len(baseline) != 2 or len(burst) != 4 or any(
        sample["stage"] != "tls" or sample["outcome"] != "ok" for sample in [*baseline, *burst, control]
    ):
        raise RuntimeError(f"missing verified TLS handshakes: {report}")


def adaptive_diagnostic(binary, root, env, scenario):
    certificate_hosts = (*DIAGNOSTIC_HOSTS, DIAGNOSTIC_RESOLVER)
    if scenario == "connectivity-wrong-origin":
        certificate_hosts = certificate_hosts[1:]
    resolver_name = "unexpected.example.com" if scenario == "connectivity-wrong-resolver" else DIAGNOSTIC_RESOLVER
    with local_https_probe(root, env, DiagnosticHTTPSHandler, certificate_hosts), ExitStack() as stack:
        dns = stack.enter_context(socketserver.ThreadingTCPServer(("127.0.0.1", 0), DiagnosticDNSHandler))
        dns.dual_stack = scenario == "connectivity-dual-stack"
        dns_context = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
        dns_context.load_cert_chain(root / "probe.pem", root / "probe.key")
        dns.socket = dns_context.wrap_socket(dns.socket, server_side=True, do_handshake_on_connect=False)
        stack.enter_context(serve(dns))
        port = free_port()
        user = {"uuid": str(uuid.uuid4())}
        server_config = root / "diagnostic-server.json"
        client_config = root / "diagnostic-client.json"
        policy = root / "policy.json"
        report_path = root / "diagnostic-report.json"
        write_json(server_config, {
            "inbounds": [{"type": "vless", "listen": "127.0.0.1", "listen_port": port, "users": [user]}],
            "outbounds": [{"type": "direct", "tag": "direct"}],
            # The synthetic public destinations are intercepted inside the
            # private namespace and forwarded to the test-owned servers.
            "route": {"final": "direct", "rules": [
                {"ip_cidr": ["1.1.1.1/32"], "port": [853], "action": "route", "outbound": "direct",
                 "override_address": "127.0.0.1", "override_port": dns.server_address[1]},
                {"ip_cidr": ["1.0.0.1/32", f"{DIAGNOSTIC_IPV6}/128"], "port": [443], "action": "route", "outbound": "direct",
                 "override_address": "127.0.0.1", "override_port": 443},
            ]},
        })
        path = {"type": "vless", "server": "127.0.0.1", "server_port": port, "network": "tcp", **user}
        write_json(client_config, {
            "outbounds": [
                {**path, "tag": "primary"}, {**path, "tag": "backup"},
                {"type": "selector", "tag": "adaptive", "outbounds": ["primary", "backup"], "default": "primary"},
            ],
            "route": {"final": "adaptive"},
        })
        write_json(policy, {
            "version": 1, "enabled": True, "failureThreshold": 2, "recoveryThreshold": 1,
            "cooldownSeconds": 0, "maxAgeSeconds": 90, "failback": False,
        })
        flags = [
            "--anti-dpi-policy", str(policy), "--anti-dpi-selector", "adaptive",
            "--anti-dpi-probe-url", "https://127.0.0.1/health", "--anti-dpi-interval", "15s",
            "--anti-dpi-diagnostic-scope", "tunnel", "--anti-dpi-diagnostic-consent",
            "--anti-dpi-diagnostic-host", DIAGNOSTIC_HOSTS[0],
            "--anti-dpi-diagnostic-dns-ip", "1.1.1.1", "--anti-dpi-diagnostic-dns-name", resolver_name,
            "--anti-dpi-diagnostic-output", str(report_path),
        ]
        if scenario in CONNECTIVITY_SCENARIOS:
            flags += ["--anti-dpi-diagnostic", "connectivity"]
        else:
            flags += [
                "--anti-dpi-diagnostic", "siberian", "--anti-dpi-diagnostic-control", DIAGNOSTIC_HOSTS[1],
                "--anti-dpi-diagnostic-fingerprint", scenario,
            ]
        server = stack.enter_context(run_fixture_core(binary, root, env, server_config, "diagnostic-server"))
        wait_for_listener(server, port)
        client = stack.enter_context(run_fixture_core(binary, root, env, client_config, "diagnostic-client", flags))
        deadline = time.monotonic() + 38
        log = root / "diagnostic-client.log"
        while "diagnostic report saved" not in log.read_text(errors="replace"):
            if client.poll() is not None or time.monotonic() >= deadline:
                raise RuntimeError("diagnostic report was not completed")
            time.sleep(0.1)
        verify_diagnostic_report(json.loads(report_path.read_text(encoding="utf-8")), scenario)
        if report_path.stat().st_mode & 0o077:
            raise RuntimeError("diagnostic report is accessible to other users")
        print(f"PASS: {scenario} matched the expected diagnostic report through the VLESS tunnel", flush=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("binary", type=Path)
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--shadowsocks", action="store_true", help="run the encrypted TCP round-trip test")
    mode.add_argument("--adaptive-failover", action="store_true", help="run the opted-in tunnel failover test")
    mode.add_argument("--adaptive-mux", choices=("vless", "trojan", "vless-h2mux", "vless-smux", "vless-rmux"),
                      nargs="?", const="vless", help="verify a local VLESS or Trojan multiplex profile")
    mode.add_argument("--adaptive-budget", action="store_true", help="verify the TCP budget over VLESS")
    mode.add_argument(
        "--adaptive-diagnostic",
        choices=(*CONNECTIVITY_SCENARIOS, "utls-chrome-auto", "utls-firefox-auto", "utls-safari-auto"),
        help="verify tunnel-bound diagnostics against a local TLS service",
    )
    args = parser.parse_args()
    binary = args.binary.resolve(strict=True)
    with tempfile.TemporaryDirectory(prefix="vetroff-cli-smoke-") as work:
        root = Path(work)
        env = dict(os.environ)
        for key in ("HOME", "XDG_CACHE_HOME", "XDG_CONFIG_HOME", "XDG_DATA_HOME"):
            directory = root / key.lower()
            directory.mkdir()
            env[key] = str(directory)
        if args.adaptive_failover or args.adaptive_mux or args.adaptive_budget or args.adaptive_diagnostic:
            if os.path.samefile("/proc/self/ns/net", "/proc/1/ns/net"):
                parser.error("the adaptive fixture requires a private network namespace")
            if args.adaptive_failover:
                adaptive_failover(binary, root, env)
            else:
                try:
                    if args.adaptive_diagnostic:
                        adaptive_diagnostic(binary, root, env, args.adaptive_diagnostic)
                    else:
                        protocol, _, mux_protocol = (args.adaptive_mux or "vless").partition("-")
                        adaptive_mux(binary, root, env, protocol, mux_protocol or "yamux", budget=args.adaptive_budget)
                except Exception:
                    for log in sorted(root.glob("*.log")):
                        print(log.name)
                        print(log.read_text(errors="replace"))
                    raise
            return
        # Only loopback services and ephemeral test credentials.
        server = http.server.ThreadingHTTPServer(("127.0.0.1", 0), LocalHandler)
        thread = threading.Thread(target=server.serve_forever, daemon=True)
        thread.start()
        try:
            endpoint = f"http://127.0.0.1:{server.server_port}/health"
            if args.shadowsocks:
                shadowsocks_round_trip(binary, root, env, endpoint)
                return
            port = free_port()
            config = root / "config.json"
            write_json(config, {
                "log": {"level": "info"},
                "inbounds": [{"type": "mixed", "tag": "local", "listen": "127.0.0.1", "listen_port": port}],
                "outbounds": [{"type": "direct", "tag": "local-direct"}],
                "route": {"final": "local-direct"},
            })
            policy = {"version": 1, "enabled": False, "failureThreshold": 2,
                      "recoveryThreshold": 3, "cooldownSeconds": 30,
                      "maxAgeSeconds": 90, "failback": False}
            disabled = root / "disabled.json"
            enabled = root / "enabled.json"
            write_json(disabled, policy)
            write_json(enabled, {**policy, "enabled": True})
            flags = ["--anti-dpi-selector", "local-direct", "--anti-dpi-probe-url", "https://probe.invalid/204"]
            successful_run(binary, root, env, config, port, endpoint, "default-disabled", [])
            successful_run(binary, root, env, config, port, endpoint, "explicit-disabled",
                           ["--anti-dpi-policy", str(disabled), *flags])
            rejected_run(binary, root, env, config, "incomplete-flags",
                         ["--anti-dpi-selector", "local-direct"], "all three Anti-DPI CLI flags are required")
            rejected_run(binary, root, env, config, "disabled-pool",
                         ["--anti-dpi-policy", str(disabled), *flags, "--anti-dpi-pool"],
                         "Anti-DPI optional modes require enabled local Adaptive Connect policy")
            rejected_run(binary, root, env, config, "unsupported-outbound",
                         ["--anti-dpi-policy", str(enabled), *flags], "Anti-DPI requires a plain selector")
        finally:
            server.shutdown()
            server.server_close()
            thread.join(timeout=5)


if __name__ == "__main__":
    main()
