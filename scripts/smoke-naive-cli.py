#!/usr/bin/env python3
"""Exercise the actual packaged CLI, not just its JSON parser."""
import http.server
import json
import os
from pathlib import Path
import socket
import subprocess
import sys
import tempfile
import threading
import time

def port():
    with socket.socket() as sock:
        sock.bind(("127.0.0.1", 0))
        return sock.getsockname()[1]

def wait_tcp(process, number):
    for _ in range(100):
        if process.poll() is not None:
            raise RuntimeError(f"Core exited: {process.returncode}")
        try:
            with socket.create_connection(("127.0.0.1", number), timeout=0.1):
                return
        except OSError:
            time.sleep(0.1)
    raise RuntimeError(f"Port {number} did not become ready")

class Handler(http.server.BaseHTTPRequestHandler):
    def do_GET(self):
        self.send_response(200)
        self.end_headers()
        self.wfile.write(b"vetroff-naive-ok")

def run(binary, quic):
    with tempfile.TemporaryDirectory() as tmp:
        folder = Path(tmp)
        cert, key = folder / "cert.pem", folder / "key.pem"
        subprocess.run(["openssl", "req", "-x509", "-newkey", "rsa:2048",
                        "-nodes", "-days", "1", "-subj", "/CN=localhost",
                        "-addext", "subjectAltName=DNS:localhost",
                        "-keyout", str(key), "-out", str(cert)],
                       check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        target = http.server.ThreadingHTTPServer(("127.0.0.1", 0), Handler)
        threading.Thread(target=target.serve_forever, daemon=True).start()
        proxy, naive = port(), port()
        inbound = {"type": "naive", "tag": "server", "listen": "127.0.0.1",
                   "listen_port": naive, "network": "udp" if quic else "tcp",
                   "users": [{"username": "smoke", "password": "local-test"}],
                   "tls": {"enabled": True, "server_name": "localhost",
                           "certificate_path": str(cert), "key_path": str(key)}}
        outbound = {"type": "naive", "tag": "client", "server": "127.0.0.1",
                    "server_port": naive, "username": "smoke", "password": "local-test",
                    "quic": quic, "tls": {"enabled": True, "server_name": "localhost",
                                          "certificate_path": str(cert)}}
        config = {"inbounds": [{"type": "mixed", "tag": "local", "listen": "127.0.0.1",
                                "listen_port": proxy}, inbound],
                  "outbounds": [{"type": "direct", "tag": "direct"}, outbound],
                  "route": {"rules": [{"inbound": ["local"], "action": "route",
                                       "outbound": "client"}], "final": "direct"}}
        profile = folder / "profile.json"
        profile.write_text(json.dumps(config), encoding="utf-8")
        env = os.environ.copy()
        library_path = env.get("LD_LIBRARY_PATH")
        env["LD_LIBRARY_PATH"] = f"{binary.parent}:{library_path}" if library_path else str(binary.parent)
        try:
            subprocess.run([str(binary), "check", "-c", str(profile)], env=env, check=True, timeout=20)
            with (folder / "core.log").open("w+") as log:
                process = subprocess.Popen([str(binary), "srun", "-c", str(profile)],
                                           env=env, stdout=log, stderr=subprocess.STDOUT)
                try:
                    wait_tcp(process, proxy)
                    result = subprocess.run(["curl", "--silent", "--show-error", "--fail",
                                             "--noproxy", "", "--proxy", f"socks5h://127.0.0.1:{proxy}",
                                             "--max-time", "20",
                                             f"http://127.0.0.1:{target.server_port}/"],
                                            check=True, capture_output=True)
                    if result.stdout != b"vetroff-naive-ok":
                        raise RuntimeError("Unexpected response through Naive")
                except Exception:
                    log.seek(0)
                    print(log.read(), file=sys.stderr)
                    raise
                finally:
                    process.terminate()
                    try:
                        process.wait(timeout=5)
                    except subprocess.TimeoutExpired:
                        process.kill()
                        process.wait()
        finally:
            target.shutdown()
            target.server_close()
        print("PASS Naive " + ("HTTP/3" if quic else "HTTP/2"))

if __name__ == "__main__":
    executable = Path(sys.argv[1]).resolve(strict=True)
    for use_quic in (False, True):
        run(executable, use_quic)
