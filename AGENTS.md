# AegisQA Engineering Instructions

## Scope

AegisQA is an offline-first quality engineering platform for regulated enterprises. The delivered product must not require external AI APIs, CDN assets, cloud licensing, or runtime package downloads.
Infrastructure must enforce default-deny egress.

## Working rules

- Read `project/PROJECT_STATE.json`, `project/CURRENT_SPRINT.md`, and the relevant ADR before changing code.
- Reusable local skills live under `factory/skills/`; the managed workspace reserves `.agents/` for platform files.
- Treat verified repository state and passing tests as authoritative; do not claim unverified features as implemented.
- Keep generated execution code isolated and restricted to explicitly authorized targets.
- Preserve human approval for security-sensitive changes, generated test cases, scripts, locator repairs, and production execution.
- Never silently remove assertions, weaken expected outcomes, bypass authentication, or add external network calls.
- Use synthetic banking data only. Do not add customer, employer-owned, or proprietary source material.
- Update `project/PROJECT_STATE.json` and `project/HANDOFF.md` at each checkpoint.

## Quality gates

Every change should have the smallest relevant deterministic check. Before a milestone checkpoint, run the checks documented in `docs/QUALITY_GATES.md` and record results in project state.

## Security baseline

Default-deny egress, local secrets, RBAC, tamper-evident audit, crypto agility, signed offline upgrades, SBOM generation, and retention/deletion controls are product requirements. Offline deployment alone is not a compliance claim.
