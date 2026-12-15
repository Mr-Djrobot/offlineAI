# Handoff

Local UX iteration adds a shared light theme, versioned draft asset explorer,
recorded execution trends and workflow waterfall, Appium connection setup and
project model selection from local llama.cpp and Ollama inventories.
The explorer is a draft library. Linking its assets into execution, RAG indexing,
mock activation and dataset generation remains outstanding. Appium hardware and
switching between installed Qwen and DeepSeek instances require device/model
provisioning for end-to-end validation. This preview is being published at the
user's request with those limitations retained.

Local branch feature/workflow-studio builds on 73857ac. Use docs/WORKFLOW.md and the workflow execution ADR. The persistent local profile is separate from the temporary preview. Access credentials and the audit key are local. Retain the key with the database. Rebuild the portal before launching. New SQL tables are created during startup.

Verify independent approval and worker containment before allowing any external application. The local service is single-process and stores evidence in the project database. A release recommendation is advisory. The current workflow executor supports one browser case per run and checkpoint cancellation. Do not infer enterprise readiness from the local checks.

## Earlier runtime work

Local branch feature/offline-runtime builds on 59e6cd3. See docs/RUNTIME.md. The developer profile runs the portal, optional sentence encoder and Qwen via llama.cpp. Rebuild both pnpm packages before testing. The Windows host did not have a working Linux container runtime. Service configuration has only been checked structurally.

Next validation needs a provisioned isolated network, real Valkey and PostgreSQL, a private OIDC issuer, device hosts, and independent reviewers. Exercise authorization, egress, recovery, crash consistency, parser containment, concurrency and audit retention. A customer pilot requires scope and acceptance evidence from the customer. Keep this branch out of main until security approval.
