# Hiddify sing-box v5 rebase

The 0.1.5 series applies directly to upstream e07bd014f40c. The fork uses
the nested modules at their original gitlinks, including sing, Soar and
MasterDnsVPN. The former fallback pins and the Soar Abort backport are retired.
The panel WARP migration belongs to the sing-box overlay. VLESS changes to
the nested sing-vmess module have their own series and expected tree.

To update the engine, work on an isolated branch. Run
`bash scripts/rebase-sing-box.sh <full-upstream-sha>` and review any
conflicts. If the nested sing-vmess or sing-tun revision changes, rebase its series
as well. Update its base revision and expected tree from a clean checkout
with the reviewed changes staged. Commit the gitlinks and series together.
Run `bash scripts/prepare.sh`, `bash scripts/test.sh --reuse-sources` and
`bash scripts/test-panel-contract.sh --reuse-sources`. The two lock files
in .build record source commits and effective trees for each release.
