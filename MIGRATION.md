# VetrOFF-Core 0.1.4

The release tracks the official Hiddify branches independently. The following
commits were checked on 29 December 2026.

| Source | Revision |
| --- | --- |
| hiddify-core main | 976874eb9a0d |
| hiddify-sing-box v5 | 978bb3d295b8 |
| ray2sing main | 1e1eae591d54 |
| nested sing-vmess | 3206fca7d113 |
| Hiddify Xray fork | 03dfb66a3b4f |

This update includes upstream DNS tunnel fixes, browser-based sign-in support
in the core API and bounded QUIC uploads for iOS VPNs.

Build with Go 1.27.5. VetroffProxy is pinned to v0.1.7. The upstream sing,
Soar and MasterDnsVPN revisions now provide the required fixes. The build
verifies the effective source trees and records each nested dependency.

## 3x-ui compatibility

Version 0.1.4 restores two integrations missing from 0.1.3. The MASQUE
server enforces the shared per-user upload and download limits configured
by the panel. Existing client-side WARP profiles require no re-registration.
The REALITY listener accepts additional server names, client version bounds,
xver and fallback traffic limits. The upstream v5 revisions stay unchanged.

## Deployment

- Back up the current binary, panel database, configuration and cache.
  Run the new binary with the check command and the active configuration
  before restarting the service. Keep the previous binary and its matching
  Cronet library together for rollback.
- The full Linux and Windows CLI bundles include Cronet and SHA-256 manifests.
  macOS links Cronet statically. Set VETROFF_NAIVE=0 for a CLI without Naive.
- For raw CLI configurations the empty Tor preset requires a separately managed
  Tor SOCKS5 listener on 127.0.0.1 port 9050. The CLI refuses executable paths,
  arguments, custom torrc settings and external data directories.
- Android now uses the sing-ffi AAR (arm64-v8a, API 24+) and a separate root
  companion. The iOS and macOS archives include Swift packages named HiddifyCore
  and HiddifyTunnelCore containing XCFrameworks. Clients built against the old
  gomobile API need updated bindings. OpenWrt IPK and APK files are router
  packages.
- The separate Adaptive Connect workflow builds the two pinned experimental
  clients with a gomobile bridge in a disposable copy of the same core. It
  translates platform callbacks, TUN options and DNS responses. This bridge
  is excluded from all stable SDKs.
- Monitoring accepts both `ipinfo_url` and the previous `ip_info_url` field.
  New configurations use `ipinfo_url`. Reverse VLESS retains addressed UDP
  datagrams with an empty payload.
- The legacy WARP conversion is included in the verified sing-box tree.
  Existing explicit cache preferences retain their value.

## Legacy WARP configuration compatibility since 0.1.2

Legacy MASQUE outbounds with an explicit non-null profile and no enrolled device
are converted in memory to WARP endpoints in MASQUE mode. No user file is
rewritten. Tags, default route, registration credentials, detours, cache identity,
MTU, TLS and transport options are retained. Explicit vhttp takes precedence.
Otherwise use_http2 true maps to h2 and false/absent maps to auto. Device-based
MASQUE remains unchanged. A missing profile still requires an enrolled device.
The old cache opt-out maps to the global store_warp_config if no explicit new
policy exists. The existing profile pool handles supported historical cache entries.
Back up the panel database, configuration and cache before upgrading. Live
registration and production cache reuse still require verification.
