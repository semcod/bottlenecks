# Ticket 022: Add read-only DockURI v1 catalog and live conformance tests for Bottlenecks

- **ID**: ticket-022
- **Owner**: agent:antigravity
- **Status**: IN_PROGRESS
- **Workflow state**: EDIT
- **Created**: 2026-12-29

## Goal and scope

Expose a closed, non-authoritative DockURI v1 read-only catalog at
`src/dockuri.json` for six existing pure/read analysis and rendering helpers in
`src/bottlenecks/`, verified by a zero-skip stdlib conformance suite at
`tests/test_dockuri_manifest.py`.

Out of scope:
- Granting execution, review, merge, or approval authority.
- Modifying existing Bottlenecks analysis rules or adding runtime dependencies.
- Modifying files managed by `wellmanifest/new-project`.

## Acceptance criteria

- [x] AC-01: `test_dockuri_manifest.py` passes (2/2, 0 skipped) and full `pytest` passes.
- [x] AC-02: `./project/governance-check.sh` reports `GOV-PASS`.
- [x] AC-03: `wellman check --json` passes and native CoTutorial `fleet-check` produces a verified receipt.

## Tracking boundary

This directory contains the minimal reviewed intent. Optional participant prose
and raw command logs are not required delivery output.
