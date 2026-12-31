"""Findings and comparisons from saved ``fixgpu`` reports.

Reads the JSON that ``fixgpu --out`` writes and never queries the GPU. A report
does not name its host, so compare only reports that come from the same one.
"""

from __future__ import annotations

import json
import math
from pathlib import Path
from statistics import median
from typing import Any, Dict, List, Optional

from .models import Bottleneck, Report
from .system import _ramp

SCHEMA = "fixgpu.observation/v1-draft"
UNKNOWN = "unknown"
# metric: (label, unit)
METRICS = {
    "vram_percent": ("VRAM", "%"),
    "busy_percent": ("busy", "%"),
    "temperature_c": ("temperature", " °C"),
    "power_w": ("power", " W"),
}
RULES = {
    "vram_percent": ("gpu-memory", "GPU memory used", 99.0,
                     "check which workloads hold GPU memory before moving or shrinking them"),
    "busy_percent": ("gpu-busy", "GPU busy", 100.0,
                     "compare throughput and latency; a busy GPU is not a fault by itself"),
}
WARN_PERCENT = 90.0  # the threshold of fixgpu's own review

Devices = Dict[str, Dict[str, Optional[float]]]


def _number(value: Any) -> Optional[float]:
    if isinstance(value, bool) or not isinstance(value, (int, float)) or not math.isfinite(value) or value < 0:
        return None
    return float(value)


def _location(row: Dict[str, Any]) -> str:
    """Name the physical card: nvidia-smi and sysfs pad the PCI domain differently."""
    domain, separator, rest = str(row.get("pci_address") or "").partition(":")
    try:
        if separator:
            return f"gpu {int(domain, 16):04x}:{rest.lower()}"
    except ValueError:
        pass
    return f"gpu {row.get('source')}/{row.get('local_id')}"


def _metrics(row: Dict[str, Any]) -> Dict[str, Optional[float]]:
    values = {name: _number(row.get(name)) for name in METRICS}
    used, total = _number(row.get("vram_used_bytes")), _number(row.get("vram_total_bytes"))
    values["vram_percent"] = 100.0 * used / total if used is not None and total and used <= total else None
    if (values["busy_percent"] or 0.0) > 100.0:
        values["busy_percent"] = None
    return values


def _load(source: str) -> Dict[str, Any]:
    data = json.loads(Path(source).read_text(encoding="utf-8"))
    if not isinstance(data, dict) or data.get("schema") != SCHEMA:
        raise ValueError(f"expected a {SCHEMA} report")
    samples = data.get("samples")
    if not isinstance(samples, list) or not samples:
        raise ValueError("the report has no samples")
    for sample in samples:
        rows = sample.get("devices") if isinstance(sample, dict) else None
        if not isinstance(rows, list) or not all(isinstance(row, dict) for row in rows):
            raise ValueError("every sample needs a list of devices")
    return data


def _devices(data: Dict[str, Any]) -> Devices:
    """Return the median of every metric per physical card; None means never observed."""
    series: Dict[str, Dict[str, List[float]]] = {}
    for sample in data["samples"]:
        # One card can have a row per source; nvidia-smi knows more than sysfs.
        rows = sorted(sample["devices"], key=lambda row: row.get("source") != "nvidia-smi")
        merged: Devices = {}
        for row in rows:
            card = merged.setdefault(_location(row), dict.fromkeys(METRICS))
            for name, value in _metrics(row).items():
                if card[name] is None:
                    card[name] = value
        for location, card in merged.items():
            values = series.setdefault(location, {name: [] for name in METRICS})
            for name, value in card.items():
                if value is not None:
                    values[name].append(value)
    return {location: {name: median(seen) if seen else None for name, seen in values.items()}
            for location, values in series.items()}


def _shown(value: Optional[float]) -> Any:
    return UNKNOWN if value is None else round(value, 2)


def _text(name: str, entry: Dict[str, Any]) -> str:
    label, unit = METRICS[name]
    if entry["value"] == UNKNOWN:
        text = f"{label} {UNKNOWN}"
    else:
        text = f"{label} {entry['value']:.0f}{unit}"
    if "change" in entry:
        change = entry["change"]
        text += f" (change {change})" if change == UNKNOWN else f" (change {change:+.0f}{unit})"
    return text


def analyze_gpu(source: str, baseline: Optional[str] = None) -> Report:
    """Report GPU signals in ``source``, with the change since ``baseline`` if given."""
    data = _load(source)
    current = _devices(data)
    before = _devices(_load(baseline)) if baseline else None
    report = Report()
    summary: Dict[str, Any] = {}
    for location in sorted(current.keys() | (before or {}).keys()):
        now = current.get(location, dict.fromkeys(METRICS))
        entries: Dict[str, Dict[str, Any]] = {}
        for name in METRICS:
            entries[name] = {"value": _shown(now[name])}
            if before is not None:
                old = before.get(location, {}).get(name)
                change = now[name] - old if now[name] is not None and old is not None else None
                entries[name].update(baseline=_shown(old), change=_shown(change))
        summary[location] = entries
        for name, (kind, label, critical, suggestion) in RULES.items():
            value = now[name]
            if value is not None and (score := _ramp(value, WARN_PERCENT, critical)):
                report.items.append(Bottleneck("system", kind, location, f"{label} {value:.0f}%", score,
                                               suggestion=suggestion, metrics={name: value}))
        report.items.append(Bottleneck("system", "gpu-metrics", location,
                                       ", ".join(_text(name, entry) for name, entry in entries.items()), 0.0,
                                       metrics=entries))
    if not current:
        report.items.append(Bottleneck("system", "gpu-not-observed", "gpu", "the report contains no GPU", 0.0))
    report.summary["gpu"] = {"samples": len(data["samples"]), "devices": summary}
    return report

