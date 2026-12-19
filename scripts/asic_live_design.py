"""Conservative pre-ABC liveness check for an ORFS canonicalized design.

The canonical RTLIL supplies the top-port contract. A subsequent Yosys
``synth -top <top> -noabc; check; stat`` supplies optimized cell counts.
Neither source declarations nor unoptimized canonical cells prove that a
processor survives synthesis, so both artifacts are required.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import re
from pathlib import Path


_SECTION = re.compile(r"(?m)^=== (.+?) ===[ \t]*$")
_CELLS = re.compile(r"(?m)^[ \t]*(\d+)[ \t]+cells[ \t]*$")
_DIRECTIONS = {"input", "output", "inout"}


def _canonical_top_ports(path: Path, top: str) -> tuple[str, list[dict]]:
    """Hash the whole RTLIL and read only the exact top module's port lines."""
    digest = hashlib.sha256()
    ports: list[dict] = []
    seen_top = False
    inside_top = False
    completed_top = False
    positions: set[int] = set()
    names: set[str] = set()
    with path.open("rb") as stream:
        for raw in stream:
            digest.update(raw)
            line = raw.decode("utf-8", errors="replace").rstrip("\r\n")
            if line.startswith("module "):
                if inside_top or line == f"module \\{top}" and seen_top:
                    raise ValueError("ambiguous_canonical_top")
                inside_top = line == f"module \\{top}"
                if inside_top:
                    seen_top = True
                continue
            if not inside_top:
                continue
            if line == "end":
                inside_top = False
                completed_top = True
                continue
            if not line.startswith("  wire "):
                continue
            tokens = line.strip().split()
            direction_at = next((index for index, token in enumerate(tokens)
                                 if token in _DIRECTIONS), None)
            if direction_at is None:
                continue
            if (direction_at + 2 >= len(tokens)
                or not tokens[direction_at + 1].isdigit()
                or not tokens[direction_at + 2].startswith("\\")):
                raise ValueError("malformed_canonical_port")
            position = int(tokens[direction_at + 1])
            name = " ".join(tokens[direction_at + 2:])[1:]
            width = 1
            if "width" in tokens[:direction_at]:
                width_at = tokens.index("width")
                if width_at + 1 >= direction_at or not tokens[width_at + 1].isdigit():
                    raise ValueError("malformed_canonical_port")
                width = int(tokens[width_at + 1])
            if (position < 1 or width < 1 or not name
                or position in positions or name in names):
                raise ValueError("malformed_canonical_port")
            positions.add(position)
            names.add(name)
            ports.append({"name": name, "direction": tokens[direction_at],
                          "width": width, "position": position})
    if not seen_top or not completed_top or inside_top:
        raise ValueError("missing_canonical_top")
    ports.sort(key=lambda port: port["position"])
    return digest.hexdigest(), ports


def _optimized_cells(log: str, top: str) -> tuple[int, bool]:
    """Take the final stat and final explicit check from one Yosys process."""
    if "End of script." not in log or "ERROR:" in log:
        raise ValueError("incomplete_generic_synthesis")
    stat_at = log.rfind("Printing statistics.")
    if stat_at < 0:
        raise ValueError("missing_generic_stat")
    check_at = log.rfind("Executing CHECK pass", 0, stat_at)
    if check_at < 0:
        raise ValueError("missing_generic_check")
    checked = "Found and reported 0 problems." in log[check_at:stat_at]
    stat = log[stat_at:log.rfind("End of script.")]
    sections = list(_SECTION.finditer(stat))
    top_sections = [i for i, match in enumerate(sections) if match.group(1) == top]
    if len(top_sections) != 1:
        raise ValueError("missing_or_ambiguous_generic_top")
    hierarchy_sections = [i for i, match in enumerate(sections)
                          if match.group(1) == "design hierarchy"]
    if len(hierarchy_sections) > 1:
        raise ValueError("ambiguous_generic_hierarchy")
    selected = hierarchy_sections[0] if hierarchy_sections else top_sections[0]
    if selected < top_sections[0]:
        raise ValueError("out_of_order_generic_hierarchy")
    start = sections[selected].end()
    end = sections[selected + 1].start() if selected + 1 < len(sections) else len(stat)
    section = stat[start:end]
    totals = _CELLS.findall(section)
    if not totals and (re.search(r"(?m)^[ \t]*\d+[ \t]+wires[ \t]*$", section)
                       and re.search(r"(?m)^[ \t]*\d+[ \t]+ports[ \t]*$", section)):
        return 0, checked
    if len(totals) != 1:
        raise ValueError("missing_or_ambiguous_generic_cell_total")
    return int(totals[0]), checked


def assess_live_design(log_path: Path, top: str, rtlil_path: Path) -> dict:
    """Return a receipt; only ``status=live`` can proceed to cell mapping."""
    result = {"status": "unsupported", "reason": "missing_evidence", "top": top,
              "generic_cells": None, "top_ports": [],
              "check_zero_problems": False, "rtlil_sha256": None,
              "log_sha256": None}
    if (not top or "\n" in top or "\r" in top
        or not log_path.is_file() or log_path.is_symlink()
        or not rtlil_path.is_file() or rtlil_path.is_symlink()):
        return result
    try:
        result["rtlil_sha256"], result["top_ports"] = _canonical_top_ports(
            rtlil_path, top)
        data = log_path.read_bytes()
        result["log_sha256"] = hashlib.sha256(data).hexdigest()
        cells, checked = _optimized_cells(data.decode("utf-8", errors="replace"), top)
        result["generic_cells"] = cells
        result["check_zero_problems"] = checked
    except (OSError, ValueError) as exc:
        result["reason"] = str(exc)
        return result
    if not checked:
        result["reason"] = "generic_check_reported_problems"
    elif not any(port["direction"] in {"output", "inout"}
                 for port in result["top_ports"]):
        result["status"] = "empty"
        result["reason"] = "no_observable_top_port"
    elif cells == 0:
        result["status"] = "empty"
        result["reason"] = "zero_optimized_cells"
    else:
        result["status"] = "live"
        result["reason"] = "observable_optimized_top"
    return result


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--log", required=True, type=Path)
    parser.add_argument("--rtlil", required=True, type=Path)
    parser.add_argument("--top", required=True)
    parser.add_argument("--output", required=True, type=Path)
    args = parser.parse_args()
    result = assess_live_design(args.log, args.top, args.rtlil)
    args.output.write_text(json.dumps(result, indent=2, sort_keys=True) + "\n")
    return 0 if result["status"] == "live" else 2


if __name__ == "__main__":
    raise SystemExit(main())
