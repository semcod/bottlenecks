"""Optional, local ApiFit routing for parameterless history, plan and help requests."""

from __future__ import annotations

from functools import lru_cache

from .dsl import DSLCommand

READ_ACTIONS = frozenset(
    {"history.list", "history.diff", "history.trend", "plan.list", "registry.list"}
)


@lru_cache(maxsize=1)
def _library():
    """Only import the optional pilot on the first natural language query."""
    try:
        from apifit.ask import ask
    except ModuleNotFoundError as exc:
        if exc.name not in ("apifit", "apifit.ask"):
            raise
        return None
    from apifit import Incompatible

    return ask, Incompatible


def profile(registry, lexicon):
    """Project the existing lexicon and the live registry onto a read-only CLI profile."""
    rows = []
    for intent in lexicon["intents"]:
        name = intent["action"]
        action = registry.get(name)
        if (
            name not in READ_ACTIONS
            or not action
            or not action.read_only
            or any(p.required for p in action.params)
        ):
            continue
        rows.append(
            {
                "id": name,
                "service": "bottlenecks",
                "title": action.title,
                "protocol": "cli",
                "readOnly": True,
                "effects": list(action.effects),
                "cli": {
                    "binary": "bottlenecks",
                    "commandTemplate": "bottlenecks dsl " + name,
                },
                "nlIntents": [
                    {"lang": lang, "phrases": list(phrases)}
                    for lang, phrases in intent.get("examples", {}).items()
                    if lang in ("pl", "en")
                ],
            }
        )
    return {
        "schema": "wellmanifest.api-registry/v1",
        "version": "1.0.0",
        "services": [{"id": "bottlenecks", "name": "Bottlenecks", "protocol": "cli"}],
        "endpoints": rows,
    }


def resolve(text, registry, lexicon):
    """Return a native command. The engine retains binding, authorization and execution."""
    library = _library()
    if library is None:
        return None
    ask, incompatible = library
    try:
        preview = ask(text, profile(registry, lexicon))
    except incompatible:
        return None
    name = preview.get("operation")
    if (
        name not in READ_ACTIONS
        or preview.get("schema") != "apifit/ask/v1"
        or preview.get("executed") is not False
        or preview.get("argv") != ["bottlenecks", "dsl", name]
    ):
        return None
    action = registry.get(name)
    if not action or not action.read_only or any(p.required for p in action.params):
        return None
    return DSLCommand(action.entity, action.operation)
