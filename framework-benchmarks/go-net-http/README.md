# Go net/http + pgxpool

This candidate serves the shared PostgreSQL portfolio API using Go's standard
HTTP server, a pgx pool capped at four connections, and exact decimal
arithmetic. It uses the same schema and seed data as the Java candidates.

Build with Go 1.27.5 on an x86-64 Linux host. From the repository root:

```sh
mkdir -p .local-experiments/go-comparison/bundles/go-net-http
(
  cd framework-benchmarks/go-net-http
  CGO_ENABLED=0 go build -trimpath \
    -o ../../.local-experiments/go-comparison/bundles/go-net-http/fb-go-http .
)
```

Follow the [v2 suite instructions](../suite-v2.md) for the four Java bundles
and the prepared Debian guest. With the same PostgreSQL tunnel used by the
other candidates, run:

```sh
python3 framework-benchmarks/scripts/verify-postgres.py --vm fb-debian-v1 \
  --go-binary .local-experiments/go-comparison/bundles/go-net-http/fb-go-http \
  --output .local-experiments/go-comparison/go-correctness
```

Add the shared guest runner and storage preflight to the Go bundle as for
the Java bundles. Deploy all five bundles with the shared preparation helper
under a fresh guest release prefix. For the historical roster, use the v2 suite invocation with:

```sh
--protocol v2 --go-comparison --bundle go-net-http=/var/tmp/fb-go-review/go-net-http
```

Use `--preparation --fail-fast` and a fresh output directory for the smoke
suite. For the approved measurement, omit `--preparation` and choose a new
output directory. The Go comparison plans two rounds with Go fifth in each.

## Observability

The `/statlite/metrics` endpoint reports HTTP counts and duration, uptime,
CPU usage and Go heap usage. Linux acceptance requires positive heap bytes
and finite nonnegative CPU usage. The common guest sampler records RSS.
