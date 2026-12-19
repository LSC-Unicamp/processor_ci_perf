"""One bounded NEORV32 VHDL conversion followed by core FPGA metrics.

The Phase 1 runner stages this file and its source manifest into an isolated
scratch directory. ``--plan-only`` prints exact nested commands and performs
the same byte checks without starting synthesis.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
import subprocess
import sys
from pathlib import Path


_SAFE = re.compile(r"[A-Za-z0-9_./+\-]+\Z")
_HEX = re.compile(r"[0-9a-f]{64}\Z")


def _hash(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def _checked(path: Path, expected: str) -> Path:
    if not _HEX.fullmatch(expected) or not path.is_file() or path.is_symlink():
        raise ValueError(f"invalid_input: {path}")
    actual = path.resolve(strict=True)
    if _hash(actual) != expected:
        raise ValueError(f"input_changed: {path}")
    return actual


def _word(path: Path) -> str:
    value = str(path)
    if not _SAFE.fullmatch(value):
        raise ValueError(f"unsafe_yosys_path: {value}")
    return value


def make_plan(
    *, manifest_path: Path, source_root: Path, yosys: Path,
    yosys_sha256: str, plugin_sha256: str, nextpnr: Path,
    nextpnr_sha256: str, python: Path, perf_main: Path,
    perf_main_sha256: str, constraint: Path, constraint_sha256: str,
    scratch: Path, source_receipt_path: Path | None = None,
    source_receipt_sha256: str | None = None,
    omit_pnr_json: bool = False,
) -> dict:
    """Check every source/tool byte and return both exact subprocess argv."""
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    if (manifest.get("kind") != "phase3-neorv32-source-stage-candidate"
            or manifest.get("top") != "neorv32_cpu"
            or manifest.get("standard") != "08"
            or len(manifest.get("ordered_sources", [])) != 20):
        raise ValueError("invalid_vhdl_manifest")
    if (source_receipt_path is None) != (source_receipt_sha256 is None):
        raise ValueError("incomplete_source_receipt")
    if source_receipt_path is not None:
        receipt_path = _checked(source_receipt_path, source_receipt_sha256)
        receipt = json.loads(receipt_path.read_text(encoding="utf-8"))
        if (receipt.get("kind") != "discover-perf-neorv32-fpga-source-stage-receipt"
                or receipt.get("status") != "accepted_source_stage_only"
                or receipt.get("stage") != "fpga_metrics"
                or receipt.get("source_revision") != manifest["source_revision"]
                or receipt.get("top") != manifest["top"]
                or receipt.get("ordered_sources") != manifest["ordered_sources"]):
            raise ValueError("source_receipt_mismatch")
    root = source_root.resolve(strict=True)
    if subprocess.run(["git", "-C", str(root), "rev-parse", "HEAD"],
                      capture_output=True, text=True, check=True).stdout.strip() != manifest["source_revision"]:
        raise ValueError("source_revision_changed")
    files = []
    for entry in manifest["ordered_sources"]:
        name = entry["path"]
        if (not isinstance(name, str) or Path(name).is_absolute()
                or ".." in Path(name).parts or entry.get("library") != "neorv32"):
            raise ValueError("invalid_source_entry")
        selected = _checked(root / name, entry["sha256"])
        if not selected.is_relative_to(root) or selected.stat().st_size != entry["size"]:
            raise ValueError("source_outside_or_size_changed")
        files.append(_word(selected))
    yosys = _checked(yosys, yosys_sha256)
    plugin = yosys.parent.parent / "share/yosys/plugins/ghdl.so"
    _checked(plugin, plugin_sha256)
    nextpnr = _checked(nextpnr, nextpnr_sha256)
    perf_main = _checked(perf_main, perf_main_sha256)
    constraint = _checked(constraint, constraint_sha256)
    python = python.resolve(strict=True)
    if not python.is_file() or not os.access(python, os.X_OK):
        raise ValueError("missing_python")
    output = scratch / "vhdl_converted.v"
    script = ("ghdl --std=08 --work=neorv32 " + " ".join(files)
              + " -e neorv32_cpu; flatten; write_verilog " + _word(output))
    return {
        "kind": "phase3-vhdl-metrics-execution-plan",
        "schema_version": "1.0.0",
        "top": "neorv32_cpu",
        "ordered_sources": files,
        "conversion_argv": [str(yosys), "-m", "ghdl", "-l",
                            str(scratch / "vhdl_conversion.log"), "-p", script],
        "metrics_argv": [
            str(python), str(perf_main), "--flow", "fpga", "--technology",
            "colorlight_i9", "--top", "neorv32_cpu", "--files", str(output),
            "--fpga-frontend", "yosys", "--no-bitstream", "--constraint",
            str(constraint), "--reports", "--report-path", "reports",
            "--nextpnr-timeout", "60",
            *(["--omit-pnr-json"] if omit_pnr_json else []),
        ],
        "tools": {
            "yosys_sha256": yosys_sha256,
            "ghdl_plugin_sha256": plugin_sha256,
            "nextpnr_sha256": nextpnr_sha256,
            "perf_main_sha256": perf_main_sha256,
        },
        "source_receipt_sha256": source_receipt_sha256,
    }


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("manifest", "source-root", "yosys", "nextpnr", "python",
                 "perf-main", "constraint"):
        parser.add_argument("--" + name, required=True, type=Path)
    parser.add_argument("--source-receipt", type=Path)
    parser.add_argument("--source-receipt-sha256")
    parser.add_argument("--omit-pnr-json", action="store_true")
    for name in ("yosys", "plugin", "nextpnr", "perf-main", "constraint"):
        parser.add_argument("--" + name + "-sha256", required=True)
    action = parser.add_mutually_exclusive_group(required=True)
    action.add_argument("--plan-only", action="store_true")
    action.add_argument("--execute", action="store_true")
    args = parser.parse_args()
    scratch = Path.cwd().resolve()
    try:
        plan = make_plan(
            manifest_path=args.manifest, source_root=args.source_root,
            yosys=args.yosys, yosys_sha256=args.yosys_sha256,
            plugin_sha256=args.plugin_sha256, nextpnr=args.nextpnr,
            nextpnr_sha256=args.nextpnr_sha256, python=args.python,
            perf_main=args.perf_main, perf_main_sha256=args.perf_main_sha256,
            constraint=args.constraint, constraint_sha256=args.constraint_sha256,
            scratch=scratch, source_receipt_path=args.source_receipt,
            source_receipt_sha256=args.source_receipt_sha256,
            omit_pnr_json=args.omit_pnr_json,
        )
    except (OSError, ValueError, KeyError, subprocess.CalledProcessError) as exc:
        print(f"preflight_failed: {exc}", file=sys.stderr)
        return 2
    encoded = json.dumps(plan, indent=2, sort_keys=True) + "\n"
    if args.plan_only:
        print(encoded, end="")
        return 0
    (scratch / "vhdl_execution_plan.json").write_text(encoded, encoding="utf-8")
    with (scratch / "vhdl_conversion.stdout.log").open("wb") as out, \
            (scratch / "vhdl_conversion.stderr.log").open("wb") as err:
        try:
            converted = subprocess.run(plan["conversion_argv"], stdout=out, stderr=err,
                                       check=False, timeout=90)
        except subprocess.TimeoutExpired:
            print("vhdl_conversion_timeout", file=sys.stderr)
            return 3
    netlist = scratch / "vhdl_converted.v"
    if converted.returncode != 0 or not netlist.is_file():
        print(f"vhdl_conversion_failed: {converted.returncode}", file=sys.stderr)
        return 3
    if not re.search(r"^module\s+neorv32_cpu\s*\(",
                     netlist.read_text(encoding="utf-8", errors="replace"), re.MULTILINE):
        print("vhdl_converted_top_missing", file=sys.stderr)
        return 3
    result = subprocess.run(plan["metrics_argv"], check=False)
    return result.returncode


if __name__ == "__main__":
    raise SystemExit(main())
