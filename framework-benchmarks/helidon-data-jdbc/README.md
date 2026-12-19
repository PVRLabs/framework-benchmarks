# Market Replay Portfolio on Helidon 27

This candidate uses Helidon WebServer with a registry-managed Data JDBC client,
Helidon's HikariCP provider, and the same PostgreSQL schema and replay contract as
the reference application. The imperative Data JDBC API is incubating.

Build with JDK 27:

```sh
mvn -B -f framework-benchmarks/helidon-data-jdbc/pom.xml clean package
```

Keep `portfolio-helidon-data-jdbc.jar` with its sibling `lib/` directory in
`target/distribution/`. Run `java -jar portfolio-helidon-data-jdbc.jar` from that
directory with the existing `MARKET_DB_*`, `MARKET_FIXTURE_URL`, and `SERVER_PORT`
settings. The HTTP listener binds to loopback, with readiness at `/readyz`
and database health at `/healthz`.

The [two-round comparison](../evidence/helidon-comparison/README.md) reports
the five candidates' measured results and limitations.

Run the [shared verifier](../../README.md#postgresql-correctness) with
`verify-postgres.py --helidon` against the disposable PostgreSQL database.
Follow the [v2 suite guide](../suite-v2.md) to assemble and deploy bundles.
Copy this candidate's distribution contents, `colocated-guest.py`, and
`benchmark-preflight.py` into a fifth bundle. To include it in the local v2
suite, add both `--helidon-comparison` and
`--bundle helidon-data-jdbc=/absolute/guest/path` to the normal four-bundle command.

## Observability

Helidon serves native heap and uptime meters and the OpenTelemetry HTTP
duration histogram at `/observe/metrics`. The pull reader uses the existing
Prometheus registry. Its 1.63.0-alpha version is compatible with the current
Prometheus model. Verify status counts and cumulative durations for 200,
404 and 503 responses. This schema has no matching StatLite target. The
check does not require a process CPU series. Use the common Linux sampler
for process comparisons.
