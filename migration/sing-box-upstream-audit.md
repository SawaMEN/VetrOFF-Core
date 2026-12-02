# sing-box upstream rebase audit

| Input | Revision or tree |
| --- | --- |
| Official Hiddify Core main and VetrOFF pin | `b5a0e200a2d7ce1b860b566d88139f898decb0b7` |
| Locked sing-box source | `a26e58b376987a3305b201ec87fbc8918f620ad3` |
| Verified sing-box tree after applying the VetrOFF patch series | `ddd277144d044f648eb65ca2854371503bd07161` |
| Last upstream revision before the unavailable dependency updates | `d43f078901de7091b9ea438dbf6a19af97209526` |
| Official sing-box v5 tip | `b11238d229fec1044638129e5bfb6d21ee81a46c` |

The three-way merge of `d43f078` into the verified tree had no
conflicts. The resulting tree, `6add0d01641a40caae9a9f28588d9007e8ec108b`,
changed three documentation files only. The hot-reload log level and
tentative balancer health fixes, together with their regression tests,
are already present in `0002-verified-v5-rc.patch`.

The current upstream tip requires these unavailable gitlinks from the
configured repositories:

| Gitlink | Required commit |
| --- | --- |
| `replace/sing` | `39d22feb8337617eeb1fb7df5c59cd10b27ebc2a` |
| `replace/soar` | `d7c81ce7dff97a295a90f9b61d9ef91bb903633a` |

The three-way merge at that tip found the following conflicting paths:

- `adapter/inbound.go`
- `docs/hiddify/app_considerations.md`
- `go.mod`
- `go.sum`
- `protocol/group/balancer/consistent_hashing.go`
- `protocol/masque/outbound.go`
- `protocol/openvpn/server.go`
- `protocol/warp/h_last_way.go`
- `test/go.mod`
- `test/go.sum`
- `transport/masque/h_connect.go`

Once both exact commits are fetchable, resolve and review the conflicts
against the verified tree, then run locked preparation, the v5 regressions,
the ordinary build matrix and the Adaptive Connect candidate workflow
before updating the pinned tree.
