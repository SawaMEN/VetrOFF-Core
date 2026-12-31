#!/usr/bin/env bash
set -Eeuo pipefail
source "$(dirname "$0")/_common.sh"
need go
need make
if [[ "${1:-}" != "--reuse-sources" ]]; then
  bash "$ROOT/scripts/prepare.sh"
fi
verify_prepared_sources
cd "$WORK"
export GOOS=linux GOARCH=amd64 CGO_ENABLED=0 VETROFF_NAIVE=1
tags=$(cli_tags)
report="$ROOT/.build/panel-source-contract.log"
tests=(
  TestH_PanelRealityOptions
  TestH_PanelMASQUERejectsUnavailableBroker
  TestXUIPanelAuthenticatedUserIsConnectionMetadata
  TestXUIPanelHTTP1RoundTrip
  TestXUIPanelSniffOverrideAction
  TestBrokerOptionalWithoutConfig
  TestBrokerOnlyRequiresCredentialsForLimitedIdentity
  TestInvalidBrokerConfigurationFailsClosed
  TestVetrOFFLegacyWARPProfileMigration
  TestVetrOFFLegacyWARPImplicitTags
  TestVetrOFFLegacyWARPLeavesNativeMASQUE
  TestVetrOFFMonitoringIPInfoURL
  TestXUIPanelReverseTCPUDPAndStats
  TestH_VisionPaddingLeaksNothing
  TestH_VisionConcurrentTLSFiltering
  TestVetrOFFLegacyFingerprints
  TestVetrOFFConduitPairing
  TestVetrOFFExplicitTProxyMark
  TestVetrOFFVLESSReload
  TestVetrOFFSnellReload
  TestVetrOFFTProxyCleanup
  TestConcurrentChainBuildsKeepTheirOwnRouteTargets
)
pattern=$(IFS='|'; printf '^(%s)$' "${tests[*]}")
go test -mod=readonly -count=1 -timeout=8m -tags "$tags" -ldflags '-checklinkname=0' -v \
  -run "$pattern" \
  github.com/sagernet/sing-box/experimental/clashapi/trafficontrol \
  github.com/sagernet/sing-box/option github.com/sagernet/sing-box/route/rule \
  github.com/sagernet/sing-box/common/tls github.com/sagernet/sing-box/transport/masque \
  github.com/sagernet/sing-tun github.com/sagernet/sing-box/protocol/snell ./v2/config ./v2/hcore \
  github.com/sagernet/sing-box/internal/xuispeed \
  github.com/sagernet/sing-box/protocol/vless github.com/sagernet/sing-vmess/vless | tee "$report"
for test in "${tests[@]}"; do
  grep -Fq -- "--- PASS: $test " "$report"
done
