"""Fixed selected FPGA metrics catalog for the existing Phase 1 service.

Building or inspecting the catalog never starts synthesis. The source,
constraint, target, and tool inputs are rechecked by Phase1Service.plan_job.
"""

from __future__ import annotations

import hashlib
from pathlib import Path
from typing import Any

from core.phase1_service import Phase1Service


_PICO_SOURCE = "0836050971b3c6cdd28ac3b1e5719a67fb645161912bef1e472e63995ceb0622"
_PICO_CONFIG = "71b671e2b0ababa573fcfc40dcabff08a7139ec567f0e9008acc76da7ed86867"
_TARGET = "picorv32-ecp5-45f-ooc-clock25-v1"
_EXPECTED = [
    "processor_ci_defines.vh",
    "reports/colorlight_i9_flow.json",
    "reports/colorlight_i9_synthesis.log",
    "reports/colorlight_i9_place_route.json",
    "reports/colorlight_i9_report.csv",
    "build/colorlight_i9.synth.json",
    "build/colorlight_i9.pnr.json",
]


def build_picorv32_catalog(
    *, perf_root: Path, discover_root: Path, source_root: Path,
    state_root: Path, python_path: Path, yosys_bin: Path, nextpnr_bin: Path,
) -> dict[str, Any]:
    """Return a fixed Phase1Service catalog for one reviewed PicoRV32 source.

    The returned record is a proposal until ``Phase1Service.plan_job``
    verifies the pinned source, revision, target asset, and executable bytes.
    """
    perf = perf_root.resolve()
    discover = discover_root.resolve()
    source = source_root.resolve()
    python = python_path.resolve()
    yosys = yosys_bin.resolve()
    nextpnr = nextpnr_bin.resolve()
    config = discover / "published/core-config/perf/v1/picorv32.json"
    profile_dir = perf / "profiles/fpga_metrics"
    profile = profile_dir / "picorv32_ecp5_45f.json"
    constraint = profile_dir / "picorv32_core_clock25.lpf"
    manifest = profile_dir / "picorv32_ecp5_45f_manifest.json"
    receipt = perf / "docs/phase0/artifacts/picorv32_metrics_final_receipt.json"
    argv = [
        str(python), str(perf / "main.py"), "--flow", "fpga",
        "--technology", "colorlight_i9", "--top", "picorv32",
        "--files", str(source / "picorv32.v"), "--fpga-frontend", "yosys",
        "--no-bitstream", "--constraint", str(constraint),
        "--reports", "--report-path", "reports", "--nextpnr-timeout", "60",
    ]
    driver = perf / "main.py"
    engine = perf / "core/fpga.py"
    return {
        "kind": "perf-phase1-catalog",
        "schema_version": "1.0.0",
        "state_root": str(state_root.resolve()),
        "selections": {
            f"fpga_metrics:{_TARGET}": {
                "config": str(config),
                "target_profile": str(profile),
                "source_root": str(source),
                "target_root": str(perf),
                "tool_path": str(python),
                "argv": argv,
                "environment": {
                    "PATH": f"{yosys.parent}:/usr/bin:/bin",
                    "PYTHONPATH": str(perf),
                    "YOSYS_INSTALL_PATH": str(yosys.parent),
                    "YOSYS_EXE": str(yosys),
                    "NEXTPNR_ECP5_EXE": str(nextpnr),
                    "OMP_NUM_THREADS": "1",
                    "MAKEFLAGS": "-j1",
                },
                "expected_outputs": list(_EXPECTED),
                "expected_metrics": [],
                "staged_inputs": [
                    {"source_path": str(driver),
                     "source_sha256": hashlib.sha256(driver.read_bytes()).hexdigest(),
                     "scratch_path": "source_pins/main.py"},
                    {"source_path": str(engine),
                     "source_sha256": hashlib.sha256(engine.read_bytes()).hexdigest(),
                     "scratch_path": "source_pins/core_fpga.py"},
                ],
                "fpga_manifest": str(manifest),
                "fpga_manifest_sha256": hashlib.sha256(manifest.read_bytes()).hexdigest(),
                "phase0_receipt": str(receipt),
                "phase0_receipt_sha256": hashlib.sha256(receipt.read_bytes()).hexdigest(),
            },
        },
    }


def inspect_picorv32_metrics(**paths: Path) -> dict[str, Any]:
    """Verify selected bytes and return the exact Phase 1 plan, without a run."""
    catalog = build_picorv32_catalog(**paths)
    plan = Phase1Service(catalog).inspect_job("fpga_metrics", _TARGET)
    selected = plan["input_receipt"]
    if selected["config_sha256"] != _PICO_CONFIG:
        raise ValueError("selected_config_changed")
    ordered = plan["ordered_inputs"]
    if ordered != [{"path": "picorv32.v", "sha256": _PICO_SOURCE}]:
        raise ValueError("selected_source_changed")
    return plan
