"""A fixed PicoRV32 job that probes truthful synthesis-only FPGA metrics.

This is a separate, opt-in diagnostic target. Its nextpnr flag deliberately
fails after the real Yosys synthesis stage; it is never a placed-job route.
"""

from __future__ import annotations

import hashlib
from pathlib import Path
from typing import Any

from core.backends.fpga.metrics_catalog import build_picorv32_catalog


TARGET_ID = "picorv32-ecp5-45f-ooc-clock25-partial-v1"
INVALID_NEXTPNR_FLAG = "--processorci-partial-probe-unsupported"


def build_partial_catalog(*, perf_root: Path, discover_root: Path, source_root: Path,
                          state_root: Path, python_path: Path, yosys_bin: Path,
                          nextpnr_bin: Path) -> dict[str, Any]:
    """Pin the selected source and one intentional nextpnr rejection."""
    base = build_picorv32_catalog(
        perf_root=perf_root, discover_root=discover_root, source_root=source_root,
        state_root=state_root, python_path=python_path, yosys_bin=yosys_bin,
        nextpnr_bin=nextpnr_bin,
    )
    selection = next(iter(base["selections"].values()))
    profile_dir = perf_root.resolve() / "profiles/fpga_metrics"
    selection["target_profile"] = str(profile_dir / "picorv32_ecp5_45f_partial.json")
    manifest = profile_dir / "picorv32_ecp5_45f_partial_manifest.json"
    selection["fpga_manifest"] = str(manifest)
    selection["fpga_manifest_sha256"] = hashlib.sha256(manifest.read_bytes()).hexdigest()
    selection["argv"].append("--nextpnr-args=" + INVALID_NEXTPNR_FLAG)
    selection["expected_outputs"] = [
        "processor_ci_defines.vh",
        "reports/colorlight_i9_flow.json",
        "reports/colorlight_i9_synthesis.log",
        "reports/colorlight_i9_place_route.json",
        "reports/colorlight_i9_report.csv",
        "build/colorlight_i9.synth.json",
        "build/colorlight_i9.pnr.json",
    ]
    base["selections"] = {f"fpga_metrics:{TARGET_ID}": selection}
    return base
