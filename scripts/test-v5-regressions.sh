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
export CGO_ENABLED=0 GOWORK=off GOTOOLCHAIN=local
tags=$(cli_tags)
report="$ROOT/.build/v5-regressions"
mkdir -p "$report"
pattern='^(TestH_HotReloadLogLevel|TestH_BalancerKeepsConnectionsThroughATentativeMiss|TestH_MonitoringCachedMemberFailsWhenItsTestDoes|TestH_IPv6UnavailableItem|TestH_IPv6UnavailableItemOnlyRoutedVia|TestH_SetMemoryLimitKeepsTheOOMKillersLimit|TestH_PsiphonActiveTunnelReachesScanner|TestH_StatusDeepSearchNotifies|TestH_StoreLastWay|TestH_TryLastWay|TestH_Better|TestH_Search|TestH_SearchLimit|TestH_StatusDeepSearch|TestH_BalancerInterruptsOnlyDeadMember|TestH_HotReloadInbounds|TestH_MASQUELastWay|TestH_MASQUESearchNoise|TestH_MASQUENoiseCandidates|TestH_PsiphonRemembersWay|TestH_PsiphonUseLastWay|TestH_PsiphonSearch|TestH_PsiphonDirectDetour|TestH_PsiphonSearchKeepsTrying|TestH_WARPLastWay|TestH_WARPLastTunnel)$'
go test -mod=readonly -count=1 -timeout=8m -tags "$tags" -ldflags '-checklinkname=0' -run "$pattern" -v github.com/sagernet/sing-box github.com/sagernet/sing-box/common/monitoring github.com/sagernet/sing-box/protocol/group/balancer github.com/sagernet/sing-box/route/rule github.com/sagernet/sing-box/experimental/libbox github.com/sagernet/sing-box/protocol/psiphon github.com/sagernet/sing-box/hiddify/edgescan github.com/sagernet/sing-box/protocol/masque github.com/sagernet/sing-box/protocol/warp | tee "$report/regressions.log"
for test in TestH_HotReloadLogLevel TestH_BalancerKeepsConnectionsThroughATentativeMiss TestH_MonitoringCachedMemberFailsWhenItsTestDoes TestH_IPv6UnavailableItem TestH_IPv6UnavailableItemOnlyRoutedVia TestH_SetMemoryLimitKeepsTheOOMKillersLimit TestH_PsiphonActiveTunnelReachesScanner TestH_StatusDeepSearchNotifies TestH_StoreLastWay TestH_TryLastWay TestH_Better TestH_Search TestH_SearchLimit TestH_StatusDeepSearch TestH_BalancerInterruptsOnlyDeadMember TestH_HotReloadInbounds TestH_MASQUELastWay TestH_MASQUESearchNoise TestH_MASQUENoiseCandidates TestH_PsiphonRemembersWay TestH_PsiphonUseLastWay TestH_PsiphonSearch TestH_PsiphonDirectDetour TestH_PsiphonSearchKeepsTrying TestH_WARPLastWay TestH_WARPLastTunnel; do
  grep -Fq -- "--- PASS: $test " "$report/regressions.log"
done
# Compile the WARP package without MASQUE as well: the last-mode
# guard must use the correct implementation in both build variants.
stub_tags=$(printf '%s' "$tags" | tr ', ' '\n\n' | grep -vx 'with_masque' | paste -sd, -)
go test -mod=readonly -count=1 -timeout=5m -tags "$stub_tags" -ldflags '-checklinkname=0' -run '^TestH_WARPLastTunnel$' -v github.com/sagernet/sing-box/protocol/warp | tee "$report/warp-stub.log"
grep -Fq -- '--- PASS: TestH_WARPLastTunnel ' "$report/warp-stub.log"

# Consumers without with_call must still register the disabled Call outbound.
no_call_tags=$(printf '%s' "$tags" | tr ', ' '\n\n' | grep -vx 'with_call' | paste -sd, -)
go test -mod=readonly -count=1 -timeout=5m -tags "$no_call_tags" -ldflags '-checklinkname=0' -run '^TestH_CallOutboundStubRegistered$' -v github.com/sagernet/sing-box/include | tee "$report/call-stub.log"
grep -Fq -- '--- PASS: TestH_CallOutboundStubRegistered ' "$report/call-stub.log"

# Cover the merged v5 behavior in the normal build workflow as well.
merged_tests=(
  ConsistentHashingSpreadsSites ConsistentHashingStableAcrossReconnects
  ConsistentHashingMemberDown ServerEndpointPeerUser PeerUserWithoutServer
  EndpointPeerUserOnFlowsAndDNS SoarCloseDropsUnsentRequest
)
merged_pattern=$(IFS='|'; printf '^TestH_(%s)$' "${merged_tests[*]}")
go test -mod=readonly -count=1 -timeout=8m -tags "$tags" -ldflags '-checklinkname=0' \
  -run "$merged_pattern" -v github.com/sagernet/sing-box/protocol/group/balancer \
  github.com/sagernet/sing-box/protocol/openvpn github.com/sagernet/sing-box/protocol/wireguard \
  github.com/sagernet/sing-box/protocol/hiddify/soar | tee "$report/merged-v5.log"
for test in "${merged_tests[@]}"; do
  grep -Fq -- "--- PASS: TestH_$test " "$report/merged-v5.log"
done

# A delayed context timer must not forward a DNS request past its deadline.
dns_tests=(
  TestVetrOFFSequentialExpiredDeadline TestH_GroupSequentialHonorsCancellation
  TestH_GroupSequentialBoundsAHangingServer TestH_GroupSequentialThroughADNSTunnel
)
dns_pattern=$(IFS='|'; printf '^(%s)$' "${dns_tests[*]}")
go test -mod=readonly -count=1 -timeout=2m -tags "$tags" -ldflags '-checklinkname=0' \
  -run "$dns_pattern" -v github.com/sagernet/sing-box/dns/transport | tee "$report/dns.log"
for test in "${dns_tests[@]}"; do
  grep -Fq -- "--- PASS: $test " "$report/dns.log"
done
