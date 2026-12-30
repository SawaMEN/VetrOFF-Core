#!/usr/bin/env bash
# Regenerate Go descriptors after merging the source .proto files. Locked
# builds use the checked-in stubs and require no extra build tools.
set -Eeuo pipefail
source "$(dirname "$0")/_common.sh"
case "$(uname -s)-$(uname -m)" in
  Linux-x86_64)   arch=linux-x86_64; sha=b2e187c8b9f2d97cd3ecae4926d1bb2cbebe3ab768e7c987cbc86bb17f319358 ;;
  Linux-aarch64)  arch=linux-aarch_64; sha=d622619dcbfb5ecb281cfb92c1a74d6a0f42e752d9a2774b197f475f7ab1c8c4 ;;
  Darwin-x86_64)  arch=osx-x86_64; sha=92186702964437d3ba2ac3427bb906d9f6b92219ddb3c397a2e734d70be59046 ;;
  Darwin-arm64)   arch=osx-aarch_64; sha=4e05879bb7f5b6209461e0cff58c20dfcb117bede7d4737ed8ec6383074fda24 ;;
  *) echo "Unsupported build host for upstream protobuf generation" >&2; exit 1 ;;
esac
tools=$(mktemp -d)
trap 'rm -rf -- "$tools"' EXIT
cd "$tools"
curl -fsSL --retry 3 "https://github.com/protocolbuffers/protobuf/releases/download/v28.0/protoc-28.0-$arch.zip" -o protoc.zip
[[ $(checksum_sha256 protoc.zip | cut -d' ' -f1) == "$sha" ]] || { echo "Invalid protoc archive" >&2; exit 1; }
unzip -q protoc.zip
export GOBIN="$tools/bin" PATH="$tools/bin:$PATH"
go install google.golang.org/protobuf/cmd/protoc-gen-go@v1.34.2
go install google.golang.org/grpc/cmd/protoc-gen-go-grpc@v1.5.1
cd "$WORK"
protoc -I . -I "$tools/include" --go_out=paths=source_relative:. --go-grpc_out=paths=source_relative:. \
  v2/hcore/hcore.proto v2/hcore/hcore_service.proto
git add -- v2/hcore/{hcore.pb.go,hcore_service.pb.go,hcore_service_grpc.pb.go}
