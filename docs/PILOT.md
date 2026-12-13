# AegisQA local evaluation

Historical pilot baseline. [Runtime setup](RUNTIME.md) supersedes the original routing, compiler, model and deployment instructions on the offline runtime branch.

This build evaluates a bounded agent on synthetic data. The agent routes goals to a fixed set of tools. It can create drafts, run in-memory simulations and inspect results. Only an editor can authorize browser execution. No model can select a network target or approve its own output.

## Try the workflow

1. Build the portal using README.md and run `python -m backend.preview`. Use the terminal credentials and open Digital banking. The preloaded mission leaves all eight cases unapproved.
2. Ask **What proof of payment is required?** With the encoder enabled, check the evidence against R4. With no language model, the response shows retrieved lines.
3. Enter **Generate 50 records**. Inspect the invalid and boundary rows in Test data. Repeat with the same seed.
4. In API studio, supply OpenAPI JSON with up to 15 operations. The simulator substitutes test IDs, then checks ten canned client outcomes per path. It does not validate request schemas or call a real server. Load individual exported stubs separately to avoid overlapping routes.
5. In Integrations, import synthetic CSV with Issue key and Summary, or a small HTML export. The importer extracts text and drafts cases. It does not synchronize with a live tracker.
6. Approve an executable draft in Test cases, inspect Automation, then authorize the local run. See Reports for evidence. For the repair exercise, choose the old locator before approving a different draft. Review the proposed selector and rerun after approval.
7. Verify the account audit. Recompute Pilot checks after project changes. A failed or pending check is an action item. A green score is not regulatory or production acceptance.

## Optional local inference

On an approved build host, install requirements-encoder.txt and provision the two assets below from Xenova/all-MiniLM-L6-v2 revision 751bff37182d3f1213fa05d7196b954e230abad9. Verify licensing separately. No assets download at application startup.

- Store onnx/model_quantized.onnx as model.onnx and tokenizer.json under the directory named by AEGIS_ENCODER. Checksums live in backend/encoder.py.
- The encoder ranks sentences and routes otherwise unmatched intents. Explicit tool keywords take priority. There is no vector database or general generative reasoning in this profile.
- Optional AEGIS_MODEL names an already installed local Ollama model. Use a dedicated host with external network blocked. Model text stays advisory. Without the encoder, keyword search remains available.

## Signed offline installation exercise

Use a trusted copy of backend/release.py with Python 3.12 and the locked cryptography package already installed on the verifier. Build for the same platform and Python ABI as the target. Never distribute signing secrets. In this example the keys are disposable test credentials. For a real build keep signing material outside the checkout on a separate signing host.

```powershell
python -m pip download --only-binary=:all: --dest .pilot/wheels -r requirements.lock
python -m backend.release keys .pilot/signing
python -m backend.release issue .pilot/signing/private.key Demo 2027-12-31 .pilot/demo.lic
python -m backend.release pack .pilot/signing/private.key .pilot/demo.zip
python backend/release.py install .pilot/signing/public.key .pilot/demo.zip .pilot/install .pilot/demo.lic
Set-Location .pilot/install
$env:PYTHONPATH="$PWD/.deps"
python -m backend.preview
```

Build the frontend before packing. Transfer the archive and license separately from the trusted public key and installer. Both Ed25519 and ML-DSA-65 signatures must verify. Installation targets a new directory, rejects an altered manifest or file and installs local Python wheels without an index. The application checks the entitlement at startup and expiry during requests. This is a pilot mechanism with local trust assumptions. Protect the installation directory and clock. The source checkout remains a development build. Keep previous versions and separately backed-up data for recovery.

The package contains the compiled UI, Python backend, fixture, worker code, dependency locks and staged wheels. Node, Edge, Playwright, optional encoder packages, weights and external services require separate provisioning. The file digest list and dependency locks do not replace an independently reviewed SBOM.

## Acceptance limits

A single process and local SQLite were exercised. Test PostgreSQL, network isolation, concurrent users, key rotation, protected backups, identity federation, log deletion detection and restoration before any bank rollout. Obtain security review before merge. Run the regression commands in QUALITY_GATES.md with the encoder configured to include semantic checks.
