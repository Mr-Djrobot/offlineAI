#!/usr/bin/env bash
set -euo pipefail

root="$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd)"
required=(
  AGENTS.md README.md
  docs/PRODUCT_VISION.md docs/ARCHITECTURE.md docs/REQUIREMENTS.md
  docs/SECURITY_POLICY.md docs/TECH_STACK.md docs/QUALITY_GATES.md docs/API_CONTRACTS.md
  project/ROADMAP.md project/BACKLOG.json project/PROJECT_STATE.json
  project/CURRENT_SPRINT.md project/HANDOFF.md project/KNOWN_ISSUES.md project/USAGE_TRACKER.csv
  .factory/agents/chief_architect.md .factory/agents/product_manager.md
  .factory/agents/security_engineer.md .factory/agents/qa_engineer.md
  .factory/agents/context_manager.md .factory/workflows/milestone.yml
  .factory/templates/adr.md
  factory/skills/bootstrap/SKILL.md factory/skills/implement-feature/SKILL.md
  factory/skills/verify-offline/SKILL.md factory/skills/checkpoint/SKILL.md
)

for path in "${required[@]}"; do
  test -s "$root/$path" || { echo "MISSING_OR_EMPTY $path" >&2; exit 1; }
done

"${CODEX_PRIMARY_RUNTIME_PYTHON:-python3}" -m json.tool "$root/project/PROJECT_STATE.json" >/dev/null
"${CODEX_PRIMARY_RUNTIME_PYTHON:-python3}" -m json.tool "$root/project/BACKLOG.json" >/dev/null
grep -q 'M0' "$root/project/PROJECT_STATE.json"
grep -q 'default-deny' "$root/AGENTS.md"
grep -q 'No product API is implemented in M0' "$root/docs/API_CONTRACTS.md"

echo "M0 validation passed: ${#required[@]} required artifacts present and valid."
