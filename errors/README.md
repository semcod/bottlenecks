# Bottlenecks Error Catalog

Consumer-facing index of runtime exceptions and validation errors raised by `semcod/bottlenecks` under `src/bottlenecks/`.

`bottlenecks` does not currently emit custom string error codes; boundary validation, ledger/plan execution, DSL parsing, and DAG checks raise typed Python exceptions with explicit diagnostic messages.

## Custom Exception Classes

| Class | Base | Source | Meaning |
|---|---|---|---|
| `LedgerNotConfigured` | `RuntimeError` | [`src/bottlenecks/ledger.py:50`](../src/bottlenecks/ledger.py#L50) | History or plan action invoked without `--state DIR` or `BOTTLENECKS_STATE_DIR` |
| `CycleError` | `ValueError` | [`src/bottlenecks/pipeline.py:21`](../src/bottlenecks/pipeline.py#L21) | Task dependency graph contains a cycle |

## Module Exceptions

| Module | Source | Exception | Condition |
|---|---|---|---|
| `actions` | [`src/bottlenecks/actions.py:30`](../src/bottlenecks/actions.py#L30) | `LedgerNotConfigured` | History/plan action requires configured state ledger |
| `actions` | [`src/bottlenecks/actions.py:43`](../src/bottlenecks/actions.py#L43) | `FileNotFoundError` | Referenced action script does not exist |
| `actions` | [`src/bottlenecks/actions.py:138-140`](../src/bottlenecks/actions.py#L138) | `ValueError`, `PermissionError` | Action cannot be scheduled, or executes code without `allow_process=true` |
| `delivery` | [`src/bottlenecks/delivery.py:30-192`](../src/bottlenecks/delivery.py#L30) | `ValueError` | Missing UTC offset, invalid queue snapshot/ticket record/ID/repository, `min_repeat < 2`, or wrong export format |
| `dsl` | [`src/bottlenecks/dsl.py:74-112`](../src/bottlenecks/dsl.py#L74) | `ValueError` | Malformed DSL envelope/command, invalid entity/operation identifier, missing `=`, or empty key |
| `engine` | [`src/bottlenecks/engine.py:63`](../src/bottlenecks/engine.py#L63) | `LookupError` | Unknown action ID (with optional close-match suggestion) |
| `engine` | [`src/bottlenecks/engine.py:66-72`](../src/bottlenecks/engine.py#L66) | `ValueError` | Unknown filter(s), unknown parameter(s), or missing required parameter |
| `engine` | [`src/bottlenecks/engine.py:200`](../src/bottlenecks/engine.py#L200) | `LedgerNotConfigured` | Plan execution requires `--state DIR` or `BOTTLENECKS_STATE_DIR` |
| `interfaces` | [`src/bottlenecks/interfaces.py:159-170`](../src/bottlenecks/interfaces.py#L159) | `ValueError` | Non-object tool arguments or missing non-empty `query`/`dsl_command` |
| `interfaces` | [`src/bottlenecks/interfaces.py:178`](../src/bottlenecks/interfaces.py#L178) | `LookupError` | Unknown MCP tool name |
| `ledger` | [`src/bottlenecks/ledger.py:77-193`](../src/bottlenecks/ledger.py#L77) | `ValueError` | Missing UTC offset, invalid duration, invalid record kind, or invalid intent status |
| `ledger` | [`src/bottlenecks/ledger.py:530`](../src/bottlenecks/ledger.py#L530) | `LookupError` | No recorded runs available to compare |
| `ledger` | [`src/bottlenecks/ledger.py:608`](../src/bottlenecks/ledger.py#L608) | `FileNotFoundError` | Missing `events.jsonl` at expected path |
| `pipeline` | [`src/bottlenecks/pipeline.py:33-203`](../src/bottlenecks/pipeline.py#L33) | `ValueError`, `CycleError` | Unknown dependency task, cyclic graph, or spec missing `tasks`/`stages` |
| `registry` | [`src/bottlenecks/registry.py:36-154`](../src/bottlenecks/registry.py#L36) | `ValueError`, `KeyError`, `LookupError` | Type/enum mismatch, unknown effect or param type, unknown arg key, or missing required param |
| `render` | [`src/bottlenecks/render.py:56`](../src/bottlenecks/render.py#L56) | `ValueError` | Unknown output format |

## See Also

- Documentation index: [`docs/README.md`](../docs/README.md)
- Release configuration: [`goal.yaml`](../goal.yaml)
