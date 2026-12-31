# Ticket 026: Compare saved fixgpu reports

- **ID**: ticket-026
- **Issue**: PLF-44451
- **Owner**: agent:claude
- **Status**: IN_PROGRESS
- **Workflow state**: EDIT
- **Created**: 2026-12-31

## Goal and scope

Read the JSON that `fixgpu --out` writes, report GPU signals and compare them
with an earlier report. The GPU is not queried.

## Acceptance criteria

- [x] AC-01: A fixed fixgpu report is compared in a test; unsupported metrics are shown as unknown.

## Authorization

`SESSION_EXECUTION_AUTHORIZATION`: the user asked to continue the remaining
fixgpu tickets on 2026-12-31. The independent Validator decides on the merge.
