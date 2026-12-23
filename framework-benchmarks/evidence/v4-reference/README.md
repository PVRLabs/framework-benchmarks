# Reference v4.0 · Protocol v4

All seven Market Replay Portfolio stacks passed two rounds on December 23, 2026. All 14 sustained windows delivered 18,500 of 18,500 requests at 100 RPS: 259,000 successful requests with no errors, timeouts or unsent requests. No guest OOM kills or forced application shutdowns were recorded.

The Debian 13 QEMU/KVM guest ran on a Linux AMD Ryzen 7 4700U host with one vCPU, 512 MiB allocated RAM and no swap. PostgreSQL 18.7 shared the guest and used password-authenticated plaintext loopback. Each application capped its pool at four connections. Each run used a fresh database and application, 10 seconds stabilization, 30 seconds idle, 30 seconds at 5 RPS, 125 seconds warm-up and 185 seconds at 100 RPS. Both rounds used the same candidate order. Java used HotSpot 27+35-2325 with G1 and a 16–80 MiB heap; Go 1.27.5 and Rust 1.100.1 used their default runtime settings. Metrics instrumentation was enabled, without periodic scraping during timed phases. Readiness includes database initialization and first quote.

Protocol v4 retains the [v3.1](../v3-reference/README.md) versions, workload and environment, but uses persistent HTTP connections instead of a fresh connection per request. See the [protocol](../../protocol-v4.md) for details. Two separate fixed-load rounds do not isolate a causal effect or establish maximum throughput.

![Two-round means for readiness, peak RSS, p99 and available guest memory](means.svg)

## Two-round means

| Stack | Readiness (s) | p95 (ms) | p99 (ms) | Peak app RSS (MiB) | Min guest available (MiB) | Guest CPU non-idle (%) |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Jex + Jdbi | 4.40 | 5.76 | 8.05 | 153.29 | 189.62 | 27.10 |
| Spring Boot + JDBC | 9.93 | 5.71 | 8.21 | 222.41 | 110.87 | 29.21 |
| Quarkus + Jdbi | 5.92 | 5.78 | 8.22 | 206.13 | 133.37 | 27.08 |
| Micronaut Data JDBC | 7.17 | 5.99 | 8.11 | 217.57 | 122.74 | 29.00 |
| Helidon Data JDBC | 4.92 | 5.64 | 7.04 | 183.79 | 157.57 | 23.79 |
| Go net/http | 0.46 | 5.47 | 6.50 | 16.25 | 309.67 | 23.53 |
| Rust Axum + SQLx | 0.36 | 5.33 | 6.20 | 6.56 | 315.85 | 22.27 |

These are arithmetic means of per-run metrics, not pooled percentiles. Latency includes client scheduling, queueing and SSH transport. RSS and guest available memory are sampled phase extrema. CPU non-idle includes I/O wait and guest work from PostgreSQL, transport and sampling. The guest sampler shares the application vCPU.

Compared with v3.1, two-round mean p99 and guest non-idle CPU were lower for all seven stacks; RSS changes were mixed. Go and Rust averaged less than 17 MiB peak app RSS; the Java applications averaged 153–222 MiB. The versions and methodology are similar, but the protocol and measurement dates differ and two runs provide limited evidence of variation.

## Comparison with v3.1

Two-round means from separate fixed-load runs. CPU non-idle includes I/O wait.

| Stack | p99 v3.1 → v4.0 (ms) | Guest CPU non-idle v3.1 → v4.0 (%) | Peak app RSS v3.1 → v4.0 (MiB) |
| --- | ---: | ---: | ---: |
| Jex + Jdbi | 8.45 → 8.05 | 34.40 → 27.10 | 151.03 → 153.29 |
| Spring Boot + JDBC | 9.25 → 8.21 | 36.11 → 29.21 | 216.92 → 222.41 |
| Quarkus + Jdbi | 8.75 → 8.22 | 35.53 → 27.08 | 211.47 → 206.13 |
| Micronaut Data JDBC | 9.17 → 8.11 | 38.84 → 29.00 | 224.72 → 217.57 |
| Helidon Data JDBC | 8.30 → 7.04 | 32.55 → 23.79 | 177.83 → 183.79 |
| Go net/http | 7.52 → 6.50 | 30.00 → 23.53 | 15.99 → 16.25 |
| Rust Axum + SQLx | 6.97 → 6.20 | 32.65 → 22.27 | 6.49 → 6.56 |

## Individual rounds

![Individual rounds for each stack](featured.svg)

| Round | Stack | Readiness (s) | p95 (ms) | p99 (ms) | Peak app RSS (MiB) | Min guest available (MiB) | Guest CPU non-idle (%) | HTTP connections |
| ---: | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| 1 | Jex + Jdbi | 4.35 | 5.76 | 7.99 | 151.51 | 191.77 | 28.27 | 8 |
| 1 | Spring Boot + JDBC | 9.97 | 5.64 | 8.24 | 219.14 | 115.60 | 28.58 | 192 |
| 1 | Quarkus + Jdbi | 5.89 | 5.81 | 8.48 | 202.58 | 136.56 | 27.42 | 8 |
| 1 | Micronaut Data JDBC | 7.03 | 5.97 | 8.20 | 214.67 | 130.68 | 29.15 | 8 |
| 1 | Helidon Data JDBC | 4.77 | 5.68 | 6.94 | 186.84 | 158.96 | 21.98 | 8 |
| 1 | Go net/http | 0.47 | 5.51 | 6.42 | 16.24 | 312.61 | 25.84 | 8 |
| 1 | Rust Axum + SQLx | 0.36 | 5.30 | 5.99 | 6.57 | 321.45 | 23.89 | 8 |
| 2 | Jex + Jdbi | 4.44 | 5.76 | 8.12 | 155.07 | 187.48 | 25.93 | 8 |
| 2 | Spring Boot + JDBC | 9.88 | 5.79 | 8.17 | 225.69 | 106.14 | 29.84 | 192 |
| 2 | Quarkus + Jdbi | 5.94 | 5.75 | 7.97 | 209.67 | 130.18 | 26.74 | 8 |
| 2 | Micronaut Data JDBC | 7.31 | 6.00 | 8.03 | 220.47 | 114.80 | 28.85 | 8 |
| 2 | Helidon Data JDBC | 5.06 | 5.60 | 7.15 | 180.73 | 156.18 | 25.61 | 8 |
| 2 | Go net/http | 0.46 | 5.44 | 6.58 | 16.27 | 306.73 | 21.22 | 8 |
| 2 | Rust Axum + SQLx | 0.35 | 5.37 | 6.41 | 6.55 | 310.26 | 20.64 | 8 |

Each sustained window used eight workers. Six candidates opened eight connections and reused them for 18,492 requests (99.96%). Spring Boot opened 192 and reused 18,308 (98.96%) in each round. This is consistent with the [Tomcat 11 connector](https://tomcat.apache.org/tomcat-11.0-doc/config/http.html) default of 100 requests per connection; the driver reconnected and all requests succeeded.

## Evidence and reproduction

- [Per-run metrics](measurements.csv) include connection reuse, PostgreSQL PSS and dispatch p99.
- [Offline evidence](offline-evidence.tar.gz) contains the suite manifest, phase observations, sampled memory, GC logs, runtime configuration and bundle inventories needed to regenerate the report. It omits incidental host logs and redacts machine identifiers, private staging paths and launch credentials.
- The measured source snapshot was based on `4c9c142` plus the recorded integration changes; its files match commit `a0adb31`. The [suite guide](../../suite-v3.md) describes setup and reproduction.

From the repository root, regenerate the report and both charts:

```bash
evidence=$(mktemp -d)
tar -xzf framework-benchmarks/evidence/v4-reference/offline-evidence.tar.gz -C "$evidence"
python3 framework-benchmarks/scripts/colocated-suite.py report "$evidence/offline-evidence/suite.json"
```

The generated report's description “Two sequential rounds per candidate” is imprecise: the suite ran the complete candidate roster in order for round one, then repeated that order for round two. The manifest and table above preserve the actual order.
