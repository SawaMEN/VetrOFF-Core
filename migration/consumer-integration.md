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

On both platforms, enable Adaptive Connect with a compatible TCP-only
selector and an owned HTTPS 204 endpoint. For device acceptance, verify
traffic via the initial tunnel, then stop that tunnel and verify traffic via
the backup. Switch Wi-Fi or Ethernet while connected, stop the VPN, and
check that the interface and routes are gone. Exercise existing TCP flows
separately from new connections. Record platform, app/core revision and
observed result without including the profile, key or probe URL.
