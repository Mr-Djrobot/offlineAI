# API Contracts

No product API is implemented in M0. Future contracts must define authentication, authorization, audit identifiers, idempotency, error shape, versioning, and evidence references before implementation.

## M1 local API

All routes use /api/v1 and same-origin cookies. POST requires X-Aegis set to portal. Errors use a detail string. There are no execution or evidence APIs yet.

- POST /login accepts name and password, rotates the presented session on success and returns name. Five consecutive failed attempts lock the account for five minutes. Sessions expire after eight hours.
- GET /dashboard returns name, role and owned projects with id, name and Unix creation time in seconds (created).
- POST /projects accepts name for editors. Returns 201 with id or 409 for an existing exact trimmed name per owner.
- POST /logout revokes the presented session and returns 204 even if already revoked.

Audit rows carry local numeric identifiers and HMAC signatures over actor, action and timestamp. This does not detect deletion or replay. Session identifiers are stored as hashes. HTTP cookies are for loopback development only. HTTPS sets Secure.

## Workspace preview
GET /api/v1/projects/{id}/work/state returns the owned workspace and revision. POST sibling actions import, design, edit, approve, legacy, run and repair require an editor and matching revision. A stale revision returns 409. Commands carry revision and optional target case number, source and text. Ask returns ranked reference lines and optional model output. Frame retrieves an authorized local screenshot. Covered means at least one approved case per requirement. Pass rate counts all completed runs, including retries.

## Agent tools

The same workspace URL accepts mission with a goal in text, dataset with count and seed, simulate with optional OpenAPI JSON in text, connect with source and export text, and pilot with revision. GET audit verifies account event signatures. GET state includes optional dataset, API simulation results, readiness and up to 12 recent missions. A new run replaces the current dataset or simulation output. Export results first when comparison is needed.

## Offline runtime

Workspace document accepts revision, source filename and base64 document. Run requires target case ID, revision, language and SHA-256 digest of the exact UTF-8 script. Its job field is the opaque identifier for GET job?id=... within the same workspace. Completion creates evidence with digest and actual compiled source. Reserve, screen, inspect and release take source as a configured device name. Sync reads an administrator-assigned provider snapshot. Metrics are exposed only on the token-protected internal monitoring path.
