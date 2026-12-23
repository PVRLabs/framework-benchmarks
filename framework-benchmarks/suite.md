# Reference suite

The current [v4.0 reference](evidence/v4-reference/README.md) uses persistent HTTP
connections. The suite and manual workflow default to [protocol v4](protocol-v4.md).
Both v3 and v4 use the same PostgreSQL setup and bundle scripts.

The maintained suite covers Jex, Spring Boot, Quarkus, Micronaut, Helidon, Go and Rust in that order. Supply a bundle for each candidate to run the full reference. Supply fewer bundles for a focused experiment. The suite uses the same protocol and canonical order for any selection.

Run the commands below from the repository root in Bash. For the full build,
install Maven 3.9.9, HotSpot 27+35-2325, Go 1.27.5 and Rust 1.100.1.
Run the harness tests with `python3 -m unittest discover -s framework-benchmarks/tests`.

## VM setup

Use an x86-64 Linux host with working `/dev/kvm`, QEMU, Lima 2.2+, OpenSSH,
Python 3, Bash and standard archive and checksum tools. The pinned official Debian 13 genericcloud image
allocates one vCPU and 512 MiB. Lima verifies the image against the pinned
SHA-512 from the [Debian manifest](https://cloud.debian.org/images/cloud/trixie/20260712-2537/SHA512SUMS).
Setup disables swap, masks scheduled package and firmware maintenance,
installs PostgreSQL 18.7, and verifies the pinned OpenJDK archive.

```sh
tools/vm.sh create fb-debian-v1 framework-benchmarks/vm-linux.yaml
tools/vm.sh start fb-debian-v1
tools/provision-benchmark-storage.sh fb-debian-v1
curl -fL -o fb-jdk.tar.gz https://download.java.net/java/GA/jdk27/55ce5470a6294008af0057ff4626d0e5/35/GPL/openjdk-27_linux-x64_bin.tar.gz
printf '%s  %s\n' 95fc37eb3a18a27a26d5904c2d89d52bace8dafa9a078ca27f4747fbc4bf070b fb-jdk.tar.gz | sha256sum -c -
tools/vm.sh put fb-debian-v1 fb-jdk.tar.gz /var/tmp/fb-jdk.tar.gz
tools/vm.sh put fb-debian-v1 framework-benchmarks/scripts /tmp/fb-setup
tools/vm.sh exec fb-debian-v1 sudo bash /tmp/fb-setup/setup-vm.sh --protocol-v3
```

The v3 PostgreSQL profile adapts Theory A from the
[PostgreSQL 18 low-memory experiment](https://pvrlabs.xyz/java-performance/experiments/postgresql-low-memory.html)
to leave more memory for the application sharing the VM. That experiment used
a read-only workload with no colocated application. Here, PostgreSQL allows
10 connections instead of five, including one reserved superuser slot.
Both v3 and v4 use the `--protocol-v3` PostgreSQL setup flag for password-authenticated
loopback connections with TLS disabled.

For an existing disposable PostgreSQL 18 cluster, run
`prepare-postgres.sh --protocol-v3` as root in the guest and stop PostgreSQL
afterward. Historical v2 provisioning uses `setup-vm.sh --protocol-v2`.

## PostgreSQL correctness

Build and deploy the selected bundles, verify them against the disposable
database, then run the shortened preparation suite. Use fresh release and
output paths. Stop if any command fails.

```bash
vm=fb-debian-v1
release=/var/tmp/fb-v4-bundles
output="$PWD/.local-experiments/v4-reference"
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
python3 framework-benchmarks/scripts/colocated-suite.py run --protocol v4 --fail-fast \
  --vm "$vm" --guest-run-root /var/tmp/fb-v4-runs --output "$output/preparation" \
  --preparation "${args[@]}"
```

Review the build inventories, artifact hashes, correctness results and
preparation manifest before measuring.

## Benchmark execution

After reviewing preparation, run the featured benchmark with `--protocol v4`
and omit `--preparation`. Use a fresh output directory and the variables
from the suite guide in the same Bash session.

```bash
python3 framework-benchmarks/scripts/colocated-suite.py run --protocol v4 \
  --vm "$vm" --guest-run-root /var/tmp/fb-v4-runs \
  --output "$output/measurement" "${args[@]}"
```

Preparation runs each selected candidate once with shortened workload windows. The measured suite runs the full selected roster once per round for two rounds, with a fresh database and process for each run. Each run includes readiness, 10 seconds of stabilization, 30 seconds idle, 30 seconds at 5 RPS, 125 seconds of warm-up at 100 RPS and 185 seconds of sustained measurement at 100 RPS. Readiness includes application-specific database initialization and first-quote availability. The complete roster schedules 259,000 sustained requests and 88 minutes and 40 seconds of timed phases, plus readiness, reset and collection overhead.

## Regenerate the reference report

For your own runs, regenerate the report offline with `python3 framework-benchmarks/scripts/colocated-suite.py report PATH/TO/suite.json`. The report checks artifact consistency, input identity, zero workload errors, zero timeouts, zero unsent requests, memory and cleanup evidence. Keep preparation evidence separate from measured runs.

For the published reference, extract the curated v4.0 evidence and run the current offline reporter.

```bash
evidence=$(mktemp -d)
tar -xzf framework-benchmarks/evidence/v4-reference/offline-evidence.tar.gz -C "$evidence"
python3 framework-benchmarks/scripts/colocated-suite.py report "$evidence/offline-evidence/suite.json"
```

The reporter writes `report.html` and the per-round chart `featured.svg` beside the manifest. Completed two-round suites also produce `means.svg`.
It supports v2, v3, and v4 manifests. For archived datasets, use the
[original v2 evidence notes](evidence/v2-reference/README.md)
and the `benchmark-v1` tag for v1 regeneration.

## Correctness CI

The [push and pull request workflow](../.github/workflows/ci.yml) runs the
fixture, workload and harness tests and checks the Jex, Spring Boot,
Quarkus and Micronaut builds and PostgreSQL behavior. The manual
[Reference Benchmark workflow](../.github/workflows/benchmark.yml) defaults
to all seven candidates and runs the shared PostgreSQL verifier and a
shortened preparation suite. Enable its measurement input to run both
measured rounds after preparation passes. The workflow and local suite both
default to protocol v4 with persistent HTTP connections.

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

## Historical v3 runs

Use `--protocol v3` for the [v3.1 release](evidence/v3-reference/README.md).
Its measured applications are at `824505e`. To reproduce the [v3.0 release](evidence/v3-reference-20261214/README.md),
use its original application revision `f08154d`. Both releases use HotSpot
27+35-2325 with G1, `-Xms16m` and `-Xmx80m` for Java and four PostgreSQL
connections per application.

Use `--protocol v3` for both preparation and measurement when following the examples above.
