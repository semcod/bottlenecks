# Ticket 024: guard-analyze-events-against-malformed-records-and-lineage

- **ID**: ticket-024
- **Owner**: agent:antigravity
- **Status**: IN_PROGRESS
- **Workflow state**: VALIDATION
- **Created**: 2026-12-29

## Goal and scope

Prevent `AttributeError` crashes in `src/bottlenecks/pipeline.py` (`analyze_events`, `_collect_runs`, `_check_episode_report`) when event windows contain non-mapping entries or malformed `inputs`/`outputs` lineage values.

- Count non-mapping entries as `other_kinds` in `duration_coverage` and skip them in `_check_episode_report`.
- Add `_extract_urns()` to ignore non-sequence/string/bytes containers and non-mapping items, retaining only non-empty string `urn` values.

## Acceptance criteria

- [x] AC-01: `test_malformed_records_and_lineage_do_not_crash` passes and validates against `src/dockuri.json`.
- [x] AC-02: Full `tests` suite passes.
- [x] AC-03: `ruff`, `wellman check`, and `./project/governance-check.sh` report 0 errors.

## Tracking boundary

This directory contains the minimal reviewed intent. Optional participant prose and raw command logs are not required delivery output.
