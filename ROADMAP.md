# VetrOFF-Core roadmap

- [x] Fetch three original Hiddify source repositories and build a single CLI.
- [x] Keep the fork changes as patch series in this repository.
- [x] Build upstream candidates automatically and keep stable source pins reproducible.
- [x] Configure desktop builds, regression tests and release publishing (current stable version: 0.0.4).
- [x] Gate upstream candidate builds behind a single patch-application preflight with conflict reports.
- [x] Detect personal fork updates not yet included in the audited patch snapshots.
- [ ] Rebase Core and sing-box patch stacks onto current original upstream revisions without losing features.
  The Core source pin already matches upstream `main` at `b5a0e20`. The upstream sing-box `v5` revision `b11238d` names two dependency commits that their configured remotes reject with `not our ref`: sing `39d22feb` and soar `d7c81ce7`. The rebase needs fetchable exact pins before validation.
- [x] Split the large Core and sing-box baseline patches into ordered subsystem groups and verify unchanged source trees.
- [x] Add native Cronet, Android and Apple library packages for GUI clients ([candidate packages](https://github.com/SawaMEN/VetrOFF-Core/actions/runs/46299042721)).

## 0.0.4 baseline migration

The [final integration](https://github.com/SawaMEN/VetrOFF-Core/actions/runs/45501843656)
resolved all 210 reviewed paths. The [root promotion](https://github.com/SawaMEN/VetrOFF-Core/actions/runs/45514252505)
validated the five desktop targets and integrated the resulting pins into main.
The separate rebase task above tracks newer upstream changes.

- [x] Preserve historical migration checkpoints and automate their replay in main.
- [x] Integrate the independent current-baseline three-way merge audit.
- [x] Reconcile historical checkpoints with the latest audited fork snapshots.
- [x] Resolve remaining WireGuard/AWG and Tailscale conflicts.
- [x] Resolve the other conflicts and review dependencies.
- [x] Fix failing routing tests and pass the integrated regression suite.
- [x] Pass the full build matrix and promote verified source pins together.

## Adaptive Connect / Anti-DPI

Client runtime target: VetrOFF-Core (used by the future client), not VetrOFF Client. See [integration candidate](migration/adaptive-connect/README.md). Stable pins are unchanged until reviewed integration and test completion.

- [x] Port the independent selection policy from 3x-ui.
- [x] Add network-generation isolation, manual mode and deterministic tests.
- [x] Add a typed URLTest/Selector adapter candidate and independent race-test workflow.
- [x] Wire the adapter into the actual URLTest/Selector and experimental Android/macOS lifecycle.
  The [integration suite](https://github.com/SawaMEN/VetrOFF-Core/actions/runs/46356906131/job/141643006927) exercises the real URLTest worker, selection and cancellation on network reset. Hardware acceptance is tracked separately below.
- [x] Define versioned opt-in policy v1 and strict decoder.
- [x] Wire local opt-in policy into the experimental Android and macOS app/core lifecycle ([integration notes](migration/consumer-integration.md)).
- [x] Add a bounded client Siberian-style diagnostic candidate with explicit path scope.
- [x] Implement layered DNS/IPv4/IPv6/TCP/TLS/HTTPS connectivity diagnostics candidate.
- [x] Add explicit pinned tunnel-leaf DNS-over-TLS and TCP diagnostic adapter in overlay.
- [x] Add explicit Linux hardware-interface physical diagnostic binding candidate with no fallback.
- [x] Add explicit one-shot diagnostic CLI and local v1 JSON report export candidate.
- [x] Add explicitly selected diagnostic-only uTLS browser presets to the existing Siberian-style report contract.
- [ ] Verify physical socket binding on real hardware, additional platforms, GUI report export, real tunnel DNS/socket behavior and live uTLS profile handshakes.
  [The local VLESS tests passed dual-stack DNS-over-TLS and HTTPS, rejected mismatched certificates at both stages, and verified the three uTLS profiles](https://github.com/SawaMEN/VetrOFF-Core/actions/runs/46824608614). [Both clients built with JSON export](https://github.com/SawaMEN/VetrOFF-Core/actions/runs/46823793525/job/143270913756). Device checks, including physical binding, remain open.
- [x] Add explicit single-address TCP/TLS/HTTPS diagnosis without DNS resolution, with separate report kind.
- [x] Add single-address report import in 3x-ui Anti-DPI.
- [ ] Review additional DPI-CH-specific tests and validate real network behavior.
  The [coverage review](migration/adaptive-connect/README.md#dpi-ch-coverage-review) records the additional upstream checks and the limits of local validation. The dual-stack fixture now exercises pinned IPv4 and IPv6 destinations through a local VLESS server.
- [x] Add opt-in Adaptive MUX policy for validated preconfigured TCP profiles.
- [x] Add opt-in CLI typed profile comparison and live MUX state validation to the selector owner for plain VLESS/Trojan TCP pairs.
- [x] Confirm integrated MUX tests and compatible server behavior for reviewed transports.
  [VLESS with yamux, h2mux, smux and rmux, plus Trojan TLS with yamux](https://github.com/SawaMEN/VetrOFF-Core/actions/runs/46358668073), passed against local sing-box servers. The reviewed bridge supports plain TCP with sing-mux-compatible peers.
- [x] Add opt-in logical connection budget candidate with race-safe reservations.
- [x] Wire optional logical TCP budget into Selector dial/close and interrupt lifecycle in overlay.
- [x] Verify integrated budget tests, real transport resource usage and broader routing coverage.
  [The VLESS fixture passed the explicit route, 32-connection limit, recovery and transport socket cleanup checks](https://github.com/SawaMEN/VetrOFF-Core/actions/runs/46360303096/job/141656479504). The integrated suite also verifies lease cleanup and network reset.
- [x] Add bounded opt-in in-memory availability history and probe ordering candidate.
- [x] Bind random attachment/profile and network-epoch identities to actual URLTest worker history and probe ordering in overlay.
- [ ] Verify history integration CI, stable platform identity recognition if available, and GUI display/clear controls.
  The experimental Android and macOS clients provide session-local history display and clearing. The integrated worker test verifies isolation at a network reset. The adapter reviewed for these clients uses a fresh process-local key per reset because the delayed platform network signal cannot safely identify the same network at attachment time. GUI display, clearing and restart isolation still need device results.
- [x] Compose Adaptive Connect, MUX, pool and history into one lifecycle controller candidate.
- [x] Add a disposable prepared-tree bridge for the actual plain TCP-only Selector, guarded manual selection and integration CI.
- [x] Add explicit context-bound fresh URLTest leaf worker bridge in the prepared-tree overlay.
- [x] Add explicit post-start Selector owner, real URLTest batch call, InterfaceUpdated reset, manual pause/resume and close hooks in overlay.
- [x] Add explicit local srun policy file and selector/probe flags; invoke the existing worker at bounded CLI cadence in the overlay.
- [ ] Verify CLI compilation and real tunnel switching; bind Hiddify GUI lifecycle, platform notifications and actual transport cleanup.
  Linux CLI build, local encrypted failover and process cleanup passed in [CI](https://github.com/SawaMEN/VetrOFF-Core/actions/runs/46302452055). The [Android ARM64 ADB checker](migration/consumer-integration.md#android-arm64-lifecycle-capture) records physical network changes and VPN interface and route cleanup for the verified APK. The [macOS ARM64 checker](migration/consumer-integration.md#macos-arm64-lifecycle-capture) observes a newly routed tunnel interface and its cleanup. Device results remain open.
- [ ] Validate candidate builds and real network behavior before promotion.
  The [candidate build verification passed](https://github.com/SawaMEN/VetrOFF-Core/actions/runs/46823793525/job/143270913756) for the local matrix, CLI and both native app builds. The [device evidence validator](migration/consumer-integration.md#combine-the-android-and-macos-results) checks both clients against the exact artifact revisions. Promotion needs field results.

- [x] Add deterministic Go runtime report serialization and reverse panel policy contract tests.
- [x] Confirm cross-repository CI against the pinned core commit (3x-ui run 45489515079; repeated after synchronization in run 45490030662).
- [x] Configure separately versioned Linux amd64 experimental CLI artifact build, smoke checks and checksums.
- [x] Add actual executable local proxy, opt-in rejection and graceful shutdown smoke gate plus practical test guide.
- [x] Confirm the experimental candidate build and executable smoke checks on [main](https://github.com/SawaMEN/VetrOFF-Core/actions/runs/46298119165).
- [ ] Perform practical testing of the experimental candidate with real devices and owned servers.
