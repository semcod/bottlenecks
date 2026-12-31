# Ticket 032: Prepare bottlenecks 0.3.1

- **ID**: ticket-032
- **Owner**: antigravity
- **Status**: IN_PROGRESS
- **Workflow state**: EDIT
- **Created**: 2026-12-31

## Goal and scope

Bump `bottlenecks` from `0.3.0` to `0.3.1` (`VERSION`, `pyproject.toml`,
`uv.lock`) to prepare a release containing `#37` (`ticket-030`) and `#39`
(`ticket-031`, `PLF-44467`). Does not publish to PyPI or push tags.

## Acceptance criteria

- [x] AC-01: `VERSION`, `pyproject.toml`, and `bottlenecks` in `uv.lock` match `0.3.1`; `./project/governance-check.sh` and tests pass.

## Tracking boundary

This directory contains the minimal reviewed intent. Optional participant prose
and raw command logs are not required delivery output.
