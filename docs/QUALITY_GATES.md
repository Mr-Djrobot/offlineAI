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

The smoke test needs Microsoft Edge and Playwright available to Node via local installation or NODE_PATH. It uses disposable in-memory data. Python tests check schema re-entry, persistence, isolation, lockout, session expiry and revocation, request guards and offline operation. Record human review before merging.
