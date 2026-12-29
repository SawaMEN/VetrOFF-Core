#!/usr/bin/env bash
set -Eeuo pipefail
ROOT="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.." && pwd)"
dir="$ROOT/patches/hiddify-sing-box"
base=$(< "$dir/base-revision")
expected=$(< "$dir/expected-tree")
[[ "$base" == b11238d229fec1044638129e5bfb6d21ee81a46c ]] || exit 0
# This is a one-time migration from the reviewed old overlay. Later CI runs
# skip it, rather than rewriting the already fixed patch.
if [[ "$expected" != b4995d1bce6c30119182945a6db4903a7813f206 ]]; then
  echo "OpenVPN repair already applied or overlay has changed: $expected"
  exit 0
fi
url=$(git config --file "$ROOT/.gitmodules" --get submodule.hiddify-sing-box.url)
mkdir -p "$ROOT/.build"
scratch=$(mktemp -d "$ROOT/.build/repair-openvpn.XXXXXX")
trap 'rm -rf -- "$scratch"' EXIT
work="$scratch/source"
git init -q "$work"
git -C "$work" fetch --no-tags --depth=1 "$url" "$base"
git -C "$work" checkout -q --detach FETCH_HEAD
git -C "$work" apply --index --whitespace=nowarn "$dir/0001-local-overlay.patch"
[[ "$(git -C "$work" write-tree)" == "$expected" ]]
python3 "$ROOT/scripts/repair-openvpn-v5.py" "$work"
git -C "$work" add -- protocol/openvpn/client.go protocol/openvpn/server.go protocol/openvpn/status.go
tree=$(git -C "$work" write-tree)
git -C "$work" diff --cached --binary --full-index --no-renames "$base" -- > "$scratch/overlay.patch"
git -C "$work" reset --hard "$base" >/dev/null
git -C "$work" apply --index --check --whitespace=nowarn "$scratch/overlay.patch"
git -C "$work" apply --index --whitespace=nowarn "$scratch/overlay.patch"
[[ "$(git -C "$work" write-tree)" == "$tree" ]]
cp "$scratch/overlay.patch" "$dir/0001-local-overlay.patch"
printf '%s\n' "$tree" > "$dir/expected-tree"
git -C "$ROOT" add -- patches/hiddify-sing-box/0001-local-overlay.patch patches/hiddify-sing-box/expected-tree
printf 'OpenVPN repaired tree: %s\nRound trip: PASS\n' "$tree"
