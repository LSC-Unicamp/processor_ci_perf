"""Discover stage-specific module providers from pinned Verilog inputs."""

from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path

from core.verilog_source_discovery import (
    SourceDiscoveryError, discover_verilog_sources,
)


def discover(spec: dict, *, source_root: Path, yosys: Path) -> dict:
    files = spec["candidate_files"]
    if not isinstance(files, list) or not files or len(files) != len(set(files)):
        raise SourceDiscoveryError("invalid candidate list")
    if set(spec["candidate_sha256"]) != set(files):
        raise SourceDiscoveryError("candidate hash set changed")
    stages = spec["stages"]
    if set(stages) != {"asic", "fpga_metrics"}:
        raise SourceDiscoveryError("unexpected stage set")
    receipts = {}
    for stage in ("asic", "fpga_metrics"):
        receipt = discover_verilog_sources(
            source_root=source_root, candidate_files=files,
            include_dirs=spec["include_dirs"], defines=stages[stage]["defines"],
            top=spec["top"], yosys=yosys,
        )
        if receipt["candidate_sha256"] != spec["candidate_sha256"]:
            raise SourceDiscoveryError("candidate source bytes changed")
        receipts[stage] = receipt
    active_asic = set(receipts["asic"]["selected_files"])
    active_fpga = set(receipts["fpga_metrics"]["selected_files"])
    return {
        "kind": "perf-verilog-stage-delta-discovery",
        "input_sha256": hashlib.sha256(
            json.dumps(spec, sort_keys=True, separators=(",", ":")).encode()
        ).hexdigest(),
        "source_revision": spec["source_revision"],
        "prepared_patch_sha256": spec["prepared_patch_sha256"],
        "stages": receipts,
        "common_unreachable": [x for x in files if x not in active_asic | active_fpga],
        "asic_only": [x for x in files if x in active_asic - active_fpga],
        "fpga_metrics_only": [x for x in files if x in active_fpga - active_asic],
    }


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
