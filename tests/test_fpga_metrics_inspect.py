"""Selected FPGA inspection checks; no compiler or synthesis is launched."""

from __future__ import annotations

import copy
import hashlib
import json
import sys
from pathlib import Path

import pytest

from core.jobs.inputs import resolve_inputs
from core.jobs.runner import plan_job
from core.backends.fpga.metrics_inspect import FpgaInspectError, inspect_fpga_metrics


ROOT = Path(__file__).resolve().parents[1]
SOURCE = Path("/home/gabcro/Code/Processor_CI/RV-Bench/cores/picorv32")
CONFIG = Path("/home/gabcro/Code/Processor_CI/processor_ci_discover/published/core-config/perf/v1/picorv32.json")
PROFILE = ROOT / "profiles/fpga_metrics/picorv32_ecp5_45f.json"
MANIFEST = ROOT / "profiles/fpga_metrics/picorv32_ecp5_45f_manifest.json"
ARCHIVE = ROOT / "docs/phase0/artifacts/picorv32_metrics_final_receipt.json"
TOOLS = Path("/home/gabcro/Code/Processor_CI/RV-Bench/toolchain/oss-cad-suite/bin")


def _selected():
    if not CONFIG.exists() or not SOURCE.exists() or not (TOOLS / "yosys").exists():
        pytest.skip("selected Discover/Pico/tool checkouts unavailable")
    pinned = json.loads(MANIFEST.read_text())
    if (pinned["driver_sha256"] != hashlib.sha256((ROOT / "main.py").read_bytes()).hexdigest()
            or pinned["flow_engine_sha256"] != hashlib.sha256((ROOT / "core/fpga.py").read_bytes()).hexdigest()):
        pytest.skip("archived Pico FPGA driver or flow engine pins differ from this checkout")
    inputs = resolve_inputs(CONFIG, PROFILE, "fpga_metrics", source_root=SOURCE, target_root=ROOT)
    python = Path(sys.executable).resolve()
    argv = [str(python), str(ROOT / "main.py"), "--flow", "fpga",
            "--technology", "colorlight_i9", "--top", "picorv32",
            "--files", str(SOURCE / "picorv32.v"), "--fpga-frontend", "yosys",
            "--no-bitstream", "--constraint",
            str(ROOT / "profiles/fpga_metrics/picorv32_core_clock25.lpf"),
            "--reports", "--report-path", "reports", "--nextpnr-timeout", "60"]
    plan = plan_job(inputs, tool_path=python, argv=argv,
                    environment={"YOSYS_EXE": str(TOOLS / "yosys"),
                                 "NEXTPNR_ECP5_EXE": str(TOOLS / "nextpnr-ecp5")},
                    expected_outputs=[], state_root=Path("/tmp/perf-phase3-inspection-test"),
                    staged_inputs=[
                        {"source_path": str(ROOT / "main.py"),
                         "source_sha256": hashlib.sha256((ROOT / "main.py").read_bytes()).hexdigest(),
                         "scratch_path": "source_pins/main.py"},
                        {"source_path": str(ROOT / "core/fpga.py"),
                         "source_sha256": hashlib.sha256((ROOT / "core/fpga.py").read_bytes()).hexdigest(),
                         "scratch_path": "source_pins/core_fpga.py"},
                    ])
    return inputs, plan


def test_selected_pico_inspection_and_fail_closed_mutations(tmp_path):
    inputs, plan = _selected()
    accepted = inspect_fpga_metrics(inputs, plan, manifest_path=MANIFEST,
                                    phase0_receipt_path=ARCHIVE)
    assert accepted["status"] == "supported"
    assert accepted["plan_digest"] == plan["plan_digest"]
    assert accepted["ordered_rtl"][0]["sha256"] == "0836050971b3c6cdd28ac3b1e5719a67fb645161912bef1e472e63995ceb0622"
    assert accepted["clock_binding"]["board_pin_binding"] is False
    assert accepted["clock_binding"]["provenance"] == "out_of_context_name_inferred"
    assert accepted["phase0_target_comparison"] == "intentional_clock_only_constraint_drift"
    assert accepted["driver_sha256"] == json.loads(MANIFEST.read_text())["driver_sha256"]

    wrong_source = json.loads(MANIFEST.read_text())
    wrong_source["ordered_sources"][0]["sha256"] = "0" * 64
    mutated_manifest = tmp_path / "manifest.json"
    mutated_manifest.write_text(json.dumps(wrong_source))
    with pytest.raises(FpgaInspectError, match="manifest_source_mismatch"):
        inspect_fpga_metrics(inputs, plan, manifest_path=mutated_manifest,
                             phase0_receipt_path=ARCHIVE)

    wrong_argv = copy.deepcopy(plan)
    index = wrong_argv["argv"].index("--constraint") + 1
    wrong_argv["argv"][index] = str(ROOT / "constraints/colorlight_i9.lpf")
    from processor_ci_configuration_contracts import canonical_digest
    wrong_argv["plan_digest"] = canonical_digest({k: v for k, v in wrong_argv.items()
                                                   if k != "plan_digest"})
    rejected = inspect_fpga_metrics(inputs, wrong_argv, manifest_path=MANIFEST,
                                    phase0_receipt_path=ARCHIVE)
    assert rejected["status"] == "unsupported"
    assert rejected["reason"] == "unbound_final_input"

    injected = copy.deepcopy(plan)
    injected["argv"].extend(["--defines", "UNREVIEWED=1"])
    injected["plan_digest"] = canonical_digest({k: v for k, v in injected.items()
                                                  if k != "plan_digest"})
    assert inspect_fpga_metrics(inputs, injected, manifest_path=MANIFEST,
                                phase0_receipt_path=ARCHIVE)["reason"] == "unbound_final_input"
