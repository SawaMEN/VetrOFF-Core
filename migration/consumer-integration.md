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
