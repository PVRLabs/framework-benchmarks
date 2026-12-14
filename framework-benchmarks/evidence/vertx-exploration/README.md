# Vert.x exploratory comparison

The exploratory run used **CoilBase 0.1.0** for both `coilbase-core` and `coilbase-jex`. The deployed artifact inventory lists `coilbase-core-0.1.0.jar` and `coilbase-jex-0.1.0.jar`, with hashes matching the shared correctness run. The inherited Helidon branch pinned `0.1.0-preview5` before this experiment. The short run covered Jex and Vert.x. This evidence records the short exploration.

One 30-second sustained window per candidate on Debian 13 under QEMU/KVM, one vCPU, 512 MiB allocated and zero swap. Both used PostgreSQL 18.7, OpenJDK 27+35-2325, G1, a 16–80 MiB heap, the same 1,000-user dataset and the four-connection cap. The 37 runner tests and both candidates' shared HTTP and PostgreSQL correctness checks passed. Both smoke runs completed before measurement.

| Metric | Avaje Jex + CoilBase 0.1.0 | Vert.x 5.2.4 |
| --- | ---: | ---: |
| Fresh-database startup to readiness | 4.08 s | 2.24 s |
| Sampled peak idle app RSS | 139.3 MiB | 116.9 MiB |
| Sampled peak sustained app RSS | 152.3 MiB | 142.1 MiB |
| Sustained app CPU, one vCPU | 26.1% | 27.1% |
| Sustained guest CPU busy, excluding I/O wait | 42.7% | 47.6% |
| Successful throughput including drain | 100.0 req/s | 100.0 req/s |
| End-to-end p50 / p95 / p99 | 4.55 / 7.97 / 11.82 ms | 5.17 / 8.78 / 11.15 ms |
| Successful / offered | 3,000 / 3,000 | 3,000 / 3,000 |
| Errors / timeouts / unsent | 0 / 0 / 0 | 0 / 0 / 0 |
| Min. guest MemAvailable under sustained load | 199.6 MiB | 206.0 MiB |
| Deployment size, application JAR plus runtime JARs | 5.31 MiB | 12.81 MiB |

CPU comes from guest phase markers and the JVM process's user-plus-system ticks between its first and last sustained samples. Guest CPU includes PostgreSQL, the SSH transport and sampling. Client latency includes dispatch, queue wait and HTTP. RSS is the highest sample in each phase. Neither run recorded an OOM kill or needed a forced shutdown.

Vert.x used less memory in both windows, while its deployment was about 2.4 times larger. The startup gap includes differences in seeding. Vert.x generates the seed rows with set-based PostgreSQL statements, while Jex inserts them individually. This measurement combines runtime startup, seed initialization and first-quote readiness. Latency moved in both directions across percentiles, and guest CPU was higher for Vert.x in this sample. A single short run gives no estimate of run-to-run variation or maximum throughput.

## Reproduction

See the [Vert.x build and correctness instructions](../../vertx/README.md) and [v2 environment and bundle guide](../../suite-v2.md). Run the PostgreSQL verifier with `--jex` and `--vertx` against the disposable database. Use `colocated-run.py` once for each candidate, in Jex then Vert.x order, with separate outputs and the standard environment. Supply `--require-debian-13 --suite-light-seconds 5 --warmup-seconds 15 --duration-seconds 30 --rate 100 --workers 8`. The runner provides a 30-second idle window and resets the database between candidates.

[Machine-readable measurements and validation](measurements.json) include the workload input hashes and both application JAR hashes. Deployment bytes cover the application JAR and its runtime libraries. Raw phase samples and logs are retained locally. The exploratory launcher relied on the application pool defaults and omitted `POOL_MAX_SIZE` from its launch capture. The shared correctness verifier explicitly tested the four-connection cap. The guest runner now sets and records that value.
