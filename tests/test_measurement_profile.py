"""Selected identity and capability decisions; no synthesis is started."""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from core.measurement.profile import (
    MeasurementProfileError, build_measurement_profile,
    load_capability_matrix, metric_capability,
)


ROOT = Path(__file__).resolve().parents[1]
SELECTED = ROOT / "docs/phase3/artifacts/pico_partial_diagnostic"


def _selected():
    plan = json.loads((SELECTED / "plan.json").read_text())
    inspection = json.loads((SELECTED / "inspection.json").read_text())
    result = {
        "backend": "ecp5-nextpnr", "tool_stage": "synth",
        "source_digest": plan["neutral_digest"],
        "target_digest": plan["target_digest"],
        "resources": {"TRELLIS_FF": {"used": 573, "status": "measured"}},
        "timing": {"status": "unavailable"},
        "power": {"status": "unavailable"},
        "validity_reason": "implementation_not_reached",
    }
    execution = {"last_stage": "synth", "frontend_flow": {
        "selected": {"parser": "read_verilog_sv", "mapping": "abc9"}}}
    methodology = {"constraint_coverage": {"timing_qualified": False,
                   "reason": "synthesis_only"},
                   "memory_model_fidelity": "native_rtl_no_substituted_memory",
                   "method": {"mapping_engine": "abc9", "frontend": "read_verilog_sv"},
                   "design_preservation": {"status": "reviewed_selected_graph"}}
    return plan, inspection, result, execution, methodology


def test_selected_profile_binds_source_target_method_and_unknowns() -> None:
    plan, inspection, result, execution, method = _selected()
    profile = build_measurement_profile(
        plan=plan, inspection=inspection, result=result,
        execution=execution, methodology=method)
    assert profile["profile_id"] == "measurement_profile/v1"
    assert profile["source_parameter_digest"] == plan["neutral_digest"]
    assert profile["target_digest"] == plan["target_digest"]
    assert profile["core_identity"] == "picorv32"
    assert profile["design_boundary"] == "bare_core"
    assert profile["target"]["part"] == "ecp5-45f"
    assert profile["target"]["pdk"] is None
    assert profile["clock_objective"]["target_mhz"] == 25.0
    assert profile["frontend"] == "read_verilog_sv"
    assert profile["mapping_method"] == "abc9"
    assert profile["qualification_levels"] == ["area_only"]
    assert profile["activity_source"] is None
    assert profile["tool_versions"]["nextpnr-ecp5"].startswith("nextpnr-")


def test_identity_drift_rejected_and_missing_metric_cannot_qualify() -> None:
    plan, inspection, result, execution, method = _selected()
    with pytest.raises(MeasurementProfileError, match="inspection_identity_mismatch"):
        build_measurement_profile(plan=plan,
            inspection={**inspection, "target_profile_digest": "0" * 64},
            result=result, execution=execution, methodology=method)
    with pytest.raises(MeasurementProfileError, match="result_identity_mismatch"):
        build_measurement_profile(plan=plan, inspection=inspection,
            result={**result, "source_digest": "0" * 64},
            execution=execution, methodology=method)
    missing = build_measurement_profile(plan=plan, inspection=inspection,
        result=None, execution=execution, methodology=method)
    assert missing["qualification_levels"] == []
    assert missing["validity_reason"] == "missing_typed_metric"


def test_asic_profile_uses_verified_synthesis_stage_over_runner_process() -> None:
    plan, inspection, result, execution, method = _selected()
    plan = {**plan, "stage": "asic"}
    result = {**result, "backend": "orfs", "stage": "synth"}
    result.pop("tool_stage")
    execution = {**execution, "last_stage": "process"}
    profile = build_measurement_profile(
        plan=plan, inspection=inspection, result=result,
        execution=execution, methodology=method)
    assert profile["implementation_stage"] == "synth"


def test_versioned_capabilities_distinguish_installed_from_reported() -> None:
    matrix = load_capability_matrix(
        ROOT / "profiles/measurement_capabilities/v1.json")
    assert metric_capability(matrix, backend="ecp5-nextpnr",
        target_id="picorv32-ecp5-45f-ooc-clock25-v1",
        metric_kind="utilization")["status"] == "supported"
    assert metric_capability(matrix, backend="gowin", target_id="tangnano_20k",
        metric_kind="utilization") == {
            "status": "unsupported", "reason": "missing_report_implementation"}
    assert metric_capability(matrix, backend="vivado",
        target_id="picorv32-vivado-nexys4-ooc-v1", metric_kind="timing")["status"] == "supported"
    assert metric_capability(matrix, backend="ecp5-nextpnr",
        target_id="picorv32-colorlight-i9-hardware-v2",
        metric_kind="utilization")["status"] == "unsupported"
    assert metric_capability(matrix, backend="ecp5-nextpnr",
        target_id="unlisted", metric_kind="timing")["reason"] == "unlisted_target"
