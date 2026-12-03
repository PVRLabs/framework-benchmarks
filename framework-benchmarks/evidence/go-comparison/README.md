# Go comparison: v2 measurements

This two-round comparison asks how Go net/http with pgxpool compares with three Java implementations of the same portfolio workload. All eight measured runs completed and passed the v2 acceptance checks. Each sustained window completed 18,500 requests at 100 requests per second with no errors, timeouts or unsent slots.

![Comparison of readiness, application RSS, sustained latency and guest memory headroom across two rounds](featured.svg)

| Round | Stack | Ready (s) | Peak app RSS (MiB) | Min guest available (MiB) | Sustained p99 (ms) | Guest CPU idle (%) |
|---|---|---:|---:|---:|---:|---:|
| 1 | Jex + CoilBase | 4.79 | 145.56 | 194.43 | 9.42 | 64.4 |
| 1 | Quarkus + CoilBase | 6.39 | 203.41 | 134.46 | 8.95 | 64.2 |
| 1 | Spring Boot | 11.15 | 227.57 | 105.54 | 9.89 | 62.8 |
| 1 | Go net/http | 0.47 | 16.10 | 310.23 | 7.54 | 66.8 |
| 2 | Jex + CoilBase | 5.07 | 162.44 | 176.21 | 9.08 | 63.1 |
| 2 | Quarkus + CoilBase | 6.37 | 199.51 | 127.48 | 8.79 | 64.9 |
| 2 | Spring Boot | 11.09 | 230.29 | 105.47 | 9.96 | 64.6 |
| 2 | Go net/http | 0.47 | 15.98 | 309.39 | 7.44 | 66.7 |

## Method

On December 3, 2026 UTC, the candidates ran sequentially in two rounds on a QEMU/KVM Debian 13 guest with one vCPU, 512 MiB allocated RAM and no swap, on an AMD Ryzen 7 4700U Linux host. PostgreSQL 18.7 was colocated in the guest; each candidate had a maximum of four database connections. Each run reset the disposable database and started a fresh application. After readiness and 10 seconds of stabilization, the suite collected 30 seconds idle, 30 seconds at 5 RPS, 125 seconds warmup at 100 RPS and 185 seconds sustained at 100 RPS. The generator used eight workers, 32 pending slots and a five-second timeout. The seeded workload used 1,000 users and a 40/25/25/8/2 mix of portfolio, edit, valuation, latest and history operations. The shared quote fixture is identified by SHA-256 `c0aa93e19e0dead195427852c7743a5b31949e2bacc0ea1da41f9298fb94aae1`.

Memory values are the sampled peak application RSS and minimum guest MemAvailable during sustained load; application RSS excludes PostgreSQL. Guest CPU idle and I/O wait are derived from guest /proc/stat counters at the phase boundaries. Non-idle in the JSON is 100 minus idle and includes I/O wait. Latencies are end-to-end generator measurements. See the [v2 protocol](../../protocol-v2.md) for the full method and [unrounded measurements](measurements.json) for p95, acceptance counts, CPU and source-evidence hashes.

## Runtime and dependencies

- PostgreSQL 18.7 (Debian package 18.7-1.pgdg13+5), with 10 maximum connections, one superuser reserved connection, 16 MiB shared buffers, 1 MiB work memory, JIT and parallel workers disabled; fsync and autovacuum enabled.
- Java: OpenJDK 27 build 27+35-2325, G1 GC, `-Xms16m -Xmx80m`, UTC. Jex: Avaje Jex 3.6, CoilBase 0.1.0-preview5, HikariCP 7.0.2, PostgreSQL JDBC 42.7.8. Quarkus: Quarkus REST 3.40.1, CoilBase 0.1.0-preview5, Agroal 3.2.1, PostgreSQL JDBC 42.7.13. Spring Boot: 4.1.1, Spring JDBC 7.0.9, Tomcat 11.0.24, HikariCP 7.0.2, PostgreSQL JDBC 42.7.13.
- Go: 1.27.4, linux/amd64, CGO disabled; pgx/v5 5.7.6, puddle/v2 2.2.2 and shopspring/decimal 1.4.0. The measured executable records a modified working tree based on revision `c0efda948903bd674069f752f1675a16d6634249`; its build metadata does not attest to a clean branch-tip build. The Go implementation was subsequently committed as `f425d4a6888c9580826852f476bcbd9bcdee3915`.

## Interpretation and provenance

These are two observed runs of a particular application, workload and small guest, not a maximum-throughput test or a general ranking. Different workloads, deployment settings and tuning can change the results. Micronaut was excluded; Spring Boot remains the baseline. The Go candidate passed the target PostgreSQL functional verifier before measurement. Guest storage was verified after reboot; PostgreSQL required a manual start before that verifier, prior to the measured runs.

The JSON identifies the source suite, report, chart and per-run source files by SHA-256. Raw captures remain in the originating local archive and are not distributed in this package. Values were checked by regenerating the report from the accepted raw evidence and comparing its manifest and chart to the originals.
