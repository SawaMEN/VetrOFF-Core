#!/usr/bin/env bash
set -Eeuo pipefail
source "$(dirname "$0")/_common.sh"
need go
need make
if [[ "${1:-}" != "--reuse-sources" ]]; then
  bash "$ROOT/scripts/prepare.sh"
fi
verify_prepared_sources

version=$(< "$ROOT/VERSION")
[[ "$version" =~ ^[0-9]+\.[0-9]+\.[0-9]+(-rc[0-9]*)?$ ]] || { echo 'Invalid VERSION' >&2; exit 1; }
mkdir -p "$DIST"
cd "$WORK"
export GOOS="${GOOS:-linux}"
export GOARCH="${GOARCH:-amd64}"
export CGO_ENABLED="${CGO_ENABLED:-0}"
export VETROFF_NAIVE="${VETROFF_NAIVE:-1}"
[[ "$VETROFF_NAIVE" == 0 || "$VETROFF_NAIVE" == 1 ]] || exit 1
if [[ "$VETROFF_NAIVE" == 1 ]]; then
  case "$GOOS" in
    darwin) export CGO_ENABLED=1 ;;
    linux|windows) export CGO_ENABLED=0 ;;
    *) echo "Unsupported full Naive target: $GOOS" >&2; exit 1 ;;
  esac
fi
tags=$(cli_tags)
extension=''
strip='-s -w'
if [[ "$GOOS" == windows ]]; then
  extension=.exe
  strip=-w
fi
name="vetroff-core-$GOOS-$GOARCH$extension"
ldflags="$strip -checklinkname=0 $(core_version_flags "$version")"
echo "Building $name with tags: $tags (CGO_ENABLED=$CGO_ENABLED)"
go build -mod=readonly -trimpath -buildvcs=false -tags "$tags" -ldflags "$ldflags" -o "$DIST/$name" ./cmd/main
if [[ "$GOOS" == darwin && "$(uname -s)" == Darwin ]]; then
  arch=$GOARCH
  [[ "$arch" != amd64 ]] || arch=x86_64
  xcrun lipo "$DIST/$name" -verify_arch "$arch"
fi
(cd "$DIST" && checksum_sha256 "$name" > "$name.sha256")
cronet_revision=disabled
if [[ "$VETROFF_NAIVE" == 1 ]]; then
  cronet_revision=$(tr -d '\r\n' < hiddify-sing-box/.github/CRONET_GO_VERSION)
  [[ "$cronet_revision" =~ ^[0-9a-f]{40}$ ]] || exit 1
  if [[ "$GOOS" != darwin ]]; then
    library=libcronet.so
    [[ "$GOOS" != windows ]] || library=libcronet.dll
    checkout=$(mktemp -d)
    trap 'rm -rf -- "$checkout"' EXIT
    git init -q "$checkout"
    git -C "$checkout" remote add origin https://github.com/sagernet/cronet-go.git
    git -C "$checkout" sparse-checkout set --no-cone "/lib/${GOOS}_${GOARCH}/$library"
    git -C "$checkout" fetch --quiet --depth=1 --filter=blob:none origin "$cronet_revision"
    git -C "$checkout" checkout --quiet --detach FETCH_HEAD
    test -s "$checkout/lib/${GOOS}_${GOARCH}/$library"
    mkdir -p "$DIST/$name.bundle"
    cp "$DIST/$name" "$checkout/lib/${GOOS}_${GOARCH}/$library" "$DIST/$name.bundle/"
    (cd "$DIST/$name.bundle" && checksum_sha256 "$name" "$library" > SHA256SUMS)
    tar -C "$DIST/$name.bundle" -czf "$DIST/$name.tar.gz" "$name" "$library" SHA256SUMS
    (cd "$DIST" && checksum_sha256 "$name.tar.gz" > "$name.tar.gz.sha256")
  fi
fi
cat > "$DIST/$name.sources.txt" <<PROVENANCE
Version: $version
Hiddify Core: $CORE_URL @ $CORE_SHA
Hiddify sing-box: $SING_URL @ $SING_SHA
ray2sing: $RAY_URL @ $RAY_SHA
Patched trees: core=$CORE_TREE sing-box=$SING_TREE ray2sing=$RAY_TREE
Build: $GOOS/$GOARCH CGO_ENABLED=$CGO_ENABLED
Cronet/Naive: $VETROFF_NAIVE
Cronet revision: $cronet_revision
Build tags: $tags
PROVENANCE
{
  printf '\nNested dependency path, revision, patched tree:\n'
  cat "$ROOT/.build/nested-sources.lock"
} >> "$DIST/$name.sources.txt"
if [[ "$GOOS/$GOARCH" == linux/amd64 && "$(uname -sm)" == 'Linux x86_64' ]]; then
  if [[ "$VETROFF_NAIVE" == 1 ]]; then
    python3 "$ROOT/scripts/check-legacy-cli.py" "$DIST/$name.bundle/$name"
    test "$("$DIST/$name" --xui-speed-broker-version)" = 'xui-speed-broker-v1'
    printf '%s\n' '{"outbounds":[{"type":"naive","tag":"cronet-check","server":"127.0.0.1","server_port":443,"username":"build-check","password":"build-check","tls":{"enabled":true}}]}' > "$DIST/$name.bundle/naive-check.json"
    (cd "$DIST/$name.bundle" && LD_LIBRARY_PATH="$PWD${LD_LIBRARY_PATH:+:$LD_LIBRARY_PATH}" "./$name" check -c naive-check.json)
  fi
  "$DIST/$name" version | tee "$DIST/$name.version.txt"
  grep -Fx "VetrOFF-Core $version" "$DIST/$name.version.txt"
  grep -Fx "Hiddify sing-box v5 ${SING_SHA:0:12}" "$DIST/$name.version.txt"
  test "$("$DIST/$name" version -n)" = "$version"
fi
