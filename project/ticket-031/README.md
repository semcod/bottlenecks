# Ticket 031: Document PR merge latency bottlenecks (`PLF-44467`)

- **ID**: ticket-031
- **Owner**: agent:antigravity (authorized by Planfile `PLF-44467` / `semcod/bottlenecks#38`)
- **Status**: IN_PROGRESS
- **Workflow state**: VALIDATION
- **Workstream**: integration
- **Created**: 2026-12-31

## Goal and scope

Document the measured `nvidia` host baseline (CPU PSI `~79.5%`, load `107.96`, GPU `21% / 26C`, zRAM `16G/16G`, disk swap `/swap.img` `5.6G/8G`, OneDev queue latency) and propose non-bypass remediations for 2x `llama-server` CPU contention and orphaned-branch `GOV-BRANCH-LIFECYCLE-002` stalls (`cotutorial/cotutorial` `ticket/322-markdown-oql`). Zero host/service/branch mutations performed.

## Acceptance criteria

- [x] AC-01: Document measured host baseline (both `PLF-44467` intake baseline and fresh `2026-12-31T12:44Z` readback) and OneDev serial queue cost.
- [x] AC-02: Propose non-bypass remediations for 2x `llama-server` CPU contention and orphaned-branch `GOV-BRANCH-LIFECYCLE-002` blocking (`ticket/322-markdown-oql`).
