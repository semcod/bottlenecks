import json

import pytest

from bottlenecks import Engine, Ledger, render

GIB = 1024 ** 3
NVIDIA = {"source": "nvidia-smi", "local_id": "0", "pci_address": "00000000:01:00.0", "vram_total_bytes": 8 * GIB,
          "vram_used_bytes": 4 * GIB, "busy_percent": 20, "temperature_c": 50, "power_w": None}
DRM = {"source": "linux-drm", "local_id": "card1", "pci_address": "0000:01:00.0", "vram_total_bytes": None,
       "vram_used_bytes": None, "busy_percent": 99, "temperature_c": None, "power_w": None}
INTEL = dict(DRM, local_id="card0", pci_address="0000:00:02.0", busy_percent=None)


def write(path, *samples):
    path.write_text(json.dumps({"schema": "fixgpu.observation/v1-draft",
                                "samples": [{"devices": list(devices)} for devices in samples]}))
    return path


def run(source, baseline=None, engine=None):
    command = f"gpu.report source={source}" + (f" baseline={baseline}" if baseline else "")
    return (engine or Engine()).execute(command)


def test_compare_with_a_baseline(tmp_path):
    before = write(tmp_path / "before.json", [NVIDIA, DRM, INTEL])
    after = write(tmp_path / "after.json", [dict(NVIDIA, vram_used_bytes=7.6 * GIB, temperature_c=None), DRM, INTEL])
    result = run(after, before)
    assert result.success
    devices = result.report.summary["gpu"]["devices"]
    assert set(devices) == {"gpu 0000:01:00.0", "gpu 0000:00:02.0"}  # two rows, one card
    card = devices["gpu 0000:01:00.0"]
    assert card["vram_percent"] == {"value": 95.0, "baseline": 50.0, "change": 45.0}
    assert card["busy_percent"] == {"value": 20.0, "baseline": 20.0, "change": 0.0}
    assert card["temperature_c"] == {"value": "unknown", "baseline": 50.0, "change": "unknown"}
    assert card["power_w"] == {"value": "unknown", "baseline": "unknown", "change": "unknown"}
    assert {entry["value"] for entry in devices["gpu 0000:00:02.0"].values()} == {"unknown"}
    assert [item.kind for item in result.report.items if item.score] == ["gpu-memory"]
    text = render(result.report, "text")
    assert "VRAM 95% (change +45%)" in text
    assert "power unknown" in text


def test_median_ignores_missing_samples(tmp_path):
    samples = [[dict(NVIDIA, busy_percent=value)] for value in (10, 96, None, 95)]
    result = run(write(tmp_path / "report.json", *samples))
    entry = result.report.summary["gpu"]["devices"]["gpu 0000:01:00.0"]["busy_percent"]
    assert entry == {"value": 95.0}
    assert "gpu-busy" in {item.kind for item in result.report.items}


def test_history_shows_a_new_finding(tmp_path):
    engine = Engine(ledger=Ledger(tmp_path / "state"))
    path = write(tmp_path / "report.json", [NVIDIA])
    assert run(path, engine=engine).success
    write(path, [dict(NVIDIA, vram_used_bytes=8 * GIB)])
    assert run(path, engine=engine).success
    diff = engine.execute("history.diff action=gpu.report")
    assert "gpu-memory" in {item.kind for item in diff.report.items}


def test_report_without_a_gpu(tmp_path):
    result = run(write(tmp_path / "report.json", []))
    assert [item.kind for item in result.report.items] == ["gpu-not-observed"]


@pytest.mark.parametrize("data", [[], {"schema": "fixgpu.snapshot/v1-draft"},
                                  {"schema": "fixgpu.observation/v1-draft", "samples": []},
                                  {"schema": "fixgpu.observation/v1-draft", "samples": [{"devices": ["x"]}]}])
def test_other_documents_are_rejected(tmp_path, data):
    path = tmp_path / "report.json"
    path.write_text(json.dumps(data))
    assert not run(path).success
