# Ticket 030: Prevent duplicate plan execution across concurrent polls and journal recovery

- **ID**: ticket-030
- **Owner**: agent:codex
- **Status**: IN_PROGRESS
- **Workflow state**: PUBLICATION
- **Created**: 2026-12-31

## Goal and scope

Two workers can run the same due occurrence. A failed journal write can
leave SQLite showing both success and cancellation, while a journal-only
restore enables another attempt. Give one worker the occurrence before it
calls the handler and persist its identity through recovery. Surface any
outcome that still needs reconciliation. All tests use local fixtures.

## Acceptance criteria

- [x] AC-01: Two independent processes polling one due plan invoke its handler once. Other plans can proceed and recurrence advances once.
- [x] AC-02: Failure before a durable claim prevents invocation. An interrupted attempt keeps its run ID and stays unavailable for execution or expiry until its outcome is known.
- [x] AC-03: SQLite restart and replay from JSONL agree after a failed write or lost acknowledgement. History shows one final outcome and no spurious cancellation.
- [x] AC-04: Focused tests, the full suite and repository governance checks pass.
