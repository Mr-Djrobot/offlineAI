# AegisQA

The current UX preview adds a shared light theme, a draft asset explorer with
revision history, execution trends and workflow waterfall, Appium connection
setup, and project model selection from local llama.cpp and Ollama services.
Explorer drafts are not yet connected to execution or RAG indexing. Physical
device execution and switching between installed Qwen and DeepSeek models
still require validation. See [handoff](project/HANDOFF.md) for details.

**Offline runtime branch.** Start with [runtime setup and validation](docs/RUNTIME.md). Install the execution package before running browser tests. The agent uses LangGraph and optional local llama.cpp. The private staging topology is under deploy/.

Open the [agent evaluation guide](docs/PILOT.md) for setup, a walkthrough and signed offline installation. See the [milestone review](project/ROADMAP.md) for verified capabilities and outstanding work. Editors create and search their projects. Viewers have read-only access to their own records. Accounts are provisioned locally. This development release is for loopback use with synthetic data.

## Run locally

Use Python 3.12, Node 24 and pnpm 11. From the repository root in PowerShell, with a virtual environment activated, run the following. Provision packages on a connected build host or from approved local caches before disconnecting.

```powershell
python -m pip install -r requirements.lock
pnpm --dir execution install --frozen-lockfile --ignore-scripts
pnpm --dir frontend install --frozen-lockfile --ignore-scripts
pnpm --dir frontend run build
$env:AEGIS_AUDIT_KEY = python -c "import secrets; print(secrets.token_hex(32))"
python -m backend.db analyst editor
python -m uvicorn backend.main:app --host 127.0.0.1 --port 8000
```

Open http://127.0.0.1:8000 and sign in as analyst with the password entered during provisioning (14–256 characters). For subsequent runs restore the same audit key from private storage and run only the server command. Keep secrets out of Git. For a viewer use a distinct lowercase username and the viewer role.

The default database is aegis.db in the working directory. Set DATABASE_URL to a local postgresql+psycopg connection URL before provisioning and startup to use PostgreSQL. Only SQLite was tested. Run python -m backend.db without arguments to initialize schema revision 2. Back up before upgrades. Unknown revisions fail closed.

See [quality gates](docs/QUALITY_GATES.md), [API](docs/API_CONTRACTS.md) and [handoff](project/HANDOFF.md) before deployment or review.

## Local quality workspace preview

After building, make Playwright available to Node in the repository root (tested with 1.62.1 and installed Microsoft Edge). Run python -m backend.preview to print a random loopback address and temporary credentials. This starts an isolated in-memory instance. Normal server startup upgrades schema 1 to 2 automatically. Back up first.

Import synthetic UTF-8 TXT or Markdown, one requirement per line. Local search ranks up to five records by shared terms and optional local semantic similarity. Optional AEGIS_MODEL selects a preinstalled model on local Ollama port 11434. Use only offline models with egress blocked. Model responses are advisory. Drafts use fixed rules. The transfer sample supports automated numeric checks, other text gets editable manual templates.

The run button reserves a job and compiles the reviewed template against execution/transfer.html. See RUNTIME.md for the Selenium, Celery and Appium profiles. Use a dedicated synthetic device and release the session when done. Reports include project content and evidence. Keep them local.

## Windows pilot launcher

After cloning, install Python 3.12+, Node 24 and pnpm 11, then build the frontend once:

```powershell
python -m pip install -r requirements.lock
pnpm --dir frontend install --frozen-lockfile --ignore-scripts
pnpm --dir frontend run build
```

Double-click [Start-AegisQA.cmd](Start-AegisQA.cmd), or run `python Start-AegisQA.py`.
It creates the local `.pilot` database and audit key, then opens
`http://localhost:60638/#project-1`. The first launch prints a demo password for
the `demo` editor account. Keep that password private. If the optional local
llama.cpp executable and model are present under `.pilot/llama` and `.models`,
the launcher enables local inference automatically. Without them, the portal
still runs with deterministic rules and keyword retrieval.

The pilot uses synthetic banking data and a bundled transfer fixture. It is a
local evaluation build. Do not connect it to customer systems or production
credentials. `.pilot`, model files, databases, audit keys, logs and generated
evidence are ignored by Git. Private AegisQA DOCX files belong in Downloads and
must never be copied into this repository.
