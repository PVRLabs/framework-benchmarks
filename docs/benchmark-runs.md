# Benchmark runs and experiments

This page collects reference results, historical comparisons and community
experiments. The [v2 reference benchmark](../README.md#historical-benchmark---v2-java-reference-comparison)
is the current maintained comparison. Runs on different hardware, with different
workloads or with different configurations are not directly comparable.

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

The current v2 reference uses 100 requests per second and 32 pending slots.
Those changes matter when comparing it with v1. The [v2 reference report](../framework-benchmarks/evidence/v2-reference/README.md)
describes the recorded results and CPU instrumentation.

## Featured branch experiments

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
include the method, all five candidates and limitations. The maintained default
v2 comparison remains the four reference stacks.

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
