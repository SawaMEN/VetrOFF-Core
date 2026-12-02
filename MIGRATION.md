# Full core migration (0.2 candidate)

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
| Hiddify sing-box v5 | `b11238d229fe` | Patch application stops at `adapter/inbound.go`. The two dependency commits below also fail to fetch. |
| ray2sing main | `a722bf1b184d` | Matches the pinned source. |

The candidate pins sing-box at `d43f078901de`, the last verified revision
before the unavailable dependency updates. Its prepared tree adds three
documentation changes to the previously verified tree.

The sing-box upstream Git links require `hiddify/sing` at
`39d22feb8337617eeb1fb7df5c59cd10b27ebc2a` and `hiddify/soar` at
`d7c81ce7dff97a295a90f9b61d9ef91bb903633a`. Both configured remotes returned
`upload-pack: not our ref`. The candidate continues to use the verified
dependency set. The latest changes in the three personal forks relative to
their audited snapshots touch only CI in Core and sing-box. ray2sing has no
new changes. This comparison checks changes since the audited snapshots.

The Core dependency patch brings chi, CEL, and Go crypto to the minimum
versions required by the 3x-ui panel. The module checksums and patched Core
tree are pinned with the candidate.

The build workflow tests Naive HTTP/2 and HTTP/3 from the extracted Linux
release archive. The native artifacts contain the Android AAR, Apple
frameworks, Linux and Windows libraries, and OpenWrt IPK and APK packages.
Each native archive has a SHA-256 checksum and includes its source lock.
The OpenWrt APK is an OpenWrt router package. Android applications consume
the AAR through a client build.

Before promoting to stable, resolve the sing-box conflict and its dependency
pins, verify the build matrix and traffic tests, and exercise the panel and
client migration and rollback paths.
