# PR Merge Latency Bottlenecks (`PLF-44467`)

- **Planfile ticket:** `PLF-44467` ([`semcod/bottlenecks#38`](https://github.com/semcod/bottlenecks/issues/38))
- **Repository ticket:** `ticket-031` (workstream `integration`, documentation only)
- **Production gate:** `HOLD` (no host service, branch, or lifecycle mutation performed by this document)

## Measured Host Baseline (`nvidia`, 2026-12-31)

| Metric | Earlier baseline (`PLF-44467` intake) | Fresh live readback (`2026-12-31T12:44Z`) |
| --- | --- | --- |
| CPU cores / load average | `16` cores, load `111.03` | `16` cores, load `107.96, 93.56, 82.66` |
| CPU PSI (`some`) | `~80%` | `avg10=79.46`, `avg60=77.67`, `avg300=74.99` (`full avg10=0.00`) |
| RTX 4060 GPU | busy `19%`, `27 C` | busy `21%`, `26 C`, `5480 MiB / 8188 MiB` |
| Swap (`zRAM` / disk) | zRAM `93.8%`, disk swap `0 KiB` | `/dev/zram0` `16G / 16G` (100%), `/swap.img` **`5.6G / 8G`** (degraded from `0 KiB`) |
| OneDev serial queue cost | `semcod/planfile`: `3096` tests / `219.41s` | `semcod/planfile#779` queued `13m21s` (`12:26:25Z → 12:39:46Z`) on initial head `66410f0286`, then re-queued after `main` moved via `#778` |

## Primary Bottlenecks Identified

### 1. 2x `llama-server` CPU Oversubscription Alongside OneDev Verification

Live process inspection at `2026-12-31T12:44Z` confirms two concurrent `llama-server` instances:

1. **`uritime-d1-2b.service` (PID `4445`):** CPU `04:04:21` in `4h42m` uptime (`86%`), running `-ngl 0 -t 5 -tb 5 -np 1` under `CPUQuota=100.00%`, `Nice=15`, `Slice=background-agents.slice` (`50-CPUQuota.conf` and `95-hostguard-background-slice.conf`). Five worker threads contend inside a single-core quota, driving live `oqllm-ollama-gate.service` timeouts (`1h ok=60, 502=168`; `24h ok=1394, 502=831`).
2. **Ollama `llama-server` (PID `491084`):** CPU `00:06:39` (`45%`), serving `qwen` multimodal model on GPU (`5480 MiB / 8188 MiB`).

### 2. Disk Swap Spill and Root Disk Headroom

`/dev/zram0` saturated at `16G / 16G` and disk swap `/swap.img` grew to `5.6G / 8G` (up from `0 KiB` at `09:00` and `1.70 GiB` at `13:21` CET). Root filesystem `/` sits at `95%` used (`99G` free).

### 3. Single Orphaned-Branch Blocking (`GOV-BRANCH-LIFECYCLE-002`)

Remote branch `origin/ticket/322-markdown-oql` remains present in `cotutorial/cotutorial` (verified read-only via `git branch -a`), which stalls unrelated PR throughput (e.g., `#437`/`#438`) when `GOV-BRANCH-LIFECYCLE-002` rejects new merges while an unmerged/orphaned branch exists.

## Non-Bypass Remediation Proposals (No Gates Weakened)

1. **Right-size `uritime-d1-2b.service` thread count to match `CPUQuota` (owner-approved host change):**
   - Change `-t 5 -tb 5` to `-t 1 -tb 1` (matching the ABBA measurement: median `10.28 → 7.16 s`, p95 `18.50 → 14.62 s`), or raise `CPUQuota` intentionally if CPU headroom permits. Keep service limits reversible and verify zero `502` regression without disabling `oqllm/proxy` admission bounds (`PLF-44410` / `ticket-150`).
2. **Separate OneDev verification scheduling from CPU-heavy local inference:**
   - Isolate OneDev executor CPU shares/slices from background `llama-server` workloads and monitor `avg60` CPU PSI before launching redundant parallel full-suite runs (`semcod/planfile` `3096` tests / `219.41s`). Do **not** skip required checks or relax `onedev/local-verify`.
3. **Batch `main` branch updates and preserve exact-head fencing:**
   - When multiple PRs queue against the same repository (`semcod/planfile#778/#779`), preserve strict exact-head verification rather than skipping re-verification on drifted bases; serialize merge-queue promotion cleanly to avoid wasted `13m+` runs.
4. **Resolve orphaned branches explicitly via owner/lifecycle policy:**
   - Reconcile `cotutorial/cotutorial` `ticket/322-markdown-oql` through its declared ticket owner (check worktree/lease/PR/ancestry before closing, archiving, or retiring). Never force-delete foreign branches or bypass `GOV-BRANCH-LIFECYCLE-002`.
5. **Restore swap and disk headroom safely (`PLF-26205`):**
   - Audit largest non-active build caches/images without touching active user data or repos (`fixos cleanup --threshold-gb 10` only with owner approval for deletion).
