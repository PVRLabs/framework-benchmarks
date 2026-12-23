# Protocol v4

Protocol v4 retains the [v3 protocol](protocol-v3.md), workload, database transport and measurement windows. It changes the HTTP load generator to reuse connections. Each worker has its own connection, preserving the existing bounded concurrency and request scheduling. Latency continues to run from scheduled time to completion.

The driver reconnects after a server closes a connection and does not retry an ambiguous failed request. It records connection creation, reuse and reuse ratio for each workload phase. Inspect unusually low reuse or frequent reconnection before accepting results. Server defaults may close otherwise healthy connections, so a reconnect alone does not invalidate a successful run. Record the behavior and its interpretation.

Use `--protocol v4` with the existing [suite instructions](suite-v3.md), a fresh output directory and seven maintained candidates. The suite enables keep-alive, verifies PostgreSQL v3 transport, and checks that retained driver evidence uses keep-alive. The normal preparation suite remains separate from the two measured rounds. Protocol v3 and its historical results retain fresh HTTP connections. See the [v4.0 reference measurements](evidence/v4-reference/README.md) for the completed two-round run.
