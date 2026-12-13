# Offline runtime evaluation

This branch replaces the fixed browser runner with compilation of the approved transfer script and adds a local inference path. Use synthetic data only. The stack is an integration candidate. It has no independent production sign-off.

## Local developer profile

Use Python 3.12, Node 24, pnpm 11 and Edge. In an isolated Python environment, install the locked requirements and optional encoder packages. Prepare all build inputs before disconnecting. From the checkout run

```powershell
python -m pip install -r requirements.lock -r requirements-encoder.txt
pnpm --dir execution install --frozen-lockfile --ignore-scripts
pnpm --dir frontend install --frozen-lockfile --ignore-scripts
pnpm --dir frontend run build
```

Use the local encoder paths in PILOT.md. For generation the Windows evaluation used llama.cpp b13171 and Qwen2.5-1.5B-Instruct Q4_K_M, SHA-256 6a1a2eb6d15622bf3c96857206351ba97e1af16c30d7a74ee38970e434e9407e. Supply a separately approved local model and runtime. The command below binds only to loopback. A public model service is never required.

```powershell
llama-server -m .models/qwen15.gguf --host 127.0.0.1 --port 18182 -t 3 -c 3072 -np 1 --no-webui --no-slots --offline
```

In a second terminal set AEGIS_LLM to llama, AEGIS_ENCODER to the encoder directory, then run python -m backend.preview. The preview always uses memory SQLite. For durable use follow README.md with a PostgreSQL URL and provisioned identity. Keep LANGSMITH_TRACING and LANGCHAIN_TRACING_V2 disabled. The workflow disables LangSmith tracing within graph execution.

### What to verify

1. Create a project. Enter “Transfers require a six digit authorization code.” Inspect the source, model-generated steps and unchanged expected rule. The model proposes up to three sets of manual steps per design call. Missing or rejected proposals use templates. Deterministic limits remain the executable fixture. The seven graph nodes route, design, generate data, simulate APIs, assess, recommend and enforce approval boundaries. They are not 13 independent agents.
2. Upload text-based PDF, DOCX, XLSX, CSV, TXT, Markdown, JSON, YAML or OpenAPI. Check source location and file hash. Up to 4 MiB per file and 200 chunks per workspace. Chunks use source order and length limits. No OCR, macros, scanned pages, formula recalculation or remote references. The parser runs in a child process with a deadline and limited environment. Keep hostile files out of this evaluation pending a hardened parser sandbox.
3. Set DATABASE_URL to postgresql+psycopg with a dedicated application role. Install the vector extension as a database administrator before startup. Migration adds tables using create-if-missing. New rows get 384-dimensional MiniLM vectors in the workspace transaction. Older records require reindexing before relying on vector search. Keyword and in-memory scoring provide fallback. SQLite does not create vector tables.
4. Approve a numeric transfer case, review the generated source and choose Approve & run. The UI hashes the exact UTF-8 source. The server regenerates the constrained template, verifies the hash, reserves the revision and dispatches only the opaque job identifier. The worker verifies the source again, compiles it and persists the result with evidence. Only the bundled transfer fixture is supported. Do not allow arbitrary uploaded programs or URLs.
5. For Selenium set JAVA_HOME to JDK 21, AEGIS_SELENIUM_JAR to a locally provisioned Selenium standalone JAR and AEGIS_EDGE_DRIVER to a matching driver. Use matching configuration on API and worker. The evaluation used Selenium 4.55.0. Default Linux Compose targets Chromium for Playwright. Provide a compatible browser and Java worker separately for Selenium.

## Independent workers and devices

For Celery set AEGIS_BROKER to the private Valkey Redis-compatible URI on API and workers. All processes need the same persistent database and audit key. Start the API once to migrate, then run

```sh
python -m celery -A backend.jobs:queue worker -Q browser --concurrency=1
```

Without a broker jobs run inline. There is one claim per job. A process crash between database reservation and publish, or during execution, can leave a queued or running record. Reconcile those records against the worker before authorizing another run. Automatic recovery and a transactional outbox remain open.

AEGIS_DEVICES is an administrator-provided JSON map. Each device needs a unique Appium endpoint, one assigned account, a test application and a known accessibility assertion. Example values are synthetic.

```json
{
  "android-lab": {"owner":"analyst","platform":"Android","endpoint":"http://127.0.0.1:4723","udid":"REPLACE","app":"internal.fixture","activity":"MainActivity","locator":"receipt","expected":"Complete"},
  "ios-lab": {"owner":"analyst","platform":"iOS","endpoint":"https://mac-lab.internal:4723","udid":"REPLACE","app":"internal.fixture","locator":"receipt","expected":"Complete"}
}
```

Provide UiAutomator2 on the Android host and a signed XCUITest installation on a Mac for iOS. Provision trust for any private HTTPS gateway. The lab supports reserve, screenshot polling, an explicit text check and release. Leases are process-local. Use one API process. Reconcile device state after crashes. The isolated Compose topology intentionally has no route to physical workers until an operator supplies an approved device network.

## Gateway and deployment

The deployment files are under deploy/. For a private staging host only, use an approved local Docker base image named aegis-python-node-playwright:local containing Python 3.12, Node, pnpm, matching Chromium files in /ms-playwright and required shared libraries. Stage matching platform wheels in deploy/private/wheels and pnpm store in deploy/private/pnpm-store. Build the UI first. Use docker build --network=none -f deploy/Dockerfile -t aegis-runtime:local . from the root. Preload all other images with reviewed digests, including a llama-server entrypoint and OAuth2 Proxy. Compose uses local tags and never pulls. Pin organization-approved immutable image versions before a pilot.

Supply the following privately, outside source control.

- Strong distinct URL-safe DB_ADMIN_PASSWORD, DB_PASSWORD and QUEUE_PASSWORD. AUDIT_KEY and METRICS_TOKEN each require at least 32 characters. GRAFANA_PASSWORD is separate.
- PUBLIC_HOST without port, HTTPS ISSUER, CLIENT_ID, CLIENT_SECRET, COOKIE_SECRET and EMAIL_DOMAIN for the private identity provider. Create the isolated aegis-private-idp network, provision the issuer and its trusted CA, configure the HTTPS callback on port 8443, and require MFA. The identity token must contain the mapped subject, audience, issuer, timestamps and amr including mfa.
- deploy/private/identity/public.pem holds the issuer RSA verification key. subjects.json in that directory maps immutable subject IDs to pre-provisioned local account names. Provision roles with backend.db using the private database. Local password sign-in is disabled in OIDC mode. Plan issuer key rotation and central logout separately.
- Under deploy/private supply tls/fullchain.pem, tls/private.key, llm/model.gguf, encoder/model.onnx, encoder/tokenizer.json, imports/ and metrics-token matching the monitoring credential. Use restrictive filesystem permissions, and grant service UIDs only the read access they need.
- Under imports/ACCOUNT/PROJECT_ID place approved jira.csv, xray.csv, page.html, gitlab.json, bitbucket.json or junit.xml snapshots. GitLab expects a JSON array, Bitbucket a values array. Each issue needs a title and identifier. Jenkins imports failed test names as review inputs. Use Integrations to synchronize new text. No outbound writes, continuous polling or vendor API credentials are implemented.

On the staging host validate docker compose -f deploy/compose.yaml config --quiet before startup. Review host firewall policy and block public egress independently, including gateway, observability and identity networks. Core networks are internal. Only loopback gateway and Grafana ports are published. Check TLS, rejected identity claims, secret isolation, Prometheus scraping, restore and worker recovery on the real target. The YAML test verifies configuration structure only. The source image deployment and signed Python distribution remain distinct paths.

## Validation

Run python -m unittest discover -s tests -v, then node tests/smoke.cjs with Playwright on NODE_PATH. Set TEST_LLM=1 only with local generation available. TEST_PG_URL must identify a disposable pgvector test database. The integration test writes synthetic records. Selenium tests require all three Java settings. Run python -m tests.load_local or execute tests/load_local.py with the repository root on PYTHONPATH. The load check uses a temporary database and one synthetic account. It cannot establish capacity or enterprise latency.

Require a separate reviewer for a security assessment and a customer sponsor for pilot acceptance. No regulatory certification follows from these tests.
