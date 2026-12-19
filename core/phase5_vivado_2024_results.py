"""Qualify the selected Vivado 2024.2 core-only report set.

This parser is deliberately version and stage bound. A new Vivado format
requires a new raw corpus and independent qualification.
"""

from __future__ import annotations

import csv
import hashlib
import io
import math
import re
from pathlib import Path
from typing import Any, Mapping


class Vivado2024ReportError(ValueError):
    def __init__(self, code: str) -> None:
        self.code = code
        super().__init__(code)


_VERSION = "Vivado v.2024.2 (lin64) Build 5239630 Fri Nov 08 22:34:34 MST 2024"
_HEX = re.compile(r"[0-9a-f]{64}\Z")
_HEAD = re.compile(r"^\|\s*(Tool Version|Command|Design|Device|Design State)\s*:\s*(.*?)\s*$", re.M)
_RESOURCE = re.compile(
    r"^\|\s*(Slice LUTs\*?|Slice Registers|Block RAM Tile|DSPs)\s*\|"
    r"\s*(\d+)\s*\|\s*\d+\s*\|\s*\d+\s*\|"
    r"\s*(\d+)\s*\|\s*(\d+(?:\.\d+)?)\s*\|\s*$", re.M)
_NAMES = {"Slice LUTs": "lut", "Slice Registers": "register",
          "Block RAM Tile": "block_ram", "DSPs": "dsp"}


def _read(path: Path, digest: str) -> str:
    if (not isinstance(path, Path) or not path.is_absolute() or path.is_symlink()
            or not path.is_file() or not isinstance(digest, str)
            or not _HEX.fullmatch(digest)):
        raise Vivado2024ReportError("missing_pinned_report")
    data = path.read_bytes()
    if hashlib.sha256(data).hexdigest() != digest:
        raise Vivado2024ReportError("changed_report")
    try:
        return data.decode("utf-8")
    except UnicodeError as exc:
        raise Vivado2024ReportError("invalid_report_encoding") from exc


def _header(text: str, *, command: str, design: str, device: str,
            state: str) -> None:
    pairs = _HEAD.findall(text)
    headers = dict(pairs)
    if len(headers) != len(pairs):
        raise Vivado2024ReportError("ambiguous_header")
    if (headers.get("Tool Version") != _VERSION or
            not headers.get("Command", "").startswith(command) or
            headers.get("Design") != design or headers.get("Device") != device or
            headers.get("Design State", "").lower() != state):
        raise Vivado2024ReportError("unsupported_report_profile")


def _resources(text: str) -> dict[str, dict[str, Any]]:
    rows: dict[str, dict[str, Any]] = {}
    for label, used_text, available_text, percent_text in _RESOURCE.findall(text):
        name = _NAMES[label.rstrip("*")]
        used, available, percent = int(used_text), int(available_text), float(percent_text)
        if available <= 0 or used > available or abs(used * 100 / available - percent) > 0.015:
            raise Vivado2024ReportError("resource_ratio_mismatch")
        value = {"used": used, "available": available, "unit": "sites",
                 "utilization_percent": used * 100 / available}
        if name in rows and rows[name] != value:
            raise Vivado2024ReportError("ambiguous_resource")
        rows[name] = value
    if set(rows) != set(_NAMES.values()):
        raise Vivado2024ReportError("missing_resource")
    return rows


def _one(text: str, expression: str, code: str) -> re.Match[str]:
    matches = list(re.finditer(expression, text, re.M))
    if len(matches) != 1:
        raise Vivado2024ReportError(code)
    return matches[0]


def _same_count(text: str, expression: str, code: str) -> int:
    values = re.findall(expression, text, re.M)
    if not values or len(set(values)) != 1:
        raise Vivado2024ReportError(code)
    return int(values[0])


def normalize_selected_vivado_2024(
    *, reports: Mapping[str, tuple[Path, str]], expected_design: str,
    expected_part: str, expected_clock: str, expected_period_ns: float,
) -> dict[str, Any]:
    """Parse pinned synthesis, routed timing/utilization and vectorless power."""
    names = {"stage", "synthesis_utilization", "routed_utilization",
             "timing", "power", "csv", "route"}
    if set(reports) != names:
        raise Vivado2024ReportError("missing_pinned_report")
    raw = {name: _read(*reports[name]) for name in names}
    if raw["stage"] != "placed_routed\n":
        raise Vivado2024ReportError("unsupported_stage")
    if "fully routed nets" not in raw["route"] or "routing errors" not in raw["route"]:
        raise Vivado2024ReportError("missing_route_evidence")
    if not re.search(r"fully routed nets\.*\s*:\s*[1-9]\d*\s*:", raw["route"]):
        raise Vivado2024ReportError("missing_route_evidence")
    if not re.search(r"routing errors\.*\s*:\s*0\s*:\s*$", raw["route"], re.M):
        raise Vivado2024ReportError("route_errors")
    _header(raw["synthesis_utilization"], command="report_utilization", design=expected_design,
            device=expected_part, state="synthesized")
    _header(raw["routed_utilization"], command="report_utilization", design=expected_design,
            device=expected_part, state="routed")
    _header(raw["power"], command="report_power", design=expected_design,
            device=expected_part, state="routed")
    # Vivado's timing header abbreviates the device name (7a100t-csg324).
    timing_device = "7a100t-csg324" if expected_part == "xc7a100tcsg324-1" else ""
    _header(raw["timing"], command="report_timing_summary", design=expected_design,
            device=timing_device, state="routed")
    synthesis = _resources(raw["synthesis_utilization"])
    routed = _resources(raw["routed_utilization"])
    summary = raw["timing"].split("| Design Timing Summary", 1)
    if len(summary) != 2:
        raise Vivado2024ReportError("missing_timing_summary")
    values = _one(summary[1], r"^\s*(-?\d+\.\d+)\s+(-?\d+\.\d+)\s+\d+\s+(\d+)\s+",
                  "missing_timing_values")
    wns, tns, endpoints = float(values[1]), float(values[2]), int(values[3])
    if endpoints == 0:
        raise Vivado2024ReportError("empty_timing")
    clock = _one(raw["timing"],
                 r"^" + re.escape(expected_clock) +
                 r"\s+\{[^}]+\}\s+(\d+\.\d+)\s+(\d+\.\d+)\s*$",
                 "missing_clock")
    period_ns, target_mhz = float(clock[1]), float(clock[2])
    if (abs(period_ns - expected_period_ns) > 1e-6 or
            abs(target_mhz - 1000 / period_ns) > 0.001 or period_ns - wns <= 0):
        raise Vivado2024ReportError("clock_or_timing_mismatch")
    undelayed_inputs = _same_count(raw["timing"], r"^\s*5\. checking no_input_delay \((\d+)\)",
                                   "missing_constraint_coverage")
    undelayed_outputs = _same_count(raw["timing"], r"^\s*6\. checking no_output_delay \((\d+)\)",
                                    "missing_constraint_coverage")
    power = {}
    for label in ("Dynamic", "Device Static"):
        match = _one(raw["power"], r"^\|\s*" + label + r" \(W\)\s*\|\s*(\d+\.\d+)\s*\|",
                     "missing_power")
        power[label] = float(match[1])
    if not re.search(r"^\| Simulation Activity File\s*\| ---\s*\|", raw["power"], re.M):
        raise Vivado2024ReportError("unsupported_power_activity")
    if not re.search(r"^\| Process\s*:\s*typical\s*$", raw["power"], re.M):
        raise Vivado2024ReportError("unsupported_corner")
    reader = csv.DictReader(io.StringIO(raw["csv"]))
    if reader.fieldnames != ["Type", "Name", "Value"]:
        raise Vivado2024ReportError("invalid_csv")
    rows = list(reader)
    csv_values = {(row["Type"], row["Name"]): row["Value"] for row in rows}
    if len(csv_values) != len(rows):
        raise Vivado2024ReportError("ambiguous_csv")
    checks = {("Resource", "Total LUTs"): routed["lut"]["used"],
              ("Resource", "FFs"): routed["register"]["used"],
              ("Resource", "DSP Blocks"): routed["dsp"]["used"]}
    if any(csv_values.get(key) != str(value) for key, value in checks.items()):
        raise Vivado2024ReportError("csv_resource_mismatch")
    fmax_mhz = 1000 / (period_ns - wns)
    try:
        csv_fmax = float(csv_values[("FMAX (MHz)", expected_clock)])
    except (KeyError, TypeError, ValueError) as exc:
        raise Vivado2024ReportError("csv_timing_mismatch") from exc
    if not math.isfinite(csv_fmax) or abs(csv_fmax - fmax_mhz) > 0.02:
        raise Vivado2024ReportError("csv_timing_mismatch")
    if (csv_values.get(("Power", "Dynamic (W)")) != str(power["Dynamic"]) or
            csv_values.get(("Power", "Device Static (W)")) != str(power["Device Static"])):
        raise Vivado2024ReportError("csv_power_mismatch")
    return {
        "kind": "perf-vivado-selected-metrics", "schema_version": "1.0.0",
        "tool_version": _VERSION, "design": expected_design, "part": expected_part,
        "stage": "routed_out_of_context", "synthesis_resources": synthesis,
        "routed_resources": routed,
        "timing": {"status": "internal_clock_only", "clock": expected_clock,
                   "clock_target_mhz": target_mhz, "fmax_mhz": fmax_mhz,
                   "wns_ns": wns, "tns_ns": tns, "total_endpoints": endpoints,
                   "unconstrained_input_ports": undelayed_inputs,
                   "unconstrained_output_ports": undelayed_outputs},
        "power": {"status": "vectorless_estimate", "corner": "typical",
                  "activity_source": None, "dynamic_w": power["Dynamic"],
                  "device_static_w": power["Device Static"]},
        "parser_provenance": {"name": "vivado_selected_2024", "version": "1.0.0",
                              "raw_format": "vivado-2024.2-text-routed-ooc"},
        "raw_report_sha256": {name: digest for name, (_, digest) in reports.items()},
    }
