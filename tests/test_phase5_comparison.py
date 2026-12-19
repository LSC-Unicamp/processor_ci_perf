"""Focused dimension and evidence checks for Phase 5 comparison admission."""

from copy import deepcopy

from core.measurement.comparison import compare_measurements


def _result(core: str = "pico") -> dict:
    return {
        "measurement_status": "qualified_stage_result",
        "measurement_profile": {
            "kind": "measurement_profile", "schema_version": "1.0.0",
            "profile_id": "measurement_profile/v1",
            "source_parameter_digest": "a" * 64 if core == "pico" else "c" * 64,
            "target_digest": "b" * 64, "core_identity": core,
            "design_boundary": "bare_core", "implementation_stage": "route",
            "backend": "ecp5-nextpnr",
            "target": {"part": "LFE5U-45F", "pdk": None, "corner": None},
            "clock_objective": {"port": "clk", "period_ns": 40.0,
                                "target_mhz": 25.0},
            "constraint_coverage": {"timing_qualified": True,
                                    "clock_ports": ["clk"], "io": "unconstrained"},
            "activity_source": None, "memory_model_fidelity": "rtl_exact",
            "frontend": "read_verilog_sv", "mapping_method": "abc9",
            "tool_versions": {"yosys": "0.69", "nextpnr": "0.11"},
            "report_parser": {"name": "ecp5-normalizer", "version": "1.0"},
            "method": {"seed": 1, "effort": "default"},
            "design_preservation": {"status": "verified_structural",
                                    "evidence": "pinned-netlist"},
            "validity_reason": "placed_report_verified",
            "qualification_levels": ["area_only", "timing_qualified"],
        },
        "fpga_metrics": {
            "resources": {"TRELLIS_COMB": {"status": "measured", "used": 1826,
                                           "unit": "cells"}},
            "timing": {"status": "measured_ooc_internal_clock",
                       "achieved_fmax_mhz": 101.55},
            "power": {"status": "unavailable"},
        },
    }


def test_known_different_cores_can_compare_one_qualified_resource() -> None:
    other = _result("other")
    other["fpga_metrics"]["resources"]["TRELLIS_COMB"]["used"] = 1600
    observed = compare_measurements(_result(), other,
                                    metric_kind="fpga_resource_used",
                                    resource="TRELLIS_COMB")
    assert observed["compatible"] is True
    assert (observed["left_value"], observed["right_value"], observed["unit"]) == (1826, 1600, "cells")


def test_all_incompatible_dimensions_are_reported_without_values() -> None:
    other = deepcopy(_result())
    profile = other["measurement_profile"]
    profile["design_boundary"] = "full_fpga_integration"
    profile["mapping_method"] = "abc"
    profile["memory_model_fidelity"] = "substituted_macro"
    profile["activity_source"] = {"kind": "vectorless", "sha256": "d" * 64}
    profile["constraint_coverage"] = None
    observed = compare_measurements(_result(), other, metric_kind="fmax_mhz")
    assert observed["compatible"] is False
    assert {"design_boundary_mismatch", "mapping_method_mismatch",
            "memory_model_fidelity_mismatch", "constraint_coverage_unknown",
            "right:timing_constraint_unqualified"} <= set(observed["reasons"])
    assert observed["left_value"] is None and observed["right_value"] is None


def test_missing_identity_and_power_do_not_become_zero() -> None:
    other = deepcopy(_result())
    other["measurement_profile"]["source_parameter_digest"] = None
    observed = compare_measurements(_result(), other, metric_kind="power_w")
    assert observed["compatible"] is False
    assert "right:source_parameter_digest_unknown" in observed["reasons"]
    assert "left:metric_unavailable" in observed["reasons"]
    assert "activity_source_unknown" in observed["reasons"]


def test_asic_power_rejects_changed_memory_and_activity() -> None:
    left = _result()
    left.pop("fpga_metrics")
    left["asic"] = {"power": {"status": "estimated", "value_w": 1.2,
                              "unit": "W"}}
    profile = left["measurement_profile"]
    profile["backend"] = "orfs-asap7"
    profile["target"] = {"part": None, "pdk": "asap7", "corner": "BC"}
    profile["activity_source"] = {"kind": "vcd", "sha256": "d" * 64,
                                  "voltage_v": 0.77, "corner": "BC"}
    profile["qualification_levels"] = ["activity_qualified_power"]
    right = deepcopy(left)
    right["measurement_profile"]["memory_model_fidelity"] = "substituted_unverified"
    right["measurement_profile"]["activity_source"]["sha256"] = "e" * 64
    observed = compare_measurements(left, right, metric_kind="power_w")
    assert observed["compatible"] is False
    assert {"memory_model_fidelity_mismatch", "activity_source_mismatch"} <= set(observed["reasons"])
    assert observed["left_value"] is None
