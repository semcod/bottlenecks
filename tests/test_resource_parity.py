"""G30. Exercise native interfaces with a fixed sampler and no transport sockets.

Run the additional mandatory-library check with the approved wheel from
tests/apifit/requirements.txt and PYTHONPATH=src python tests/test_resource_parity.py.
"""
import copy
import io
import json
from contextlib import redirect_stdout
from unittest.mock import patch

import pytest

from bottlenecks import cli, interfaces, system
from bottlenecks.engine import Engine


def _window(cpu, io, memory, swap, written):
    return {
        "cpu_percent": cpu, "swap_percent": swap,
        "pressure_avg60_percent": {"io": {"some": io}, "memory": {"some": memory}},
        "swap_io_bytes_per_second": {"in": 0, "out": written},
    }


WINDOWS = [
    (_window(12, 0, 0, 5, 0), set()),
    (_window(95, 31, 1, 5, 0), {"cpu-saturation", "io-pressure"}),
    (_window(24, 2, 22, 75, 3145728), {"memory-stall", "swapping"}),
    ({"cpu_percent": 12, "swap_percent": 5}, set()),
]


def _rest(engine):
    """Send an actual HTTP request through the handler using in-memory streams."""
    body = b'{"dsl":"system.sample"}'
    request = (b"POST /dsl HTTP/1.0\r\nContent-Type: application/json\r\n"
               b"Content-Length: %d\r\n\r\n" % len(body)) + body
    response = io.BytesIO()

    class MemoryRequest:
        def makefile(self, mode, buffering):
            return io.BytesIO(request)

        def sendall(self, data):
            response.write(data)

    interfaces.make_handler(engine)(MemoryRequest(), ("127.0.0.1", 0), None)
    headers, data = response.getvalue().split(b"\r\n\r\n", 1)
    assert headers.startswith(b"HTTP/1.0 200 ")
    return json.loads(data)


def _mcp(engine):
    message = interfaces.mcp_handle(engine, {
        "jsonrpc": "2.0", "id": 7, "method": "tools/call",
        "params": {"name": "execute_dsl", "arguments": {"dsl_command": "system.sample"}},
    })
    assert message["id"] == 7
    return json.loads(message["result"]["content"][0]["text"])


def reports(metrics):
    engine = Engine(ledger=None)
    stdout = io.StringIO()
    with patch.object(system, "collect_metrics", side_effect=lambda **kw: copy.deepcopy(metrics)) as sample:
        with patch.object(Engine, "from_env", return_value=engine), redirect_stdout(stdout):
            assert cli.run(["system", "--format", "json"]) == 0
        direct = engine.execute("system.sample").to_dict()
        replies = {"dsl": direct, "rest": _rest(engine), "mcp": _mcp(engine)}
        assert sample.call_count == 4

    # CLI JSON carries the full report. Only the envelope supplies the display count.
    raw = json.loads(stdout.getvalue())
    assert raw["count"] == len(raw["items"])
    result = {"cli": {"shown": len(raw["items"]), **raw}}
    for name, response in replies.items():
        assert response["success"] is True and response["status"] == "OK"
        assert not response["errors"] and response["meta"]["actionId"] == "system.sample"
        result[name] = response["data"]
    return result


@pytest.mark.parametrize("metrics,kinds", WINDOWS, ids=["quiet", "cpu-io", "swap", "partial"])
def test_system_reports(metrics, kinds):
    results = reports(metrics)
    for result in results.values():
        assert result["summary"]["system"] == metrics  # Missing observations must stay absent.
        assert result["count"] == result["shown"] == len(result["items"]) == len(kinds)
        assert {item["kind"] for item in result["items"]} == kinds
        assert result == results["dsl"]


def _object(**fields):
    return {"type": "object", "properties": fields, "required": list(fields), "additionalProperties": False}


def _contract(name, unit="B/s"):
    # These are inert decoded reply contracts. No live MCP tools or routes are registered.
    percent = {"type": "number", "x-apifit-unit": "%"}
    rate = {"type": "number", "x-apifit-unit": unit}
    traffic = _object(**{"in": rate, "out": rate})
    psi = _object(some=percent)
    summary = _object(cpu_percent=percent, swap_percent=percent,
                      pressure_avg60_percent=_object(io=psi, memory=psi), swap_io_bytes_per_second=traffic)
    summary["required"] = ["cpu_percent", "swap_percent"]
    detail = _object(cpu_percent=percent, swap_percent=percent, avg60_percent=psi, swap_io_bytes_per_second=traffic)
    detail["required"] = []
    text = {"type": "string"}
    count = {"type": "integer", "minimum": 0}
    finding = _object(domain={"const": "system"}, kind=text, severity=text, message=text, location=text,
                      suggestion=text, score={"type": "number"}, metrics=detail)
    output = _object(summary=_object(system=summary), count=count, shown=count, worst_severity=text,
                     items={"type": "array", "items": finding})
    return {"tools": [{"name": name, "x-apifit-id": "system.sample", "annotations": {"readOnlyHint": True},
                       "inputSchema": _object(), "outputSchema": output}]}


def _check_envelope(report, metrics):
    if type(report["count"]) is not int or type(report["shown"]) is not int:
        raise ValueError("invalid cardinality")
    if report["count"] != report["shown"] or report["count"] != len(report["items"]):
        raise ValueError("unexpected truncation")
    if report["summary"]["system"] != metrics:
        raise ValueError("different observations")
    for item in report["items"]:
        if item["kind"] == "swapping" and (
            item["metrics"].get("swap_io_bytes_per_second") != metrics.get("swap_io_bytes_per_second")
        ):
            raise ValueError("changed swap rate")


@pytest.mark.parametrize("field,bad,reason", [
    ("count", True, "invalid cardinality"),
    ("shown", 1, "unexpected truncation"),
    ("summary", {"system": {}}, "different observations"),
])
def test_reject_inconsistent_reports(field, bad, reason):
    metrics = WINDOWS[2][0]
    report = reports(metrics)["rest"]
    _check_envelope(report, metrics)
    with pytest.raises(ValueError, match=reason):
        _check_envelope({**report, field: bad}, metrics)


def test_swap_traffic_is_preserved_in_findings():
    metrics = WINDOWS[2][0]
    for report in reports(metrics).values():
        _check_envelope(report, metrics)
        swap, = [item for item in report["items"] if item["kind"] == "swapping"]
        swap["metrics"]["swap_io_bytes_per_second"] = {"in": 0, "out": 3}
        with pytest.raises(ValueError, match="changed swap rate"):
            _check_envelope(report, metrics)


def verify_apifit():
    """Explicit local integration gate. Missing or broken ApiFit is a hard failure here."""
    import apifit

    for metrics, _ in WINDOWS:
        results = reports(metrics)
        for name, result in results.items():
            _check_envelope(result, metrics)
            fit = apifit.fit(_contract("dsl"), _contract(name), "dsl", {}, reply=result)
            assert fit["executed"] is False and fit["responseStatus"] == "validated"
            assert fit["response"] == results["dsl"]

    result = reports(WINDOWS[2][0])["rest"]
    with pytest.raises(apifit.Incompatible, match="incompatible_semantics"):
        apifit.fit(_contract("dsl"), _contract("rest", "MiB/s"), "dsl", {}, reply=result)
    with pytest.raises(apifit.Incompatible, match="response_source"):
        apifit.fit(_contract("dsl"), _contract("rest"), "dsl", {}, reply={**result, "count": True})


if __name__ == "__main__":
    if not __debug__:
        raise RuntimeError("verification requires assertions")
    verify_apifit()
    print("ApiFit validated 16 decoded reports and rejected 2 incompatible replies")
