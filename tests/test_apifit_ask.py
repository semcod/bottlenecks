"""Compare the pilot with native DSL, including installations without ApiFit."""

import pytest

from bottlenecks import ask_profile
from bottlenecks.engine import Engine


def test_native_parser_without_extra(monkeypatch):
    monkeypatch.setattr(ask_profile, "_library", lambda: None)
    parser = Engine().parser
    assert parser.parse("show history").action_id == "history.list"
    assert parser.parse("nie pokazuj historii") is None


def test_direct_dsl_and_negation_precede_the_pilot(monkeypatch):
    monkeypatch.setattr(
        ask_profile, "resolve", lambda *args: pytest.fail("unexpected resolution")
    )
    parser = Engine().parser
    assert parser.parse("history.list limit=2").arguments["limit"] == "2"
    assert parser.parse("do not show history") is None


def test_effectful_suggestion_cannot_enter_native_dsl(monkeypatch):
    def suggest(*args):
        return {
            "schema": "apifit/ask/v1",
            "executed": False,
            "operation": "plan.run_due",
            "argv": ["bottlenecks", "dsl", "plan.run_due"],
        }

    monkeypatch.setattr(ask_profile, "_library", lambda: (suggest, ValueError))
    engine = Engine()
    assert ask_profile.resolve("help", engine.registry, engine.lexicon) is None
    assert "plan.run_due" not in {
        e["id"]
        for e in ask_profile.profile(engine.registry, engine.lexicon)["endpoints"]
    }


def test_real_lexicon_parity():
    pytest.importorskip("apifit.ask")
    engine = Engine()
    profile = ask_profile.profile(engine.registry, engine.lexicon)
    assert len(profile["endpoints"]) == 5
    for row in profile["endpoints"]:
        for intent in row["nlIntents"]:
            for phrase in intent["phrases"]:
                command = engine.parser.parse(phrase)
                assert engine.parser.last_trace["resolver"] == "apifit"
                assert command.action_id == row["id"]
                assert command.raw_dsl is None
                assert engine.compile(command)[2] == engine.compile(row["id"])[2]
    result = engine.ask("Co potrafisz?", allow_llm_fallback=False)
    assert result.success and result.meta["nl"]["trace"]["resolver"] == "apifit"
    assert engine.parser.parse("wykonaj zaplanowane skany").action_id == "plan.run_due"
    assert "resolver" not in engine.parser.last_trace
