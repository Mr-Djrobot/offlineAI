# Quality Gates

| Gate | M0 check |
| --- | --- |
| Build | Repository structure and executable validation script are present |
| Tests | M0 validation passes; product tests are added with product code |
| Security | No runtime services or external network calls are introduced by M0 |
| Compatibility | No API or database migration exists in M0 |
| Documentation | Architecture, requirements, security, stack, roadmap, state, and handoff are current |
| Governance | Generated output remains a proposal until human approval is recorded |
| Recovery | Git checkpoint is created before milestone handoff |

Later milestones must extend these gates with compilation, targeted tests, migration validation, egress tests, and security review evidence.

## M1 verification

Run the M0 check above, then from the repository root after installing dependencies as documented:

```sh
python -m compileall -q backend tests
python -m unittest discover -s tests -v
pnpm --dir frontend run build
node tests/smoke.cjs
```

The smoke test needs Microsoft Edge and Playwright available to Node via local installation or NODE_PATH. It uses a disposable SQLite database with separate worker connections. Python tests check schema re-entry, persistence, isolation, lockout, session expiry and revocation, request guards and offline operation. Record human review before merging.

## Workflow checks

Run the same commands with the local runtime enabled. The extended Edge test checks the daily template and executes the full banking template after source review. Require a screenshot while the job is running, an explicit release recommendation, an authenticated HTTP mock exchange and synthetic batch approval. Use TEST_LLM=1 for the local risk review and TEST_PG_URL for vector retrieval. Review the single-user limitations in WORKFLOW.md.

## Agent evaluation

Run the preceding checks with AEGIS_ENCODER configured per PILOT.md. Require all 16 Python checks and the Edge flow. Without an encoder the semantic test skips. Exercise signed installation in a fresh directory, verify the entitlement and confirm the portal serves its compiled index. Pilot checks cover fixture consistency and current project evidence only.

## Runtime checks

Use docs/RUNTIME.md for prerequisites. On the development host the local model, Java worker and embedded PostgreSQL tests were enabled. All 27 Python checks and the Edge workflow passed. The Celery process test used an emulated broker. The load harness completed 100 requests per concurrency setting for a single synthetic account with ten projects.

| Concurrent threads | Median ms | p95 ms | Requests/s |
|---|---|---|---|
| 1 | 5.7 | 6.6 | 173.4 |
| 4 | 29.9 | 45.6 | 117.0 |
| 8 | 67.4 | 109.5 | 110.7 |

This is an in-process SQLite read benchmark. The throughput decline warrants separate measurement on the server, database and worker topology. It excludes TLS, inference latency, network overhead and execution worker load.
