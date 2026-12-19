"""Discover stage-specific module providers from pinned Verilog inputs."""

from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path

if __package__ in (None, ""):
    import sys

    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))


from core.discovery.checked_jobs import build_discovery_spec_from_checked_jobs
from core.discovery.frontend_inputs import capture_frontend_inputs, compare_compile_inputs
from core.discovery.verilog import (
    SourceDiscoveryError, derive_stage_file_deltas, discover_verilog_sources,
    verify_candidate_hashes,
)


def discover(spec: dict, *, source_root: Path, yosys: Path,
             slang: Path = Path("/opt/oss-cad-suite/bin/slang")) -> dict:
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
        if (not isinstance(mode, dict) or set(mode) - {
                "defines", "candidate_files", "include_dirs", "graph_frontend",
                "language_standard", "single_unit", "frontend_single_unit",
                "required_library_files"}
                or not isinstance(mode.get("defines"), list)
                or any(not isinstance(value, str) for value in mode["defines"])):
            raise SourceDiscoveryError(f"invalid stage mode: {stage}")
        eligible = mode.get("candidate_files", files)
        includes = mode.get("include_dirs", spec["include_dirs"])
        if (not isinstance(eligible, list) or not eligible
                or len(eligible) != len(set(eligible))
                or any(name not in files for name in eligible)
                or not isinstance(includes, list)
                or any(not isinstance(name, str) for name in includes)
                or len(includes) != len(set(includes))):
            raise SourceDiscoveryError(f"invalid stage candidate pool: {stage}")
        eligible_by_stage[stage] = (eligible, includes)
    receipts = {}
    for stage, (eligible, includes) in eligible_by_stage.items():
        mode = stages[stage]
        receipt = discover_verilog_sources(
            source_root=source_root, candidate_files=eligible,
            include_dirs=includes, defines=mode["defines"],
            top=spec["top"], yosys=yosys, slang=slang,
            graph_frontend=mode.get("graph_frontend", "yosys"),
            language_standard=mode.get("language_standard", "1800-2017"),
            single_unit=mode.get("single_unit", False),
            required_library_files=mode.get("required_library_files", []),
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
    root = source_root.resolve(strict=True)
    for receipt in receipts.values():
        for field in ("included_provider_sha256", "consumed_header_sha256"):
            for name, expected in receipt.get(field, {}).items():
                path = (root / name).resolve(strict=True)
                if (not path.is_relative_to(root) or not path.is_file()
                        or hashlib.sha256(path.read_bytes()).hexdigest() != expected):
                    raise SourceDiscoveryError("included input changed before publication")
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


def discover_checked_jobs(bundle: dict, *, source_root: Path, yosys: Path,
                          slang: Path = Path("/opt/oss-cad-suite/bin/slang")) -> dict:
    """Discover fixed-top deltas and verify each stage's frontend inputs."""
    spec, pins = build_discovery_spec_from_checked_jobs(
        bundle, source_root=source_root,
    )
    result = discover(spec, source_root=source_root, yosys=yosys, slang=slang)
    receipts = {}
    for stage in result["stages"]:
        job = bundle["stages"][stage]["effective_job"]
        receipts[stage] = capture_frontend_inputs(
            source_root=source_root, job=job,
            selected_files=result["stages"][stage]["selected_files"],
            yosys=yosys, slang=slang,
            language_standard=spec["stages"][stage].get("language_standard"),
            single_unit=spec["stages"][stage].get(
                "frontend_single_unit",
                spec["stages"][stage].get("single_unit", False)),
        )
    result["checked_frontend_inputs"] = receipts
    result["asic_fpga_compile_input_comparison"] = compare_compile_inputs(receipts)
    result["input_kind"] = "checked-effective-jobs"
    result["checked_job_pins"] = pins
    return result


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("inputs", type=Path)
    parser.add_argument("source_root", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument("--yosys", type=Path, default=Path("/opt/oss-cad-suite/bin/yosys"))
    parser.add_argument("--slang", type=Path, default=Path("/opt/oss-cad-suite/bin/slang"))
    parser.add_argument("--checked-jobs", action="store_true",
                        help="derive file pools and defines from saved effective jobs")
    args = parser.parse_args()
    run = discover_checked_jobs if args.checked_jobs else discover
    options = {"source_root": args.source_root, "yosys": args.yosys,
               "slang": args.slang}
    result = run(json.loads(args.inputs.read_text(encoding="utf-8")), **options)
    args.output.write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8")
