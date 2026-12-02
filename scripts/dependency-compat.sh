# Explicit source compatibility overlay for the two unpublished upstream gitlinks.
# Only this reviewed engine revision may use these pins. No network-dependent fallback.
if [[ "$sing" == b11238d229fec1044638129e5bfb6d21ee81a46c ]]; then
  engine="$WORK/hiddify-sing-box"
  while read -r path requested available; do
    [[ "$path" == replace/sing || "$path" == replace/soar ]] || exit 1
    [[ "$requested" =~ ^[0-9a-f]{40}$ && "$available" =~ ^[0-9a-f]{40}$ ]] || exit 1
    actual=$(git -C "$engine" ls-files -s -- "$path")
    [[ "$actual" == "160000 $requested 0"$'\t'"$path" ]] || {
      echo "Unexpected dependency gitlink: $actual" >&2; exit 1;
    }
    git -C "$engine" update-index --cacheinfo "160000,$available,$path"
    printf 'Compatibility pin: %s %s -> %s\n' "$path" "$requested" "$available"
  done < "$ROOT/patches/dependencies/compat-pins"
  # Go only honors replace directives in the main module. Use the same
  # OpenVPN fork as sing-box instead of the legacy module without LookupPeer.
  python3 - "$WORK/go.mod" <<'PY'
from pathlib import Path
import sys
p = Path(sys.argv[1])
s = p.read_text()
old = "replace github.com/sagernet/sing-openvpn => github.com/sagernet/sing-openvpn v0.0.0-20260903200517-e060dda5b1f1"
new = "replace github.com/sagernet/sing-openvpn => ./hiddify-sing-box/replace/sing-openvpn"
if s.count(old) != 1:
    raise SystemExit("Unexpected main-module OpenVPN replacement")
p.write_text(s.replace(old, new))
PY
  git -C "$WORK" add -- go.mod
fi
