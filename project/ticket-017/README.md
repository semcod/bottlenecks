# Ticket 017: Reduce fuzzy matching cost in bilingual ask while preserving ApiFit routing

- **ID**: ticket-017
- **Owner**: unresolved:human
- **Status**: IN_PROGRESS
- **Workflow state**: PUBLICATION
- **Created**: 2026-12-16

## Goal and scope

Use a bounded one-edit comparison for fallback stem matching. Keep ApiFit, negation, direct DSL and confirmation rules intact.

SESSION_EXECUTION_AUTHORIZATION: user requested continued rollout and performance improvements with semcod/bottlenecks.

## Acceptance criteria

- [x] AC-01: Match the original prefix distance predicate for exact matches, substitutions, insertions and deletions.
- [x] AC-02: Verify bilingual routing and compare the same parser workloads before and after the change.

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
