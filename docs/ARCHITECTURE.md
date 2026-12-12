# Architecture

## Boundaries

The target architecture separates the React portal, FastAPI backend and orchestration, local inference, knowledge and retrieval, persistent storage, and browser/mobile workers. Inference and execution scale independently.

## Non negotiable principles

- Zero external runtime network calls by default; infrastructure enforces deny-by-default egress.
- Local models, embeddings, storage, authentication, telemetry, and execution.
- Human approval before generated scripts or security-sensitive actions are executed.
- Evidence is retained with source requirements, generated output, approvals, diffs, logs, screenshots, and results.
- Crypto-agile interfaces support bank-approved AES-256 at rest, TLS 1.3 in transit, and PQC transition planning.

## Initial module boundaries

`frontend/` owns presentation; `backend/` owns API, RBAC, audit, and orchestration; `inference/` owns local model adapters; `knowledge/` owns ingestion and retrieval; `execution/` owns approved automation; `workers/` owns device-specific execution; and the remaining top-level directories map to the product roadmap.
