# Framework Benchmarks

Framework Benchmarks is an extensible, cross-language project for comparing
application frameworks under realistic resource constraints. It measures readiness,
memory consumption, throughput, and latency with equivalent applications, shared
workloads, and documented environments. Correctness checks establish comparable
behavior before measurement.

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

## Featured benchmark — v3

All seven stacks passed two rounds on a Debian 13 QEMU/KVM guest with one vCPU,
512 MiB allocated RAM and zero swap. Each shared the guest with PostgreSQL 18.7
using password-authenticated TCP loopback with TLS disabled. Java used HotSpot
27, G1 and a 16–80 MiB heap. All 14 runs sustained 100 RPS and completed all
259,000 scheduled requests with zero workload errors, timeouts, unsent requests
or OOM kills.

![Protocol v3 results for seven stacks across both rounds. Panels show readiness, peak application RSS, sustained p99 and minimum guest MemAvailable.](framework-benchmarks/evidence/v3-reference/featured.svg)

Go and Rust averaged under half a second to readiness and under 17 MiB of
sampled peak app RSS. The five Java stacks averaged 4.32–10.47 seconds
and 150.58–230.49 MiB. Across all stacks, two-round mean sustained p99
ranged from 7.15 to 9.65 ms. Readiness includes database initialization and
first quote, and latency includes client scheduling and SSH transport.

See the [v3 reference measurements](framework-benchmarks/evidence/v3-reference/README.md)
for both rounds, the two-round means, and offline reproduction. The
[v2 reference](framework-benchmarks/evidence/v2-reference/README.md) remains
available with its original stack versions and measurement method.

### Try your own JVM settings

Fork the repository, customize the JVM settings, and run the same benchmark
protocol. Share your configuration and results in a GitHub issue or pull request.

[Fork this repository](https://github.com/PVRLabs/framework-benchmarks/fork) ·
[Run locally](framework-benchmarks/custom-runs.md#run-locally) ·
[Run with GitHub Actions](framework-benchmarks/custom-runs.md#run-with-github-actions)

### Why CoilBase instead of Hibernate in Quarkus?

Spring Boot + Spring JDBC is the reference implementation. This benchmark
compares lightweight, SQL-first applications with equivalent functionality.
Quarkus REST handles HTTP, Quarkus supplies JDBC connectivity, and Agroal
manages the connection pool. The Quarkus target uses only `coilbase-core`
from CoilBase, with Jdbi for SQL access and explicit transaction management.
Neither `coilbase-jex` nor Avaje Jex is part of this target.

In the earlier [Hibernate isolation experiment](https://pvrlabs.xyz/java-performance/experiments/jpa-memory-experiment-revisited.html),
the same demo app used either Jdbi or direct Hibernate without Spring Data JPA.
Under the mixed workload, the Jdbi implementation used about 55–58 MiB less
process RSS (95.2–96.4 MiB versus 151.8–153.6 MiB). That is an application-level
difference, not an isolated measurement of Hibernate's library overhead. It
motivates keeping Hibernate ORM outside the current SQL-first comparison.

Readers interested in Hibernate or another persistence approach are welcome to
reproduce the benchmark and submit a proposal or PR with supporting measurements.
Additions should answer a specific comparison question.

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

### PostgreSQL correctness

Follow the [v3 suite guide](framework-benchmarks/suite-v3.md) to deploy the
seven bundles, run `verify-v3-candidates.sh` against the disposable guest
database, and complete the shortened preparation suite.

### Benchmark execution

Run the measurement in a fresh output directory with `--preparation` omitted.
The full suite runs each candidate twice at 100 RPS during sustained
measurement. Use the [JVM settings guide](framework-benchmarks/custom-runs.md)
for custom comparisons.

### Regenerate the reference report

Extract the curated v3 evidence and run the current offline reporter.

```bash
evidence=$(mktemp -d)
tar -xzf framework-benchmarks/evidence/v3-reference/offline-evidence.tar.gz -C "$evidence"
python3 framework-benchmarks/scripts/colocated-suite.py report "$evidence/offline-evidence/suite.json"
```

The reporter writes `report.html` and `featured.svg` beside the manifest.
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
