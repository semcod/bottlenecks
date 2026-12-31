"""Scheduling across independent connections, process interruption and journal replay."""

import json
import multiprocessing
import os
import shutil
from contextlib import contextmanager
from pathlib import Path

import pytest

from bottlenecks.engine import Engine
from bottlenecks.ledger import Ledger, format_utc_us, parse_utc_us
from bottlenecks.registry import Action

AT = parse_utc_us("2026-12-31T10:00:00Z")
SECOND = 1_000_000


@pytest.fixture(autouse=True)
def private_state(monkeypatch):
    monkeypatch.delenv("URTLOG_STATE_DIR", raising=False)
    monkeypatch.delenv("BOTTLENECKS_STATE_DIR", raising=False)


@contextmanager
def worker(path, handler):
    engine = Engine(ledger=Ledger(path), translator=object())
    engine.registry.register(Action("fixture", "observe", "Test observation", handler, produces_report=False))
    try:
        yield engine
    finally:
        engine.close()


def schedule(engine, every=""):
    result = engine.execute(f'plan.schedule command="fixture.observe" at={format_utc_us(AT)} window=60s {every}')
    assert result.success, result.errors
    return result.data["plan"]


def journal(path):
    return [json.loads(line) for line in (path / "events.jsonl").read_text(encoding="utf-8").splitlines()]


def replay(path):
    copy = path / "replay"
    copy.mkdir()
    shutil.copyfile(path / "events.jsonl", copy / "events.jsonl")
    return copy


def hold_run(path, entered, release):
    def observe():
        entered.set()
        if not release.wait(25):
            raise TimeoutError("poller did not finish")
        return {"ok": True}

    with worker(path, observe) as engine:
        result = engine.run_due(AT)
        assert [r["status"] for r in result["executed"]] == ["OK"]


def test_independent_pollers_share_one_occurrence(tmp_path):
    ctx = multiprocessing.get_context("spawn")
    entered, release = ctx.Event(), ctx.Event()
    calls = []
    with worker(tmp_path, lambda: calls.append("duplicate")) as other:
        plan = schedule(other, "every=5m")
        child = ctx.Process(target=hold_run, args=(tmp_path, entered, release))
        child.start()
        try:
            assert entered.wait(20)
            overlap = other.run_due(AT + SECOND)
            late = other.run_due(AT + 61 * SECOND)
            # A handler never holds a database lock that prevents unrelated work.
            separate = schedule(other)
            unrelated = other.run_due(AT)
        finally:
            release.set()
            child.join(30)
            if child.is_alive():
                child.terminate()
                child.join(10)
        assert child.exitcode == 0
        assert overlap["executed"] == []
        assert late["canceled"] == []
        assert [r["plan"] for r in unrelated["executed"]] == [separate]
        assert len(calls) == 1
        runs = [r for r in other.ledger.runs() if r["cause"] == plan]
        assert [r["status"] for r in runs] == ["succeeded"]
        assert overlap["unresolved"] == [{"plan": plan, "run": runs[0]["run_id"]}]
        assert [p["urt"]["at_us"] for p in other.ledger.pending_plans()] == [AT + 300 * SECOND]


def fail_append(monkeypatch, path, when):
    original = Path.open

    def open_file(self, mode="r", *args, **kwargs):
        if self == path / "events.jsonl" and mode.startswith("a") and when():
            raise OSError("journal unavailable")
        return original(self, mode, *args, **kwargs)

    monkeypatch.setattr(Path, "open", open_file)


def test_claim_write_failure_does_not_invoke_handler(tmp_path, monkeypatch):
    calls = []
    with worker(tmp_path, lambda: calls.append(1)) as engine:
        plan = schedule(engine)
        with monkeypatch.context() as patch:
            fail_append(patch, tmp_path, lambda: True)
            result = engine.execute(f"plan.run_due now={format_utc_us(AT)}")
        assert not result.success
        assert calls == []
        assert [p["event_id"] for p in engine.ledger.pending_plans()] == [plan]
        assert [r["status"] for r in journal(tmp_path)] == ["planned"]
        assert engine.run_due(AT + 60 * SECOND)["executed"][0]["plan"] == plan
        assert calls == [1]


def test_missing_terminal_write_is_never_reclassified_or_retried(tmp_path, monkeypatch):
    calls = []
    with worker(tmp_path, lambda: calls.append(1)) as engine:
        plan = schedule(engine, "every=5m")
        with monkeypatch.context() as patch:
            fail_append(patch, tmp_path, lambda: bool(calls))
            result = engine.execute(f"plan.run_due now={format_utc_us(AT)}")
        assert not result.success and result.status == "EXECUTION_ERROR"
        assert result.errors[0]["code"] == "PLAN_OUTCOME_UNKNOWN"
        assert [r["status"] for r in journal(tmp_path)] == ["planned", "started"]
        unresolved = [{"plan": plan, "run": journal(tmp_path)[1]["run_id"]}]
        assert result.data["unresolved"] == unresolved
        assert engine.ledger.runs() == []
    for path in (tmp_path, replay(tmp_path)):
        with worker(path, lambda: calls.append(2)) as engine:
            assert engine.execute("plan.list").data == {"plans": [], "unresolved": unresolved}
            for offset in (0, 60, 61, 3600):
                result = engine.run_due(AT + offset * SECOND)
                assert not any(result[k] for k in ("executed", "canceled", "scheduled_next"))
                assert result["unresolved"] == unresolved
            assert engine.ledger.rebuild() == 2
            assert not engine.ledger.pending_plans()
    assert calls == [1]


def crash_on_flush(path, record_number):
    """Stop a disposable worker between durable JSONL and SQLite commit."""
    original = os.fsync
    count = 0

    def crash(fd):
        nonlocal count
        original(fd)
        count += 1
        if count == record_number:
            os._exit(73)

    with worker(path, lambda: (path / "observed").touch()) as engine:
        os.fsync = crash
        engine.run_due(AT)


@pytest.mark.parametrize("record_number", [1, 2], ids=["claim", "result"])
def test_crash_after_journal_before_commit(tmp_path, record_number):
    with worker(tmp_path, lambda: pytest.fail("unexpected retry")) as other:
        plan = schedule(other, "every=5m")
        ctx = multiprocessing.get_context("spawn")
        child = ctx.Process(target=crash_on_flush, args=(tmp_path, record_number))
        child.start()
        child.join(25)
        if child.is_alive():
            child.terminate()
            child.join(10)
        assert child.exitcode == 73
        assert (tmp_path / "observed").exists() == (record_number == 2)
        assert not other.run_due(AT)["executed"]  # already-open SQLite connection
    run_id = journal(tmp_path)[1]["run_id"]
    for path in (tmp_path, replay(tmp_path)):
        with worker(path, lambda: pytest.fail("unexpected retry")) as engine:
            engine.ledger.rebuild()
            state = engine.execute("plan.list").data
            if record_number == 1:
                assert state == {"plans": [], "unresolved": [{"plan": plan, "run": run_id}]}
                assert not engine.ledger.runs()
            else:
                assert [p["at"] for p in state["plans"]] == [format_utc_us(AT + 300 * SECOND)]
                assert [(r["run_id"], r["status"]) for r in engine.ledger.runs()] == [(run_id, "succeeded")]
            assert not engine.run_due(AT)["executed"]


def test_stale_snapshot_cannot_cancel_or_run_a_claimed_plan(tmp_path, monkeypatch):
    calls = []
    with worker(tmp_path, lambda: calls.append(1)) as owner, worker(tmp_path, lambda: calls.append(2)) as stale:
        plan = schedule(owner, "every=5m")
        snapshot = stale.ledger.pending_plans()
        monkeypatch.setattr(stale.ledger, "pending_plans", lambda: snapshot)
        first = owner.run_due(AT)
        assert [r["plan"] for r in first["executed"]] == [plan]
        for offset in (0, 61):
            poll = stale.run_due(AT + offset * SECOND)
            assert not any(poll[k] for k in ("executed", "canceled", "scheduled_next"))
        assert [r["status"] for r in journal(tmp_path)] == ["planned", "started", "succeeded", "planned"]
    assert calls == [1]


def test_interrupted_pair_recovers_just_one_successor(tmp_path):
    with worker(tmp_path, lambda: True) as engine:
        schedule(engine, "every=5m")
        expected = engine.run_due(AT)["scheduled_next"]
    path = replay(tmp_path)
    journal_path = path / "events.jsonl"
    journal_path.write_bytes(b"".join(journal_path.read_bytes().splitlines(keepends=True)[:-1]))
    with worker(path, lambda: True) as engine:
        pending = engine.ledger.pending_plans()
        assert [{"plan": p["event_id"], "at": p["urt"]["at"]} for p in pending] == expected
        assert len(engine.run_due(AT + 300 * SECOND)["executed"]) == 1
        assert not engine.run_due(AT + 300 * SECOND)["executed"]
        assert engine.ledger.rebuild() == 7
        assert len(engine.ledger.runs()) == 2


def test_torn_tail_is_never_skipped_and_rebuild_rolls_back(tmp_path):
    calls = []
    with worker(tmp_path, lambda: calls.append(1)) as engine:
        plan = schedule(engine)
        with (tmp_path / "events.jsonl").open("ab") as fh:
            fh.write(b'{"kind":"log"')
        with pytest.raises(ValueError, match="incomplete"):
            engine.run_due(AT)
        with pytest.raises(ValueError, match="incomplete"):
            engine.ledger.rebuild()
        assert engine.ledger.get(plan)["status"] == "planned"
    with pytest.raises(ValueError, match="incomplete"):
        Ledger(tmp_path)
    assert calls == []


def test_failed_handler_is_a_single_completed_run(tmp_path):
    def fail():
        raise RuntimeError("known failure")

    with worker(tmp_path, fail) as engine:
        plan = schedule(engine)
        run = engine.run_due(AT)["executed"][0]
        assert run["status"] == "EXECUTION_ERROR"
        assert not engine.run_due(AT)["executed"]
        assert engine.execute("plan.list").data == {"plans": []}
        assert [(r["cause"], r["run_id"], r["status"]) for r in engine.ledger.runs(limit=1)] == [
            (plan, run["run"], "failed")]
        assert [r["status"] for r in journal(tmp_path)] == ["planned", "started", "failed"]


def test_legacy_projection_upgrades_without_reexecution(tmp_path):
    with worker(tmp_path, lambda: True) as engine:
        schedule(engine)
        engine.run_due(AT)
        # Historical databases predate durable starts and the replay cursor.
        engine.ledger.conn.execute("DROP TABLE journal_position")
        engine.ledger.conn.execute("DELETE FROM events WHERE status='started'")
        engine.ledger.conn.commit()
    path = tmp_path / "events.jsonl"
    records = [r for r in journal(tmp_path) if r["status"] != "started"]
    path.write_text("".join(json.dumps(r) + "\n" for r in records), encoding="utf-8")
    with worker(tmp_path, lambda: pytest.fail("historical retry")) as engine:
        assert not engine.run_due(AT)["executed"]
        assert len(engine.ledger.runs()) == 1
        assert engine.ledger.rebuild() == 2


def test_lost_acknowledgement_is_reconciled_without_repeating(tmp_path, monkeypatch):
    calls = []
    with worker(tmp_path, lambda: calls.append(1)) as engine:
        plan = schedule(engine, "every=5m")
        original = engine.ledger.record_run

        def lose_ack(**kwargs):
            original(**kwargs)
            raise OSError("reply interrupted")

        monkeypatch.setattr(engine.ledger, "record_run", lose_ack)
        response = engine.execute(f"plan.run_due now={format_utc_us(AT)}")
        assert response.success
        run = response.data["executed"][0]
        assert run["plan"] == plan and run["status"] == "OK"
        assert len(response.data["scheduled_next"]) == 1
        assert run["run"] == engine.ledger.runs()[0]["run_id"]
        assert not engine.run_due(AT + SECOND)["executed"]
        assert [r["status"] for r in journal(tmp_path)] == ["planned", "started", "succeeded", "planned"]
    assert calls == [1]


def test_legacy_sqlite_only_outcome_blocks_unsafe_rebuild(tmp_path):
    with worker(tmp_path, lambda: True) as engine:
        schedule(engine)
        engine.run_due(AT)
        engine.ledger.conn.execute("DROP TABLE journal_position")
        engine.ledger.conn.execute("DELETE FROM events WHERE status='started'")
        engine.ledger.conn.commit()
    path = tmp_path / "events.jsonl"
    path.write_bytes(path.read_bytes().splitlines(keepends=True)[0])
    with pytest.raises(ValueError, match="legacy"):
        Ledger(tmp_path)


def test_only_the_original_result_can_settle_an_interrupted_claim(tmp_path, monkeypatch):
    captured = []
    calls = []
    with worker(tmp_path, lambda: calls.append(1)) as engine:
        plan = schedule(engine, "every=5m")
        original = engine.ledger._project_batch

        def interrupt(record):
            if record["status"] == "succeeded":
                captured.append(record)
                raise OSError("no durable result")
            return original(record)

        with monkeypatch.context() as patch:
            patch.setattr(engine.ledger, "_project_batch", interrupt)
            run = engine.run_due(AT)["unresolved"][0]["run"]
    with worker(tmp_path, lambda: calls.append(2)) as engine:
        ledger = engine.ledger
        assert captured[0]["run_id"] == run
        assert not ledger.cancel(ledger.get(plan), "misfire", at=AT + 61 * SECOND)
        assert not ledger.append(dict(captured[0], run_id="run-unrelated"))
        assert ledger.append(captured[0])
        assert not ledger.append(captured[0])
        assert not ledger.unresolved_plans()
        assert len(ledger.runs()) == 1
        assert [p["urt"]["at_us"] for p in ledger.pending_plans()] == [AT + 300 * SECOND]
        assert not engine.run_due(AT + SECOND)["executed"]
    assert calls == [1]


def test_simultaneous_misfires_keep_distinct_parents(tmp_path):
    with worker(tmp_path, lambda: pytest.fail("late handler")) as engine:
        plans = {schedule(engine), schedule(engine, "every=5m")}
        late = engine.run_due(AT + 3600 * SECOND)
        assert {r["plan"] for r in late["canceled"]} == plans
        assert {r["cause"] for r in engine.ledger.runs()} == plans
        assert [r["at"] for r in late["scheduled_next"]] == [format_utc_us(AT + 3600 * SECOND)]
