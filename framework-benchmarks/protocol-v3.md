# Protocol v3

Protocol v3 retains the [v2 workload and measurements](protocol-v2.md). It requires PostgreSQL `ssl=off` for the dedicated Debian 13 guest. Applications and the colocated PostgreSQL server communicate over IPv4 TCP loopback with password authentication. The runner checks the pinned server package, rejects an unsuccessful transport probe or a server that accepts an incorrect password, and checks the live application sessions for plaintext loopback before workload phases. Each target has a four-connection cap, checked under contention by the shared correctness verifier.

The reference uses PostgreSQL 18.7 (`18.7-1.pgdg13+5`), as did the previous v2 and experimental v3 comparisons. PostgreSQL 19 is a separate server major version. The package selection is independent of the protocol's TLS change, and the application roster and dependency versions are independent of protocol selection.

The [v3.1 reference](evidence/v3-reference/README.md) and [historical v3.0 reference](evidence/v3-reference-20261214/README.md) use this same protocol. Each release includes both rounds and offline evidence. Use the [suite instructions](suite-v3.md) for preparation and reproducibility. Earlier [v1](protocol-v1.md), [v2](protocol-v2.md), and [experimental v3](evidence/rust-comparison/README.md) results retain their own evidence and source versions.

For offline regeneration of the original experimental v3 comparison, use
its [recorded historical revision](https://github.com/PVRLabs/framework-benchmarks/tree/468699a7c7b22fe11d6296c39ada017f83ee84aa).
The maintained v3 runner requires per-candidate transport evidence.
