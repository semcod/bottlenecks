# Ticket 025: Resource interface parity

- **ID**: ticket-025
- **Owner**: agent:codex
- **Status**: IN_PROGRESS
- **Workflow state**: VALIDATION
- **Created**: 2026-12-31

## Goal and scope

Verify PLF-26200 (G30, #30) on fixed resource snapshots. Exercise the
CLI, DSL, in-memory REST handler and MCP tool. Compare the decoded reports
with ApiFit in a test-only contract. Preserve the existing read profile.
No live sampling, network listener, process control or policy changes.

## Acceptance criteria

- [x] AC-01: All four interfaces preserve pressure, swap I/O in bytes per second and findings across three fixed windows. A partial input stays partial.
- [x] AC-02: ApiFit validates decoded results with the optional local dependency. Reject a changed unit and an invalid count. No command is executed by ApiFit.
- [x] AC-03: Run the focused and full test suites and the governance check.

## Tracking boundary

This directory contains the minimal reviewed intent. Optional participant prose
and raw command logs are not required delivery output.

<!-- ticket-radar:start -->
## Ticket Radar

Initial planned-scope estimate; advisory only, not execution or merge approval.

| Measure | Initial assessment |
| --- | --- |
| Impact score | 48/100 |
| Complexity | M |
| Estimated effort | 44 min |
| Planning budget | 30 min |
| Split recommended | yes |

Diagnostics: RADAR-ACCEPTANCE-MISSING, RADAR-BUDGET-EXCEEDED.
<!-- ticket-radar:end -->
