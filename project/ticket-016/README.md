# Ticket 016: Correct handoff timing and scale long pipeline analysis

- **ID**: ticket-016
- **Owner**: unresolved:human
- **Status**: IN_PROGRESS
- **Workflow state**: EDIT
- **Created**: 2026-12-16

## Goal and scope

SESSION_EXECUTION_AUTHORIZATION PLF-29705. Measure pipeline bottlenecks, repair erroneous URN handoff attribution and reduce analysis overhead on long queues. Keep the existing report contract.

## Acceptance criteria

- [x] AC-01: Use only completed upstream events, handle repeated outputs, retain deterministic critical paths and skip unnecessary reachability scans.

## Tracking boundary

This directory contains the minimal reviewed intent. Optional participant prose
and raw command logs are not required delivery output.

<!-- ticket-radar:start -->
## Ticket Radar

Initial planned-scope estimate; advisory only, not execution or merge approval.

| Measure | Initial assessment |
| --- | --- |
| Impact score | 52/100 |
| Complexity | M |
| Estimated effort | 51 min |
| Planning budget | 30 min |
| Split recommended | yes |

Diagnostics: RADAR-ACCEPTANCE-MISSING, RADAR-BUDGET-EXCEEDED.
<!-- ticket-radar:end -->

## Verification

A serial graph of 4,000 one-second tasks took 1.380 s to analyze before this change and 0.032 s after it (median of three local runs per revision). Both computed a 4,000 s critical path. The regression test checks traversal behavior without a host-specific time limit. Branch-heavy DAGs can still require repeated descendant walks.

The URTLog replay used a repeated output completed at seconds 2 and 31, then consumed at second 31. The old result included a 29 s handoff. The corrected report links the latest completed producer and emits no delay. Lineage inference relies on event IDs, matching URNs and comparable timestamps. It excludes ambiguous event IDs from edges while retaining them in operation metrics.
