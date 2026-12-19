"""Source-only NEORV32 candidate catalog and exact nested execution plan.

This candidate is deliberately separate from the selected FPGA MCP catalog
until its source stage and converter outcome have been independently reviewed.
"""

from __future__ import annotations

import hashlib
from pathlib import Path
from typing import Any

from core.phase1_service import Phase1Service
from scripts.phase3_vhdl_metrics_job import make_plan


_TARGET = "neorv32-ecp5-45f-ooc-clock25-candidate-v1"
_CONFIG_SHA = "9c94af894d38db97b54ca880addd4b4b2d638c81ab7f72b6926887b123a11d6c"
_MANIFEST_SHA = "91e0f5302e0666d41bf86800342d46b8a92274c5a6d03245a26ae152915ab007"
_YOSYS_SHA = "7c3e3396b38c129dd7485be5a0a0f0da8e495a94c8fd486059e3bea043a588d6"
_NEXTPNR_SHA = "ca7e27ea434997fd00996f80354e2e16f166070692c292678fe305761915d836"
_PLUGIN_SHA = "27f9f681707a69c2383ff6f85368060fc00ed4ef0b59a2ed7c1876c55ef0123c"
_CONSTRAINT_SHA = "a2fb7587696727c0dd202a49afa0a5d039a521e4991bcd4b506f741cef6b3c29"


def _sha(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def build_neorv32_candidate_catalog(
    *, perf_root: Path, source_root: Path, state_root: Path,
    python_path: Path, yosys_bin: Path, nextpnr_bin: Path,
    temp_root: Path | None = None,
) -> dict[str, Any]:
    """Return one Phase1Service candidate; this neither plans nor executes it."""
    perf = perf_root.resolve()
    source = source_root.resolve()
    python = python_path.resolve()
    yosys = yosys_bin.resolve()
    nextpnr = nextpnr_bin.resolve()
    config = perf / "docs/phase3/artifacts/neorv32_fpga_metrics_unreviewed_candidate.json"
    manifest = perf / "docs/phase3/artifacts/neorv32_fpga_metrics_source_candidate_manifest.json"
    profile = perf / "profiles/fpga_metrics/neorv32_ecp5_45f_candidate.json"
    constraint = perf / "profiles/fpga_metrics/neorv32_core_clock25.lpf"
    runner = perf / "scripts/phase3_vhdl_metrics_job.py"
    main_sha = _sha(perf / "main.py")
    plugin = yosys.parent.parent / "share/yosys/plugins/ghdl.so"
    for path, expected in (
        (config, _CONFIG_SHA), (manifest, _MANIFEST_SHA),
        (constraint, _CONSTRAINT_SHA),
        (yosys, _YOSYS_SHA), (nextpnr, _NEXTPNR_SHA), (plugin, _PLUGIN_SHA),
    ):
        if _sha(path) != expected:
            raise ValueError(f"candidate_input_changed: {path}")
    staged = [
        {"source_path": str(runner), "source_sha256": _sha(runner),
         "scratch_path": "vhdl_metrics_job.py"},
        {"source_path": str(manifest), "source_sha256": _MANIFEST_SHA,
         "scratch_path": "neorv32_manifest.json"},
    ]
    argv = [
        str(python), "{scratch}/vhdl_metrics_job.py", "--execute",
        "--manifest", "{scratch}/neorv32_manifest.json",
        "--source-root", str(source), "--yosys", str(yosys),
        "--yosys-sha256", _YOSYS_SHA, "--plugin-sha256", _PLUGIN_SHA,
        "--nextpnr", str(nextpnr), "--nextpnr-sha256", _NEXTPNR_SHA,
        "--python", str(python), "--perf-main", str(perf / "main.py"),
        "--perf-main-sha256", main_sha, "--constraint", str(constraint),
        "--constraint-sha256", _CONSTRAINT_SHA,
    ]
    environment = {
        "PATH": f"{yosys.parent}:/usr/bin:/bin",
        "PYTHONPATH": str(perf), "YOSYS_EXE": str(yosys),
        "NEXTPNR_ECP5_EXE": str(nextpnr),
        "YOSYS_INSTALL_PATH": str(yosys.parent),
        "OMP_NUM_THREADS": "1", "MAKEFLAGS": "-j1",
    }
    if temp_root is not None:
        temp = temp_root.resolve(strict=True)
        if not temp.is_dir():
            raise ValueError("invalid_temp_root")
        environment["TMPDIR"] = str(temp)
    return {
        "kind": "perf-phase1-catalog", "schema_version": "1.0.0",
        "state_root": str(state_root.resolve()),
        "selections": {
            "fpga_metrics:" + _TARGET: {
                "config": str(config), "target_profile": str(profile),
                "source_root": str(source), "target_root": str(perf),
                "tool_path": str(python), "argv": argv,
                "environment": environment,
                "expected_outputs": [
                    "vhdl_execution_plan.json", "vhdl_conversion.log",
                    "vhdl_conversion.stdout.log", "vhdl_conversion.stderr.log",
                    "vhdl_converted.v", "processor_ci_defines.vh",
                    "reports/colorlight_i9_flow.json",
                    "reports/colorlight_i9_place_route.json",
                    "reports/colorlight_i9_report.csv",
                    "build/colorlight_i9.synth.json",
                    "build/colorlight_i9.pnr.json",
                ],
                "expected_metrics": [], "staged_inputs": staged,
            }
        },
    }


def inspect_neorv32_candidate(**paths: Path) -> dict[str, Any]:
    """Return the Phase 1 plan plus exact converter and Perf argv, source only."""
    catalog = build_neorv32_candidate_catalog(**paths)
    selected = catalog["selections"]["fpga_metrics:" + _TARGET]
    plan = Phase1Service(catalog).inspect_job("fpga_metrics", _TARGET)
    nested = make_plan(
        manifest_path=Path(selected["staged_inputs"][1]["source_path"]),
        source_root=Path(selected["source_root"]),
        yosys=Path(selected["environment"]["YOSYS_EXE"]),
        yosys_sha256=_YOSYS_SHA, plugin_sha256=_PLUGIN_SHA,
        nextpnr=Path(selected["environment"]["NEXTPNR_ECP5_EXE"]),
        nextpnr_sha256=_NEXTPNR_SHA,
        python=Path(selected["tool_path"]),
        perf_main=Path(paths["perf_root"]) / "main.py",
        perf_main_sha256=selected["argv"][selected["argv"].index("--perf-main-sha256") + 1],
        constraint=Path(paths["perf_root"]) / "profiles/fpga_metrics/neorv32_core_clock25.lpf",
        constraint_sha256=_CONSTRAINT_SHA, scratch=Path(plan["cwd"]),
    )
    return {"phase1_plan": plan, "nested_plan": nested,
            "qualification_status": "candidate_unreviewed_vhdl_conversion"}
