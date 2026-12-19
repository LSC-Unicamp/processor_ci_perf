"""One pinned PicoRV32 board build candidate over the neutral job runner.

This catalog selects inputs; the Phase 4A inspector must admit the Wrapper
integration before the hardware service may launch synthesis.
"""

from __future__ import annotations

import hashlib
import json
import sys
from pathlib import Path
from typing import Any

from core.backends.fpga.hardware_inspect import _RESET_EVIDENCE


_TARGET = "picorv32-colorlight-i9-hardware-v2"
_CONFIG_SHA = "71b671e2b0ababa573fcfc40dcabff08a7139ec567f0e9008acc76da7ed86867"
_PROFILE_SHA = "6491b9149aebb0a120f598838e08da11531af12496b782fc8718b023e473c45c"
_SOURCE_RECEIPT_SHA = "6b5f7502292bb2b8f44a46ff96d7573f44a8119f4a550124de2c56930d4e6811"
_PHASE0_RECEIPT_SHA = "255b7b58034c9fbe9b813f8516e09f7153aed85a6c5f74e06c5cb8a7041265d2"
_YOSYS_SHA = "7c3e3396b38c129dd7485be5a0a0f0da8e495a94c8fd486059e3bea043a588d6"
_NEXTPNR_SHA = "ca7e27ea434997fd00996f80354e2e16f166070692c292678fe305761915d836"
_PACKER_SHA = "3485a54d9015b8f08a6ed1c22155ddc9b8b2d1f210997dd1c9a7c7e95ce86aec"
_PICO_REPORT_SHA = "10b57fc54e173dc3f1cb917e6e51a69229f92c7164148d22169c2454279317ea"
_PICO_REFERENCE_SHA = "b2973a417f7ae3b142165bc1bb665091928ea6d54dd5f775e07bd66d65f1a81d"
_PICO_REPORT_ID = "d3dc6d8a9bff83a8824ffd4aa5462255868e8524f8a0ff0517c71d035d9b9df7"
_PICO_REFERENCE_ID = "46ccda95e8e7e009f08303e74ac72dfb2fc6efc4d3905cf52fb9b74be9750038"


def _sha(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def build_picorv32_hardware_catalog(
    *, perf_root: Path, discover_root: Path, rv_bench_root: Path,
    source_root: Path, state_root: Path, python_path: Path | None = None,
    yosys_bin: Path, nextpnr_bin: Path, packer_bin: Path,
    wrapper_integration_report: Path | None = None,
    wrapper_integration_report_sha256: str | None = None,
    wrapper_root: Path | None = None,
    temp_root: Path | None = None,
) -> dict[str, Any]:
    """Build one exact selection without claiming Wrapper admission."""
    perf = perf_root.resolve(strict=True)
    discover = discover_root.resolve(strict=True)
    rv_bench = rv_bench_root.resolve(strict=True)
    source = source_root.resolve(strict=True)
    python = (python_path or Path(sys.executable)).resolve(strict=True)
    yosys = yosys_bin.resolve(strict=True)
    nextpnr = nextpnr_bin.resolve(strict=True)
    packer = packer_bin.resolve(strict=True)
    config = discover / "published/core-config/perf/v1/picorv32.json"
    target = perf / "profiles/fpga_hardware/picorv32_colorlight_i9_neutral_v1.json"
    profile = perf / "profiles/fpga_hardware/picorv32_colorlight_i9_v2.json"
    loader = perf / "profiles/fpga_hardware/colorlight_i9_loader_v1.json"
    source_receipt = perf / "docs/phase0/artifacts/picorv32_selected_stage_selection_receipt.json"
    phase0_receipt = perf / "docs/phase0/artifacts/picorv32_hardware_final_v2_receipt.json"
    for path, expected in (
        (config, _CONFIG_SHA), (profile, _PROFILE_SHA),
        (source_receipt, _SOURCE_RECEIPT_SHA),
        (phase0_receipt, _PHASE0_RECEIPT_SHA),
        (yosys, _YOSYS_SHA), (nextpnr, _NEXTPNR_SHA),
        (packer, _PACKER_SHA),
    ):
        if _sha(path) != expected:
            raise ValueError(f"hardware_input_changed: {path}")
    reset_evidence = {}
    for key, (relative, digest) in _RESET_EVIDENCE.items():
        path = perf / relative
        if path.is_symlink() or not path.is_file() or _sha(path) != digest:
            raise ValueError(f"split_reset_evidence_changed: {path}")
        reset_evidence[key] = str(path)
        reset_evidence[key + "_sha256"] = digest
    selected = json.loads(profile.read_text(encoding="utf-8"))
    assets = selected["ordered_external_assets"]
    if len(assets) != 15 or selected["core_top"] != "picorv32" or selected["integration_top"] != "fpga_top":
        raise ValueError("hardware_profile_changed")
    core = source / "picorv32.v"
    staged = [
        {"source_path": str(core), "source_sha256": _sha(core),
         "scratch_path": "hardware_sources/core/picorv32.v"},
    ]
    files = ["{scratch}/hardware_sources/core/picorv32.v"]
    for asset in assets:
        path = rv_bench / asset["path"]
        if _sha(path) != asset["sha256"] or path.stat().st_size != asset["bytes"]:
            raise ValueError(f"hardware_asset_changed: {asset['path']}")
        destination = "hardware_sources/" + asset["path"]
        staged.append({"source_path": str(path), "source_sha256": asset["sha256"],
                       "scratch_path": destination})
        files.append("{scratch}/" + destination)
    constraint = perf / selected["constraint"]["path"]
    if _sha(constraint) != selected["constraint"]["sha256"]:
        raise ValueError("hardware_constraint_changed")
    staged.append({"source_path": str(constraint),
                   "source_sha256": selected["constraint"]["sha256"],
                   "scratch_path": "target/colorlight_i9.lpf"})
    for path, name in ((perf / "main.py", "source_pins/main.py"),
                       (perf / "core/fpga.py", "source_pins/core_fpga.py")):
        staged.append({"source_path": str(path), "source_sha256": _sha(path),
                       "scratch_path": name})
    if (wrapper_integration_report is None) != (wrapper_integration_report_sha256 is None):
        raise ValueError("incomplete_wrapper_integration_report")
    report = (wrapper_integration_report.resolve(strict=True)
              if wrapper_integration_report is not None else None)
    if report is not None and _sha(report) != wrapper_integration_report_sha256:
        raise ValueError("wrapper_integration_report_changed")
    if wrapper_root is not None and Path(wrapper_root).is_symlink():
        raise ValueError("invalid_wrapper_root")
    selected_wrapper_root = wrapper_root.resolve(strict=True) if wrapper_root else None
    reference = None
    if selected_wrapper_root is not None:
        if selected_wrapper_root.is_symlink() or not selected_wrapper_root.is_dir():
            raise ValueError("invalid_wrapper_root")
        reference = (selected_wrapper_root / "docs/evidence/picorv32_perf"
                     / f"reference-{_PICO_REFERENCE_ID}.json")
        selected_report = (selected_wrapper_root / "docs/evidence/picorv32_perf"
                           / f"report-{_PICO_REPORT_ID}.json")
        if (_sha(reference) != _PICO_REFERENCE_SHA
                or _sha(selected_report) != _PICO_REPORT_SHA):
            raise ValueError("selected_wrapper_reference_changed")
    environment = {
        "PATH": f"{yosys.parent}:/usr/bin:/bin",
        "PYTHONPATH": str(perf),
        "YOSYS_INSTALL_PATH": str(yosys.parent),
        "YOSYS_EXE": str(yosys),
        "NEXTPNR_ECP5_EXE": str(nextpnr),
        "ECPPACK_EXE": str(packer),
        "OMP_NUM_THREADS": "1", "MAKEFLAGS": "-j1",
    }
    if temp_root is not None:
        temp = temp_root.resolve(strict=True)
        if not temp.is_dir():
            raise ValueError("invalid_temp_root")
        environment["TMPDIR"] = str(temp)
    argv = [
        str(python), str(perf / "main.py"), "--flow", "fpga",
        "--technology", "colorlight_i9", "--top", "fpga_top",
        "--reports", "--report-path", "reports", "--fpga-frontend", "yosys",
        "--constraint", "{scratch}/target/colorlight_i9.lpf",
        "--files", *files,
    ]
    record = {
        "config": str(config), "target_profile": str(target),
        "source_root": str(source), "target_root": str(perf),
        "rv_bench_root": str(rv_bench),
        "tool_path": str(python), "argv": argv,
        "environment": environment,
        "expected_outputs": [
            "processor_ci_defines.vh", "reports/colorlight_i9_flow.json",
            "reports/colorlight_i9_synthesis.log",
            "reports/colorlight_i9_place_route.json",
            "reports/colorlight_i9_report.csv",
            "build/colorlight_i9.synth.json", "build/colorlight_i9.config",
            "colorlight_i9.bit",
        ],
        "expected_metrics": [], "staged_inputs": staged,
        "hardware_profile": str(profile), "hardware_profile_sha256": _PROFILE_SHA,
        "board_loader_profile": str(loader),
        "board_loader_profile_sha256": _sha(loader),
        "source_selection_receipt": str(source_receipt),
        "source_selection_receipt_sha256": _SOURCE_RECEIPT_SHA,
        "phase0_hardware_receipt": str(phase0_receipt),
        "phase0_hardware_receipt_sha256": _PHASE0_RECEIPT_SHA,
        "wrapper_integration_report": str(report) if report else None,
        "wrapper_integration_report_sha256": wrapper_integration_report_sha256,
        "wrapper_root": str(selected_wrapper_root) if selected_wrapper_root else None,
        "wrapper_integration_reference": str(reference) if reference else None,
        "wrapper_integration_reference_sha256": _PICO_REFERENCE_SHA if reference else None,
        "tool_files": [
            {"role": "yosys", "path": str(yosys), "sha256": _YOSYS_SHA},
            {"role": "nextpnr-ecp5", "path": str(nextpnr), "sha256": _NEXTPNR_SHA},
            {"role": "ecppack", "path": str(packer), "sha256": _PACKER_SHA},
        ],
        "metrics_inspection_profile": "picorv32-colorlight-i9-hardware-v2",
        **reset_evidence,
    }
    return {"kind": "perf-phase1-catalog", "schema_version": "1.0.0",
            "state_root": str(state_root.resolve()),
            "selections": {"fpga_hardware:" + _TARGET: record}}
