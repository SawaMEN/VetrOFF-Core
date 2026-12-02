# Full core migration (0.2 candidate)

The stable 0.1.0 release remains unchanged until compatibility checks pass.
The full desktop CLI defaults to Naive outbound; Linux/Windows packages include
the matching Cronet shared library and SHA-256 manifest. macOS uses native CGO
and the static Cronet dependency. Keep the executable and shared library together.
The legacy no-Naive build is explicitly available with VETROFF_NAIVE=0.

Source update policy: resolve official Core main, sing-box v5 (not obsolete main),
and ray2sing main independently in upstream mode. Apply the existing local patches
and fail on conflicts; never silently drop a patch or publish an unlocked build.
The current stable pins remain unchanged pending the upstream rebase verification.

Outstanding: compare old fork source inventories and APIs, rebase overlapping
patches onto current v5, exercise Naive inbound/outbound over real traffic,
restore Android/iOS/OpenWrt and native library release packaging, verify panel
integration and migration/rollback. Do not mark the candidate stable based on
compilation alone.
