"""Exact VexRiscv board-build probe for a reviewed source repair replay.

This admits a build only. It does not qualify the Wrapper's behavior or a
physical Colorlight board run.
"""

from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path
from typing import Mapping

from processor_ci_configuration_contracts import canonical_digest

from core.backends.fpga.hardware_inspect import (
    _LOADER_SHA, _V2_PROFILE_SHA, _pinned, _tools,
)
from core.jobs.service import Phase1ServiceError


_CORE_SHA = "465818cbe2ff15dce9fc73f1508b9513eb5eefdaa8700ed75757ca7001167b8f"
_WRAPPER_SHA = "1cce102e1351953278c6c8d1e631e098e4901ba53e58f3f97c7279480956f7f9"
_WRONG_PORT = b".iBusWishbone_CYX"
_RIGHT_PORT = b".iBusWishbone_CYC"
_TARGET = "vexriscv-colorlight-i9-hardware-probe-v1"
_BOARD_PROFILE_SHA = "60eff03e28cb10d44f3c081975bfe384e0435dff90232ba2cd5f08dc947dd64d"
_PERF_SOURCE_SHA = {
    "main.py": "c410284fd0846a320ff240a7d03931c57e3c3fe299a3fe182a74fbf064a6910f",
    "core/fpga.py": "17248a00e9e17b982681bfc3269d5d75effe541793d11c61632e6e157a2f2789",
}
_OUTPUTS = [
    "processor_ci_defines.vh", "reports/colorlight_i9_flow.json",
    "reports/colorlight_i9_synthesis.log", "reports/colorlight_i9_place_route.json",
    "reports/colorlight_i9_report.csv", "build/colorlight_i9.synth.json",
    "build/colorlight_i9.config", "colorlight_i9.bit",
]


def inspect_vexriscv_hardware_probe(
    record: Mapping[str, Any], inputs: Mapping[str, Any], plan: Mapping[str, Any],
) -> dict[str, Any]:
    """Admit only the exact bad-port fixture or its original-byte repair."""
    if (plan.get("stage") != "fpga_hardware"
            or plan.get("input_receipt") != inputs
            or plan.get("plan_digest") != canonical_digest({
                key: value for key, value in plan.items() if key != "plan_digest"})):
        raise Phase1ServiceError("hardware_plan_mismatch", "vexriscv")
    variant = record.get("hardware_probe")
    if variant not in {"vexriscv_bad_wb_port_v1", "vexriscv_good_v1"}:
        raise Phase1ServiceError("unreviewed_hardware_probe", "vexriscv")
    perf = Path(record["target_root"])
    if perf.resolve() != Path(__file__).resolve().parents[3]:
        raise Phase1ServiceError("unreviewed_hardware_probe", "Perf root")
    board = json.loads(_pinned(
        perf / "profiles/fpga_hardware/picorv32_colorlight_i9_neutral_v1.json",
        _BOARD_PROFILE_SHA, "board profile"))
    board["target_id"] = _TARGET
    board["assets"] = [item for item in board["assets"]
                       if item["role"] != "hardware_integration_profile"]
    if inputs.get("target_profile") != board:
        raise Phase1ServiceError("unreviewed_hardware_target", "vexriscv")
    _pinned(perf / "profiles/fpga_hardware/colorlight_i9_loader_v1.json",
            _LOADER_SHA, "loader_descriptor")

    source_root = Path(record["source_root"])
    core = source_root / "VexRiscv.v"
    _pinned(core, _CORE_SHA, "VexRiscv.v")
    try:
        revision = subprocess.run(
            ["git", "rev-parse", "HEAD"], cwd=source_root,
            capture_output=True, text=True, check=True, timeout=5).stdout.strip()
    except (OSError, subprocess.CalledProcessError, subprocess.TimeoutExpired) as exc:
        raise Phase1ServiceError("missing_hardware_revision", "vexriscv") from exc
    expected_config = {
        "kind": "core-config", "schema_version": "1.1.0",
        "config_key": "vexriscv", "name": "VexRiscv", "folder": "VexRiscv",
        "repository": "https://github.com/SpinalHDL/VexRiscv",
        "source_revision": revision,
        "source_sets": {"files": ["VexRiscv.v"], "include_dirs": [],
                        "stages": {stage: {"include": [], "exclude": []}
                                   for stage in ("asic", "fpga_metrics", "fpga_hardware")}},
        "elaboration": {"top": "VexRiscv"},
    }
    if (json.loads(Path(record["config"]).read_text()) != expected_config
            or inputs.get("effective_job", {}).get("top") != "VexRiscv"
            or inputs.get("source_snapshot", {}).get("ordered_rtl") != [{
                "path": "VexRiscv.v", "resolved_path": "VexRiscv.v",
                "sha256": _CORE_SHA, "size": core.stat().st_size}]):
        raise Phase1ServiceError("hardware_source_selection_mismatch", "vexriscv")

    rv_bench = Path(record["rv_bench_root"])
    original_wrapper = rv_bench / "overlay/VexRiscv/wrappers/VexRiscv.sv"
    original = _pinned(original_wrapper, _WRAPPER_SHA, "VexRiscv wrapper")
    if original.count(_RIGHT_PORT) != 1:
        raise Phase1ServiceError("hardware_wrapper_mismatch", "VexRiscv")
    selected = (original.replace(_RIGHT_PORT, _WRONG_PORT, 1)
                if variant == "vexriscv_bad_wb_port_v1" else original)
    wrapper = Path(record["probe_wrapper_source"])
    if wrapper.read_bytes() != selected:
        raise Phase1ServiceError("hardware_wrapper_mismatch", "probe bytes")
    from hashlib import sha256
    expected_staged = [
        {"source_path": str(core), "source_sha256": _CORE_SHA,
         "scratch_path": "hardware_sources/core/VexRiscv.v"},
        {"source_path": str(wrapper), "source_sha256": sha256(selected).hexdigest(),
         "scratch_path": "hardware_sources/overlay/VexRiscv/wrappers/VexRiscv.sv"},
    ]
    shared = perf / "profiles/fpga_hardware/picorv32_colorlight_i9_v2.json"
    profile = json.loads(_pinned(shared, _V2_PROFILE_SHA, "shared board assets"))
    for item in profile["ordered_external_assets"][1:]:
        path = rv_bench / item["path"]
        _pinned(path, item["sha256"], item["path"])
        expected_staged.append({"source_path": str(path),
                                "source_sha256": item["sha256"],
                                "scratch_path": "hardware_sources/" + item["path"]})
    constraint = perf / "constraints/colorlight_i9.lpf"
    _pinned(constraint, board["assets"][0]["sha256"], "constraint")
    expected_staged.append({"source_path": str(constraint),
                            "source_sha256": board["assets"][0]["sha256"],
                            "scratch_path": "target/colorlight_i9.lpf"})
    for path, name in ((perf / "main.py", "source_pins/main.py"),
                       (perf / "core/fpga.py", "source_pins/core_fpga.py")):
        _pinned(path, _PERF_SOURCE_SHA[str(path.relative_to(perf))], name)
        expected_staged.append({"source_path": str(path),
                                "source_sha256": _PERF_SOURCE_SHA[str(path.relative_to(perf))],
                                "scratch_path": name})
    if record.get("staged_inputs") != expected_staged:
        raise Phase1ServiceError("hardware_probe_inputs_changed", "catalog staging")
    if plan.get("staged_inputs") != expected_staged:
        raise Phase1ServiceError("hardware_probe_inputs_changed", "plan staging")
    if plan.get("expected_outputs") != _OUTPUTS:
        raise Phase1ServiceError("hardware_probe_inputs_changed", "outputs")
    scratch = Path(plan["cwd"])
    files = [str(scratch / item["scratch_path"]) for item in expected_staged
             if item["scratch_path"].startswith("hardware_sources/")]
    expected_argv = [record["tool_path"], str(perf / "main.py"),
                     "--flow", "fpga", "--technology", "colorlight_i9",
                     "--top", "fpga_top", "--reports", "--report-path", "reports",
                     "--fpga-frontend", "yosys", "--constraint",
                     str(scratch / "target/colorlight_i9.lpf"), "--files", *files]
    if plan.get("argv") != expected_argv:
        raise Phase1ServiceError("hardware_probe_argv_changed", "vexriscv")
    tools = _tools(record)
    binary = {item["role"]: item["path"] for item in tools}
    environment = record.get("environment", {})
    if (record["tool_path"] != str(Path(sys.executable).resolve(strict=True))
            or environment.get("PYTHONPATH") != str(perf)
            or environment.get("YOSYS_EXE") != binary["yosys"]
            or environment.get("NEXTPNR_ECP5_EXE") != binary["nextpnr-ecp5"]
            or environment.get("ECPPACK_EXE") != binary["ecppack"]
            or environment.get("OMP_NUM_THREADS") != "1"
            or environment.get("MAKEFLAGS") != "-j1"):
        raise Phase1ServiceError("hardware_probe_environment_changed", "vexriscv")
    return {"kind": "perf-fpga-hardware-inspection", "schema_version": "1.0.0",
            "status": "supported", "qualification": "build_probe_only",
            "plan_digest": plan["plan_digest"], "tool_files": tools,
            "core_sha256": _CORE_SHA, "wrapper_sha256": sha256(selected).hexdigest(),
            "physical_board_status": "unavailable_on_selected_host"}
