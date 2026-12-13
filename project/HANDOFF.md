# Handoff

Local branch feature/offline-runtime builds on 59e6cd3. See docs/RUNTIME.md. The developer profile runs the portal, optional sentence encoder and Qwen via llama.cpp. Rebuild both pnpm packages before testing. The Windows host did not have a working Linux container runtime. Service configuration has only been checked structurally.

Next validation needs a provisioned isolated network, real Valkey and PostgreSQL, a private OIDC issuer, device hosts, and independent reviewers. Exercise authorization, egress, recovery, crash consistency, parser containment, concurrency and audit retention. A customer pilot requires scope and acceptance evidence from the customer. Keep this branch out of main until security approval.
