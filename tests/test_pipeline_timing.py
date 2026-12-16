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
