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
