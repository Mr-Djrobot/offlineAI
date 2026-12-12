# AegisQA

M1 adds a local React portal and FastAPI service. Editors create and search their projects. Viewers have read-only access to their own records. Accounts are provisioned locally. This development release is for loopback use with synthetic data.

## Run locally

Use Python 3.12, Node 24 and pnpm 11. From the repository root in PowerShell, with a virtual environment activated, run the following. Provision packages on a connected build host or from approved local caches before disconnecting.

```powershell
python -m pip install -r requirements.lock
pnpm --dir frontend install --frozen-lockfile --ignore-scripts
pnpm --dir frontend run build
$env:AEGIS_AUDIT_KEY = python -c "import secrets; print(secrets.token_hex(32))"
python -m backend.db analyst editor
python -m uvicorn backend.main:app --host 127.0.0.1 --port 8000
```

Open http://127.0.0.1:8000 and sign in as analyst with the password entered during provisioning (14–256 characters). For subsequent runs restore the same audit key from private storage and run only the server command. Keep secrets out of Git. For a viewer use a distinct lowercase username and the viewer role.

The default database is aegis.db in the working directory. Set DATABASE_URL to a local postgresql+psycopg connection URL before provisioning and startup to use PostgreSQL. Only SQLite was tested. Run python -m backend.db without arguments to initialize schema revision 1. Back up before upgrades. Unknown revisions fail closed.

See [quality gates](docs/QUALITY_GATES.md), [API](docs/API_CONTRACTS.md) and [handoff](project/HANDOFF.md) before deployment or review.
