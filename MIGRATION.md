# VetrOFF-Core 0.1.5

The release tracks the official Hiddify branches independently. The following
commits were checked on 31 December 2026.

| Source | Revision |
| --- | --- |
| hiddify-core main | 2cdf9bec791c |
| hiddify-sing-box v5 | e07bd014f40c |
| ray2sing main | 83d00b56adf1 |
| nested sing-tun | 9dd8e7efc625 |
| nested sing-vmess | 3206fca7d113 |
| Hiddify Xray fork | 03dfb66a3b4f |

## Upgrading from 0.1.2 or 0.1.4

- The CLI accepts the five short uTLS names used by older profiles.
  `chrome_133` and `chrome_155` select Chrome 155, as in 0.1.2.
  `firefox_148`, `safari_26_3` and `randomizednoalpn` keep their named profiles.
- Psiphon reads `conduit_pairing_id` as `inproxy_personal_compartment_id`.
  Different nonempty values in one profile are rejected.
- The TUN reads `auto_redirect_tproxy_mark` again. Zero or an omitted value
  selects automatic allocation. Give an explicit mark its own value, distinct
  from other redirect marks. Reserved Android bits are rejected. The configured
  mark also reaches the root companion and Linux cleanup after a crash.
- Raw CLI Tor profiles can still contain a local relative `data_directory`.
  The CLI warns and leaves that directory untouched. If Tor state is needed,
  set DataDirectory on the separate Tor service listening on 127.0.0.1:9050.
  Absolute or escaping paths, executables, extra arguments, detours and
  custom torrc directives in these profiles are rejected.
- VLESS reverse portals and Snell QUIC use an inbound rebuild when their users
  change. This keeps the portal references and the UDP and TCP user lists in sync.
  Ordinary user lists can use the new upstream live update API.

Build with Go 1.27.5. VetroffProxy is pinned to v0.1.7. The upstream sing,
Soar and MasterDnsVPN revisions now provide the required fixes. The build
verifies the effective source trees and records each nested dependency.

## 3x-ui compatibility

This version retains the 0.1.4 fixes for two integrations missing from 0.1.3. The MASQUE
server enforces the shared per-user upload and download limits configured
by the panel. Existing client-side WARP profiles require no re-registration.
The REALITY listener accepts additional server names, client version bounds,
xver and fallback traffic limits.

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
