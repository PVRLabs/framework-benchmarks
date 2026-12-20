# Protocol v3 suite

Use `--protocol v3` for the [v3.1 release](evidence/v3-reference/README.md).
Its measured applications are at `824505e`. To reproduce the [v3.0 release](evidence/v3-reference-20261214/README.md),
use its original application revision `f08154d`. Both releases use HotSpot
27+35-2325 with G1, `-Xms16m` and `-Xmx80m` for Java and four PostgreSQL
connections per application.

The maintained suite covers Jex, Spring Boot, Quarkus, Micronaut, Helidon, Go and Rust in that order. Supply a bundle for each candidate to run the full reference. Supply fewer bundles for a focused experiment. The suite uses the same protocol and canonical order for any selection.

Use an x86-64 Linux host with Maven, HotSpot 27+35-2325, Go 1.27.5 and Rust 1.100.1. Prepare the Debian 13 QEMU/KVM guest with the shared storage helper and the [existing guest setup](suite-v2.md). Use `setup-vm.sh --protocol-v3` for a fresh guest, or run `prepare-postgres.sh --protocol-v3` as root for the disposable existing PostgreSQL 18 cluster and stop it afterward. The historical v2 provisioning command is `setup-vm.sh --protocol-v2`.

From the repository root on the Linux host, with fresh output and release paths:

```bash
vm=fb-debian-v1
release=/var/tmp/fb-v3-bundles
output="$PWD/.local-experiments/v3-reference"
candidates=(jex-coilbase spring-boot quarkus-coilbase micronaut-data-jdbc
            helidon-data-jdbc go-net-http rust-axum)
export GOTOOLCHAIN=go1.27.5 RUSTUP_TOOLCHAIN=1.100.1

bash framework-benchmarks/scripts/build-v3-bundles.sh "$output/bundles" "${candidates[@]}"
args=()
for candidate in "${candidates[@]}"; do
  tools/prepare.sh "$vm" "$output/bundles/$candidate" "$release/$candidate" \
    "$output/deployment/$candidate"
  args+=(--bundle "$candidate=$release/$candidate")
done
bash framework-benchmarks/scripts/verify-v3-candidates.sh "$vm" "$output/bundles" \
  "$output/correctness" "${candidates[@]}"
python3 framework-benchmarks/scripts/colocated-suite.py run --protocol v3 --fail-fast \
  --vm "$vm" --guest-run-root /var/tmp/fb-v3-runs --output "$output/preparation" \
  --preparation "${args[@]}"
```

Review the build inventories, artifact hashes, correctness results and the preparation manifest before using a measurement output directory and omitting `--preparation`. The manual GitHub Actions workflow defaults to preparation and accepts a space-separated candidate selection. Its measurement input is opt-in.

Preparation runs each selected candidate once with shortened workload windows. The measured suite runs each candidate twice, sequentially, with a fresh database and process for each run. Each run includes readiness, 10 seconds of stabilization, 30 seconds idle, 30 seconds at 5 RPS, 125 seconds of warm-up at 100 RPS and 185 seconds of sustained measurement at 100 RPS. Readiness includes application-specific database initialization and first-quote availability. The complete roster schedules 259,000 sustained requests and 88 minutes and 40 seconds of timed phases, plus readiness, reset and collection overhead.

Regenerate the report offline with `python3 framework-benchmarks/scripts/colocated-suite.py report PATH/TO/suite.json`. The report checks artifact consistency, input identity, zero workload errors, zero timeouts, zero unsent requests, memory and cleanup evidence. Keep preparation evidence separate from measured runs.

## Instrumentation and acceptance

Build clean distributions and use fresh destination paths. The Spring
reference profile packages PostgreSQL alone. Inspect the runtime libraries
in the extracted bundle separately from test dependencies in the Maven tree.

The verifier samples each metrics endpoint before and after successful, 404
and 503 traffic. Linux checks require CPU and memory samples from Jex, Go
and Rust after the initial scrape. See each candidate README for the metric
definitions and Helidon limitations. Leave instrumentation enabled throughout
the suite. Run neither StatLite nor periodic endpoint scrapes during the
workload. Keep the common guest sampler and the application's built-in
health checks enabled.
