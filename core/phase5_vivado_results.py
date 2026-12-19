"""Bounded Vivado 2021.2 optimized-design utilization report parser.

This diagnostic format has no qualified clock objective or placed timing. It
is kept separate from the selected ECP5 metrics result and cannot supply a
cross-target comparison row.
"""

from __future__ import annotations

import hashlib
import re
from pathlib import Path
from typing import Any


class VivadoReportError(ValueError):
    def __init__(self, code: str) -> None:
        self.code = code
        super().__init__(code)


_SHA = re.compile(r"[0-9a-f]{64}\Z")
_HEADER = re.compile(r"^\| (Tool Version|Command|Design|Device|Design State)\s*:\s*(.*?)\s*$", re.M)
_ROW = re.compile(
    r"^\|\s*(Slice LUTs\*|Slice Registers|Block RAM Tile|DSPs)\s*\|"
    r"\s*([0-9]+)\s*\|\s*[0-9]+\s*\|\s*[0-9]+\s*\|"
    r"\s*([0-9]+)\s*\|\s*([0-9]+(?:\.[0-9]+)?)\s*\|\s*$",
    re.M,
)
_NAMES = {"Slice LUTs*": "lut", "Slice Registers": "register",
          "Block RAM Tile": "block_ram", "DSPs": "dsp"}
_TOP_RESOURCE_ROW = re.compile(
    r"^\| ([^ |][^|]*?)\s*\|\s*([0-9]+)\s*\|\s*[0-9]+\s*\|"
    r"\s*[0-9]+\s*\|\s*[0-9]+\s*\|\s*[0-9]+(?:\.[0-9]+)?\s*\|\s*$",
    re.M,
)


def normalize_vivado_optimized_utilization(
    *, log_path: Path, log_sha256: str, expected_design: str, expected_part: str,
) -> dict[str, Any]:
    """Return exact optimized utilization while withholding clock/timing claims."""
    if (not isinstance(log_path, Path) or not log_path.is_absolute()
            or log_path.is_symlink() or not log_path.is_file()
            or not isinstance(log_sha256, str) or not _SHA.fullmatch(log_sha256)):
        raise VivadoReportError("missing_pinned_report")
    raw = log_path.read_bytes()
    if hashlib.sha256(raw).hexdigest() != log_sha256:
        raise VivadoReportError("changed_report")
    try:
        text = raw.decode("utf-8")
    except UnicodeError as exc:
        raise VivadoReportError("invalid_report_encoding") from exc
    if "opt_design completed successfully\n" not in text or "# report_utilization\n" not in text:
        raise VivadoReportError("missing_optimized_stage")
    section = text.split("# report_utilization\n", 1)[1]
    if "# report_timing\n" not in section:
        raise VivadoReportError("truncated_report")
    section = section.split("# report_timing\n", 1)[0]
    headers: dict[str, str] = {}
    for key, value in _HEADER.findall(section):
        if key in headers:
            raise VivadoReportError("ambiguous_report_header")
        headers[key] = value
    if (headers.get("Tool Version") !=
            "Vivado v.2021.2 (lin64) Build 3367213 Tue Oct 19 02:47:39 MDT 2021"
            or headers.get("Command") != "report_utilization"
            or headers.get("Design") != expected_design
            or headers.get("Device") != expected_part
            or headers.get("Design State") != "Optimized"):
        raise VivadoReportError("unsupported_report_profile")
    resources: dict[str, dict[str, Any]] = {}
    for name, used_text, available_text, reported_text in _ROW.findall(section):
        key = _NAMES[name]
        if key in resources:
            raise VivadoReportError("ambiguous_resource")
        used, available, reported = int(used_text), int(available_text), float(reported_text)
        if available <= 0 or used > available or abs(100 * used / available - reported) > 0.015:
            raise VivadoReportError("resource_ratio_mismatch")
        resources[key] = {"used": used, "available": available,
                          "utilization_percent": 100 * used / available,
                          "unit": "sites"}
    if set(resources) != set(_NAMES.values()):
        raise VivadoReportError("missing_resource")
    omitted_positive = [{"name": name.strip(), "used": int(used)}
                        for name, used in _TOP_RESOURCE_ROW.findall(section)
                        if int(used) > 0 and name.strip() not in _NAMES]
    return {"kind": "perf-vivado-optimized-utilization", "schema_version": "1.0.0",
            "measurement_status": "partial_optimized_unplaced",
            "design": expected_design, "part": expected_part,
            "resources": resources,
            "resource_accounting_status": "partial_known_subset",
            "omitted_positive_resources": omitted_positive,
            "timing": {"status": "unavailable", "reason": "unbound_clock_and_unplaced",
                       "clock_target_mhz": None, "fmax_mhz": None, "wns_ns": None},
            "power": {"status": "unavailable", "reason": "no_power_report"},
            "parser_provenance": {"name": "vivado_optimized_utilization",
                                  "version": "1.0.0", "raw_format": "vivado-2021.2-text",
                                  "raw_tool_version": headers["Tool Version"]},
            "raw_report_sha256": log_sha256}
