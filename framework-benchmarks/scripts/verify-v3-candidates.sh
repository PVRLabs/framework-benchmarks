#!/usr/bin/env bash
# Run the shared verifier against the dedicated guest's disposable database.
set -euo pipefail
vm=${1:?VM required}
bundles=${2:?bundle directory required}
output=${3:?output directory required}
shift 3
test "$#" -gt 0
mkdir -p "$output"
tools/vm.sh exec "$vm" sudo systemctl start postgresql@18-main
tools/vm.sh tunnel "$vm" 15432 5432 > "$output/tunnel.log" 2>&1 &
tunnel=$!
cleanup() {
    kill "$tunnel" 2>/dev/null || true
    wait "$tunnel" 2>/dev/null || true
    tools/vm.sh exec "$vm" sudo systemctl stop postgresql@18-main
}
trap cleanup EXIT
for attempt in {1..30}; do
    if (echo > /dev/tcp/127.0.0.1/15432) 2>/dev/null; then break; fi
    kill -0 "$tunnel"
    sleep 1
done
kill -0 "$tunnel"
for candidate do
    args=()
    case "$candidate" in
        spring-boot) ;;
        jex-coilbase) args+=(--jex) ;;
        quarkus-coilbase) args+=(--quarkus) ;;
        micronaut-data-jdbc) args+=(--micronaut) ;;
        vertx) args+=(--vertx) ;;
        helidon-data-jdbc) args+=(--helidon) ;;
        go-net-http) args+=(--go-binary "$bundles/$candidate/fb-go-http") ;;
        rust-axum) args+=(--rust-binary "$bundles/$candidate/fb-rust-axum") ;;
        *) echo "Unknown candidate $candidate" >&2; exit 2 ;;
    esac
    python3 framework-benchmarks/scripts/verify-postgres.py --vm "$vm" \
        --output "$output/$candidate" "${args[@]}"
done
