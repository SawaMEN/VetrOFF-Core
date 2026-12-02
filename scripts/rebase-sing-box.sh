#!/usr/bin/env bash
# Produce a single verified overlay against an exact upstream sing-box commit.
set -Eeuo pipefail
ROOT="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.." && pwd)"
dir="$ROOT/patches/hiddify-sing-box"
patch_base=$(< "$dir/base-revision")
expected=$(< "$dir/expected-tree")
base=$(git -C "$ROOT" rev-parse HEAD:hiddify-sing-box)
target=${1:?Pass exact upstream sing-box commit}
for sha in "$base" "$patch_base" "$target" "$expected"; do [[ "$sha" =~ ^[0-9a-f]{40}$ ]]; done
if [[ "$base" == "$target" && "$patch_base" == "$target" ]]; then
  echo "Already rebased on $target"
  exit 0
fi
url=$(git config --file "$ROOT/.gitmodules" --get submodule.hiddify-sing-box.url)
mkdir -p "$ROOT/.build"
scratch=$(mktemp -d "$ROOT/.build/sing-rebase.XXXXXX")
report="$ROOT/.build/sing-rebase-report"
rm -rf "$report"; mkdir -p "$report"
trap 'rm -rf -- "$scratch"' EXIT
work="$scratch/source"
git init -q "$work"
git -C "$work" remote add origin "$url"
# Fetch all required objects in one operation. Repeated shallow fetches of
# ancestor revisions can race with Git's shallow-boundary update.
refs=("$base:refs/vetroff/base" "$target:refs/vetroff/target")
if [[ "$patch_base" != "$base" && "$patch_base" != "$target" ]]; then
  refs+=("$patch_base:refs/vetroff/patch-base")
fi
git -C "$work" fetch --no-tags --depth=1 origin "${refs[@]}"
git -C "$work" checkout -q --detach "$base"
args=(--index --whitespace=nowarn)
[[ "$patch_base" == "$base" ]] || args+=(--3way)
while IFS= read -r patch || [[ -n "$patch" ]]; do
  [[ -z "$patch" || "$patch" == \#* ]] && continue
  [[ "$patch" =~ ^[A-Za-z0-9_.-]+\.patch$ ]]
  echo "Reconstructing $patch"
  git -C "$work" apply "${args[@]}" "$dir/$patch"
done < "$dir/series" 2>&1 | tee "$report/reconstruction.log"
local_tree=$(git -C "$work" write-tree)
[[ "$local_tree" == "$expected" ]] || {
  echo "Old patched tree mismatch: $local_tree != $expected" >&2; exit 1;
}
git -C "$work" config user.name 'VetrOFF patch rebase'
git -C "$work" config user.email 'patch-rebase@users.noreply.github.com'
# Synthetic sibling commits have the same exact base, even with shallow fetches.
local_commit=$(printf 'Local verified overlay\n' | git -C "$work" commit-tree "$local_tree" -p "$base")
new_tree=$(git -C "$work" rev-parse "$target^{tree}")
upstream_commit=$(printf 'New upstream snapshot\n' | git -C "$work" commit-tree "$new_tree" -p "$base")
git -C "$work" reset --hard "$base" >/dev/null
git -C "$work" checkout -q --detach "$upstream_commit"
if ! git -C "$work" -c merge.conflictStyle=zdiff3 merge --no-ff --no-commit -X patience "$local_commit" 2>&1 | tee "$report/merge.log"; then
  if [[ -z "$(git -C "$work" ls-files -u)" ]]; then
    echo 'Merge failed without conflict stages' >&2
    exit 1
  fi
  python3 "$ROOT/scripts/resolve-singbox-rebase.py" "$work" "$report"
  python3 "$ROOT/scripts/resolve-singbox-v5-reviewed.py" "$work" "$report"
fi
if [[ -n "$(git -C "$work" ls-files -u)" ]]; then
  git -C "$work" diff --name-only --diff-filter=U > "$report/unresolved.txt"
  git -C "$work" diff --cc > "$report/conflicts.diff"
  git -C "$work" ls-files -u > "$report/conflict-stages.txt"
  echo 'Unresolved changes: refusing to discard either side:' >&2
  cat "$report/unresolved.txt" >&2
  exit 1
fi
merged_tree=$(git -C "$work" write-tree)
git -C "$work" diff --cached --binary --full-index --no-renames "$target" -- > "$scratch/0001-local-overlay.patch"
git -C "$work" diff --cached --stat "$target" -- > "$report/local-overlay.stat"
git -C "$work" reset --hard "$target" >/dev/null
if [[ -s "$scratch/0001-local-overlay.patch" ]]; then
  git -C "$work" apply --index --check --whitespace=nowarn "$scratch/0001-local-overlay.patch"
  git -C "$work" apply --index --whitespace=nowarn "$scratch/0001-local-overlay.patch"
fi
[[ "$(git -C "$work" write-tree)" == "$merged_tree" ]] || { echo 'Round-trip tree mismatch' >&2; exit 1; }
# No project file is modified until the complete new patch applies cleanly.
find "$dir" -maxdepth 1 -name '*.patch' -type f -delete
if [[ -s "$scratch/0001-local-overlay.patch" ]]; then
  cp "$scratch/0001-local-overlay.patch" "$dir/0001-local-overlay.patch"
  printf '%s\n' 0001-local-overlay.patch > "$dir/series"
else
  : > "$dir/series"
fi
printf '%s\n' "$target" > "$dir/base-revision"
printf '%s\n' "$merged_tree" > "$dir/expected-tree"
git -C "$ROOT" update-index --cacheinfo "160000,$target,hiddify-sing-box"
git -C "$ROOT" add -A -- patches/hiddify-sing-box
printf 'Old upstream: %s\nNew upstream: %s\nOld overlay tree: %s\nNew overlay tree: %s\nRound trip: PASS\n' "$base" "$target" "$local_tree" "$merged_tree" | tee "$report/result.txt"
