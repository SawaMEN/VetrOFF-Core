# Adaptive Connect — VetrOFF-Core integration candidate

Target: the VetrOFF-Core sing-box runtime, not VetrOFF Client or the standalone
Hiddify Core upstream. 3x-ui remains the configuration/diagnostics producer.
This candidate is deliberately outside the stable patch series until the
upstream migration and tests are complete.

## Implemented

- Transport-independent selector ported from [3x-ui Anti-DPI](https://github.com/SawaMEN/3x-ui/tree/Anti-DPI/internal/adaptiveconnect).
- Explicit opt-in, consecutive failure/recovery thresholds, freshness,
  cooldown, optional failback and confirmed active state.
- Network generation isolation; stale probe completions cannot affect a new
  network. Manual mode suppresses automatic decisions.
- Deterministic tests with no external connections or dependencies.

Run: `bash scripts/test-adaptive-connect.sh`.

## Runtime integration contract

The existing sing-box patch series already has URLTest failover, monitoring,
selector, and Xray-compatible balancer support. Review the migration result
before introducing a second scheduler. Reuse completed end-to-end health
measurements rather than TCP connect success. The adapter must provide only
eligible tunnel outbounds and reject direct, block and hidden transport tags.
Separate TCP/UDP eligibility where appropriate. A canceled probe is not a
failure. Serialize network changes, selection and tunnel activation; verify
the new active connection before calling ConfirmActive. Never treat a
recommendation as an executed switch. Preserve manual selection and do not
fall back to direct. On interface changes reset the generation and discard
in-flight results. No telemetry is transmitted.

## Promotion checklist

- [x] Independent selection policy and tests.
- [x] Network generation and manual selection guards.
- [ ] Connect to reviewed URLTest/Selector runtime and platform lifecycle.
- [ ] Agree versioned opt-in configuration with 3x-ui; retain ordinary subscriptions.
- [ ] End-to-end transfer probes and integration tests on reviewed source trees.
- [ ] Client-side Siberian/DPI diagnostic correlation, with explicit user consent.
- [ ] Validate mobile/desktop builds and real network behavior before promoting
  the candidate into ordered patches and regenerating expected-tree hashes.

No stable gitlink, patch series, expected tree, or release version changes.
The candidate does not yet select real traffic or implement packet manipulation.

## Runtime adapter candidate

The new Runtime accepts typed completed probe events and filters resolved tunnel candidates by TCP/UDP support. Canceled and skipped tests never count as failures. A selector-owner adapter must implement SwitchVerified as a compare-and-activate transaction, keeping the old selection on errors. Rejected activation invalidates the candidate's health streak. Manual resume starts a new generation. The tests use an in-memory selector double, not a real tunnel. An independent CI workflow runs the package race tests on Anti-DPI without fetching upstream or releasing binaries.

The remaining integration work is to wire this adapter into actual URLTest result delivery and the Selector owner, coordinate lifecycle events, and validate the real switch transaction. The current migration candidate is not part of a production binary.

## Portable configuration v1

The standalone policy uses seven required fields, including version and explicit enabled. See [default fixture](testdata/policy-v1.json). Failure/recovery thresholds are 1..10, cooldown 0..300 seconds and maximum observation age 5..600 seconds. Unknown versions, fields, duplicates, null values and trailing data fail closed. The local user must independently opt in; importing an enabled policy does not activate routing. The adapter accepts no endpoint addresses, credentials, commands or direct fallback from this policy. A compatible 3x-ui UI can export this document separately; normal subscription payloads are unchanged. Actual import into the running app/core remains pending.

## Client Siberian-style diagnostic candidate

The diagnostic runner uses an explicit platform-provided DiagnosticPath for both DNS and TCP, distinguishes client-physical and client-tunnel reports, and rejects an unknown path or changed network generation. No default dialer/resolver, implicit direct fallback, certificate bypass, automatic run or telemetry is provided. It requires local consent and two owned test hostnames with valid certificates sharing exactly one public IP; one bounded run per minute. Baselines must succeed before a small comparison burst. TLS timeouts with a successful control are a lead, not proof of censorship. Other errors or partial results are inconclusive. No evidence from this diagnostic is fed directly into the Adaptive Connect selector. The report is local, versioned JSON and omits raw error messages.

This is a standard Go TLS comparison inspired by [Siberian Check](https://github.com/iddserg/siberian-check), not the upstream implementation or uTLS fingerprint test. Actual platform-bound adapters, fingerprint support and runtime integration remain pending. The 3x-ui Anti-DPI branch now imports and compares the original client report format. Unit tests use injected paths; they do not verify mobile network routing.

## Layered connectivity diagnostic candidate

CheckConnectivity uses the same explicitly bound DiagnosticPath and shared manual-run cooldown as the Siberian comparison. It resolves IPv4/IPv6 separately, rejects unsafe or mismatched answers, and checks up to two distinct public addresses per family. Each address is pinned for a TCP connection, verified TLS handshake and a single HTTPS HEAD request to the owned hostname on port 443. Redirects are not followed, no response body is downloaded, and no credentials are sent. A final HTTP status (including 403 or 503) proves a response, not application health. Certificate failures, absent DNS answers, timeouts and untested stages remain distinct. Partial reports carry complete=false, and the result never changes routing. The versioned connectivity report is distinct from the Siberian report. The 3x-ui Anti-DPI branch imports connectivity reports; platform binding and full DPI-CH-specific checks remain pending. Tests cover injected failures, address limits, path changes and an isolated local TLS server; they do not contact third parties.

## Adaptive MUX candidate

The locked sing-box source has outbound multiplex options for h2mux, smux, yamux and rmux. VLESS's constructor can clear Flow when mux is enabled; the new policy conservatively excludes nonempty Flow (including Vision), transport-level multiplexing, special modes, unreviewed protocols and unverified server compatibility. VMess, Trojan, Shadowsocks and VLESS without flow are eligible only after actual adapter validation. The core must supply two preconfigured, otherwise equivalent tunnel outbounds and a local opaque pair identity derived from effective options, not a subscription-provided string. No new mux protocol or scheduler is introduced. The policy uses the existing Runtime and verified switch transaction, is TCP-only, and requires both Adaptive Connect and Adaptive MUX opt-in plus local consent. The default preference is non-multiplexed; failback retains the Adaptive Connect policy. Existing streams must not be reconfigured in place. The controller must not compete with another controller for the same selector. Actual profile construction, server compatibility validation and runtime wiring are pending. Tests use fake switchers and do not establish real transport compatibility.

## Connection budget candidate

The existing sing-box group Pool balances outbound slots; sing-mux and XHTTP XMUX already own physical transport connection reuse. Do not duplicate those pools. The new PoolBudget accounts for logical connection opens and lifetimes across profiles and network generations. It is disabled by default and requires local consent. Defaults are 64 total reservations, 32 per profile and 8 pending opens (candidate values, not measured production recommendations). A nonblocking reservation is acquired before a dial and committed only on success. On errors or connection close, release exactly once; duplicate releases are harmless. Old-generation pending opens cannot commit and continue consuming the budget until actually cleaned up. Active connections remain counted across network changes. Budget exhaustion is local admission control, not network filtering or a reason to retry through another route. No new sockets, background workers, queues or physical-connection limits are implemented. The adapter must wire this to actual dial/close hooks, including the failure cleanup, share one budget across selectors, and preserve the transport's own limits. The tests check resource limits, concurrency, stale generation and opt-in; actual transport integration remains pending.

## Local availability history candidate

AvailabilityHistory stores only bounded successful/failed end-to-end observations in memory. It requires explicit opt-in and is disabled by default. Defaults: 24-hour retention, 128 network/profile/transport series, 32 observations per series; oldest series are evicted when full. The adapter supplies opaque process-local network and effective-profile identities (derive with a random local secret, not raw SSID, IP, credential or subscription tag). TCP and UDP remain separate. The RecordWithHistory adapter records only accepted Runtime samples; canceled, skipped, duplicate and stale-generation observations are rejected. The owner must serialize identity binding with network lifecycle events. History can suggest a stable order for existing probes using a smoothed success fraction and a minimum of three samples, but never marks a candidate healthy, bypasses fresh probes, skips probes or changes live routing. Clear discards history; no disk persistence or telemetry. Tests cover bounds, retention, opt-in, concurrency and network isolation. Platform identity derivation and actual probe worker integration remain pending.

## Unified controller candidate

Controller composes one runtime per independently routed TCP/UDP selector, one shared optional PoolBudget and one optional AvailabilityHistory. The existing Config v1 remains unchanged; ControllerConfig is an internal composition, not a subscription schema. All features require Adaptive Connect opt-in plus their own optional consent. A validated MUX pair replaces the ordinary runtime for its binding rather than competing with it. The controller requires an initial network reset and complete active-route snapshot, prevalidates resets, serializes lifecycle events and rejects foreign or stale probe tickets (including after manual resume). It never imports historical data as fresh health. Pool reservations survive path changes until real cleanup; Close stops new admissions and clears history, but the transport owner must cancel/close real I/O. Switch callbacks must not re-enter the controller, and separate bindings must correspond to independent selectors. The candidate does not yet create actual platform bindings, derive real profile/network identities, or register in a production core. The owner must serialize physical path changes and actual manual selection with controller calls. Tests exercise composed behavior using fakes, including independent routes, shared budgets, failed reset and stale callbacks.

## Prepared-tree selector bridge

The experimental overlay in migration/anti-dpi-overlay integrates a Switcher with the actual locked, patched sing-box Selector source. It uses the existing selection path with a mutex and revision guard against intervening manual selections (including ABA). The first bridge is intentionally restricted to a plain started selector with TCP-only reviewed leaf outbounds, no dependencies and no hidden/direct/block/group members. An owner must supply a verified HTTPS 204 endpoint it controls. A bounded GET via the chosen outbound, normal TLS verification and exact response status are required; cached URLTest latency alone is insufficient. Probe exposes an outcome for the existing worker; no scheduler or automatic binding is added. Existing SelectOutbound callers retain normal behavior with serialized selection changes. The overlay runs in a disposable copy of the locked prepared tree and does not alter stable patches or tree locks. Tests exercise the actual Selector with injected fake outbounds and verifier; real tunnel, platform events, URLTest delivery, configuration attachment and shared TCP/UDP selection remain pending. Run bash scripts/test-anti-dpi-overlay.sh. CI adds a separate integration job; build success is required before promoting this bridge.

### URLTest worker bridge and integration CI repair

The first integration CI run prepared all locked trees successfully but stopped before Go compilation: patched sing-box requires Go >=1.27.3, while the workflow installed Go 1.26.11. The integration job now prepares sources first and reads the Go version from the prepared sing-box go.mod. The explicit WithAdaptiveURLTest context binds a fresh worker batch to a controller generation before testing. Only matching uncached leaf probes, the same resolved outbound object and the exact configured single HTTPS 204 URL use the strict verifier; unrelated, cached and multi-URL tests keep their normal implementation. The worker rejects stale observations from adaptive history and does not treat them as a failed URLTest result. A network owner must cancel old contexts and invoke Tick after completed batches; this is not yet wired into automatic startup or platform callbacks. Rejected activation now preserves the probe timestamp watermark while clearing streaks. Stable source pins remain untouched.

### Selector lifecycle candidate

The corrected prepared-tree integration CI passed both jobs. The new explicit post-start EnableAdaptive API attaches one controller only after a valid policy and local consent. RunAdaptiveCycle calls the actual existing URLTest worker with a private history and force=true, then ticks the controller if its epoch is still current. No additional periodic scheduler is introduced. Selector.InterfaceUpdated cancels old verification and resets the current generation; Selector.Close and DisableAdaptive cancel and detach. Public manual selection pauses automation and invalidates the running batch; ResumeAdaptive requires fresh observations. The first bridge remains TCP-only, plain leaf selectors and explicit owned HTTPS 204 endpoint; MUX, pool and history are deliberately not activated by this API until real transport hooks and identities are reviewed. Tests exercise the actual worker with injected verifier, manual mode, reset, cancellation and close. The app must still call EnableAdaptive and RunAdaptiveCycle from its lifecycle/normal probe cadence, and supply a scope context. Stable builds do not include the overlay.

### Explicit CLI startup candidate

The Selector lifecycle integration passed both CI jobs. For an experimental build with this overlay applied, srun accepts three separate local flags: --anti-dpi-policy PATH, --anti-dpi-selector TAG and --anti-dpi-probe-url HTTPS_URL. The local flags constitute explicit opt-in; the strict policy still has to request enabled=true. The usual sing-box config/subscription is not an authorization source. An optional --anti-dpi-interval defaults to 30s, bounded to 15..300s and shorter than policy max age. Only the explicitly named plain TCP-only Selector is attached after successful Box.Start; invalid requested options fail startup rather than silently enabling another route. Since a plain selector has no own periodic probe scheduler, one CLI-owned completion-paced timer invokes the existing URLTest worker; it stops with the instance context and does not add an independent probe implementation. Ordinary srun behavior is unchanged with no flags. SIGHUP recreates the instance and rereads the local policy. The existing manual and network hooks remain in control. Tests cover local flag/policy parsing and compile the actual CLI package in disposable prepared sources. This does not produce a released binary, add Hiddify GUI settings, support mixed TCP/UDP selectors, or enable the optional pool/MUX/history features yet.

### Logical connection budget on real Selector TCP opens

The experimental overlay now wires the existing PoolBudget into Selector.DialContext for the one attached TCP-only Selector. Local CLI --anti-dpi-pool explicitly enables the optional limit; --anti-dpi-pool-total, --anti-dpi-pool-profile and --anti-dpi-pool-pending default to 64/32/8. Reservation precedes the real dial, failure cleans up the lease, and a successful connection is committed and wrapped inside the existing interrupt.Group so both normal and interrupted close release the lease. A distinct pending-dial context is canceled on network reset and controller close; manual mode does not cancel all user dials. Late successes on obsolete paths or changed selection are closed. Established old connections retain their reservations until close. Existing strict health probes bypass this logical user-connection budget and local admission failures do not enter health history. There is no automatic direct route, retry, or new physical socket pool. This counts only connections opened through the attached selector after enabling it, not preexisting connections, leaf accesses outside it, UDP, or physical mux sockets. Disabling/re-attaching does not carry an old budget into a new owner; the CLI only attaches once per instance. Tests use net.Pipe and actual Selector dial/interrupt paths; real transport memory/resource profiling and new CI results are pending.

### Local Adaptive MUX pair attachment

The experimental CLI accepts --anti-dpi-mux and optional --anti-dpi-mux-prefer. The first flag is explicit local confirmation that the server supports the chosen mux implementation, not remote proof. Before Box.New the CLI compares the actual decoded typed outbound options (including non-JSON fields) after removing only Multiplex. The first attachment allows exactly two plain Selector members, VLESS without flow/encryption/reverse/testseed/testpre/transport or Trojan without transport; enabled brutal and unspecified/unreviewed mux implementations are rejected. Both leaves must advertise TCP only after startup, and the resolved runtime MultiplexEnabled state must match the validated pair. No credentials or endpoint data enter the pair identity; a random process-local key is used. The existing Controller chooses the pair using MuxRuntime, and a fresh strict HTTPS probe is required before switching. The preference applies to eligible selection/failback, not an unconditional forced switch at startup. The ordinary policy and optional pool remain available; no live mux reconfiguration or additional scheduler is introduced. Tests cover option mismatch, opt-in, live MUX state and simulated selection. Actual remote compatibility, mixed-network selectors, other protocol types and GUI activation remain pending. Stable source pins are unchanged.

### Availability history attachment

The experimental CLI --anti-dpi-history enables local in-memory history through the same controller that receives actual strict URLTest worker results. Profile identities are random per immutable attachment; network identities are random per reset, not derived from raw network metadata or the delayed NetworkEnvironment hash. This intentionally does not recognize a previously visited network after another network event, including a memory-release reset. A fresh complete probe list is ordered by the existing bounded history ranking, with a minimum of three observations; the worker still tests every member, and the parallel worker does not guarantee completion order. History never authorizes selection or skips verification. Local AdaptiveHistoryState and ClearAdaptiveHistory APIs expose current-epoch counts and clearing without exposing opaque identity values. Defaults remain disabled, 24h/128 series/32 samples per series, no persistence or telemetry. History is cleared on controller detach. The CLI does not yet display a history screen or export history. Tests exercise actual worker results, reset isolation, disabled behavior and controller ordering. Stable network recognition, GUI controls and real platform tests remain pending.

### Explicit tunnel diagnostic binding

The overlay exposes AdaptiveSiberian and AdaptiveConnectivity on the attached plain TCP Selector. Each requires explicit per-test consent and a locally specified public DNS-over-TLS endpoint (IP plus certificate hostname, TCP 853). All diagnostic DNS and HTTPS/TLS sockets are dialed through the same pinned resolved leaf, with certificate validation and no system DNS/direct fallback for diagnostic destinations. The VPN transport's own server bootstrap remains governed by its existing configuration. The DNS parser checks transaction/question identity, response bounds and answer-owner/CNAME chain, rejects private/mismatched IPs, and does not perform implicit alias lookups. One process-wide tester shares the existing cooldown. A diagnostic pauses new automatic batches; it cannot start during a running batch and network/manual epoch cancellation invalidates the result. Reports retain the existing JSON contracts; no diagnosis alters selection or health statistics. This is an explicit API, not a CLI/GUI command yet. The tunnel scope only is implemented; physical-path protection, actual platform verification, uTLS fingerprint tests, full DPI-CH parity, and real resolver/remote tunnel tests remain pending. Tests exercise DNS parsing and stale-path rejection using fake leaves. The stable build is untouched.

### Linux physical-network diagnostic candidate

AdaptivePhysicalConnectivity and AdaptivePhysicalSiberian require separate explicit local consent and a named hardware-backed Linux interface matching the core's monitored default interface. The first candidate requires /sys/class/net/<name>/device, rejects loopback/down/unknown interfaces and checks name/index/default-path continuity. Each diagnostic socket uses SO_BINDTODEVICE and verifies it with getsockopt before connect; failure never falls back. Both DNS-over-TLS and pinned HTTPS use the same binding and existing report contracts, with scope client-physical. Other platforms return unsupported. This intentionally excludes Android, macOS, Windows and many virtual interfaces; no privileged operations are attempted without user invocation. The diagnostic gate, bounded timeout and network epoch checks are reused. Binding does not prove that an external upstream network or policy is free from tunneling/filtering; local routing and real hardware tests remain necessary. Tests cover consent, unsupported/unverified binding and injected no-fallback behavior, not real privileged physical sockets. Physical and tunnel reports can be imported separately into the existing 3x-ui comparator; CLI/GUI export and real same-network comparison remain pending. Stable source pins remain unchanged.

### One-shot diagnostic CLI report export

The experimental srun accepts --anti-dpi-diagnostic connectivity|siberian, --anti-dpi-diagnostic-scope tunnel|physical, --anti-dpi-diagnostic-host HOST, --anti-dpi-diagnostic-control HOST (Siberian only), --anti-dpi-diagnostic-dns-ip IP, --anti-dpi-diagnostic-dns-name NAME, --anti-dpi-diagnostic-output PATH, --anti-dpi-diagnostic-consent, and --anti-dpi-diagnostic-interface NAME for physical scope only. These flags require an enabled local Adaptive Connect policy and the existing selector/probe flags. A diagnostic runs once after the instance and selector start, before the automatic probe loop; successful export suppresses repeat runs on SIGHUP. Separate invocations and separate files are needed for physical/tunnel comparison. The JSON uses existing v1 report structs, capped at 64 KiB, with exclusive file creation (0600 on Unix). Existing files and symlinks are never overwritten. Choose a trusted output directory; failed writes may leave a partial file and report an error. Valid partial reports are saved and logged as incomplete; failures before a report exists fail startup. Reports contain test hostnames, resolved public IPs and timestamps; review before sharing. No telemetry or automatic upload. DNS resolver certificate errors remain DNS-stage errors under the panel's existing strict v1 contract. Tests cover consent, scopes, file permissions, exclusive creation and partial report export; actual network and cross-repository importer CI are pending.

### Diagnostic-only TLS profiles

The existing Siberian-style diagnostic can explicitly select --anti-dpi-diagnostic-fingerprint go-standard (default), utls-chrome-auto, utls-firefox-auto, or utls-safari-auto. The actual pinned metacubex/uTLS dependency used by the core supplies the browser presets. Each run uses one named preset for all attempts with normal certificate/hostname validation, the existing public pinned IP and explicit consent, timeout and cooldown. Unsupported profiles do not silently fall back. No traffic transport settings are changed, and results are not used by automatic routing. Existing v1 reports retain the fingerprint field; new profile values require the matching panel importer update. The auto preset labels identify the library presets, not a measured JA3/JA4 or a specific browser release. Compare only reports from the same core/library build, same network conditions and matching fingerprint. Tests cover the trusted adapter contract and supported names, not actual live uTLS handshakes. Full upstream Siberian Check and DPI-CH parity is not claimed.

### Single-address connectivity diagnosis and TLS regression repair

Fixed the two older positional SiberianRequest literals after the fingerprint field was added, which caused both jobs of run 45487054052 to fail before the CLI test stage. The new explicit address diagnostic takes one authorized public IP and an owned certificate hostname; it never resolves the test hostname, enumerates CIDR ranges or sends traffic to unrelated addresses. It uses the same pinned path, verified TLS, single HEAD request, consent and cooldown as connectivity diagnostics. CLI kind address and --anti-dpi-diagnostic-ip select this mode. The existing resolver flags remain required by the shared path setup but no diagnostic DNS query is sent in this mode. Report kind address-connectivity v1 is separate from DNS connectivity reports, and contains a single address result; it cannot be used as evidence of DNS success or an entire subnet whitelist. Tests cover pinned address, no DNS, cooldown, private IP and changed path. Panel import for the new kind and real-network validation are separate work. This is not a port of upstream L4-25 or CIDR Whitelist.

### Cross-repository JSON contract

The standard-library test TestExportDiagnosticContractFixtures serializes the actual Go v1 report types into eleven deterministic synthetic JSON files (four TLS profiles, partial Siberian, complete/partial connectivity, physical/tunnel/partial address and default policy). Set VETROFF_CONTRACT_DIR to an existing local directory to write the fixtures; the ordinary unit suite only validates serialization. The matching 3x-ui CI checks the real frontend importers against these files and exports default and enabled policy files. TestPanelPolicyContract then uses ParseConfig to validate the real panel exports. No network traffic or production credentials are involved. The consumer workflow must pin the reviewed core commit; update that pin when reviewing contract changes.

### Experimental CLI artifact

The Anti-DPI candidate workflow now compiles a separate Linux amd64 binary after the disposable overlay integration and CLI tests. It uses the existing locked source preparation and CLI tags, adds an explicit prerelease version suffix and checks the executable's version and srun help for the Anti-DPI flags. The GitHub Actions artifact contains the binary, SHA256SUMS, source provenance, CLI help, documentation and a disabled example policy. It is not uploaded to GitHub Releases or installed by the stable update mechanism. Local reproduction: `bash scripts/test-anti-dpi-overlay.sh --build-candidate` on Linux x86_64 with the pinned Go toolchain. Real VPN connections and physical interface privileges still need manual validation. No GUI library or mobile package is produced.

### Executable local smoke gate

The candidate artifact now requires five executable smoke cases: ordinary startup with no Anti-DPI flags, explicitly disabled policy, incomplete flags rejected, optional pool rejected without enabled policy, and enabled policy rejected for a direct outbound. Successful cases transfer a real HTTP request through the candidate's loopback mixed proxy to a local HTTP server and terminate with SIGTERM. No real VPN server, TUN or external test endpoint is used. The script uses only Python's standard library, a private temporary directory and local listener sockets; it never replaces an installed binary. The artifact includes the smoke script, its output and a Russian practical test guide. Passing this gate demonstrates the disabled path and startup validation, not live adaptive switching or a physical-network diagnostic.

### Diagnostic cancellation regression

Single-address reports now distinguish a diagnostic-owned endpoint timeout (a measured outcome) from a canceled or expired caller context (incomplete report). TCP/TLS/HTTP/DNS operation failures preserve the active context cause instead of reporting generic socket-close errors. Connectivity stops after a canceled stage and retains the collected partial result. Existing v1 report fields are unchanged. Synthetic tests cover parent cancellation, parent deadline, no additional dials and successful operation preservation. CI verification remains required.


## Native client bridge

The experimental overlay adds `mobile.AttachAdaptiveConnect` to the native
binding. After the client starts Core and the user enables Adaptive Connect,
pass the local v1 policy JSON, the running plain TCP selector tag, an owned
HTTPS 204 probe URL, the interval in seconds, and the independent pool and
history preferences. Keep policy and probe settings separate from the
subscription and the tunnel profile.

Keep the returned `AdaptiveSession` in the process that owns the tunnel.
Use `Select(tag)` to select a profile and pause automatic selection, `Resume()`
to restore it, `StateJSON()` for the active tag and optional local observations,
and `ClearHistory()` to clear those observations. `Close()` cancels checks and
waits for the worker to stop; call it off the UI thread. Closing the Core
instance also cancels the worker. Establish a new attachment if the instance
or selector was replaced during reload.

`CheckConnectivityJSON(host, resolverIP, resolverName, consent)` runs the
same v1 tunnel-scoped connectivity diagnostic used by the CLI. Call it
off the UI thread after explicit consent with a locally supplied owned
hostname and a pinned DoT resolver. It returns JSON for display or a
user-selected file. A partial result contains `complete: false`; if no
report could be collected, the binding returns an error. A running probe,
the shared diagnostic cooldown or a closed session can prevent a run.

After the experimental integration job passes, the Adaptive Connect
workflow builds native SDKs from the same overlay revision.

| Artifact | Contents |
| --- | --- |
| `vetroff-adaptive-android-arm64-<commit>` | `hiddify-core.aar` with the Java bindings and `libhiddify-root.so` |
| `vetroff-adaptive-macos-arm64-<commit>` | Zipped `HiddifyCore.xcframework` with the Objective-C bindings |

Both archives contain `SHA256SUMS`, the prepared source lock and the overlay
commit. Android verifies the session API in the AAR's Java classes. macOS
checks the framework architecture and the generated declarations. The
standard SDKs and the Android/macOS settings screens still use their
existing integration.

## DPI-CH coverage review

The reference is the [DPI-CH documentation at `bb1c3ef`](https://github.com/hyperion-cs/dpi-checkers/blob/bb1c3efbaf2fe7410a95d982555dc6cd986ea318/ru/dpi-ch/docs/README.md).

| DPI-CH area | VetrOFF-Core coverage |
| --- | --- |
| Webhost reachability | An operator-supplied hostname is checked through authenticated DNS, pinned TCP, TLS and HTTPS HEAD. Local VLESS CI includes an empty AAAA response and a separate case with both IPv4 and IPv6 destinations. |
| TLS comparison | Local CI checks the target and the control with each supported uTLS profile. Field comparisons require owned endpoints with normal certificate validation and a shared address. |
| DNS spoofing, resolver hijacking and DoH | The diagnostic authenticates one configured DoT resolver and validates question and answer ownership. Comparing multiple resolver transports is outside the current diagnostic. |
| Public network identity, subnet-wide classification and transfer-size or throughput checks | Reviewed as separate measurements. The current report has no observations about these categories. |

For field acceptance, run the same diagnostic revision against the same
owned endpoints on the explicitly selected physical path and through the
VPN. Record scope, IP family, and the first stage that differs. Keep an
unmeasured family or failed control separate from a measured endpoint
failure. The isolated CI transport uses synthetic destination addresses
and validates routing and report semantics inside the namespace.
