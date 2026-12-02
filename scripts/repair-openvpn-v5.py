#!/usr/bin/env python3
"""Repair the OpenVPN API/lifecycle against the exact upstream v5 source."""
from pathlib import Path
import subprocess
import sys

repo = Path(sys.argv[1])
def git(*args):
    return subprocess.check_output(["git", "-C", str(repo), *args], text=True)
def replace_once(text, old, new):
    if text.count(old) != 1:
        raise SystemExit("Unexpected OpenVPN source: " + old[:160])
    return text.replace(old, new)
def section(s, start, end):
    return s[s.index(start):s.index(end, s.index(start))]

path = "protocol/openvpn/server.go"
s = (repo / path).read_text()
s = replace_once(s, "serverOptions.DataChannel.PacketHeadroom = s.device.FrontHeadroom() // H: supported by sing-openvpn v5",
                 "serverOptions.IncomingPacketHeadroom = s.device.FrontHeadroom")
(repo / path).write_text(s)

path = "protocol/openvpn/client.go"
s = (repo / path).read_text()
upstream = git("show", "HEAD:" + path)
# Keep local device options, transport configuration and endpoint behavior,
# but restore the complete upstream scoped startup and read loop.
start = "func (c *ClientEndpoint) Start("
end = "func (c *ClientEndpoint) InterfaceUpdated("
old = section(s, start, end)
if "scope.Add(c.Close)" not in old or "c.client.Start()" in old:
    raise SystemExit("Unexpected local client lifecycle")
s = replace_once(s, old, section(upstream, start, end))
s = replace_once(s, "\treadLoopDone      chan struct{}\n", "")
s = replace_once(s, "\tchallengeLoopDone chan struct{}\n", "")
s = replace_once(s, "\tclient, err := ovpn.NewClient(clientOptions)", "\tclientOptions.IncomingPacketHeadroom = func() int {\n\t\treturn clientEndpoint.device.FrontHeadroom()\n\t}\n\tclient, err := ovpn.NewClient(clientOptions)")
s = replace_once(s, "if !keep {\n\t\tc.client.Suspend()\n\t}", "if keep {\n\t\tc.client.Resume()\n\t} else {\n\t\tc.client.Suspend()\n\t}")
(repo / path).write_text(s)

path = "protocol/openvpn/status.go"
s = (repo / path).read_text()
upstream = git("show", "HEAD:" + path)
# The local diff only removed challenge/error handling. Restore those functions.
if "func (c *ClientEndpoint) watchChallenges" in s:
    raise SystemExit("Unexpected local status implementation")
(repo / path).write_text(upstream)

# The server uses scoped cleanup for server/listener/loop and device. Keep
# the existing local Close method and packet device layout.
