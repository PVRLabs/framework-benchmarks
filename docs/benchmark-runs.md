# Benchmark runs and experiments

This page collects reference results, historical comparisons and community
experiments. Hardware, workloads, and configuration determine which results
can be compared directly.

## Current reference — v4.0, December 23

All seven stacks completed two rounds at 100 RPS on a Debian 13 guest with
one vCPU, 512 MiB RAM, no swap and colocated PostgreSQL 18.7. All 259,000
sustained requests succeeded. [Protocol v4](../framework-benchmarks/protocol-v4.md)
uses persistent HTTP connections. The [v4.0 results](../framework-benchmarks/evidence/v4-reference/README.md)
compare both rounds with v3.1, which opened a fresh connection per request.

![Two-round means for the seven-stack v4.0 reference](../framework-benchmarks/evidence/v4-reference/means.svg)

## Historical reference — v3.1, December 19–20

Seven stacks completed 14 runs at 100 RPS with 259,000 successful sustained
requests. The Debian 13 guest had one vCPU, 512 MiB RAM, zero swap and colocated
PostgreSQL 18.7 with TLS disabled. See the
[reference results and evidence](../framework-benchmarks/evidence/v3-reference/README.md)
and [protocol](../framework-benchmarks/protocol-v3.md).

All seven applications exposed metrics without periodic scraping. Both v3.1 and
v3.0 use the same protocol v3 workload, host and VM settings.

![Two-round averages for the December 19–20 reference](../framework-benchmarks/evidence/v3-reference/means.svg)

## Historical reference — v3.0, December 14–15

The [previous seven-stack reference](../framework-benchmarks/evidence/v3-reference-20261214/README.md)
preserves the earlier versions, chart, measurements and offline archive.

## Historical reference — v2

The [v2 reference](../framework-benchmarks/evidence/v2-reference/README.md)
ran Jex, Quarkus, Spring Boot and Micronaut twice at 100 RPS. Its CPU measurements
use external guest samples. See the [v2 protocol](../framework-benchmarks/protocol-v2.md).

## Historical reference: v1

The published v1 comparison ran two rounds each of Jex, Quarkus, Spring Boot
and Micronaut on the Lenovo Linux host, using a Debian 13 QEMU/KVM guest with
one vCPU, 512 MiB RAM, no swap and colocated PostgreSQL 18.7. The workload
sustained 40 requests per second with eight workers and eight pending slots.
All eight runs completed without workload errors, timeouts, unsent requests or
OOM kills.

![Historical Debian 13 v1 results for all four stacks, with separate bars for each round.](featured-v1.svg)

- [Full v1 report](../framework-benchmarks/evidence/debian-v1/report.html)
- [Suite manifest and evidence](../framework-benchmarks/evidence/debian-v1/)
- [V1 protocol](../framework-benchmarks/protocol-v1.md) and [suite guide](../framework-benchmarks/suite-v1.md)
- [Original v1 implementation and configuration at the benchmark-v1 tag](https://github.com/PVRLabs/framework-benchmarks/tree/benchmark-v1)

Pre-release runs used historical market prices. The public v1 fixture uses
synthetic prices with the same symbols, sample count and replay cadence.
The archive omits historical prices and derived portfolio valuations, but
preserves the accepted measurements, slot observations, memory samples,
pressure counters and artifact hashes. Host identifiers and local paths
were redacted.

The subsequent v2 reference uses 100 requests per second and 32 pending slots.
Those changes matter when comparing it with v1. The [v2 reference report](../framework-benchmarks/evidence/v2-reference/README.md)
describes the recorded results and CPU instrumentation.

## Featured branch experiments

### Vert.x and three JDBC stacks

The [Vert.x experiment](https://github.com/PVRLabs/framework-benchmarks/tree/experiment-vertx)
compared Vert.x 5.2.5 and its reactive PostgreSQL client with Jex, Spring Boot
and Helidon in a separate four-stack run under protocol v4. All 148,000
sustained requests succeeded at 100 RPS on a one-vCPU, 512 MiB guest.

Vert.x recorded the lowest sustained p99 in both rounds (6.91 and 6.96 ms).
Its implementation incorporated recommendations from @franz1981 in
[issue #7](https://github.com/PVRLabs/framework-benchmarks/issues/7), including
prepared statement caching, a single event loop and pipelined database reads.
Readiness includes database initialization, where Vert.x used set-based inserts.

[Two-round means](https://github.com/PVRLabs/framework-benchmarks/blob/4ae30dcbe4cd6815c7394be27dbc56acdb7a8b2c/framework-benchmarks/evidence/vertx-v4-comparison/means.svg) · [Individual rounds](https://github.com/PVRLabs/framework-benchmarks/blob/4ae30dcbe4cd6815c7394be27dbc56acdb7a8b2c/framework-benchmarks/evidence/vertx-v4-comparison/featured.svg) · [Measurements](https://github.com/PVRLabs/framework-benchmarks/blob/4ae30dcbe4cd6815c7394be27dbc56acdb7a8b2c/framework-benchmarks/evidence/vertx-v4-comparison/measurements.csv)

### Rust, Go and Java comparison

The protocol v3 branch experiment ran Rust + Axum + SQLx, Go + net/http +
pgxpool, Jex + Jdbi, and Spring Boot + JDBC twice on a 512 MiB, one-vCPU
Debian 13 guest with colocated PostgreSQL 18.7. Protocol v3 retains the
v2 workload and measurement method and requires PostgreSQL TLS disabled
(`ssl=off`). All eight runs passed acceptance and completed 18,500 requests
each at 100 RPS with zero errors, timeouts, or unsent requests.

![Protocol v3 comparison with two-round averages for peak app RSS and per-round charts for readiness, RSS, sustained p99, and guest memory headroom.](featured-v3.svg)

The two-round mean sampled peak app RSS was **6.2 MiB** for Rust, **15.9 MiB**
for Go, **157.6 MiB** for Jex, and **226.9 MiB** for Spring Boot. Sustained p99
ranged from 7.08–7.09 ms for Rust to 9.38–9.53 ms for Spring Boot. This four-stack experiment preceded the seven-stack v3.0 reference.
[Issue #3](https://github.com/PVRLabs/framework-benchmarks/issues/3) tracks the reference integration.

[Exact experiment revision](https://github.com/PVRLabs/framework-benchmarks/tree/468699a7c7b22fe11d6296c39ada017f83ee84aa) ·
[Curated evidence](https://github.com/PVRLabs/framework-benchmarks/tree/468699a7c7b22fe11d6296c39ada017f83ee84aa/framework-benchmarks/evidence/rust-comparison)

### Helidon comparison

The [Helidon experiment branch](https://github.com/PVRLabs/framework-benchmarks/tree/experiment-helidon)
adds Helidon 27 WebServer and incubating Data JDBC with HikariCP as an opt-in
fifth candidate. All five applications ran twice on the same Lenovo Linux host
and Debian 13 guest, with one vCPU, 512 MiB RAM, no swap, PostgreSQL 18.7,
OpenJDK 27, a four-connection pool and a sustained 100 RPS workload. All ten
runs completed with zero workload errors, timeouts or unsent requests.

![Two rounds comparing readiness, sustained p99 latency and sampled peak application RSS for Jex, Quarkus, Spring Boot, Micronaut and Helidon.](helidon-comparison.svg)

Helidon reached readiness in 5.04 and 5.29 seconds. Its sustained p99 was
8.48 and 8.35 ms, the lowest observed in each round, and its sampled peak app
RSS was 168.04 and 167.41 MiB, second-lowest behind Jex. These are two
observations at one fixed offered rate; they do not establish maximum
throughput or long-term stability. Helidon ran fifth in both rounds.

The [experiment results and evidence](https://github.com/PVRLabs/framework-benchmarks/blob/experiment-helidon/framework-benchmarks/evidence/helidon-comparison/README.md)
include the method, all five candidates and limitations.

### Go comparison

All four candidates ran sequentially in two rounds of the same suite on one Debian 13 VM with one vCPU, 512 MiB RAM, no swap and colocated PostgreSQL 18.7. Each sustained 100 requests per second for 185 seconds. All eight runs completed their 18,500 scheduled requests without errors, timeouts or unsent requests.

![Go and Java readiness, peak application RSS, sustained p99 and guest memory headroom across both rounds.](go-comparison.svg)

Go reached readiness in 0.47 seconds on average and peaked at 16.04 MiB of app RSS, compared with 4.93–11.12 seconds and 154.00–228.93 MiB for the Java stacks. The latency and CPU differences were smaller. Go averaged 7.49 ms p99 versus 8.87–9.93 ms for Java. The guest spent about one-third of the sustained window outside CPU idle across all four stacks. The suite compares application stacks at a fixed load. Maximum throughput was outside its scope.

[Go experiment branch](https://github.com/PVRLabs/framework-benchmarks/tree/experiment-go) · [Curated evidence](https://github.com/PVRLabs/framework-benchmarks/tree/experiment-go/framework-benchmarks/evidence/go-comparison) · [PVR Labs write-up](https://pvrlabs.xyz/java-performance/experiments/go-comparison-512mib.html)

## Community experiments

Community results are welcome. A contribution can be linked here when it
includes enough information for readers to understand and reproduce the run:

- Contributor, date and the question being investigated.
- Protocol and workload, including any deviations from the reference.
- Host and guest environment, runtime, configuration and application versions.
- A concise result summary, acceptance status and relevant limitations.
- Links to the exact source revision, report and supporting evidence.

Share a proposed experiment in a GitHub issue or pull request. Label it as a
community experiment and keep its results distinct from the maintained
reference; inclusion does not imply that it was independently reproduced or
that its results can be ranked against runs from another environment.
