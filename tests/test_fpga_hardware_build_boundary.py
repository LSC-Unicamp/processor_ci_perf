"""Focused source-plan and fail-closed artifact boundary checks."""

from __future__ import annotations

import hashlib
import json
import sys
from pathlib import Path

import pytest

from core.jobs.service import Phase1Service
from core.backends.fpga.hardware_catalog import build_picorv32_hardware_catalog
from core.backends.fpga.hardware_service import normalize_hardware_build


def _sha(raw: bytes) -> str:
    return hashlib.sha256(raw).hexdigest()


def test_selected_hardware_plan_stages_exact_core_and_integration_inputs(tmp_path: Path):
    root = Path("/home/gabcro/Code/Processor_CI")
    perf = Path(__file__).resolve().parents[1]
    selected_rv_bench = Path("/home/gabcro/.cache/processorci-perf/worktrees/phase4-rvbench")
    tools = root / "RV-Bench/toolchain/oss-cad-suite/bin"
    if not (selected_rv_bench / "tools/controller/rtl/controller.sv").is_file():
        pytest.skip("pinned RV-Bench hardware checkout unavailable")
    catalog = build_picorv32_hardware_catalog(
        perf_root=perf, discover_root=root / "processor_ci_discover",
        rv_bench_root=selected_rv_bench, source_root=root / "RV-Bench/cores/picorv32",
        state_root=tmp_path / "state", python_path=Path(sys.executable),
        yosys_bin=tools / "yosys", nextpnr_bin=tools / "nextpnr-ecp5",
        packer_bin=tools / "ecppack")
    plan = Phase1Service(catalog).plan_job(
        "fpga_hardware", "picorv32-colorlight-i9-hardware-v2")
    assert plan["stage"] == "fpga_hardware"
    assert plan["top"] == "picorv32"
    assert len(plan["staged_inputs"]) == 19
    assert plan["argv"][plan["argv"].index("--top") + 1] == "fpga_top"
    files = plan["argv"][plan["argv"].index("--files") + 1:]
    assert len(files) == 16 and files[0].endswith("hardware_sources/core/picorv32.v")
    assert files[-1].endswith("hardware_sources/overlay/_shared/wrappers/ahblite_to_wishbone.sv")
    assert catalog["selections"]["fpga_hardware:picorv32-colorlight-i9-hardware-v2"]["wrapper_integration_report"] is None


def test_partial_outer_success_cannot_publish_unqualified_bitstream(tmp_path: Path):
    scratch = tmp_path / "scratch"
    results = tmp_path / "results"
    scratch.mkdir()
    results.mkdir()
    bitstream = results / "colorlight_i9.bit"
    bitstream.write_bytes(b"unqualified-bitstream")
    stdout = tmp_path / "stdout.log"
    stderr = tmp_path / "stderr.log"
    stdout.write_text("no synthesis, place, route or pack command\n")
    stderr.write_bytes(b"")
    outputs = ["processor_ci_defines.vh", "reports/colorlight_i9_flow.json",
               "reports/colorlight_i9_synthesis.log", "reports/colorlight_i9_place_route.json",
               "reports/colorlight_i9_report.csv", "build/colorlight_i9.synth.json",
               "build/colorlight_i9.config", "colorlight_i9.bit"]
    plan = {"kind": "perf-job-plan", "job_id": "1" * 64,
            "plan_digest": "2" * 64, "stage": "fpga_hardware",
            "cwd": str(scratch), "results_dir": str(results),
            "neutral_digest": "3" * 64, "target_digest": "4" * 64,
            "input_receipt": {"effective_job": {"config_key": "picorv32"}},
            "expected_outputs": outputs}
    execution = {"kind": "perf-job-execution", "plan_digest": plan["plan_digest"],
                 "status": "succeeded", "exit_code": 0,
                 "artifacts": [{"path": str(bitstream), "sha256": _sha(bitstream.read_bytes())}],
                 "stdout": {"path": str(stdout), "sha256": _sha(stdout.read_bytes())},
                 "stderr": {"path": str(stderr), "sha256": _sha(stderr.read_bytes())}}
    inspection = {"status": "supported", "plan_digest": plan["plan_digest"],
                  "tool_files": []}
    result = normalize_hardware_build(
        plan, execution, inspection, execution_receipt_sha256="5" * 64)
    assert result["measurement_status"] == "partial_or_failed"
    assert result["artifact"] is None
    assert all(value == "unavailable" for value in result["stages"].values())
    flow = results / "reports/colorlight_i9_flow.json"
    flow.parent.mkdir()
    flow.write_text(json.dumps({"requested_frontend": "yosys", "selected": None,
                                "attempts": [{"executable": "/pinned/yosys",
                                              "return_code": 1}]}) + "\n")
    failed_execution = {**execution, "status": "failed", "exit_code": 1,
                        "artifacts": [*execution["artifacts"],
                                      {"path": str(flow),
                                       "sha256": _sha(flow.read_bytes())}]}
    failed_inspection = {**inspection, "tool_files": [
        {"role": "yosys", "path": "/pinned/yosys"}]}
    failed_result = normalize_hardware_build(
        plan, failed_execution, failed_inspection,
        execution_receipt_sha256="5" * 64)
    assert failed_result["measurement_status"] == "partial_or_failed"
    assert failed_result["frontend"] is None
    assert failed_result["artifact"] is None
    with pytest.raises(ValueError, match="unbound_hardware_flow"):
        normalize_hardware_build(
            plan, {**failed_execution, "status": "succeeded", "exit_code": 0},
            failed_inspection, execution_receipt_sha256="5" * 64)
    bitstream.write_bytes(b"changed")
    with pytest.raises(ValueError, match="changed_hardware_evidence"):
        normalize_hardware_build(
            plan, execution, inspection, execution_receipt_sha256="5" * 64)
