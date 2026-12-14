# Helidon comparison: two-round measurements

This opt-in comparison adds Helidon WebServer 27.0.2, Helidon Data JDBC (incubating), and HikariCP to the four v2 reference implementations. All five candidates ran in two consecutive rounds on the same Lenovo host and dedicated Debian 13 QEMU/KVM guest (one vCPU, 512 MiB, no swap), with PostgreSQL 18.7 and OpenJDK 27+35-2325. These are fresh measurements from 2026-12-03 UTC, not a mixture of the earlier [v2 reference](../v2-reference/README.md).

| Round | Stack | Ready (s) | Peak app RSS (MiB) | Min guest available (MiB) | Sustained p99 (ms) | Guest CPU idle (%) |
|---|---|---:|---:|---:|---:|---:|
| 1 | Jex + CoilBase | 4.71 | 151.29 | 197.30 | 9.10 | 65.0 |
| 1 | Quarkus + CoilBase | 5.94 | 202.95 | 143.08 | 8.70 | 64.6 |
| 1 | Spring Boot + JDBC | 10.72 | 239.33 | 110.39 | 10.10 | 63.2 |
| 1 | Micronaut Data JDBC | 7.23 | 197.45 | 150.93 | 10.77 | 61.8 |
| 1 | Helidon Data JDBC | 5.04 | 168.04 | 183.10 | 8.48 | 66.0 |
| 2 | Jex + CoilBase | 4.81 | 149.83 | 195.80 | 9.39 | 60.0 |
| 2 | Quarkus + CoilBase | 6.05 | 203.25 | 139.31 | 8.72 | 64.5 |
| 2 | Spring Boot + JDBC | 11.04 | 232.16 | 111.98 | 10.03 | 62.6 |
| 2 | Micronaut Data JDBC | 7.69 | 222.88 | 125.75 | 8.98 | 62.1 |
| 2 | Helidon Data JDBC | 5.29 | 167.41 | 176.79 | 8.35 | 66.3 |

All applications used a four-connection pool and the same synthetic replay and JVM flags (`-Xms16m -Xmx80m -XX:+UseG1GC -Duser.timezone=UTC`). Each run used 30 seconds idle, 30 seconds at 5 RPS, 125 seconds warm-up at 100 RPS, and 185 seconds of sustained measurement at 100 RPS, with eight workers and 32 pending slots. The host ran the workload and replay; latency includes SSH transport and client scheduling. See the [v2 protocol](../../protocol-v2.md) and [suite guide](../../suite-v2.md).

All ten entries passed the suite checks. Each sustained window completed all 18,500 offered requests with no errors, timeouts or unsent slots; all light and warm-up phases did likewise. Correctness verification passed for all five implementations, including concurrency, rollback, replay, restart and database outage recovery. Deployments matched between rounds, and no OOM kills or forced shutdowns were recorded.

Helidon had the lowest observed sustained p99 in both rounds and the second-lowest sampled peak application RSS, behind Jex. These are two observations under one fixed offered rate, not a maximum-throughput, long-term stability or general framework ranking. All candidates used the same host and guest sequentially; cache state could carry between runs. Helidon always ran fifth. Micronaut RSS varied notably between its two runs.

The [machine-readable measurements](measurements.json) retain unrounded phase summaries, workload configuration, versions and verification checks. The source suite manifest hash identifies the original capture. The complete raw captures, including individual request observations and per-second samples, are not included; independent reanalysis of those streams requires the original captures. The suite accepted the original raw data before this compact summary was prepared. The existing runner report labels Jex and Quarkus as Jdbi; these runs used the CoilBase stacks listed here.

For reproduction, use the opt-in `--helidon-comparison` suite with all five deployed bundles and a fresh disk-backed evidence directory, following the [suite guide](../../suite-v2.md) and the [Helidon candidate instructions](../../helidon-data-jdbc/README.md). Keep the default four-candidate suite unchanged.
