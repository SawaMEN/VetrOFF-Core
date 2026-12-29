#!/usr/bin/env bash
set -Eeuo pipefail
source "$(dirname "$0")/_common.sh"
verify_prepared_sources
target=${1:?native target required}
version=$(< "$ROOT/VERSION")
mkdir -p "$DIST"
cd "$WORK"
export PATH="$(go env GOPATH)/bin:$PATH"
code_version="$(core_version_flags "$version")"
verify_apple_package() {
  test -s "$1/Package.swift"
  python3 - "$1" "$target" <<'PYTHON'
import pathlib, plistlib, sys

root, platform = pathlib.Path(sys.argv[1]), sys.argv[2]
framework, = root.glob("*.xcframework")
with (framework / "Info.plist").open("rb") as f:
    libraries = plistlib.load(f)["AvailableLibraries"]
actual = {}
for lib in libraries:
    binary = framework / lib["LibraryIdentifier"] / lib["LibraryPath"]
    if not binary.is_file() or not binary.stat().st_size:
        sys.exit(f"Missing library: {binary}")
    key = lib["SupportedPlatform"], lib.get("SupportedPlatformVariant", "")
    actual.setdefault(key, set()).update(lib["SupportedArchitectures"])
both = {"arm64", "x86_64"}
expected = {("macos", ""): both} if platform == "macos" else {
    ("ios", ""): {"arm64"}, ("ios", "simulator"): both,
}
if actual != expected:
    sys.exit(f"Unexpected {platform} slices: {actual}, expected {expected}")
print(framework, actual)
PYTHON
}

case "$target" in
  android-arm64)
    make NAIVE=1 CODE_VERSION="$code_version" android
    test -s bin/hiddify-core.aar
    unzip -tq bin/hiddify-core.aar
    unzip -Z1 bin/hiddify-core.aar | grep -Ex 'jni/arm64-v8a/[^/]+\.so'
    compiler="$ANDROID_NDK_HOME/toolchains/llvm/prebuilt/linux-x86_64/bin/aarch64-linux-android24-clang"
    test -x "$compiler"
    root_tags=$(make -s print-TAGS NAIVE=1)
    GOOS=android GOARCH=arm64 CGO_ENABLED=1 CC="$compiler" go build -mod=readonly -trimpath \
      -buildmode=pie -tags "$root_tags" -ldflags "-s -w -checklinkname=0 $code_version -extldflags=-Wl,-z,max-page-size=16384" \
      -o bin/libhiddify-root.so ./cmd/android-root
    test -s bin/libhiddify-root.so
    ;;
  ios)
    make NAIVE=1 CODE_VERSION="$code_version" ios
    verify_apple_package bin/HiddifyCore
    ;;
  macos)
    make NAIVE=1 CODE_VERSION="$code_version" macos
    test -s bin/hiddify-core.dylib
    xcrun lipo bin/hiddify-core.dylib -verify_arch x86_64 arm64
    verify_apple_package bin/HiddifyTunnelCore
    ;;
  linux-amd64|linux-arm64)
    arch=${target#linux-}
    make "cronet-$arch"
    make NAIVE=1 CODE_VERSION="$code_version" "$target"
    test -s bin/lib/hiddify-core.so
    ;;
  windows-amd64)
    make NAIVE=1 VERSION="$version" CODE_VERSION="$code_version" windows-amd64
    cp bin/HiddifyCore.exe bin/HiddifyCli.exe
    test -s bin/hiddify-core.dll
    test -s bin/libcronet.dll
    ;;
  openwrt)
    # The upstream OpenWrt target intentionally excludes Cronet on constrained routers.
    need apk
    for arch in amd64 arm64; do
      wrt_arch=x86_64
      [[ "$arch" != arm64 ]] || wrt_arch=aarch64_generic
      tags=$(make -s print-WRT_TAGS NAIVE=0)
      mkdir -p bin/wrt
      binary="$WORK/bin/wrt/vetroff-core-$arch"
      GOOS=linux GOARCH="$arch" CGO_ENABLED=0 go build -mod=readonly -trimpath \
        -tags "$tags" -ldflags "-s -w -checklinkname=0 $code_version" -o "$binary" ./cmd/main
      make openwrt-packages WRT_ARCH="$wrt_arch" WRT_BINARY="$binary" WRT_VERSION="$version"
      test -n "$(find "bin/openwrt/$wrt_arch" -name '*.ipk' -type f -print -quit)"
      test -n "$(find "bin/openwrt/$wrt_arch" -name '*.apk' -type f -print -quit)"
      test -s "bin/openwrt/$wrt_arch/packages.adb"
    done
    ;;
  *) echo "Unsupported native target: $target" >&2; exit 1 ;;
esac
git diff --exit-code -- go.mod go.sum
cp "$ROOT/.build/prepared-sources.lock" bin/VETROFF-SOURCES.lock
cp "$ROOT/.build/nested-sources.lock" bin/VETROFF-NESTED-SOURCES.lock
archive="native-$target.tar.gz"
tar -C bin -czf "$DIST/$archive" .
(cd "$DIST" && checksum_sha256 "$archive" > "$archive.sha256")
