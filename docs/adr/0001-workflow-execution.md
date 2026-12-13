# ADR 0001 Project workflow execution

## Status

Local evaluation

## Context

A QA manager needs to reproduce which cases, reviewers, scripts and evidence influenced a release decision. Generating a script and authorizing it are separate actions.

## Decision

Keep the editable graph and published snapshots separate. Validate the graph on the server, run its nodes sequentially in dependency order and record each output. Require a security check, source generation, a time-limited approval and digest verification before browser execution. Restrict script generation to the transfer fixture. Use model output for advice and draft creation only. A condition can stop the workflow. It cannot authorize execution.

## Consequences

A single server handles scheduling and graph progression. Only one active run per project and one browser case per run are supported. Other branches share project state. A run can stop after earlier outputs have been saved. Cancellation takes effect at checkpoints. The local launcher marks interrupted runs failed after a restart. Review jobs and evidence before resubmission. A missed interval while a project is busy is skipped. Publishing pauses the prior schedule.

## Validation

Use the workflow tests for graph validation, revision pinning, idempotency and review. Use the Edge smoke test for browser evidence and the authenticated HTTP mock. Independent production isolation, retention, crash recovery and maker-checker controls remain open.
