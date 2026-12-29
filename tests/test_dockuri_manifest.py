from __future__ import annotations

import copy
import importlib
import json
import sys
import tempfile
import unittest
from pathlib import Path
from typing import Any

try:
    from jsonschema import Draft202012Validator
except ImportError:  # pragma: no cover - stdlib-only environment fallback
    Draft202012Validator = None  # type: ignore[assignment]

ROOT = Path(__file__).resolve().parent.parent
SRC_DIR = ROOT / "src"
PKG_DIR = SRC_DIR / "bottlenecks"
MANIFEST_PATH = SRC_DIR / "dockuri.json"

if str(SRC_DIR) not in sys.path:
    sys.path.insert(0, str(SRC_DIR))

EXPECTED_OPERATION_IDS = {
    "analyze_bottlenecks_source",
    "analyze_bottlenecks_pipeline",
    "analyze_bottlenecks_events",
    "analyze_bottlenecks_delivery",
    "analyze_bottlenecks_metrics",
    "render_bottlenecks_report",
}
ALLOWED_EFFECTS = {"pure", "read"}


def _reject_duplicate_keys(pairs: list[tuple[str, Any]]) -> dict[str, Any]:
    result: dict[str, Any] = {}
    for key, value in pairs:
        if key in result:
            raise ValueError(f"Duplicate JSON key: {key}")
        result[key] = value
    return result


def _load_manifest() -> dict[str, Any]:
    raw = MANIFEST_PATH.read_text(encoding="utf-8")
    data = json.loads(raw, object_pairs_hook=_reject_duplicate_keys)
    if not isinstance(data, dict):
        raise TypeError("Manifest root must be a JSON object")
    return data


def _resolve_runtime_ref(runtime_ref: str) -> Any:
    rel_path, attr_name = runtime_ref.split(":", 1)
    target = (ROOT / rel_path).resolve()
    pkg_root = PKG_DIR.resolve()
    if not target.is_relative_to(pkg_root) or not target.is_file():
        raise AssertionError(
            f"runtimeRef outside src/bottlenecks/ or missing: {runtime_ref}"
        )
    module = importlib.import_module(f"bottlenecks.{target.stem}")
    fn = getattr(module, attr_name)
    if not callable(fn):
        raise TypeError(f"runtimeRef target is not callable: {runtime_ref}")
    return fn


def _validate_output(schema: dict[str, Any], value: Any) -> None:
    if Draft202012Validator is not None:
        Draft202012Validator.check_schema(schema)
        Draft202012Validator(schema).validate(value)


class TestDockuriManifest(unittest.TestCase):
    def test_manifest_is_closed_pure_and_non_authoritative(self) -> None:
        manifest = _load_manifest()
        self.assertEqual(manifest.get("schema"), "wellmanifest.dockuri/manifest/v1")
        self.assertEqual(manifest.get("app"), "semcod-bottlenecks")
        self.assertEqual(
            manifest.get("repository"), "https://github.com/semcod/bottlenecks"
        )
        self.assertEqual(manifest.get("authority"), "catalog_only_no_execution_grant")
        self.assertIs(manifest.get("grants_execution_authority"), False)

        operations = manifest.get("operations")
        self.assertIsInstance(operations, list)
        self.assertEqual(len(operations), 6)

        seen_ids: set[str] = set()
        seen_uris: set[str] = set()
        for op in operations:
            self.assertIsInstance(op, dict)
            op_id = op.get("id")
            uri = op.get("uri")
            effects = op.get("effects")
            schema = op.get("inputSchema")
            output_schema = op.get("outputSchema")
            self.assertIsInstance(op_id, str)
            self.assertNotIn(op_id, seen_ids)
            seen_ids.add(op_id)

            self.assertIsInstance(uri, str)
            self.assertTrue(uri.startswith("proc://semcod-bottlenecks/"))
            self.assertTrue(uri.endswith("/v1"))
            self.assertNotIn(uri, seen_uris)
            seen_uris.add(uri)

            self.assertIsInstance(effects, list)
            self.assertTrue(effects)
            self.assertTrue(set(effects).issubset(ALLOWED_EFFECTS))

            self.assertIsInstance(schema, dict)
            self.assertEqual(schema.get("type"), "object")
            self.assertIs(schema.get("additionalProperties"), False)

            self.assertIsInstance(output_schema, dict)
            self.assertIn("type", output_schema)
            if Draft202012Validator is not None:
                Draft202012Validator.check_schema(output_schema)
            if op_id == "analyze_bottlenecks_events":
                summary_props = output_schema["properties"]["summary"]["properties"]
                self.assertIn("duration_coverage", summary_props)
                self.assertIn(
                    "missing_bounds",
                    summary_props["duration_coverage"]["required"],
                )
                self.assertIn(
                    "measured",
                    summary_props["duration_coverage"]["required"],
                )

        self.assertEqual(seen_ids, EXPECTED_OPERATION_IDS)

    def test_runtime_refs_resolve_and_invoke_all_six_operations(self) -> None:
        manifest = _load_manifest()
        ops_by_id = {op["id"]: op for op in manifest["operations"]}
        callables = {
            op_id: _resolve_runtime_ref(op["runtimeRef"])
            for op_id, op in ops_by_id.items()
        }
        self.assertEqual(set(callables.keys()), EXPECTED_OPERATION_IDS)

        analyze_source = callables["analyze_bottlenecks_source"]
        snippet = "for i in range(3):\n    for j in range(3):\n        pass\n"
        src_findings = analyze_source(snippet)
        self.assertTrue(any(item.kind == "nested-loops" for item in src_findings))
        _validate_output(
            ops_by_id["analyze_bottlenecks_source"]["outputSchema"],
            [item.to_dict() for item in src_findings],
        )

        analyze_pipeline = callables["analyze_bottlenecks_pipeline"]
        pipe_report = analyze_pipeline(
            {
                "stages": [
                    {"name": "build", "service_time": 0.5, "workers": 1},
                    {"name": "test", "service_time": 2.0, "workers": 1},
                ]
            }
        )
        self.assertEqual(pipe_report.summary["stages"]["limiting_stage"], "test")
        _validate_output(
            ops_by_id["analyze_bottlenecks_pipeline"]["outputSchema"],
            pipe_report.to_dict(),
        )

        analyze_events = callables["analyze_bottlenecks_events"]
        events_report = analyze_events([])
        self.assertEqual(events_report.items, [])
        _validate_output(
            ops_by_id["analyze_bottlenecks_events"]["outputSchema"],
            events_report.to_dict(),
        )

        missing_end_report = analyze_events(
            [
                {
                    "kind": "log",
                    "event_id": "open-run",
                    "status": "running",
                    "uri": {"op_path": "op/open-run"},
                    "urt": {"start": "2026-12-16T19:00:01Z"},
                }
            ]
        )
        missing_end_dict = missing_end_report.to_dict()
        self.assertEqual(missing_end_dict["summary"]["duration_coverage"]["missing_bounds"], 1)
        self.assertEqual(missing_end_dict["summary"]["duration_coverage"]["measured"], 0)
        _validate_output(
            ops_by_id["analyze_bottlenecks_events"]["outputSchema"],
            missing_end_dict,
        )

        analyze_delivery = callables["analyze_bottlenecks_delivery"]
        with tempfile.TemporaryDirectory() as tmp_dir:
            export_path = Path(tmp_dir) / "tickets.json"
            export_path.write_text(
                json.dumps([{"id": "T-1", "status": "done", "title": "ok"}]),
                encoding="utf-8",
            )
            delivery_report = analyze_delivery(
                str(export_path), repository="semcod/bottlenecks"
            )
            self.assertEqual(delivery_report.summary["projects_analyzed"], 1)
            _validate_output(
                ops_by_id["analyze_bottlenecks_delivery"]["outputSchema"],
                delivery_report.to_dict(),
            )

        analyze_metrics = callables["analyze_bottlenecks_metrics"]
        metrics_report = analyze_metrics(
            {"cpu_percent": 95.0, "mem_percent": 40.0, "cpu_count": 4}
        )
        self.assertTrue(
            any(item.kind == "cpu-saturation" for item in metrics_report.items)
        )
        _validate_output(
            ops_by_id["analyze_bottlenecks_metrics"]["outputSchema"],
            metrics_report.to_dict(),
        )

        render = callables["render_bottlenecks_report"]
        rendered_raw_json = render(metrics_report, fmt="json")
        rendered_text = render(metrics_report, fmt="text")
        rendered_md = render(metrics_report, fmt="markdown")
        for out in (rendered_raw_json, rendered_text, rendered_md):
            _validate_output(ops_by_id["render_bottlenecks_report"]["outputSchema"], out)
        rendered_json = json.loads(rendered_raw_json)
        self.assertIn("items", rendered_json)
        self.assertTrue(rendered_text.startswith("bottlenecks:"))
        self.assertTrue(rendered_md.startswith("# Bottlenecks report"))
        with self.assertRaises(ValueError):
            render(metrics_report, fmt="xml")

    def test_output_schema_rejects_invalid_payloads(self) -> None:
        if Draft202012Validator is None:
            self.skipTest("jsonschema not installed in stdlib-only interpreter")

        manifest = _load_manifest()
        ops_by_id = {op["id"]: op for op in manifest["operations"]}
        events_schema = ops_by_id["analyze_bottlenecks_events"]["outputSchema"]
        events_validator = Draft202012Validator(events_schema)
        metrics_validator = Draft202012Validator(
            ops_by_id["analyze_bottlenecks_metrics"]["outputSchema"]
        )

        valid_events = {
            "summary": {
                "check_episodes": {
                    "opened": 0,
                    "recovered": 0,
                    "without_observed_recovery": 0,
                },
                "duration_coverage": {
                    "parsed_records": 1,
                    "matching_logs": 1,
                    "other_kinds": 0,
                    "outside_prefix": 0,
                    "missing_bounds": 1,
                    "invalid_bounds": 0,
                    "measured": 0,
                },
                "events": {"runs": 0, "operations": 0},
            },
            "count": 0,
            "worst_severity": "info",
            "items": [],
        }
        self.assertTrue(events_validator.is_valid(valid_events))

        bad_severity = copy.deepcopy(valid_events)
        bad_severity["worst_severity"] = "accepted"
        self.assertFalse(events_validator.is_valid(bad_severity))

        missing_bound_field = copy.deepcopy(valid_events)
        del missing_bound_field["summary"]["duration_coverage"]["missing_bounds"]
        self.assertFalse(events_validator.is_valid(missing_bound_field))

        bad_score = {
            "summary": {},
            "count": 1,
            "worst_severity": "high",
            "items": [
                {
                    "domain": "system",
                    "kind": "cpu-saturation",
                    "location": "cpu",
                    "message": "too high",
                    "score": 1.5,
                    "severity": "high",
                    "suggestion": "scale",
                    "metrics": {},
                }
            ],
        }
        self.assertFalse(metrics_validator.is_valid(bad_score))
