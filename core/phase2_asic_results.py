"""Normalize one pinned ordinary OpenROAD ASIC result without signoff claims."""

from __future__ import annotations

import csv
import hashlib
import io
import math
import re
from pathlib import Path
from typing import Any, Mapping


class AsicReportError(ValueError):
    def __init__(self, code: str, detail: str):
        self.code = code
        self.detail = detail
        super().__init__(f"{code}: {detail}")


_NUMBER = r"[-+]?(?:\d+(?:\.\d*)?|\.\d+)(?:[eE][-+]?\d+)?"
_WNS = re.compile(rf"^wns max\s+({_NUMBER})\s*$", re.M)
_TNS = re.compile(rf"^tns max\s+({_NUMBER})\s*$", re.M)
_CLOCK = re.compile(rf"^(\S+) period_min = ({_NUMBER}) fmax = ({_NUMBER})\s*$", re.M)
_SETUP = re.compile(r"^setup violation count\s+(\d+)\s*$", re.M)
_HOLD = re.compile(r"^hold violation count\s+(\d+)\s*$", re.M)
_POWER = re.compile(rf"^Total\s+({_NUMBER})\s+({_NUMBER})\s+({_NUMBER})\s+({_NUMBER})\s+100\.0%\s*$", re.M)


def _number(raw: Any, *, label: str, positive: bool = False) -> float:
    if isinstance(raw, bool):
        raise AsicReportError("invalid_measurement", label)
    try:
        value = float(raw)
    except (TypeError, ValueError) as exc:
        raise AsicReportError("invalid_measurement", label) from exc
    if not math.isfinite(value) or value < 0 or (positive and value == 0):
        raise AsicReportError("invalid_measurement", label)
    return value


def _one(pattern: re.Pattern[str], raw: str, label: str) -> re.Match[str]:
    matches = list(pattern.finditer(raw))
    if len(matches) != 1:
        raise AsicReportError("missing_or_ambiguous_measurement", label)
    return matches[0]


def _csv_area(raw: bytes) -> dict[str, Any]:
    try:
        reader = csv.DictReader(io.StringIO(raw.decode("utf-8")))
        if reader.fieldnames != ["Type", "Name", "Count", "Area"]:
            raise AsicReportError("invalid_report_header", "area CSV")
        rows = list(reader)
    except UnicodeError as exc:
        raise AsicReportError("invalid_report_encoding", "area CSV") from exc
    if not rows or any(set(row) != set(reader.fieldnames)
                       or any(value is None for value in row.values())
                       for row in rows):
        raise AsicReportError("invalid_report_header", "area CSV")
    def unique(row_type: str, name: str) -> Mapping[str, str]:
        found = [row for row in rows if row["Type"] == row_type and row["Name"] == name]
        if len(found) != 1:
            raise AsicReportError("missing_or_ambiguous_measurement", f"{row_type}:{name}")
        return found[0]
    total = _number(unique("Chip", "Total")["Area"], label="cell area", positive=True)
    sequential = _number(unique("Chip", "Sequential")["Area"], label="sequential area")
    if sequential > total:
        raise AsicReportError("contradictory_measurement", "sequential exceeds total")
    cells = [row for row in rows if row["Type"] == "Cell"]
    if not cells:
        raise AsicReportError("empty_measurement", "cell rows")
    cell_sum = sum(_number(row["Area"], label=f"cell:{row['Name']}") for row in cells)
    # Per-cell report rows are rounded to three decimals; the total is not.
    if abs(cell_sum - total) > max(0.01, len(cells) * 0.0006):
        raise AsicReportError("contradictory_measurement", "cell rows versus total")
    macro_rows = [row for row in rows if row["Type"] == "Macro"]
    macro_area = (sum(_number(row["Area"], label=f"macro:{row['Name']}")
                      for row in macro_rows) if macro_rows else None)
    physical_rows = [row for row in rows if row["Type"] == "Chip" and row["Name"] == "Footprint"]
    footprint = (_number(physical_rows[0]["Area"], label="footprint", positive=True)
                 if len(physical_rows) == 1 else None)
    filler_rows = [row for row in cells if re.search(r"(?:FILL|TAP)", row["Name"], re.I)]
    filler_tap = (sum(_number(row["Area"], label=f"filler:{row['Name']}")
                      for row in filler_rows) if filler_rows else None)
    return {"status": "measured", "unit": "library_area_unit",
            "standard_cell_area": total, "sequential_cell_area": sequential,
            "macro_area": macro_area, "physical_footprint_area": footprint,
            "filler_tap_area": filler_tap, "cell_row_count": len(cells)}


def _timing(raw: str, clock_binding: Mapping[str, Any]) -> dict[str, Any]:
    if not isinstance(clock_binding, Mapping) or clock_binding.get("verified") is not True:
        return {"status": "unavailable", "reason": "unbound_clock", "requested_period": None,
                "minimum_period": None, "achieved_fmax_mhz": None, "fmax_mhz": None,
                "clock_target_mhz": None, "wns": None, "tns": None}
    requested = _number(clock_binding.get("sdc_period"), label="SDC clock period", positive=True)
    requested_ns = _number(clock_binding.get("period_ns"), label="clock period ns", positive=True)
    if not isinstance(clock_binding.get("source_port"), str) or not clock_binding["source_port"]:
        raise AsicReportError("invalid_clock_binding", "source_port")
    unit = clock_binding.get("period_unit", "platform_time_unit")
    if not isinstance(unit, str) or not unit:
        raise AsicReportError("invalid_clock_binding", "period_unit")
    wns = float(_one(_WNS, raw, "WNS").group(1))
    if not math.isfinite(wns):
        raise AsicReportError("invalid_measurement", "WNS")
    tns = float(_one(_TNS, raw, "TNS").group(1))
    if not math.isfinite(tns) or tns > 0:
        raise AsicReportError("invalid_measurement", "TNS")
    clock = _one(_CLOCK, raw, "clock minimum period")
    minimum = _number(clock.group(2), label="minimum period", positive=True)
    fmax = _number(clock.group(3), label="Fmax", positive=True)
    setup = int(_one(_SETUP, raw, "setup violations").group(1))
    hold = int(_one(_HOLD, raw, "hold violations").group(1))
    if abs((requested - minimum) - wns) > max(0.05, abs(wns) * 0.001):
        raise AsicReportError("contradictory_measurement", "clock period versus WNS")
    # ORFS reports both the minimum period and an independently rounded MHz
    # number. A stale frequency field must not be used for comparison.
    period_ns = minimum * requested_ns / requested
    expected_fmax = 1000.0 / period_ns
    if abs(fmax - expected_fmax) > max(0.02, expected_fmax * 0.00001):
        raise AsicReportError("contradictory_measurement", "Fmax versus period")
    clock_target_mhz = 1000.0 / requested_ns
    return {"status": "measured", "tool_stage": "finish", "clock_name": clock.group(1),
            "source_port": clock_binding["source_port"], "requested_period": requested,
            "requested_period_ns": requested_ns,
            "minimum_period": minimum, "period_unit": unit, "achieved_fmax_mhz": fmax,
            "fmax_mhz": fmax, "clock_target_mhz": clock_target_mhz,
            "wns": wns, "tns": tns, "setup_violations": setup, "hold_violations": hold,
            "timing_objective": "met" if wns >= 0 and setup == 0 else "failed"}


def normalize_ordinary_asic(
    area_csv: str | Path | None, finish_report: str | Path | None, *,
    source_digest: str, target_digest: str, clock_binding: Mapping[str, Any],
    assumptions: Mapping[str, Any], last_stage: str = "finish",
    area_sha256: str | None = None, finish_sha256: str | None = None,
) -> dict[str, Any]:
    """Return independent area/timing/power decisions from exact saved reports.

    Raw power numbers remain candidates until voltage, corner, and activity
    are all pinned. The report is not a functional or signoff qualification.
    """
    if not isinstance(source_digest, str) or not re.fullmatch(r"[0-9a-f]{64}", source_digest):
        raise AsicReportError("invalid_source_digest", str(source_digest))
    if not isinstance(target_digest, str) or not re.fullmatch(r"[0-9a-f]{64}", target_digest):
        raise AsicReportError("invalid_target_digest", str(target_digest))
    if not isinstance(assumptions, Mapping):
        raise AsicReportError("invalid_assumptions", "assumptions")
    if last_stage not in {"synth", "floorplan", "place", "cts", "route", "finish"}:
        raise AsicReportError("invalid_stage", last_stage)
    def read_report(path: str | Path | None, expected: str | None, name: str) -> bytes | None:
        if path is None:
            if expected is not None:
                raise AsicReportError("missing_pinned_report", name)
            return None
        selected = Path(path)
        if selected.is_symlink() or not selected.is_file():
            raise AsicReportError("missing_pinned_report", name)
        raw = selected.read_bytes()
        if expected is not None:
            if not isinstance(expected, str) or not re.fullmatch(r"[0-9a-f]{64}", expected):
                raise AsicReportError("invalid_report_digest", name)
            if hashlib.sha256(raw).hexdigest() != expected:
                raise AsicReportError("changed_report", name)
        return raw
    csv_bytes = read_report(area_csv, area_sha256, "area CSV")
    finish_bytes = read_report(finish_report, finish_sha256, "finish report")
    if last_stage == "finish" and finish_bytes is None:
        raise AsicReportError("missing_final_report", "finish")
    if finish_bytes is not None and last_stage != "finish":
        raise AsicReportError("contradictory_stage", last_stage)
    try:
        finish_text = finish_bytes.decode("utf-8") if finish_bytes is not None else None
    except UnicodeError as exc:
        raise AsicReportError("invalid_report_encoding", "finish report") from exc
    if finish_text is not None and ("finish report_tns\n" not in finish_text
                                    or "finish report_power\n" not in finish_text):
        raise AsicReportError("truncated_finish_report", "stage markers")
    area = (_csv_area(csv_bytes) if csv_bytes is not None else
            {"status": "unavailable", "reason": "missing_area_report"})
    timing = (_timing(finish_text, clock_binding) if finish_text is not None else
              {"status": "unavailable", "reason": "finish_not_reached", "wns": None})
    raw_power_w = None
    if finish_text is not None:
        power_matches = list(_POWER.finditer(finish_text))
        if len(power_matches) > 1:
            raise AsicReportError("missing_or_ambiguous_measurement", "power summary")
        if power_matches:
            raw_power_w = _number(power_matches[0].group(4), label="power")
    pins = {key: assumptions.get(key) for key in ("voltage_v", "corner", "activity")}
    power_qualified = (_number(pins["voltage_v"], label="voltage", positive=True)
                       if pins["voltage_v"] is not None else None)
    activity = pins["activity"]
    activity_valid = (isinstance(activity, Mapping)
                      and activity.get("kind") in {"vectorless", "vcd", "saif"}
                      and isinstance(activity.get("sha256"), str)
                      and bool(re.fullmatch(r"[0-9a-f]{64}", activity["sha256"])))
    if (raw_power_w is None or power_qualified is None or not isinstance(pins["corner"], str) or not pins["corner"]
            or not activity_valid):
        power = {"status": "unavailable", "reason": ("finish_not_reached" if finish_text is None
                 else "power_report_missing" if raw_power_w is None
                 else "voltage_corner_or_activity_unpinned"),
                 "value_w": None, "raw_reported_value_w": raw_power_w}
    else:
        power = {"status": "estimated", "value_w": raw_power_w,
                 "unit": "W", "activity_source": dict(activity),
                 "voltage_v": power_qualified, "corner": pins["corner"]}
    return {"kind": "perf-ordinary-asic-result", "schema_version": "1.0.0",
            "source_digest": source_digest, "target_digest": target_digest,
            "tool_stage": last_stage, "area": area, "timing": timing,
            "power": power, "assumptions": dict(assumptions),
            "parser_provenance": {"name": "orfs_area_finish", "version": "1.1.0",
                                  "raw_format": "orfs-area-csv+finish-text",
                                  "raw_tool_version": None},
            "raw": {"area_csv_sha256": hashlib.sha256(csv_bytes).hexdigest() if csv_bytes else None,
                    "finish_report_sha256": hashlib.sha256(finish_bytes).hexdigest() if finish_bytes else None}}
