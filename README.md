# Framework Benchmarks

Framework Benchmarks is an extensible, cross-language project for comparing
application frameworks under realistic resource constraints. It measures readiness,
memory consumption, throughput, and latency with equivalent applications, shared
workloads, and documented environments. Correctness checks establish comparable
behavior before measurement.

## Candidate selection

Established frameworks such as Spring Boot provide mainstream reference points
alongside frameworks and runtimes chosen for their potential resource efficiency.
The maintained benchmark uses SQL-first persistence and targets a budget VPS
with 1 vCPU, 512 MiB RAM, no swap, and colocated PostgreSQL.

[StatLite](https://github.com/PVRLabs/statlite) is a lightweight, self-hosted
application monitoring tool for small servers. Running it alongside the
application and PostgreSQL on the same VPS is a stretch goal. Controlled
performance runs exclude external collectors and periodic scraping. See the
[candidate selection guide](framework-benchmarks/candidate-selection.md) for
the SQL-first rationale and optional operational experiments.

## Reference candidates

- [Jex + Jdbi](framework-benchmarks/jex-coilbase/README.md)
- [Quarkus + Jdbi](framework-benchmarks/quarkus-coilbase/README.md)
- [Spring Boot + JDBC](market-replay-portfolio/app/)
- [Micronaut Data JDBC](framework-benchmarks/micronaut-data-jdbc/README.md)
- [Helidon Data JDBC](framework-benchmarks/helidon-data-jdbc/README.md)
- [Go + net/http + pgxpool](framework-benchmarks/go-net-http/README.md)
- [Rust + Axum + SQLx](framework-benchmarks/rust-axum/README.md)

CoilBase provides application structure and persistence integration for the
Jex and Quarkus stacks. Each candidate guide identifies its HTTP, persistence
and connection-pool components. The benchmark maintainer
is also the CoilBase author. The measurements describe complete application
stacks and do not isolate framework overhead.

[Market Replay Portfolio](market-replay-portfolio/README.md) simulates an
investment portfolio service with portfolio reads and updates, valuations,
and periodic market price ingestion. These operations exercise HTTP, database
access, transactions, and background processing.

The candidates share the PostgreSQL schema, correctness contract, and public
synthetic replay. See the [v3 suite guide](framework-benchmarks/suite-v3.md)
and the [v2 suite guide](framework-benchmarks/suite-v2.md) for historical reproduction.

## Vert.x comparison — protocol v4

[Vert.x 5.2.5](framework-benchmarks/vertx/README.md) used its reactive PostgreSQL
client alongside three JDBC stacks in this comparison. Each stack completed
both rounds at 100 requests per second with persistent HTTP connections.
All 148,000 sustained requests succeeded.

![Two-round means for Vert.x, Jex, Spring Boot and Helidon showing readiness, peak app RSS, p99 latency and guest memory headroom](framework-benchmarks/evidence/vertx-v4-comparison/means.svg)

[Individual rounds](framework-benchmarks/evidence/vertx-v4-comparison/featured.svg) · [Chart data](framework-benchmarks/evidence/vertx-v4-comparison/measurements.csv)

Vert.x recorded the lowest sustained p99 in both rounds (6.91 and 6.96 ms).
Readiness includes database initialization and the first quote. Vert.x seeds
the database with set-based inserts, which affects readiness comparisons.

Thanks to @franz1981 for recommending prepared statement caching, a single
event loop for the one-vCPU guest, and pipelined database reads in
[issue #7](https://github.com/PVRLabs/framework-benchmarks/issues/7).
We incorporated all three recommendations into the Vert.x implementation.

The [earlier Vert.x comparison](framework-benchmarks/evidence/vertx-monitored-comparison/README.md)
used fresh HTTP connections and an earlier Vert.x implementation.

## Historical seven-stack reference — v3.1

The v3.1 reference incorporates community feedback on [observability parity (#5)](https://github.com/PVRLabs/framework-benchmarks/issues/5)
and [Spring Boot configuration (#6)](https://github.com/PVRLabs/framework-benchmarks/issues/6).
All seven stacks now expose application metrics. We removed unused dependencies
from the Spring Boot distribution and simplified request handling and quote polling.
Both v3.0 and v3.1 use [protocol v3](framework-benchmarks/protocol-v3.md)
with the same hardware, JVM settings, workload, resource limits and measurement method.

All seven stacks passed two rounds on a Debian 13 QEMU/KVM guest with one vCPU,
512 MiB allocated RAM and zero swap. Each shared the guest with PostgreSQL 18.7
using password-authenticated TCP loopback with TLS disabled. Java used HotSpot
27, G1 and a 16–80 MiB heap. All 14 runs sustained 100 RPS and completed all
259,000 scheduled requests with zero workload errors, timeouts, unsent requests
or OOM kills.

We verified metrics endpoints during preparation and kept instrumentation enabled
throughout measurement. No StatLite process or periodic scraping ran during timed phases.

![Reference v3.1 two-round averages for seven stacks. Panels show readiness, peak application RSS, sustained p99 and minimum guest MemAvailable.](framework-benchmarks/evidence/v3-reference/means.svg)

Go and Rust averaged under half a second to readiness and under 17 MiB of
sampled peak app RSS. The five Java stacks averaged 4.46–9.99 seconds
and 151.03–224.72 MiB. Across all stacks, two-round mean sustained p99
ranged from 6.97 to 9.25 ms. Readiness includes database initialization and
first quote, and latency includes client scheduling and SSH transport.

Compared with [v3.0](framework-benchmarks/evidence/v3-reference-20261214/README.md),
**Spring Boot’s mean peak RSS fell 5.9%**, from 230.49 to 216.92 MiB.
Jex had the lowest Java peak RSS with CoilBase monitoring enabled.
Its mean peak stayed close to v3.0 (150.58 to 151.03 MiB), as did p99
(8.48 to 8.45 ms). Application, dependency and instrumentation changes
shipped together, so the comparison cannot isolate their individual costs.

See the [v3.1 reference measurements](framework-benchmarks/evidence/v3-reference/README.md)
for both rounds, the two-round means, and offline reproduction. The
[v2 reference](framework-benchmarks/evidence/v2-reference/README.md) remains
available with its original stack versions and measurement method.

### Try your own JVM settings

Fork the repository, customize the JVM settings, and run the same benchmark
protocol. Share your configuration and results in a GitHub issue or pull request.

[Fork this repository](https://github.com/PVRLabs/framework-benchmarks/fork) ·
[Run locally](framework-benchmarks/custom-runs.md#run-locally) ·
[Run with GitHub Actions](framework-benchmarks/custom-runs.md#run-with-github-actions)

### Historical benchmarks and reporting

See the [v2 reference report](framework-benchmarks/evidence/v2-reference/README.md),
[measurements and provenance](framework-benchmarks/evidence/v2-reference/measurements.json),
and [v2 protocol](framework-benchmarks/protocol-v2.md). The original dataset
used external guest CPU samples; it predates the current runner’s phase-boundary
CPU counters. The [published v1 report](framework-benchmarks/evidence/debian-v1/report.html)
and [v1 protocol](framework-benchmarks/protocol-v1.md) remain available; reproduce
v1 with the `benchmark-v1` tagged checkout.

Suite completion and the offline `report` command produce a detailed report and,
for complete measurement suites, a chart beside `suite.json`. Review results
before promotion.

Each target is one evolving implementation. Historical results stay tied to
the exact component versions and configuration used.

### Why AOT is not featured

Featured HotSpot results prioritize conventional deployments, reproducibility
and low maintenance overhead. Framework AOT and JDK AOT caches can deliver
meaningful runtime improvements, as the [PetClinic AOT experiment](https://github.com/ejboy/coilbase-petclinic/blob/main/docs/aot-experiment.md)
shows. They also add build and training workflows, deployment validation and
cache compatibility requirements. We aim to represent practical, maintainable
application deployments, and may evaluate AOT or Native Image separately as
optional optimization studies.

The pre-release runs used historical market prices. The v1 suite uses
synthetic prices with the same symbols, sample count, and replay cadence.
The pre-release archive omits historical prices and derived valuations from the
post-load portfolio snapshots. The accepted performance measurements are
unchanged. The featured Debian results use the public fixture.

The archived evidence retains slot observations, memory samples, pressure
counters, and artifact hashes. Host identifiers and local paths were redacted,
and infrastructure captures unrelated to report regeneration were omitted.

## Building and verifying

From the repository root on x86-64 Linux, use HotSpot 27+35-2325,
Maven 3.9.9, Go 1.27.5 and Rust 1.100.1 to build the measured distributions.

```bash
mkdir -p work
work=$(mktemp -d "$PWD/work/v3-build.XXXXXX")
export GOTOOLCHAIN=go1.27.5 RUSTUP_TOOLCHAIN=1.100.1
bash framework-benchmarks/scripts/build-v3-bundles.sh "$work/bundles" \
  jex-coilbase spring-boot quarkus-coilbase micronaut-data-jdbc \
  helidon-data-jdbc go-net-http rust-axum
python3 -m unittest discover -s framework-benchmarks/tests
```

### Correctness CI

The [push and pull request workflow](.github/workflows/ci.yml) runs the
fixture, workload and harness tests and checks the Jex, Spring Boot,
Quarkus and Micronaut builds and PostgreSQL behavior. The manual
[Protocol v3 Benchmark workflow](.github/workflows/benchmark.yml) defaults
to all seven candidates and runs the shared PostgreSQL verifier and a
shortened preparation suite. Enable its measurement input to run both
measured rounds after preparation passes.

### VM setup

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
Protocol v3 disables PostgreSQL TLS for password-authenticated loopback connections. See the [v3 protocol](framework-benchmarks/protocol-v3.md).

### PostgreSQL correctness for the historical v3 reference

The preparation and execution steps below reproduce the seven-stack v3.1
reference with fresh HTTP connections. The four-stack Vert.x comparison
above used protocol v4 with persistent HTTP connections.

Follow the [v3 suite guide](framework-benchmarks/suite-v3.md) to deploy the
seven bundles, run `verify-v3-candidates.sh` against the disposable guest
database, and complete the shortened preparation suite.

### Historical v3 benchmark execution

Run the measurement in a fresh output directory with `--preparation` omitted.
The full suite runs each candidate twice at 100 RPS during sustained
measurement. Use the [JVM settings guide](framework-benchmarks/custom-runs.md)
for custom comparisons.

### Regenerate the historical v3.1 reference report

Extract the curated v3.1 evidence and run the current offline reporter.

```bash
evidence=$(mktemp -d)
tar -xzf framework-benchmarks/evidence/v3-reference/offline-evidence.tar.gz -C "$evidence"
python3 framework-benchmarks/scripts/colocated-suite.py report "$evidence/offline-evidence/suite.json"
```

The reporter writes `report.html` and the per-round chart `featured.svg` beside the manifest. Completed two-round suites also produce `means.svg`.
It supports current v2 and v3 manifests. For archived datasets, use the
[original v2 evidence notes](framework-benchmarks/evidence/v2-reference/README.md)
and the `benchmark-v1` tag for v1 regeneration.

## Published runs and experiments

See [benchmark runs and experiments](docs/benchmark-runs.md) for the historical
v1 comparison and guidance for sharing community experiments.

## Future comparisons

See the [branch strategy for benchmark experiments](framework-benchmarks/branch-strategy.md)
for how we develop and publish new comparisons. Further framework, runtime and
language comparisons can be developed in experiment branches.
