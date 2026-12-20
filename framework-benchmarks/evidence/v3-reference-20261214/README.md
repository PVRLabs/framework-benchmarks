# Historical reference v3.0

This release used protocol v3. The [v3.1 reference](../v3-reference/README.md) retains the same measurement method and updates the applications and instrumentation.

All seven Market Replay Portfolio stacks passed both rounds on December 14–15, 2026 UTC. Each of the 14 sustained windows completed all 18,500 requests at 100 RPS. The suite recorded 259,000 successful sustained requests, 175,000 warm-up requests and 2,100 light-load requests with zero workload errors, timeouts, or unsent requests. All runs recorded normal cleanup and zero guest OOM kills.

The Debian 13 QEMU/KVM guest ran on an AMD Ryzen 7 4700U Linux host with one vCPU, 512 MiB allocated RAM and zero swap. PostgreSQL 18.7 shared the guest, used password-authenticated plaintext TCP loopback. Each application capped its pool at four connections. Java used HotSpot 27+35-2325, G1 and a 16–80 MiB heap. Go 1.27.5 and Rust 1.100.1 used their default runtime settings. Both rounds used the same candidate order and a fresh database and process for each run. Readiness includes database initialization and the first quote.

![Protocol v3 reference results for seven stacks across two rounds](featured.svg)

## v3.0 two-round means

| Stack | Readiness (s) | p95 (ms) | p99 (ms) | Peak app RSS (MiB) | Min guest available (MiB) | Guest CPU non-idle (%) |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Jex + Jdbi | 4.32 | 6.16 | 8.48 | 150.58 | 191.99 | 34.90 |
| Spring Boot + JDBC | 10.47 | 6.37 | 9.65 | 230.49 | 99.56 | 38.36 |
| Quarkus + Jdbi | 5.27 | 6.39 | 8.59 | 201.12 | 144.02 | 34.62 |
| Micronaut Data JDBC | 6.45 | 6.43 | 8.67 | 218.06 | 127.68 | 34.93 |
| Helidon Data JDBC | 4.41 | 6.07 | 7.93 | 156.79 | 181.73 | 30.45 |
| Go net/http | 0.43 | 5.91 | 7.59 | 16.03 | 313.11 | 31.58 |
| Rust Axum + SQLx | 0.36 | 5.90 | 7.15 | 6.44 | 311.17 | 31.07 |

These are arithmetic means of per-run metrics. Latency percentiles use successful end-to-end client observations, including scheduling and SSH transport. Memory values are sustained-phase sampled extrema. CPU non-idle is 100 minus the idle fraction of phase-boundary guest CPU counters and includes I/O wait.

Rust and Go averaged under half a second to readiness and under 17 MiB of peak app RSS. The five Java stacks averaged 4.32–10.47 s and 150.58–230.49 MiB. The p99 means spanned 7.15–9.65 ms across all seven stacks, and guest CPU non-idle spanned 30.45–38.36%. Spring Boot had the smallest guest memory margin, reaching 99.16 MiB available in round 2.

## v3.0 per-round results

| Round | Stack | Readiness (s) | p95 (ms) | p99 (ms) | Peak app RSS (MiB) | Min guest available (MiB) | Guest CPU non-idle (%) |
| ---: | --- | ---: | ---: | ---: | ---: | ---: | ---: |
| 1 | Jex + Jdbi | 4.39 | 6.14 | 8.85 | 149.45 | 194.30 | 35.54 |
| 1 | Spring Boot + JDBC | 10.61 | 6.31 | 9.73 | 234.24 | 99.96 | 38.83 |
| 1 | Quarkus + Jdbi | 5.26 | 6.41 | 8.28 | 204.58 | 140.29 | 33.58 |
| 1 | Micronaut Data JDBC | 6.17 | 6.50 | 8.44 | 217.42 | 129.35 | 34.70 |
| 1 | Helidon Data JDBC | 4.32 | 5.92 | 7.73 | 163.08 | 170.36 | 31.22 |
| 1 | Go net/http | 0.38 | 5.95 | 7.56 | 15.96 | 311.34 | 32.09 |
| 1 | Rust Axum + SQLx | 0.36 | 5.87 | 7.20 | 6.41 | 310.42 | 32.01 |
| 2 | Jex + Jdbi | 4.24 | 6.18 | 8.11 | 151.71 | 189.69 | 34.26 |
| 2 | Spring Boot + JDBC | 10.34 | 6.44 | 9.57 | 226.73 | 99.16 | 37.89 |
| 2 | Quarkus + Jdbi | 5.27 | 6.37 | 8.90 | 197.66 | 147.75 | 35.67 |
| 2 | Micronaut Data JDBC | 6.73 | 6.37 | 8.90 | 218.70 | 126.00 | 35.16 |
| 2 | Helidon Data JDBC | 4.51 | 6.22 | 8.14 | 150.51 | 193.10 | 29.69 |
| 2 | Go net/http | 0.49 | 5.87 | 7.62 | 16.09 | 314.88 | 31.08 |
| 2 | Rust Axum + SQLx | 0.36 | 5.92 | 7.10 | 6.46 | 311.91 | 30.12 |

All sustained windows had 180–181 in-window guest samples. The sampled interval showed at most one allocation stall and 213 directly scanned reclaim pages per run. No full GC pauses appeared in the sustained JVM logs. Jex recorded 289 and 163 pauses, and Helidon recorded 44 and 195. Helidon's summed pause time increased from 70.95 to 539.28 ms while its peak RSS fell from 163.08 to 150.51 MiB. These two runs show measured variation without establishing a cause. GC counts use JVM uptime mapped to guest monotonic time using the launch record and are approximate near the phase boundaries.

The suite tests a fixed offered rate and a fixed execution order on one host. It does not establish maximum throughput or isolate framework overhead. The earlier v2 comparison used different stack versions and TLS settings. Several Java readiness measurements improved, but those changes cannot be attributed to a single dependency or transport change from these runs.

## Measured dependency versions

| Stack | HTTP framework | Persistence and connection pool | PostgreSQL client |
| --- | --- | --- | --- |
| Jex + Jdbi | Avaje Jex 3.7, Avaje HTTP 3.13 | CoilBase Core and Jex adapter 0.2.0, Jdbi 3.55.0, HikariCP 7.1.0 | pgJDBC 42.7.15 |
| Spring Boot + JDBC | Spring Boot 4.2.0, Tomcat 11.0.27 | Spring JDBC 7.1.0, HikariCP 7.1.0 | pgJDBC 42.7.14 |
| Quarkus + Jdbi | Quarkus REST 4.0.2 | CoilBase Core 0.2.0, Jdbi 3.55.0, Agroal 3.2.1 | pgJDBC 42.7.15 |
| Micronaut Data JDBC | Micronaut HTTP Server Netty 5.2.30 | Micronaut Data JDBC 5.2.5, Micronaut JDBC Hikari 7.2.1, HikariCP 7.1.0 | pgJDBC 42.7.15 |
| Helidon Data JDBC | Helidon WebServer 27.0.2 | Helidon Data JDBC 27.0.2, HikariCP 7.1.0 | pgJDBC 42.7.15 |
| Go net/http | Go standard library 1.27.5 | pgxpool 5.11.0 | pgx 5.11.0 |
| Rust Axum + SQLx | Axum 0.8.9, Tokio 1.54.1 | SQLx 0.9.1 | SQLx PostgreSQL 0.9.1 |

The [offline evidence archive](offline-evidence.tar.gz) contains each run's bundle inventory in `environment/artifacts.txt` and the native build metadata in `guest/go-build.txt` or `guest/rust-build.txt`.

## Evidence and reproduction

- [Machine-readable per-run metrics](measurements.csv) includes guest PostgreSQL PSS, dispatch/queue/HTTP p99, I/O wait, direct reclaim, allocation stalls, and GC. Reclaim and allocation deltas span the first and last sustained samples.
- [Offline evidence archive](offline-evidence.tar.gz) contains the suite manifest, report, sample streams, workload observations, launch settings, transport verification, GC logs, and bundle inventories required for offline review. It omits incidental host logs and redacts machine identifiers, private staging paths, and launch credentials.
- Source revision `f08154db177f84cd63ae63f1bf98ef6b7eea7da3` identifies the measured implementation. The [v3 protocol](../../protocol-v3.md) and [suite guide](../../suite-v3.md) describe the workload, toolchains and setup.

From the repository root, extract into a new directory and regenerate the report and chart.

```bash
evidence=$(mktemp -d)
tar -xzf framework-benchmarks/evidence/v3-reference-20261214/offline-evidence.tar.gz -C "$evidence"
python3 framework-benchmarks/scripts/colocated-suite.py report "$evidence/offline-evidence/suite.json"
```
