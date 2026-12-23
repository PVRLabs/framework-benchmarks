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
synthetic replay. See [protocol v4](framework-benchmarks/protocol-v4.md) for the
featured benchmark and the [suite guide](framework-benchmarks/suite.md) for setup.

## Featured benchmark — v4.0

The v4.0 reference retains the [v3.1](framework-benchmarks/evidence/v3-reference/README.md) application versions, workload and resource limits.

[Protocol v4](framework-benchmarks/protocol-v4.md) incorporates feedback from
@franz1981 in [issue #7](https://github.com/PVRLabs/framework-benchmarks/issues/7),
which led to the adoption of persistent HTTP connections across all seven
benchmark candidates.

All seven stacks passed two rounds on a Debian 13 QEMU/KVM guest with one vCPU, 512 MiB allocated RAM, no swap and colocated PostgreSQL 18.7. All 14 sustained windows completed 18,500 requests at 100 RPS: 259,000 successful requests with no errors, timeouts, unsent requests or recorded OOM kills. Instrumentation remained enabled without periodic scraping during timed phases.

![Reference v4.0 two-round averages for seven stacks. Panels show readiness, peak application RSS, sustained p99 and minimum guest MemAvailable.](framework-benchmarks/evidence/v4-reference/means.svg)

Go and Rust averaged under half a second to readiness and under 17 MiB sampled peak app RSS. The five Java stacks averaged 4.40–9.93 seconds and 153–222 MiB. Two-round mean sustained p99 ranged from 6.20 to 8.22 ms. Readiness includes database initialization and the first quote; latency includes client scheduling and SSH transport.

Compared with v3.1, mean guest non-idle CPU and p99 were lower for all seven stacks; app RSS changes were mixed. These are separate fixed-load runs with different HTTP connection behavior, so they do not isolate the cause or establish maximum throughput. See the [v4.0 reference measurements](framework-benchmarks/evidence/v4-reference/README.md) for both rounds, connection reuse and offline reproduction.

### Why AOT is not featured

Featured HotSpot results prioritize conventional deployments, reproducibility
and low maintenance overhead. Framework AOT and JDK AOT caches can deliver
meaningful runtime improvements, as the [PetClinic AOT experiment](https://github.com/ejboy/coilbase-petclinic/blob/main/docs/aot-experiment.md)
shows. They also add build and training workflows, deployment validation and
cache compatibility requirements. We aim to represent practical, maintainable
application deployments, and may evaluate AOT or Native Image separately as
optional optimization studies.

## Run or reproduce the benchmark

- [Run locally](framework-benchmarks/suite.md) on Linux with KVM. The guide covers VM setup, correctness checks, preparation and both measured rounds.
- [Run on GitHub Actions](framework-benchmarks/custom-runs.md#run-with-github-actions) in your fork. Enable **measure** to run both rounds after preparation.
- [Regenerate the report and charts](framework-benchmarks/suite.md#regenerate-the-reference-report) from archived evidence without running a VM.

To compare JVM settings, [fork the repository](https://github.com/PVRLabs/framework-benchmarks/fork) and follow the [custom runs guide](framework-benchmarks/custom-runs.md).

## Published runs and experiments

See [benchmark runs and experiments](docs/benchmark-runs.md) for the current
reference, historical results, branch comparisons including Vert.x, and
guidance for sharing community experiments.

## Future comparisons

See the [branch strategy for benchmark experiments](framework-benchmarks/branch-strategy.md)
for how we develop and publish new comparisons. Further framework, runtime and
language comparisons can be developed in experiment branches.
