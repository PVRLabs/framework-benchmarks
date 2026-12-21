# Monitored Vert.x comparison: Linux results

On 2026-12-21, all eight runs in the [protocol v3 suite](../../suite-v3.md) completed and passed suite compatibility checks. Each sustained window delivered 18,500 of 18,500 requests at 100 requests/s, for 148,000 in total, with no errors, timeouts or unsent requests. The light and warm-up phases also delivered every request without loss. The largest sustained dispatch p99 was 0.49 ms. There were no recorded OOM kills or forced application shutdowns.

The four stacks ran sequentially twice on a Debian 13 QEMU/KVM guest: one vCPU, 512 MiB allocated, no swap, PostgreSQL 18.7, and OpenJDK 27+35-2325 with explicit G1 and a 16–80 MiB heap. Each run used a fresh database and application, 1,000 users, a four-connection cap, and the same replay and workload. Instrumentation was enabled without periodic metrics scraping during the timed phases. Readiness includes fresh database initialization and first-quote availability; it is not a framework-only startup measurement.

| Stack | Round | Ready (s) | Idle peak RSS (MiB) | Sustained peak RSS (MiB) | App CPU (%) | Guest busy CPU (%) | DB PSS (MiB) | Min available (MiB) | p95 / p99 (ms) |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Jex + CoilBase | 1 | 4.42 | 132.8 | 144.8 | 12.7 | 32.9 | 40.4 | 196.7 | 6.19 / 8.81 |
| Jex + CoilBase | 2 | 4.40 | 133.3 | 171.4 | 10.9 | 30.6 | 40.2 | 159.1 | 6.20 / 8.04 |
| Spring Boot | 1 | 10.15 | 192.8 | 231.6 | 13.1 | 32.0 | 39.0 | 113.3 | 6.43 / 9.31 |
| Spring Boot | 2 | 10.15 | 198.5 | 226.4 | 12.4 | 37.2 | 40.2 | 113.6 | 6.35 / 9.31 |
| Helidon Data JDBC | 1 | 5.22 | 167.7 | 180.5 | 9.7 | 28.8 | 41.8 | 160.0 | 5.95 / 7.67 |
| Helidon Data JDBC | 2 | 5.05 | 165.2 | 181.1 | 9.8 | 29.5 | 41.7 | 164.1 | 5.84 / 7.76 |
| Vert.x | 1 | 2.56 | 119.3 | 157.9 | 11.7 | 35.4 | 45.6 | 184.4 | 6.62 / 8.61 |
| Vert.x | 2 | 2.56 | 122.8 | 167.4 | 11.6 | 33.2 | 45.9 | 178.6 | 6.68 / 8.82 |

RSS and database PSS are the highest samples in the stated phase; available memory is the lowest. App CPU is the process user-plus-system tick change between the first and last sustained samples, divided by elapsed time on the single vCPU. Guest busy CPU excludes idle and I/O wait and includes PostgreSQL, transport and sampling. Latency includes dispatch and queueing. Deployment sizes for application and runtime JARs were 5.44 MiB for Jex, 25.88 MiB for Spring, 15.48 MiB for Helidon and 16.38 MiB for Vert.x.

Vert.x had the lowest idle RSS in both rounds, while sustained RSS overlapped Jex's observed range and remained below the observed Helidon and Spring peaks. Helidon had the lowest measured p99 in these two windows; all four sustained the offered rate. These are two fixed-load observations, not capacity limits or estimates of general framework performance. Vert.x's set-based seeding differs from the other applications' individual inserts, so its shorter readiness time cannot be attributed to the framework alone. The earlier [unmonitored exploration](../vertx-exploration/README.md) used different versions, transport and durations and cannot isolate monitoring overhead.

## Evidence and reproduction

[Per-run measurements](measurements.csv), [phase results](phase-results.json), and [application CPU samples](app-cpu-samples.csv) contain the accepted summaries for all eight runs. The CSV includes application CPU, calculated from the first and last sustained samples using the guest's 100 Hz process clock. The phase data include workload delivery, guest CPU counters, latency, resource extrema and cleanup. These are curated summaries; the other original sample streams and logs are not included.

All four database correctness and metrics checks passed before four separate preparation runs. PostgreSQL and application processes stopped afterward, with no OOM kills or forced shutdowns. Each sustained phase had zero errors, timeouts and unsent requests. The selected bundles used CoilBase 0.2.1, Spring Boot 4.2.1, Helidon 27.0.2 and Vert.x 5.2.5.

The measured source is [revision fa9c3e6](https://github.com/PVRLabs/framework-benchmarks/commit/fa9c3e646eb0529b124132080cbb4a67146ebada). The [suite guide](../../suite-v3.md) documents provisioning, building, deployment and the v3 protocol; select `jex-coilbase spring-boot helidon-data-jdbc vertx`. Run `python3 validate.py` in this directory to check the curated data and its consistency with the phase summaries. This validation checks the published summaries, not the omitted raw samples.
