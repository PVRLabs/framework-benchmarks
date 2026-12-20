# Reference v3.1 · Protocol v3

All seven Market Replay Portfolio stacks passed both rounds on December 19–20, 2026 UTC. Each of the 14 sustained windows completed all 18,500 requests at 100 RPS. The suite recorded 259,000 successful sustained requests, 175,000 warm-up requests and 2,100 light-load requests with zero workload errors, timeouts, or unsent requests. All runs recorded normal cleanup and zero guest OOM kills.

The Debian 13 QEMU/KVM guest ran on an AMD Ryzen 7 4700U Linux host with one vCPU, 512 MiB allocated RAM and zero swap. PostgreSQL 18.7 shared the guest and used password-authenticated plaintext TCP loopback. Each application capped its pool at four connections. Each run used 10 seconds of stabilization, 30 seconds idle, 30 seconds at 5 RPS, 125 seconds of warm-up and 185 seconds of sustained traffic at 100 RPS. Java used HotSpot 27+35-2325, G1 and a 16–80 MiB heap. Go 1.27.5 and Rust 1.100.1 used their default runtime settings. Both rounds used the same candidate order and a fresh database and process for each run. Readiness includes database initialization and the first quote.

## What changed since [v3.0](../v3-reference-20261214/README.md)

Community feedback on [observability parity (#5)](https://github.com/PVRLabs/framework-benchmarks/issues/5)
and [Spring Boot configuration (#6)](https://github.com/PVRLabs/framework-benchmarks/issues/6)
guided the update. The hardware, VM budget, JVM configuration, workload,
candidate order and measurement methodology stayed the same.

- All five Java applications reuse their quote polling request. Clean builds
  prevent stale libraries from entering the distributions. All use pgJDBC 42.7.15.
- Spring Boot moved from 4.2.0 to 4.2.1. Its extracted PostgreSQL build uses
  Jackson 3 for MVC and quote parsing and omits Jackson 2 databind, H2,
  MariaDB and WebSocket support. The library count fell from 66 to 57.
  JSON routes declare their media types. Unused form and multipart processing
  are disabled. We kept standard MVC serialization and the shared G1 settings.
- Jex and Quarkus moved from CoilBase 0.2.0 to 0.2.1. Jex enables built-in
  request monitoring and database health checks. Quarkus exposes Micrometer
  metrics. Helidon uses its native exporter.

All seven implementations expose application metrics. Instrumentation stayed enabled during measurement. We verified endpoints during preparation and ran neither StatLite nor periodic scrapes during the timed phases.

Jex, Go and Rust expose `/statlite/metrics`. Spring Boot exposes `/actuator/prometheus`, Quarkus `/q/metrics`, Micronaut `/prometheus` and Helidon `/observe/metrics`. Spring Boot already had Actuator and Micrometer enabled in the earlier reference.

![Two-round means for readiness, peak RSS, p99 and available guest memory](means.svg)

## v3.1 two-round means

| Stack | Readiness (s) | p95 (ms) | p99 (ms) | Peak app RSS (MiB) | Min guest available (MiB) | Guest CPU non-idle (%) |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Jex + Jdbi | 4.46 | 6.22 | 8.45 | 151.03 | 183.84 | 34.40 |
| Spring Boot + JDBC | 9.99 | 6.33 | 9.25 | 216.92 | 119.13 | 36.11 |
| Quarkus + Jdbi | 5.85 | 6.51 | 8.75 | 211.47 | 124.07 | 35.53 |
| Micronaut Data JDBC | 7.39 | 6.55 | 9.17 | 224.72 | 111.64 | 38.84 |
| Helidon Data JDBC | 4.98 | 6.08 | 8.30 | 177.83 | 159.81 | 32.55 |
| Go net/http | 0.47 | 5.86 | 7.52 | 15.99 | 310.09 | 30.00 |
| Rust Axum + SQLx | 0.37 | 5.86 | 6.97 | 6.49 | 311.56 | 32.65 |

These are arithmetic means of per-run metrics. Latency percentiles use successful end-to-end client observations, including scheduling and SSH transport. Memory values are sustained-phase sampled extrema. CPU non-idle is 100 minus the idle fraction of phase-boundary guest CPU counters and includes I/O wait.

Jex had the lowest mean Java peak RSS, followed by Helidon, Quarkus, Spring Boot and Micronaut. Go and Rust averaged under 17 MiB. Micronaut had the smallest guest margin, reaching 106.98 MiB available in round 2.

## Changes from v3.0 to v3.1

Each cell shows v3.0 → v3.1. Values are two-round means under protocol v3. Differences use unrounded measurements.

| Stack | Peak app RSS (MiB) | Guest non-idle (%) | p99 (ms) | Min available (MiB) |
| --- | ---: | ---: | ---: | ---: |
| Jex + Jdbi | 150.58 → 151.03 | 34.90 → 34.40 | 8.48 → 8.45 | 191.99 → 183.84 |
| Spring Boot + JDBC | 230.49 → 216.92 | 38.36 → 36.11 | 9.65 → 9.25 | 99.56 → 119.13 |
| Quarkus + Jdbi | 201.12 → 211.47 | 34.62 → 35.53 | 8.59 → 8.75 | 144.02 → 124.07 |
| Micronaut Data JDBC | 218.06 → 224.72 | 34.93 → 38.84 | 8.67 → 9.17 | 127.68 → 111.64 |
| Helidon Data JDBC | 156.79 → 177.83 | 30.45 → 32.55 | 7.93 → 8.30 | 181.73 → 159.81 |
| Go net/http | 16.03 → 15.99 | 31.58 → 30.00 | 7.59 → 7.52 | 313.11 → 310.09 |
| Rust Axum + SQLx | 6.44 → 6.49 | 31.07 → 32.65 | 7.15 → 6.97 | 311.17 → 311.56 |

Spring Boot’s mean peak RSS fell 5.9%. Both new peaks were below both v3.0 peaks.
Its mean minimum guest headroom increased by 19.6 MiB. Jex stayed close to its
previous mean peak RSS and p99 with CoilBase monitoring enabled. Its 0.45 MiB
increase in mean peak RSS was smaller than the 8.74 MiB difference between
its v3.1 rounds. Helidon had the largest increase in mean peak RSS (21.03 MiB).
Two rounds give limited evidence about variability. The combined changes prevent
attributing these differences to dependency cleanup or instrumentation alone.

## v3.1 per-round results

![Individual rounds for each stack](featured.svg)

| Round | Stack | Readiness (s) | p95 (ms) | p99 (ms) | Peak app RSS (MiB) | Min guest available (MiB) | Guest CPU non-idle (%) |
| ---: | --- | ---: | ---: | ---: | ---: | ---: | ---: |
| 1 | Jex + Jdbi | 4.44 | 6.29 | 8.36 | 155.40 | 187.41 | 34.76 |
| 1 | Spring Boot + JDBC | 9.81 | 6.30 | 9.43 | 215.89 | 124.36 | 38.62 |
| 1 | Quarkus + Jdbi | 5.75 | 6.52 | 8.52 | 213.61 | 124.04 | 33.84 |
| 1 | Micronaut Data JDBC | 7.32 | 6.51 | 8.79 | 223.05 | 116.30 | 39.16 |
| 1 | Helidon Data JDBC | 5.11 | 6.14 | 8.71 | 172.86 | 168.70 | 31.53 |
| 1 | Go net/http | 0.47 | 6.02 | 7.41 | 16.14 | 311.14 | 28.35 |
| 1 | Rust Axum + SQLx | 0.36 | 5.90 | 6.91 | 6.51 | 313.65 | 30.71 |
| 2 | Jex + Jdbi | 4.48 | 6.14 | 8.54 | 146.66 | 180.27 | 34.03 |
| 2 | Spring Boot + JDBC | 10.17 | 6.36 | 9.06 | 217.95 | 113.91 | 33.60 |
| 2 | Quarkus + Jdbi | 5.94 | 6.51 | 8.99 | 209.34 | 124.09 | 37.22 |
| 2 | Micronaut Data JDBC | 7.47 | 6.59 | 9.55 | 226.40 | 106.98 | 38.52 |
| 2 | Helidon Data JDBC | 4.85 | 6.03 | 7.90 | 182.80 | 150.93 | 33.57 |
| 2 | Go net/http | 0.47 | 5.71 | 7.63 | 15.84 | 309.04 | 31.65 |
| 2 | Rust Axum + SQLx | 0.37 | 5.82 | 7.03 | 6.46 | 309.48 | 34.59 |

Each sustained window included 180–181 samples. Guest counters recorded 17 allocation stalls and 1,604 directly scanned pages during the second Jex window, compared with one stall and 140 pages in its first. These counters cover the entire guest. No full GC pauses appeared in sustained JVM logs. Helidon recorded 273 and 46 pauses totaling 703.19 and 88.64 ms respectively. Its p99 moved from 8.71 to 7.90 ms. Two rounds cannot establish causality. GC counts use launch time to approximate JVM uptime at phase boundaries.

The suite tests a fixed offered rate and a fixed execution order on one host. It does not establish maximum throughput or isolate framework overhead. The earlier v2 comparison used different stack versions and TLS settings. Several Java readiness measurements improved, but those changes cannot be attributed to a single dependency or transport change from these runs.

## v3.1 measured dependency versions

| Stack | HTTP framework | Persistence and connection pool | PostgreSQL client |
| --- | --- | --- | --- |
| Jex + Jdbi | Avaje Jex 3.7, Avaje HTTP 3.13 | CoilBase Core and Jex adapter 0.2.1, Jdbi 3.55.0, HikariCP 7.1.0 | pgJDBC 42.7.15 |
| Spring Boot + JDBC | Spring Boot 4.2.1, Tomcat 11.0.30 | Spring JDBC 7.1.1, HikariCP 7.1.0 | pgJDBC 42.7.15 |
| Quarkus + Jdbi | Quarkus REST 4.0.2 | CoilBase Core 0.2.1, Jdbi 3.55.0, Agroal 3.2.1 | pgJDBC 42.7.15 |
| Micronaut Data JDBC | Micronaut HTTP Server Netty 5.2.30 | Micronaut Data JDBC 5.2.5, Micronaut JDBC Hikari 7.2.1, HikariCP 7.1.0 | pgJDBC 42.7.15 |
| Helidon Data JDBC | Helidon WebServer 27.0.2 | Helidon Data JDBC 27.0.2, HikariCP 7.1.0 | pgJDBC 42.7.15 |
| Go net/http | Go standard library 1.27.5 | pgxpool 5.11.0 | pgx 5.11.0 |
| Rust Axum + SQLx | Axum 0.8.9, Tokio 1.54.1 | SQLx 0.9.1 | SQLx PostgreSQL 0.9.1 |

The [offline evidence archive](offline-evidence.tar.gz) contains each run's bundle inventory in `environment/artifacts.txt` and the native build metadata in `guest/go-build.txt` or `guest/rust-build.txt`.

## Evidence and reproduction

- [Machine-readable per-run metrics](measurements.csv) includes guest PostgreSQL PSS, dispatch/queue/HTTP p99, I/O wait, direct reclaim, allocation stalls, and GC. Reclaim and allocation deltas span the first and last sustained samples.
- [Offline evidence archive](offline-evidence.tar.gz) contains the suite manifest, report, sample streams, workload observations, launch settings, transport verification, GC logs, and bundle inventories required for offline review. It omits incidental host logs and redacts machine identifiers, private staging paths, and launch credentials.
- Source revision `824505e631dd7e0b8da9d69e36769530d4d8a0d0` identifies the measured implementation. The [v3 protocol](../../protocol-v3.md) and [suite guide](../../suite-v3.md) describe the workload, toolchains and setup.

The curated manifest labels this release with `reference_release`. The protocol identifier remains `v3`. From the current repository root, extract into a new directory and regenerate the report, two-round chart (`means.svg`) and per-round chart (`featured.svg`).

```bash
evidence=$(mktemp -d)
tar -xzf framework-benchmarks/evidence/v3-reference/offline-evidence.tar.gz -C "$evidence"
python3 framework-benchmarks/scripts/colocated-suite.py report "$evidence/offline-evidence/suite.json"
```
