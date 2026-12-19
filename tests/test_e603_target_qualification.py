"""One pinned e603 source proof against its saved ORFS mapped job."""

from __future__ import annotations

import shutil
from pathlib import Path

import pytest

from core.qualification.e603_delta import prove_e603_exact_delta
from core.qualification.e603_target import E603TargetError, qualify_e603_asic_target


ROOT = Path("/tmp/perf-e603-stage")
ARTIFACTS = Path(__file__).resolve().parents[1] / "docs/phase0/artifacts"
MAPPED = Path("/home/gabcro/.cache/processorci-perf/p0-e603-asic-corrected-probe/prepared/src/results/asap7/e603_core_rams/base/1_synth.odb")
YOSYS = Path("/opt/oss-cad-suite/bin/yosys")


def test_pinned_e603_synthesis_only_target_and_owner_boundary() -> None:
    if not (ROOT.is_dir() and MAPPED.is_file() and YOSYS.is_file() and shutil.which("docker")):
        pytest.skip("pinned e603 source, mapped cache, Yosys and Docker are required")
    proof = prove_e603_exact_delta(ROOT, yosys=YOSYS, artifacts_dir=ARTIFACTS)
    result = qualify_e603_asic_target(proof, source_root=ROOT, artifacts=ARTIFACTS)
    assert result["outcome"] == "synthesis_only_qualified"
    assert result["asic_only_core_source"] == ["design/tech/e603_gnrl_tech_ram.v"]
    assert result["comparison_basis"] == "selected_fpga_metrics_graph"
    assert result["neutral_stage_patch"] == "not_derived_without_lint_backed_discover_base"
    assert result["target_library_membership"] == [
        "syn/techlib/library/std_lvt/verilog/std_lvt.v"]
    assert result["target_library_active_binding"] == "not_active_under_selected_defines"
    assert result["mapped_structure"]["remaining_memory_bits"] == 0
    assert result["memory_model_fidelity"] == "flop_expanded_no_sram_macro_ppa_unqualified"
    assert result["source_warning"]["total_messages"] == 10
    assert result["mapping_warnings"]["named_cells_retained_in_mapped_verilog"] == []
    assert result["clock"] == {"port": "core_clk_aon", "period_ns": 10.0,
                               "timing_qualified": False}
    assert result["physical_status"] == "floorplan_timeout_unclocked_and_unconstrained_endpoints"
    assert result["config_publication"] == "blocked"

    changed = {**proof, "delta": {**proof["delta"],
                                  "asic_only_core_source": proof["delta"]["target_library"]}}
    with pytest.raises(E603TargetError, match="proof_or_job_mismatch"):
        qualify_e603_asic_target(changed, source_root=ROOT, artifacts=ARTIFACTS)
