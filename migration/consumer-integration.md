# Consumer migration: VetrOFF-Core 0.0.5-rc

The existing 0.0.4 stable release is unchanged. The verified RC is now in
the ordinary patch stack (a34bbb9). The CI promotion's final push was
rejected because the workflow token lacked workflow-write permission;
the exact tested commit was subsequently fast-forwarded through the
authorized repository connection.

Consumers are pinned for the initial compatibility assessment:
3x-ui 7186c696b756c81e63715aa6b7dc30ea02d14f7c and native hiddify-app
159bb746be8d759b85217eaebf480f62336062de.

- Panel: audit native source anchors, all required security module
  versions, compile with the actual panel tag list (including Naive
  and Cronet), run the panel protocol tests and config validation.
  The ordinary CLI disables Naive and does not satisfy the legacy
  version/revision/target.json parser. Do not rename it as a replacement.
  The new provider must eventually support exact VetrOFF tree provenance,
  matching Cronet, staged config checks, statistics and traffic tests,
  atomic install, and rollback. Do not change the Xray backend.
- Android: build AAR and ARM64 root companion with the existing native
  API, then compile an isolated debug APK against those exact files.
  The production client currently downloads the legacy stable release;
  do not repoint it until the archive contract, API and runtime pass.
- macOS: bind a native ARM64 XCFramework and link the Swift application
  and Network Extension, including existing Swift smoke tests. No
  separate CLI process, no signed DMG publication in this audit.

- iOS: package the ARM64 device and Apple Silicon simulator slices
  in one XCFramework. Verify the binary architecture and public headers
  for both slices before archiving. The SDK archive preserves framework
  symlinks and ships with a checksum and the prepared source lock.

The [consumer compatibility run](https://github.com/SawaMEN/VetrOFF-Core/actions/runs/46299042721)
provides the candidate packages:

| Artifact | Contents |
| --- | --- |
| `panel-consumer-candidate` | Linux amd64 panel CLI and matching Cronet library |
| `android-consumer-candidate` | ARM64 AAR, root companion and debug APK |
| `macos-consumer-candidate` | ARM64 XCFramework tested with the Swift app and Network Extension |
| `ios-sdk-candidate` | Checksummed XCFramework archive for iOS ARM64 and the ARM64 simulator |

The jobs use isolated candidate builds. The stable release and production
client channels are unchanged. Device testing still needs installed
clients and an owned test server. The Linux namespace test covers
opening new TCP and UDP flows after switching network interfaces;
Android and macOS client lifecycle and existing flows need separate
device checks. The iOS package verifies the SDK build and slices.


## Experimental Adaptive Connect clients

Android uses [adaptive-connect-android](https://github.com/SawaMEN/hiddify-app/tree/adaptive-connect-android).
[CI built the ARM64 debug APK](https://github.com/SawaMEN/VetrOFF-Core/actions/runs/46309500201/artifacts/15329853487)
with the experimental binding and companion. The local setting is applied
by the in-process VPN service.

macOS uses [adaptive-connect-macos](https://github.com/SawaMEN/hiddify-app/tree/adaptive-connect-macos).
The experimental workflow builds the app and PacketTunnel from the same-run
XCFramework. The app stores the selector and probe preferences in the shared
Keychain. PacketTunnel reads them on connect and closes the adaptive session
before stopping Core. The workflow archive is unsigned. Real tunnel
validation requires a provisioned host and extension with the existing
Network Extension and shared Keychain entitlements.

Both experimental clients provide a separate availability-history switch.
Android exposes refresh and clear actions in the Adaptive Connect settings.
macOS exposes them in Diagnostics through the Network Extension message
channel. History is held in memory for the current tunnel instance.

### Adaptive Connect device acceptance

Use the APK or macOS app and PacketTunnel from the same experimental
workflow run. Record the installed platform version, app and core
revisions, and the workflow URL. On macOS use a signed and provisioned
build with the entitlements described above.

Configure a compatible TCP-only selector with two owned test tunnels and
an owned HTTPS 204 endpoint. Run each check on Android ARM64 and macOS
ARM64. Record a pass, fail or untested result with the observed behavior.
Omit profile URLs, probe URLs, device network identifiers and credentials.

| Check | Procedure and expected result |
| --- | --- |
| History opt-in | With history disabled, start the VPN and refresh the history UI. No observations appear. Enable history, start a new tunnel instance, and refresh after fresh probes. Observations appear for the current session. |
| History clearing | Clear history with the tunnel running and refresh promptly. Pre-clear observations disappear. Observations collected by later probes can appear again. |
| Tunnel failover | Confirm traffic via the initial tunnel. Stop that owned server and confirm that a new connection reaches the backup. Record the behavior of a connection opened before the failure separately. |
| Network change | Switch between available Wi-Fi, Ethernet or mobile data while connected. Confirm that fresh connections and fresh observations use the new path. Record any stale observation counted as a fresh result. |
| Tunnel restart | Stop the VPN and verify removal of its interface and routes. Start a new tunnel instance and confirm that observations from the previous session are absent. Record results before new probes can repopulate the view. |
| Connectivity report | On Android open Adaptive Connect settings. On macOS open Diagnostics. With the VPN connected, enter the owned test hostname and the pinned DNS-over-TLS address and certificate hostname, give consent and run the check. Save the report as JSON. Confirm version 1, kind `connectivity`, scope `client-tunnel`, and the expected DNS, TCP, TLS and HTTP outcomes for the test server. Repeat with a deliberately incorrect resolver certificate hostname to confirm the resolver failure is reported. |

Use the **Adaptive Connect candidate build verification** job as the build
result for the exact revision under test. Record device results separately.
The connectivity JSON includes the tested hostname and IPs. For acceptance
records, keep only the relevant outcomes and omit endpoint identifiers.

For each device, export the report before and after the network switch,
then export a third report with an intentionally mismatched resolver
certificate hostname. Allow a minute between checks for the Core cooldown.
Verify them locally using the expected response status of your test server:

```bash
python3 scripts/verify-connectivity-exports.py --before before.json \
  --after after.json --wrong-resolver wrong-resolver.json --http-status 204
```

The verifier prints only the passing address families and the DNS control
result. Pair it with a network-change observation from the device and the
VPN route cleanup check. A DNS error in a report is generic; the separate
controlled certificate-mismatch case in CI verifies that specific cause.

#### Android ARM64 lifecycle capture

Download and extract the [experimental debug APK with connectivity export](https://github.com/SawaMEN/VetrOFF-Core/actions/runs/46823793525/artifacts/15578216257)
or a newer artifact from the Adaptive Connect workflow. Install it on a
dedicated Android ARM64 test device. Enable USB debugging, connect it over
USB and find its serial with `adb devices`. Run with Python 3.11 or later
and Android platform-tools installed:

```bash
python3 scripts/check_android_vpn_lifecycle.py \
  --serial DEVICE_SERIAL --artifact ./extracted-artifact --output android-vpn-lifecycle.json
```

The checker verifies the installed APK against the artifact, observes the
physical default network before and after the switch, and verifies that
the client's VPN network and observed interfaces and routes disappear
after disconnect. It saves the app and core revisions and transport
types without the device serial, network names, addresses or raw Android
diagnostics. The operator still checks application traffic and history
through the UI. Android builds with a different connectivity dump format
report an incomplete check.

#### macOS ARM64 lifecycle capture

Use a candidate archive with app and Core revisions embedded in the app
and PacketTunnel. Sign and provision both bundles as described above.
Keep other tunnels unchanged during the check. With Python 3.11 or later:

```bash
python3 scripts/check_macos_vpn_lifecycle.py --app /Applications/VetrOFF.app \
  --output macos-vpn-lifecycle.json
```

The checker observes one new `utun` interface with routes when you connect
VetrOFF and confirms that the interface and its IPv4/IPv6 routes disappear
when you disconnect. The report includes the matching revisions read from
the signed app and PacketTunnel. Existing interfaces are excluded from attribution.
Keep the network switch and post-switch endpoint check in the separate
diagnostic export procedure above.

#### Combine the Android and macOS results

Use the full commit IDs from `app-revision` and `overlay-revision` in
the two artifacts from the same successful run. Save the output of each
connectivity export verifier as `android-connectivity.json` or
`macos-connectivity.json`. For each physical device, record the manual
checks in a separate JSON file, keeping each value false until observed:

```json
{
  "version": 1,
  "platform": "android-arm64",
  "appRevision": "<full app commit>",
  "coreRevision": "<full overlay commit>",
  "checks": {
    "historyOptIn": false,
    "historyCleared": false,
    "historyIsolatedAfterRestart": false,
    "ownedTunnelFailover": false,
    "networkChange": false
  }
}
```

Use `macos-arm64` for the macOS manual record. Validate the six files
against the expected artifact revisions and produce one summary:

```bash
python3 scripts/verify-adaptive-device-evidence.py \
  --core-revision CORE_SHA \
  --android-app-revision ANDROID_SHA --macos-app-revision MACOS_SHA \
  --android-lifecycle android-vpn-lifecycle.json --macos-lifecycle macos-vpn-lifecycle.json \
  --android-connectivity android-connectivity.json --macos-connectivity macos-connectivity.json \
  --android-manual android-manual.json --macos-manual macos-manual.json
```

The summary checks matching revisions and passing results from both
platforms. Record Linux physical socket binding and any other field
diagnostic results separately before deciding on promotion.
