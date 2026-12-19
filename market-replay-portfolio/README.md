# Market Replay Portfolio

Market Replay Portfolio is a sample backend application used by
[Framework Benchmarks](../README.md) to compare application frameworks. It
simulates an investment portfolio service where users own shares and their
portfolio values change as market prices update.

- **Portfolio reads:** Retrieve a user's holdings.
- **Portfolio updates:** Buy or sell shares by changing holdings.
- **Valuations:** Calculate portfolio value using the latest stock prices.
- **Market data:** Periodically fetch prices from a simulated market feed.
- **Price history:** Retrieve recent and historical market prices.

These operations combine HTTP requests, database reads and writes,
transactions, JSON responses, and background processing. The benchmark
measures startup, memory use, throughput, and latency under a shared workload.

The [Spring Boot reference implementation](app/) and the Quarkus, Jex, and
[Micronaut Data JDBC](../framework-benchmarks/micronaut-data-jdbc/) v1 candidates
use the same PostgreSQL schema. The CSV fixture serves successive
quote snapshots at the configured replay interval. Each application polls that
fixture, persists quote history in PostgreSQL, and uses persisted prices to
value portfolios. See the [main README](../README.md) for results, methodology, and
build and test commands.

## Spring Boot reference build

The [v3 builder](../framework-benchmarks/scripts/build-v3-bundles.sh) runs
`mvn -B -P reference -f market-replay-portfolio/app/pom.xml clean package`
and extracts the application. Run that distribution with
`SPRING_PROFILES_ACTIVE=postgres`. Only PostgreSQL ships in the reference
build. H2 remains on the test classpath. The default Maven build retains
H2, MariaDB and PostgreSQL for standalone use.

Spring Boot 4.2.1 supplies Jackson 3 for MVC and the quote client. The
application uses JSON endpoints and disables form and multipart processing.
Actuator exposes health at `/actuator/health` and Micrometer exports HTTP,
JVM and process metrics at `/actuator/prometheus`.
