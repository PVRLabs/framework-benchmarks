# Rust + Axum + SQLx

This candidate serves the shared Market Replay Portfolio API on Tokio. It uses
the shared PostgreSQL schema, a four-connection SQLx pool, and TCP loopback in
the benchmark guest. Protocol v3 requires PostgreSQL `ssl=off` for every
candidate. Serde preserves JSON decimal numbers and BigDecimal computes
holding values and portfolio totals exactly. Holding edits lock the user row
and quote polls commit all three samples in one transaction.

Build on x86-64 Linux from the repository root. The initial build used rustc
and Cargo 1.100.1. Cargo.lock records the dependency versions.

```sh
export CARGO_TARGET_DIR="$PWD/.local-experiments/rust-comparison/target"
cargo build --locked --release --manifest-path framework-benchmarks/rust-axum/Cargo.toml
"$CARGO_TARGET_DIR/release/fb-rust-axum" --build-info
```

With the PostgreSQL tunnel from the [v2 setup](../suite-v2.md), run the
shared functional verifier against the disposable guest database.

```sh
python3 framework-benchmarks/scripts/verify-postgres.py --vm fb-debian-v1 \
  --rust-binary "$CARGO_TARGET_DIR/release/fb-rust-axum" \
  --output .local-experiments/rust-comparison/correctness
```

Use `--protocol v3 --rust-comparison` for the initial v3 dataset. The roster
option takes one bundle each for
`rust-axum`, `go-net-http`, `jex-coilbase` and `spring-boot`. Stage the Rust
executable as `fb-rust-axum` beside the shared `colocated-guest.py` and
`benchmark-preflight.py`. Deploy the four bundles using the v2 instructions.
Use `--preparation --fail-fast` for a short smoke. For measurement, use a fresh
output directory and the default v2 phases. One suite invocation produces
both rounds at 100 RPS in a single manifest.

## Observability

The `/statlite/metrics` endpoint reports HTTP counts and duration and uptime.
On Linux, the first sample initializes the CPU baseline. The next sample
must include finite nonnegative CPU usage and positive RSS. The shared
`runtime_heap_used_bytes` field carries RSS here, unlike Go heap usage.
