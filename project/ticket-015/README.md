# Ticket 015: Use ApiFit for bounded bilingual ask intents

- **ID**: ticket-015
- **Owner**: unresolved:human
- **Status**: IN_PROGRESS
- **Workflow state**: PUBLICATION
- **Created**: 2026-12-16

## Goal and scope

Resolve explicit read-only requests via ApiFit and bind the selected operation to the existing native parser. Keep unsupported language on the existing path. Test with and without the private package.

SESSION_EXECUTION_AUTHORIZATION: user requested ApiFit as a dependency in Semcod ask pilots, testing and quality improvements.

## Acceptance criteria

- [x] AC-01: Use the ApiFit library as a pinned optional pilot dependency for exact Polish and English queries.
- [x] AC-02: Keep native DSL and negation handling, verify operation allowlists and behavior without the dependency.

## Tracking boundary

This directory contains the minimal reviewed intent. Optional participant prose
and raw command logs are not required delivery output.

<!-- ticket-radar:start -->
## Ticket Radar

Initial planned-scope estimate; advisory only, not execution or merge approval.

| Measure | Initial assessment |
| --- | --- |
| Impact score | 56/100 |
| Complexity | M |
| Estimated effort | 57 min |
| Planning budget | 30 min |
| Split recommended | yes |

Diagnostics: RADAR-ACCEPTANCE-MISSING, RADAR-BUDGET-EXCEEDED.
<!-- ticket-radar:end -->

## Verification

71 tests passed with the pilot installed. Without it 70 passed and the integration test skipped. All 12 phrases across five supported actions matched their DSL identifiers. The installed CLI returned the registry for the Polish help question. The existing missing error catalog is visible in Wellman.

Both modes retain the host execution boundary. For the optional Python
3.11+ environment, install the host and the pinned dependency from the
approved wheel directory using the instructions in tests/apifit/requirements.txt.
The profile validated against the WellManifest NL-API registry schema.
