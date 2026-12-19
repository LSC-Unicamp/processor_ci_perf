"""Typed FPGA core metrics from pinned ECP5 backend reports.

This parser measures a standalone core. It never produces a bitstream or a
board-qualified result, and it keeps synthesis-only utilization distinct from
implementation timing.
"""

from __future__ import annotations

import csv
import hashlib
import io
import json
import math
import re
from collections import Counter
from pathlib import Path
from typing import Any, Mapping


class FpgaMetricsError(ValueError):
    def __init__(self, code: str, detail: str = "") -> None:
        self.code = code
        super().__init__(f"{code}: {detail}" if detail else code)


def _pinned(path: Path | None, expected: str | None, label: str) -> bytes:
    if (not isinstance(path, Path) or not path.is_absolute() or path.is_symlink()
            or not path.is_file() or not isinstance(expected, str)
            or re.fullmatch(r"[0-9a-f]{64}", expected) is None):
        raise FpgaMetricsError("missing_pinned_report", label)
    raw = path.read_bytes()
    if hashlib.sha256(raw).hexdigest() != expected:
        raise FpgaMetricsError("changed_report", label)
    return raw


def _finite(value: Any, label: str, *, positive: bool = False) -> float:
    if isinstance(value, bool) or not isinstance(value, (int, float, str)):
        raise FpgaMetricsError("invalid_metric", label)
    try:
        parsed = float(value)
    except (TypeError, ValueError) as exc:
        raise FpgaMetricsError("invalid_metric", label) from exc
    if not math.isfinite(parsed) or (parsed <= 0 if positive else parsed < 0):
        raise FpgaMetricsError("invalid_metric", label)
    return parsed


def _integer(value: Any, label: str) -> int:
    if isinstance(value, bool) or not isinstance(value, (int, str)):
        raise FpgaMetricsError("invalid_metric", label)
    text = str(value)
    if re.fullmatch(r"[0-9]+", text) is None:
        raise FpgaMetricsError("invalid_metric", label)
    return int(text)


def _percent(value: str, label: str, *, bounded: bool = True) -> float:
    if not isinstance(value, str) or re.fullmatch(r"[0-9]+(?:\.[0-9]+)?%", value) is None:
        raise FpgaMetricsError("invalid_metric", label)
    number = _finite(value[:-1], label)
    if bounded and number > 100:
        raise FpgaMetricsError("invalid_metric", label)
    return number


def _rows(raw: bytes) -> dict[str, dict[str, str]]:
    try:
        reader = csv.DictReader(io.StringIO(raw.decode("utf-8-sig")))
        if reader.fieldnames != ["Resource", "Used", "Available", "Utilization %"]:
            raise FpgaMetricsError("invalid_utilization_report", "header")
        rows = list(reader)
    except UnicodeError as exc:
        raise FpgaMetricsError("invalid_utilization_report", "encoding") from exc
    if not rows:
        raise FpgaMetricsError("empty_utilization_report")
    selected: dict[str, dict[str, str]] = {}
    for row in rows:
        name = row.get("Resource")
        if (not isinstance(name, str) or re.fullmatch(r"[A-Z0-9_]+", name) is None
                or name in selected or set(row) != set(reader.fieldnames)):
            raise FpgaMetricsError("invalid_utilization_report", str(name))
        selected[name] = row
    return selected


def _pnr(raw: bytes) -> dict[str, Any]:
    try:
        report = json.loads(raw)
    except (UnicodeError, ValueError) as exc:
        raise FpgaMetricsError("invalid_implementation_report") from exc
    if (not isinstance(report, dict) or not isinstance(report.get("fmax"), dict)
            or not isinstance(report.get("utilization"), dict)):
        raise FpgaMetricsError("invalid_implementation_report")
    return report


def normalize_fpga_metrics(
    *, report_path: Path, report_sha256: str, source_digest: str,
    target_digest: str, target_clock_mhz: float, clock_binding: Mapping[str, Any],
    last_stage: str, pnr_path: Path | None = None, pnr_sha256: str | None = None,
    synth_json_path: Path | None = None, synth_json_sha256: str | None = None,
    mapped_top: str | None = None,
    backend: str = "ecp5-nextpnr",
) -> dict[str, Any]:
    """Normalize one pinned selected ECP5 core-metrics report.

    PNR utilization is the authority for a placed job; CSV rows must agree
    exactly on used/available counts. A synthesis-only CSV remains partial.
    The CSV FMAX row is a legacy encoding, not a resource.
    """
    if backend != "ecp5-nextpnr" or last_stage not in {"synth", "place", "route"}:
        raise FpgaMetricsError("unsupported_metrics_profile", backend)
    if (not isinstance(source_digest, str) or not isinstance(target_digest, str)
            or re.fullmatch(r"[0-9a-f]{64}", source_digest) is None
            or re.fullmatch(r"[0-9a-f]{64}", target_digest) is None):
        raise FpgaMetricsError("missing_job_identity")
    requested = _finite(target_clock_mhz, "target_clock_mhz", positive=True)
    rows = _rows(_pinned(report_path, report_sha256, "csv"))
    legacy_fmax = rows.pop("FMAX", None)
    if not rows:
        raise FpgaMetricsError("empty_utilization_report")
    resources: dict[str, dict[str, Any]] = {}
    for name, row in rows.items():
        used = _integer(row["Used"], name + ":used")
        available = _integer(row["Available"], name + ":available")
        reported = _percent(row["Utilization %"], name + ":percent")
        if available == 0 and used:
            raise FpgaMetricsError("invalid_metric", name + ":zero_available")
        computed = 100 * used / available if available else None
        if computed is not None and abs(computed - reported) > 0.51:
            raise FpgaMetricsError("utilization_mismatch", name)
        resources[name] = {"used": used, "available": available,
                           "utilization_percent": computed,
                           "status": "measured" if available else "zero_available",
                           "unit": "cells"}
    report: dict[str, Any] | None = None
    if pnr_path is not None or pnr_sha256 is not None:
        report = _pnr(_pinned(pnr_path, pnr_sha256, "pnr"))
        pnr_resources = report["utilization"]
        if set(resources) != set(pnr_resources):
            raise FpgaMetricsError("resource_set_mismatch")
        for name, item in resources.items():
            observed = pnr_resources[name]
            if (not isinstance(observed, dict)
                    or _integer(observed.get("used"), name) != item["used"]
                    or _integer(observed.get("available"), name) != item["available"]):
                raise FpgaMetricsError("resource_count_mismatch", name)
    if last_stage in {"place", "route"} and report is None:
        raise FpgaMetricsError("missing_implementation_evidence")
    if last_stage == "synth" and report is not None:
        raise FpgaMetricsError("stage_report_mismatch")
    mapped_cells: dict[str, int] = {}
    unreported_cells: dict[str, int] = {}
    if synth_json_path is not None or synth_json_sha256 is not None:
        if last_stage != "synth" or not isinstance(mapped_top, str) or not mapped_top:
            raise FpgaMetricsError("invalid_synthesis_context")
        try:
            synth = json.loads(_pinned(synth_json_path, synth_json_sha256, "synth_json"))
        except (UnicodeError, ValueError) as exc:
            raise FpgaMetricsError("invalid_synthesis_report") from exc
        modules = synth.get("modules") if isinstance(synth, dict) else None
        selected = modules.get(mapped_top) if isinstance(modules, dict) else None
        cells = selected.get("cells") if isinstance(selected, dict) else None
        if not isinstance(cells, dict) or not cells:
            raise FpgaMetricsError("missing_mapped_top", mapped_top)
        counts = Counter(cell.get("type") for cell in cells.values()
                         if isinstance(cell, dict))
        if (not all(isinstance(name, str) for name in counts)
                or ("TRELLIS_COMB" in resources
                    and counts.get("LUT4", 0) != resources["TRELLIS_COMB"]["used"])
                or ("TRELLIS_FF" in resources
                    and counts.get("TRELLIS_FF", 0) != resources["TRELLIS_FF"]["used"])):
            raise FpgaMetricsError("synthesis_accounting_mismatch")
        mapped_cells = {name: int(counts[name]) for name in
                        ("LUT4", "TRELLIS_FF", "DP16KD", "TRELLIS_DPR16X4")
                        if counts.get(name, 0) > 0}
        for name in ("DP16KD", "TRELLIS_DPR16X4"):
            if counts.get(name, 0) > 0 and name not in resources:
                unreported_cells[name] = int(counts[name])
    # ECP5 RAMW are distributed RAM write ports; DP16KD is block RAM.
    groups = {"lut": "TRELLIS_COMB", "register": "TRELLIS_FF",
              "block_ram": "DP16KD", "distributed_ram_write": "TRELLIS_RAMW"}
    summary = {label: resources[name] if name in resources else
               {"status": "unavailable", "reason": "resource_not_reported"}
               for label, name in groups.items()}
    unsupported = sorted(name for name, item in resources.items()
                         if name not in {"ALU54B", "CLKDIVF", "DCCA", "DCSC", "DCUA",
                                         "DDRDLL", "DLLDELD", "DP16KD", "DQSBUFM", "DTR",
                                         "ECLKBRIDGECS", "ECLKSYNCB", "EHXPLLL", "EXTREFB",
                                         "GND", "GSR", "IOLOGIC", "JTAGG", "MULT18X18D",
                                         "OSCG", "PCSCLKDIV", "SEDGA", "SIOLOGIC",
                                         "TRELLIS_COMB", "TRELLIS_ECLKBUF", "TRELLIS_FF",
                                         "TRELLIS_IO", "TRELLIS_RAMW", "USRMCLK", "VCC"}
                         and item["used"] > 0)
    unsupported = sorted(set(unsupported) | set(unreported_cells))
    timing: dict[str, Any] = {"status": "unavailable", "reason": "implementation_not_reached",
                              "requested_clock_mhz": requested, "achieved_fmax_mhz": None,
                              "clock_target_mhz": requested, "fmax_mhz": None,
                              "wns_ns": None, "timing_objective": "unavailable"}
    if report is not None:
        clock_name = clock_binding.get("port") if isinstance(clock_binding, Mapping) else None
        clock_ports = clock_binding.get("ports") if isinstance(clock_binding, Mapping) else None
        bound = (clock_binding.get("source_verified") is True
                 and clock_binding.get("constraint_verified") is True)
        clocks = report["fmax"]
        if isinstance(clock_ports, list):
            if (clock_name is not None or not clock_ports
                    or any(not isinstance(port, str) or not port for port in clock_ports)
                    or len(set(clock_ports)) != len(clock_ports)):
                raise FpgaMetricsError("ambiguous_implementation_clock")
            selected_ports = clock_ports
        else:
            selected_ports = [clock_name] if isinstance(clock_name, str) else []
        if not bound or not selected_ports or not set(selected_ports).issubset(clocks):
            raise FpgaMetricsError("unbound_implementation_clock")
        if set(clocks) != set(selected_ports):
            raise FpgaMetricsError("ambiguous_implementation_clock")
        per_clock = {}
        for port in selected_ports:
            entry = clocks[port]
            if not isinstance(entry, Mapping):
                raise FpgaMetricsError("invalid_implementation_report", "fmax")
            frequency = _finite(entry.get("achieved"), "fmax", positive=True)
            constrained = _finite(entry.get("constraint"), "constraint", positive=True)
            if abs(constrained - requested) > 0.005:
                raise FpgaMetricsError("target_clock_mismatch")
            per_clock[port] = {"achieved_fmax_mhz": frequency,
                               "constraint_mhz": constrained,
                               "timing_objective": "met" if frequency >= requested else "failed"}
        achieved = min(item["achieved_fmax_mhz"] for item in per_clock.values())
        if legacy_fmax is not None:
            csv_target = _finite(legacy_fmax["Used"], "csv_target", positive=True)
            csv_fmax = _finite(legacy_fmax["Available"], "csv_fmax", positive=True)
            csv_ratio = _percent(legacy_fmax["Utilization %"], "csv_fmax_percent",
                                 bounded=False)
            if abs(csv_target - requested) > 0.005 or abs(csv_fmax - achieved) > 0.005:
                raise FpgaMetricsError("fmax_report_mismatch")
            if abs(csv_ratio - (100 * csv_target / csv_fmax)) > 0.02:
                raise FpgaMetricsError("fmax_report_mismatch", "CSV ratio")
        timing = {"status": "measured_ooc_internal_clock",
                  "reason": "port_and_clock_coverage_not_board_qualified",
                  "requested_clock_mhz": requested,
                  "achieved_fmax_mhz": achieved,
                  "clock_target_mhz": requested, "fmax_mhz": achieved,
                  "wns_ns": None,
                  "timing_objective": "met" if achieved >= requested else "failed",
                  **({"clock_port": clock_name} if clock_name is not None else
                     {"clock_ports": selected_ports, "per_clock": per_clock})}
    elif legacy_fmax is not None:
        # A synthesis-only CSV may contain an FMAX row from a stale report.
        # It must not become a timing measurement.
        _finite(legacy_fmax["Used"], "csv_target", positive=True)
        _finite(legacy_fmax["Available"], "csv_fmax", positive=True)
        _percent(legacy_fmax["Utilization %"], "csv_fmax_percent", bounded=False)
    return {"kind": "perf-fpga-core-metrics", "schema_version": "1.0.0",
            "source_stage": "fpga_metrics", "tool_stage": last_stage,
            "backend": backend, "source_digest": source_digest,
            "target_digest": target_digest,
            "measurement_status": "measured_ooc" if report else "partial_synthesis",
            "validity_reason": ("placed_report_and_source_bound_clock_verified" if report
                                else "implementation_not_reached"),
            "resources": resources, "summary": summary,
            "unsupported_resources": unsupported, "timing": timing,
            "mapped_synthesis_cells": mapped_cells,
            "unreported_mapped_cells": unreported_cells,
            "parser_provenance": {"name": "ecp5_nextpnr_metrics", "version": "1.1.0",
                                  "raw_format": "ecp5-utilization-csv+pnr-json",
                                  "raw_tool_version": None},
            "power": {"status": "unavailable", "reason": "no_qualified_power_report"},
            "bitstream": {"status": "unavailable", "reason": "core_metrics_only"},
            "raw_reports": {"csv_sha256": report_sha256,
                            "pnr_sha256": pnr_sha256 if report else None,
                            "synth_json_sha256": synth_json_sha256 if mapped_cells else None}}
