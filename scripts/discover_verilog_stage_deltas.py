"""Discover stage-specific module providers from pinned Verilog inputs."""

from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path

from core.verilog_source_discovery import (
    SourceDiscoveryError, derive_stage_file_deltas, discover_verilog_sources,
    verify_candidate_hashes,
)


def discover(spec: dict, *, source_root: Path, yosys: Path) -> dict:
    files = spec["candidate_files"]
    if (not isinstance(files, list) or not files
            or any(not isinstance(name, str) for name in files)
            or len(files) != len(set(files))):
        raise SourceDiscoveryError("invalid candidate list")
    if (not isinstance(spec.get("candidate_sha256"), dict)
            or set(spec["candidate_sha256"]) != set(files)):
        raise SourceDiscoveryError("candidate hash set changed")
    verify_candidate_hashes(
        source_root=source_root, candidate_files=files,
        expected_sha256=spec["candidate_sha256"],
    )
    stages = spec["stages"]
    if (not isinstance(stages, dict)
            or not {"asic", "fpga_metrics"}.issubset(stages)
            or set(stages) - {"asic", "fpga_metrics", "fpga_hardware"}):
        raise SourceDiscoveryError("unexpected stage set")
    eligible_by_stage = {}
    for stage in ("asic", "fpga_metrics", "fpga_hardware"):
        if stage not in stages:
            continue
        mode = stages[stage]
        if (not isinstance(mode, dict) or set(mode) - {"defines", "candidate_files"}
                or not isinstance(mode.get("defines"), list)
                or any(not isinstance(value, str) for value in mode["defines"])):
            raise SourceDiscoveryError(f"invalid stage mode: {stage}")
        eligible = mode.get("candidate_files", files)
        if (not isinstance(eligible, list) or not eligible
                or len(eligible) != len(set(eligible))
                or any(name not in files for name in eligible)):
            raise SourceDiscoveryError(f"invalid stage candidate pool: {stage}")
        eligible_by_stage[stage] = eligible
    receipts = {}
    for stage, eligible in eligible_by_stage.items():
        mode = stages[stage]
        receipt = discover_verilog_sources(
            source_root=source_root, candidate_files=eligible,
            include_dirs=spec["include_dirs"], defines=mode["defines"],
            top=spec["top"], yosys=yosys,
        )
        if receipt["candidate_sha256"] != {
            name: spec["candidate_sha256"][name] for name in eligible
        }:
            raise SourceDiscoveryError("candidate source bytes changed")
        receipts[stage] = receipt
    verify_candidate_hashes(
        source_root=source_root, candidate_files=files,
        expected_sha256=spec["candidate_sha256"],
    )
    active_asic = set(receipts["asic"]["selected_files"])
    active_fpga = set(receipts["fpga_metrics"]["selected_files"])
    active_any = set().union(*(set(x["selected_files"]) for x in receipts.values()))
    result = {
        "kind": "perf-verilog-stage-delta-discovery",
        "input_sha256": hashlib.sha256(
            json.dumps(spec, sort_keys=True, separators=(",", ":")).encode()
        ).hexdigest(),
        "source_revision": spec["source_revision"],
        "prepared_patch_sha256": spec["prepared_patch_sha256"],
        "stages": receipts,
        "common_unreachable": [x for x in files if x not in active_any],
        "asic_only": [x for x in files if x in active_asic - active_fpga],
        "fpga_metrics_only": [x for x in files if x in active_fpga - active_asic],
    }
    if "base_files" in spec:
        result["candidate_file_deltas"] = derive_stage_file_deltas(
            top=spec["top"], base_files=spec["base_files"],
            candidate_sha256=spec["candidate_sha256"], stages=receipts,
        )
    return result


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("inputs", type=Path)
    parser.add_argument("source_root", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument("--yosys", type=Path, default=Path("/opt/oss-cad-suite/bin/yosys"))
    args = parser.parse_args()
    result = discover(json.loads(args.inputs.read_text(encoding="utf-8")),
                      source_root=args.source_root, yosys=args.yosys)
    args.output.write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8")
