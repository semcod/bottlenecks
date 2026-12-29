# Ticket 023: add typed outputSchema contracts to src/dockuri.json for FLOW-DIAGNOSTICS

- **ID**: ticket-023
- **Owner**: agent:antigravity
- **Status**: IN_PROGRESS
- **Workflow state**: PUBLICATION
- **Created**: 2026-12-29
- **Authorization**: SESSION_EXECUTION_AUTHORIZATION

## Goal and scope

Add strict typed JSON Schema `outputSchema` definitions for all six operations in `src/dockuri.json` (including explicit `duration_coverage`, `check_episodes`, and `events` summary fields on `analyze_bottlenecks_events`) without modifying any runtime Python modules, and validate all live invocation outputs plus negative cases in `tests/test_dockuri_manifest.py`.

## Acceptance criteria

- [x] AC-01: All six operations in `src/dockuri.json` declare strict Draft 2020-12 `outputSchema` definitions matching real runtime outputs, including `duration_coverage` (`missing_bounds`, `measured`, etc.) for `analyze_bottlenecks_events`.
- [x] AC-02: `tests/test_dockuri_manifest.py` validates live outputs (including missing-end event latency), rejects invalid outputs via negative schema tests, and passes both stdlib `unittest` and `.venv` `pytest` suites.
- [x] AC-03: `wellman check` reports 0 errors and `./project/governance-check.sh` reports `GOV-PASS`.

## Tracking boundary

This directory contains the minimal reviewed intent. Optional participant prose
and raw command logs are not required delivery output.
