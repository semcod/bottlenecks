"""Regression cases for pipeline timing with repeated URNs and long queues."""

from bottlenecks import pipeline


def event(name, start, end, inputs=(), outputs=()):
    return {
        "kind": "log", "event_id": name, "status": "succeeded",
        "uri": {"op_path": "op/" + name},
        "urt": {"start": f"2026-12-16T19:00:{start:02}Z", "end": f"2026-12-16T19:00:{end:02}Z"},
        "inputs": [{"urn": key} for key in inputs],
        "outputs": [{"urn": key} for key in outputs],
    }


def test_reused_output_is_joined_as_of_consumer_start():
    records = [
        event("consumer", 31, 32, inputs=["urn:job", "urn:job"]),
        event("old", 1, 2, outputs=["urn:job"]),
        event("future", 34, 35, outputs=["urn:job"]),
        event("overlap", 28, 33, outputs=["urn:job"]),
        event("retry", 30, 31, outputs=["urn:job"]),
    ]
    for rows in (records, list(reversed(records))):
        report = pipeline.analyze_events(rows)
        assert report.summary["events"]["lineage_edges"] == 1
        assert not any(item.kind == "handoff-latency" for item in report.items)
        _, _, edges = pipeline._lineage_graph(pipeline._collect_runs(rows, None)[0])
        assert [(a["id"], b["id"]) for a, b in edges] == [("retry", "consumer")]


def test_consumer_before_first_completion_has_no_producer():
    records = [
        event("read", 1, 2, inputs=["urn:r"]),
        event("produce", 0, 3, outputs=["urn:r"]),
    ]
    assert pipeline.analyze_events(records).summary["events"]["lineage_edges"] == 0


def test_repeated_output_keeps_only_real_gap():
    records = [
        event("first", 1, 2, outputs=["urn:r"]),
        event("again", 5, 6, inputs=["urn:r"], outputs=["urn:r"]),
        event("last", 6, 8, inputs=["urn:r"]),
    ]
    result = pipeline.analyze_events(records)
    assert result.summary["events"]["critical_path"] == ["op/first", "op/again", "op/last"]
    gaps = [b.metrics["gap_s"] for b in result.items if b.kind == "handoff-latency"]
    assert gaps == [3.0]


def test_ambiguous_ids_preserve_statistics_without_false_edges():
    dup = event("dup", 1, 2, outputs=["urn:r"])
    records = [dup, dup, event("read", 4, 5, inputs=["urn:r"])]
    summary = pipeline.analyze_events(records).summary["events"]
    assert (summary["runs"], summary["lineage_edges"]) == (3, 0)


def test_same_instant_does_not_create_cycles():
    rows = [event(i, 2, 2, inputs=["urn:r"], outputs=["urn:r"]) for i in ("b", "a")]
    assert pipeline.analyze_events(rows).summary["events"]["lineage_edges"] == 1


def test_serial_pipeline_does_not_walk_every_suffix(monkeypatch):
    def unexpected(*args):
        raise AssertionError("no node can be a choke point in a serial pipeline")

    monkeypatch.setattr(pipeline, "_descendants", unexpected)
    rows = [{"name": str(i), "duration": 1, "deps": [str(i - 1)] if i else []} for i in range(4000)]
    summary = pipeline.analyze_dag(rows).summary["pipeline"]
    assert summary["makespan"] == 4000
    assert summary["critical_path"] == [str(i) for i in range(4000)]


def test_malformed_records_and_lineage_do_not_crash():
    import json
    from pathlib import Path

    records = [
        "bad-entry",
        None,
        123,
        {
            "kind": "log",
            "event_id": "ok-1",
            "status": "succeeded",
            "uri": {"op_path": "op/demo"},
            "urt": {"start": "2026-12-29T10:00:00Z", "end": "2026-12-29T10:00:02Z"},
            "inputs": "urn:str",
            "outputs": ["urn:raw", None, {"urn": "urn:ok"}, {"urn": 42}],
        },
    ]
    report = pipeline.analyze_events(records)
    assert report.summary["duration_coverage"] == {
        "parsed_records": 4,
        "matching_logs": 1,
        "other_kinds": 3,
        "outside_prefix": 0,
        "missing_bounds": 0,
        "invalid_bounds": 0,
        "measured": 1,
    }
    assert report.summary["events"]["runs"] == 1
    runs, _ = pipeline._collect_runs(records, None)
    assert runs[0]["inputs"] == []
    assert runs[0]["outputs"] == ["urn:ok"]

    try:
        from jsonschema import Draft202012Validator
    except ImportError:
        return
    manifest = json.loads((Path(__file__).resolve().parents[1] / "src" / "dockuri.json").read_text(encoding="utf-8"))
    out_schema = next(op["outputSchema"] for op in manifest["operations"] if op["id"] == "analyze_bottlenecks_events")
    Draft202012Validator(out_schema).validate(report.to_dict())
