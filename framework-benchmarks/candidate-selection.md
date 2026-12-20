# Candidate selection

- **Industry relevance.** Include established frameworks such as Spring Boot
  to give readers a mainstream reference point.
- **Resource efficiency.** Prioritize frameworks and runtimes that can show
  meaningful differences in throughput, latency, memory use, startup time, or
  operational behavior within the current resource budget.
- **Practical deployment.** Evaluate the full stack on a budget VPS with
  1 vCPU, 512 MiB RAM, and no swap. Account for the operating system,
  colocated PostgreSQL, and the headroom left after the application is running.
- **Monitoring.** Explore whether an application can expose meaningful metrics
  and be monitored with StatLite within the same resource budget. StatLite
  compatibility is an optional stretch goal for candidates.
- **Maintenance cost.** A new candidate should answer a meaningful comparison
  question and justify the effort to implement, verify, and maintain it.

## Why SQL-first instead of ORM?

The maintained reference benchmark prioritizes lightweight, SQL-first stacks,
with Spring Boot + Spring JDBC as the reference implementation. Equivalent
application functionality takes priority over each framework's default
persistence technology.

Object-relational mapping (ORM) can add memory use, CPU work, startup costs,
and runtime complexity through features such as mapping initialization, entity
tracking, and query generation. The costs depend on the workload, database,
and configuration, and matter when PostgreSQL and potentially StatLite share
the same 512 MiB VPS.

In an independent comparison, jOOQ was more efficient than Hibernate for both
simple and complex queries under the tested conditions.
[Hibernate and jOOQ comparison](https://ph.pollub.pl/index.php/jcsi/article/view/7306)

Another study found that Java CRUD execution times varied with the operation,
persistence technology, and database engine. That study provides context for
execution performance. The process RSS figures below come from the project's
own experiment.
[Java CRUD performance study](https://www.mdpi.com/2076-3417/14/7/2743)

In the project's earlier Hibernate isolation experiment, the same demo app
used either Jdbi or direct Hibernate without Spring Data JPA. Under the mixed
workload, the Jdbi implementation used about 55–58 MiB less process RSS
(95.2–96.4 MiB versus 151.8–153.6 MiB). The figures describe whole application
processes and include the effects of both persistence implementations.
[Hibernate isolation experiment](https://pvrlabs.xyz/java-performance/experiments/jpa-memory-experiment-revisited.html)

In the maintained Quarkus candidate, Quarkus REST handles HTTP, Quarkus supplies
JDBC connectivity, and Agroal manages the connection pool. The candidate uses
only `coilbase-core` from CoilBase, with Jdbi for SQL access and explicit
transaction management. Its stack excludes `coilbase-jex` and Avaje Jex.

ORM-based implementations are welcome as separate experiments when they answer
a meaningful comparison question. Reproduce the benchmark and share the
comparison and supporting measurements in a proposal or pull request.

## Operational evaluation

Conventional monitoring stacks such as Prometheus and Grafana can run on a
separate host. Running a full monitoring stack alongside PostgreSQL and the
application may be impractical on a 512 MiB VPS. StatLite is a lightweight
monitoring tool for small servers and a candidate for colocation.
[StatLite repository](https://github.com/PVRLabs/statlite)

Separate operational experiments may evaluate the following:

- How the application exposes metrics and how StatLite collects them.
- Whether the collected metrics are accurate and useful for operating the
  application.
- Additional CPU and memory use compared with the same stack without monitoring.
- Remaining system headroom with the application, PostgreSQL, and StatLite
  running on the same VPS.

The current reference keeps application metrics enabled and excludes
StatLite and periodic scraping. Operational experiments run outside the benchmark workload,
runner, CI, and correctness contract. Published benchmark results establish
performance under the documented benchmark conditions. StatLite compatibility
and overhead require separate evidence.
