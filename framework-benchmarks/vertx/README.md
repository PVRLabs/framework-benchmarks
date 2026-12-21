# Vert.x portfolio application

The Market Replay Portfolio uses Vert.x Web and the native reactive PostgreSQL client from [Vert.x 5.2.5](https://vertx.io/docs/vertx-core/java/). It shares the reference schema, seed formula, fixture, HTTP routes, domain records and validation rules. Jackson serializes the same decimal quantities and ISO-8601 timestamps as the Helidon candidate.

## Build and verify

Use the benchmark JDK from the [v2 suite guide](../suite-v3.md). Keep the application JAR and its sibling `lib/` directory together.

```sh
mvn -B -f framework-benchmarks/vertx/pom.xml clean package
java -jar framework-benchmarks/vertx/target/distribution/portfolio-vertx.jar
```

With the dedicated disposable PostgreSQL database running in the VM and the PostgreSQL tunnel in place, run the [shared correctness verifier](../../README.md#postgresql-correctness). The verifier resets `fb_baseline`.

```sh
python3 framework-benchmarks/scripts/verify-postgres.py --vertx \
  --vm fb-debian-v1 --output .local-experiments/vertx-correctness
```

## Architecture and defaults

- The launcher wires a router, one PostgreSQL pool and one fixture HTTP client. SQL calls use Vert.x futures, with bound parameters and explicit row mapping. The launcher waits for schema and seed initialization before it opens the listener.
- Holding edits lock the user row through commit. Each quote batch commits or rolls back on one pinned connection. Valuation reads holdings and latest prices in the same statement. The asynchronous fixed-delay timer schedules the next poll after the current poll finishes.
- The shared connection cap is four. Vert.x opens connections on demand and retains them under its default idle policy. The pool keeps its default 30-second acquisition timeout, unbounded wait queue and disabled statement cache. Pipelining is limited to one command per connection so simultaneous database commands require separate connections, as with the JDBC candidates. [Reactive PostgreSQL client documentation](https://vertx.io/docs/vertx-pg-client/java/)
- Vert.x uses its default two event loops per available processor, giving a pool size of two on the benchmark guest. The default worker pool capacity is 20. Request handlers, polling and database access do not submit blocking work to it. Blocked-thread checks remain active. [Vert.x Core documentation](https://vertx.io/docs/vertx-core/java/)
- Application logging uses `System.Logger`, and Vert.x uses its JUL fallback in this package. Successful quote polls and failures are logged. Per-request access logging is disabled.
- Seed initialization uses two set-based prepared inserts to generate the same data in PostgreSQL. Startup-to-readiness includes that work, the first quote poll and the runner's readiness probe interval, so it measures deployment startup with an empty database.

| Environment variable | Default |
| --- | --- |
| `SERVER_PORT` | `8080`, bound to loopback |
| `MARKET_DB_URL` | `jdbc:postgresql://127.0.0.1:15432/fb_baseline` |
| `MARKET_DB_USER`, `MARKET_DB_PASSWORD` | `fb_baseline` |
| `POOL_MAX_SIZE` | `4` |
| `PORTFOLIO_SEED_USERS` | `1000` |
| `MARKET_FIXTURE_URL` | `http://127.0.0.1:8090/quotes` |
| `MARKET_POLL_ENABLED` | `true` |
| `MARKET_POLL_INTERVAL_MS` | `60000` |
| `MARKET_POLL_INITIAL_DELAY_MS` | `0` |

## Protocol v3

Use the [v3 suite guide](../suite-v3.md) with the selection
`jex-coilbase spring-boot helidon-data-jdbc vertx`. The build helper stages the
distribution and dependency inventory. Run the shared verifier before measurement.

Micrometer exposes Prometheus text on `/metrics`. A Vert.x Web handler times
requests through response completion, tagging the HTTP method, response status
and route template. Unmatched requests use a bounded fallback label. Scrapes
run on a worker and bypass request timing. Runtime binders expose JVM memory,
uptime, process start and CPU. The verifier checks runtime gauges and HTTP
count and duration changes for 200, 404 and 503 responses. Keep instrumentation
enabled and leave metrics unscraped during measured traffic.

The [December 13 exploration](../evidence/vertx-exploration/README.md) used
Vert.x 5.2.4 without monitoring and CoilBase 0.1.0.
