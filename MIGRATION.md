# VetrOFF-Core 0.1.1 migration

The stable 0.1.0 release remains unchanged until compatibility checks pass.
The full desktop CLI defaults to Naive outbound; Linux/Windows packages include
the matching Cronet shared library and SHA-256 manifest. macOS uses native CGO
and the static Cronet dependency. Keep the executable and shared library together.
The legacy no-Naive build is explicitly available with VETROFF_NAIVE=0.

Upstream verification resolves official Core main, sing-box v5, and ray2sing
main independently. The locked build uses the three Git submodule revisions and
verifies the resulting source trees after applying the local patch series.

| Component | Upstream head checked | Result |
| --- | --- | --- |
| Hiddify Core main | `b5a0e200a2d7` | Matches the pinned source. |
| Hiddify sing-box v5 | `b11238d229fe` | The rebased overlay and OpenVPN repair are included. |
| ray2sing main | `a722bf1b184d` | Matches the pinned source. |

The sing-box upstream Git links require `hiddify/sing` at
`39d22feb8337617eeb1fb7df5c59cd10b27ebc2a` and `hiddify/soar` at
`d7c81ce7dff97a295a90f9b61d9ef91bb903633a`. Both configured remotes returned
`upload-pack: not our ref`. The compatibility overlay pins `sing` at
`b40ea077780d` and `soar` at `e18587bc9fb6` and adds the Soar Abort
backport. Build provenance records the effective dependencies. The latest
changes in the three personal forks relative to
their audited snapshots touch only CI in Core and sing-box. ray2sing has no
new changes. This comparison checks changes since the audited snapshots.

The Core dependency patch brings chi, CEL, and Go crypto to the minimum
versions required by the 3x-ui panel. The module checksums and patched Core
tree are pinned with the candidate.

The build workflow tests Naive HTTP/2 and HTTP/3 from the extracted Linux
release archive. The native artifacts contain the Android AAR, Apple
frameworks, Linux and Windows libraries, and OpenWrt IPK and APK packages.
Each native archive has a SHA-256 checksum and includes both source locks.
The OpenWrt APK is an OpenWrt router package. Android applications consume
the AAR through a client build.

Before publishing 0.1.1, verify the build matrix, traffic tests, and the panel
and client migration and rollback paths.

## 0.1.2: legacy WARP configuration compatibility

Legacy MASQUE outbounds with an explicit non-null profile and no enrolled device
are converted in memory to WARP endpoints in MASQUE mode. No user file is
rewritten. Tags, default route, registration credentials, detours, cache identity,
MTU, TLS and transport options are retained. Explicit vhttp takes precedence;
otherwise use_http2 true maps to h2 and false/absent maps to auto. Device-based
MASQUE remains unchanged. A missing profile still requires an enrolled device.
The old cache opt-out maps to the global store_warp_config if no explicit new
policy exists. The existing profile pool handles supported historical cache entries.
Back up the panel database, configuration and cache before upgrading; live
registration and production cache reuse still require verification.
The additional patch is recorded in the prepared-source tree lock. CI tests both
WARP schemas and the panel WireGuard translation.
