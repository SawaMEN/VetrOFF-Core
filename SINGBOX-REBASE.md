# Independent sing-box v5 patch rebase

Target: `b11238d229fec1044638129e5bfb6d21ee81a46c` (official Hiddify sing-box v5).
Previous source pin: `d43f078901de7091b9ea438dbf6a19af97209526`.
The 0.1.1 branch uses the target revision with the rebased overlay and OpenVPN repair.

The old verified patch tree is reconstructed before migration. Rather than
replaying every historical patch onto a tree containing the same fixes, the
rebase merges complete source snapshots against their original base.
Identical upstream changes are deduplicated. The reviewed inbound lookahead
declarations and strictly identified metadata conflicts are reconciled.
Unresolved source or submodule changes stop the operation and produce a report.

The new single overlay must apply to an untouched checkout of the exact target
and reproduce the merged tree hash. Only then is the isolated branch updated.
Dependency availability and build/tests are checked separately, so a missing
upstream gitlink cannot conceal the source-only rebase result. The known unavailable sing and soar revisions are NOT silently substituted.

No changes to main or a stable release are made.
To reproduce manually: `bash scripts/rebase-sing-box.sh "$(cat patches/hiddify-sing-box/target-revision)"`.
Commit the resulting staged patch series and gitlink before running
`bash scripts/prepare.sh`.

## Explicit dependency compatibility candidate

The exact upstream sing and soar gitlinks are unavailable from their declared
remotes. The compatibility overlay pins the last accessible upstream commits
for these two modules only and adds a local Soar Abort backport. The new OpenVPN
fork is selected consistently by the root Go module. The original rebased trees
are checked before the explicit overlay, then effective trees and nested gitlinks
are recorded and checked again before testing. These are NOT equivalent to the
missing upstream performance updates; do not promote to stable until verified.
