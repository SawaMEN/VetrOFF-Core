#!/usr/bin/env bash
set -Eeuo pipefail
ROOT="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.." && pwd)"
WORK="$ROOT/.build/hiddify-core"
DIST="$ROOT/dist"
# macOS ships shasum. Avoid waiting for a full Homebrew update on every build.
checksum_sha256() {
  if command -v sha256sum >/dev/null; then
    sha256sum "$@"
  else
    shasum -a 256 "$@"
  fi
}

submodule_commit() {
  local mode kind sha path
  read -r mode kind sha path < <(git -C "$ROOT" ls-tree HEAD -- "$1")
  if [[ "$mode" != 160000 || "$kind" != commit || "$path" != "$1" ]]; then
    echo "Missing Git submodule $1 in the VetrOFF-Core checkout" >&2
    return 1
  fi
  printf '%s\n' "$sha"
}

submodule_url() {
  git config --file "$ROOT/.gitmodules" --get "submodule.$1.url"
}

CORE_URL=$(submodule_url hiddify-core)
SING_URL=$(submodule_url hiddify-sing-box)
RAY_URL=$(submodule_url ray2sing)
CORE_SHA=$(submodule_commit hiddify-core)
SING_SHA=$(submodule_commit hiddify-sing-box)
RAY_SHA=$(submodule_commit ray2sing)
CORE_TREE=$(< "$ROOT/patches/hiddify-core/expected-tree")
SING_TREE=$(< "$ROOT/patches/hiddify-sing-box/expected-tree")
RAY_TREE=$(< "$ROOT/patches/ray2sing/expected-tree")

need() {
  command -v "$1" >/dev/null || { echo "Missing tool: $1" >&2; exit 1; }
}
assert_sha() {
  local actual
  actual="$(git -C "$1" rev-parse HEAD)"
  if [[ "$actual" != "$2" ]]; then
    echo "Source pin mismatch at $1: actual=$actual expected=$2" >&2
    exit 1
  fi
}

nested_manifest() {
  local mode sha stage path nested
  printf '%s %s %s\n' third_party/xray-core "$(git -C "$WORK/third_party/xray-core" rev-parse HEAD)" "$(git -C "$WORK/third_party/xray-core" write-tree)"
  while read -r mode sha stage path; do
    [[ "$mode" == 160000 ]] || continue
    nested="$WORK/hiddify-sing-box/$path"
    assert_sha "$nested" "$sha"
    printf '%s %s %s\n' "$path" "$sha" "$(git -C "$nested" write-tree)"
  done < <(git -C "$WORK/hiddify-sing-box" ls-files -s)
}

verify_prepared_sources() {
  local locked_revisions="$CORE_SHA $SING_SHA $RAY_SHA"
  source "$ROOT/.build/prepared-sources.lock"
  if [[ "${SOURCE_MODE:-locked}" == locked && "$CORE_SHA $SING_SHA $RAY_SHA" != "$locked_revisions" ]]; then
    echo 'Prepared sources use different source pins. Run scripts/prepare.sh again.' >&2
    exit 1
  fi
  assert_sha "$WORK" "$CORE_SHA"
  assert_sha "$WORK/hiddify-sing-box" "$SING_SHA"
  assert_sha "$WORK/ray2sing" "$RAY_SHA"
  assert_sha "$WORK/hiddify-sing-box/replace/sing-tun" "$SING_TUN_SHA"
  assert_source_tree "$WORK/hiddify-sing-box/replace/sing-tun" "$SING_TUN_TREE"
  assert_sha "$WORK/hiddify-sing-box/replace/sing-vmess" "$SING_VMESS_SHA"
  assert_sha "$WORK/third_party/xray-core" "$XRAY_SHA"
  assert_source_tree "$WORK/third_party/xray-core" "$XRAY_TREE"
  assert_source_tree "$WORK" "$CORE_TREE"
  assert_source_tree "$WORK/hiddify-sing-box" "$SING_TREE"
  assert_source_tree "$WORK/ray2sing" "$RAY_TREE"
  assert_source_tree "$WORK/hiddify-sing-box/replace/sing-vmess" "$SING_VMESS_TREE"
  diff -u "$ROOT/.build/nested-sources.lock" <(nested_manifest)
}

assert_source_tree() {
  local actual
  actual=$(git -C "$1" write-tree)
  if [[ "$actual" != "$2" ]]; then
    echo "Prepared tree mismatch at $1: actual=$actual expected=$2" >&2
    exit 1
  fi
}

core_version_flags() {
  printf '%s\n' "-X github.com/hiddify/hiddify-core/v2/hcommon/constants.Version=$1 -X github.com/hiddify/hiddify-core/cmd.singBoxRevision=${SING_SHA:0:12}"
}

cli_tags() {
  local tags
  tags="$(make -s print-CLI_TAGS NAIVE="${VETROFF_NAIVE:-0}")"
  if [[ "${VETROFF_NAIVE:-0}" == 1 && "${GOOS:-linux}" != darwin ]]; then
    tags="$tags,with_purego"
  fi
  # The Linux CLI is also the managed server candidate for 3x-ui.
  # Keep the existing native/client profiles unchanged and retain Cronet.
  if [[ "${GOOS:-linux}" == linux && "${VETROFF_NAIVE:-0}" == 1 ]]; then
    tags="$tags,with_xui_panel,http2legacy"
  fi
  if [[ "${GOOS:-linux}" == windows ]]; then
    tags="${tags//tfogo_checklinkname0,/}"
    tags="${tags//,tfogo_checklinkname0/}"
  fi
  [[ -n "$tags" ]] || { echo 'Upstream CLI tags were empty' >&2; return 1; }
  printf '%s\n' "$tags"
}
