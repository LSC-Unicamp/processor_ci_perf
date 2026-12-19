"""Focused checks for selected Phase 5 method and preservation evidence."""

from __future__ import annotations

import gzip
import hashlib
import json
from pathlib import Path

import pytest

from core.measurement.methodology import (
    MethodologyError,
    derive_methodology,
    qualify_neorv32_fpga_preservation,
    qualify_pico_asic_preservation,
    qualify_pico_fpga_preservation,
)


ROOT = Path(__file__).resolve().parents[1]
P0 = ROOT / "docs/phase0/artifacts"
P3 = ROOT / "docs/phase3/artifacts/pico_partial_diagnostic"


def _read(path: Path) -> dict:
    return json.loads(path.read_text())


def _sha(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def test_selected_pico_fpga_structure_and_mutated_memory(tmp_path: Path) -> None:
    inspection = _read(P3 / "inspection.json")
    graph = P0 / "picorv32_metrics_graph_receipt.json"
    synth = P3 / "synth.json.gz"
    checked = qualify_pico_fpga_preservation(
        inspection=inspection, source_graph_path=graph,
        source_graph_sha256=_sha(graph), synth_json_path=synth,
        synth_json_sha256=_sha(synth))
    assert checked["status"] == "verified_structural"
    assert checked["evidence"]["mapped_distributed_ram_cells"] == 32
    assert checked["evidence"]["mapped_flip_flops"] == 573
    assert checked["evidence"]["functional_equivalence"] == "unqualified"

    mutated = json.loads(gzip.decompress(synth.read_bytes()))
    ram = next(name for name, cell in mutated["modules"]["picorv32"]["cells"].items()
               if cell["type"] == "TRELLIS_DPR16X4")
    mutated["modules"]["picorv32"]["cells"][ram]["connections"]["WCK"] = [9999999]
    changed = tmp_path / "synth.json.gz"
    changed.write_bytes(gzip.compress(json.dumps(mutated).encode()))
    with pytest.raises(MethodologyError, match="clock_or_memory_mapping_mismatch"):
        qualify_pico_fpga_preservation(
            inspection=inspection, source_graph_path=graph,
            source_graph_sha256=_sha(graph), synth_json_path=changed,
            synth_json_sha256=_sha(changed))


def test_selected_pico_asic_structure_and_mutated_clock(tmp_path: Path) -> None:
    inspection = _read(ROOT / "docs/phase2/artifacts/picorv32_asic_inspection.json")
    graph = P0 / "picorv32_metrics_graph_receipt.json"
    netlist = P0 / "picorv32_asic_highmem_final.v.gz"
    receipt = P0 / "picorv32_asic_highmem_receipt.json"
    check = P0 / "picorv32_asic_highmem_synth_check.txt"
    args = dict(inspection=inspection, source_graph_path=graph,
                source_graph_sha256=_sha(graph), final_netlist_path=netlist,
                final_netlist_sha256=_sha(netlist), run_receipt_path=receipt,
                run_receipt_sha256=_sha(receipt), synth_check_path=check,
                synth_check_sha256=_sha(check))
    checked = qualify_pico_asic_preservation(**args)
    assert checked["status"] == "verified_structural"
    assert checked["evidence"]["register_file_bit_wires"] == 1024
    assert checked["evidence"]["mapped_flip_flops"] == 1597
    assert checked["evidence"]["functional_equivalence"] == "unqualified"

    changed = tmp_path / "final.v.gz"
    raw = gzip.decompress(netlist.read_bytes()).replace(
        b".CLK(clknet_leaf_83_clk)", b".CLK(missing_clk)", 1)
    changed.write_bytes(gzip.compress(raw))
    args.update(final_netlist_path=changed, final_netlist_sha256=_sha(changed))
    with pytest.raises(MethodologyError, match="mapped_clock_or_check_mismatch"):
        qualify_pico_asic_preservation(**args)


def test_method_identity_and_unavailable_power_from_real_asic_result() -> None:
    inspection = _read(ROOT / "docs/phase2/artifacts/picorv32_asic_inspection.json")
    result = _read(ROOT / "docs/phase2b/artifacts/picorv32_normalized.json")
    plan = {"neutral_digest": result["source_digest"],
            "target_digest": result["target_digest"],
            "plan_digest": inspection["plan_digest"]}
    method = derive_methodology(plan=plan, inspection=inspection, result=result,
                                execution={})
    assert method["constraint_coverage"]["timing_qualified"] is True
    assert method["constraint_coverage"]["timing_scope"] == "primary_clock_only"
    assert method["constraint_coverage"]["io_paths"] is None
    assert method["area_components"]["standard_cell"] == 1529.52948
    assert method["area_components"]["macro"] is None
    assert method["activity_source"] is None
    assert method["voltage_v"] == 0.77 and method["corner"] == "BC"
    assert method["memory_model_fidelity"] == "native_rtl_no_substituted_memory"
    assert method["method"]["placement_density"] == 0.1

    result["assumptions"]["place_density"] = 0.3
    with pytest.raises(MethodologyError, match="assumption_mismatch"):
        derive_methodology(plan=plan, inspection=inspection, result=result, execution={})


def test_fpga_mapping_and_synthesis_only_clock_limit() -> None:
    inspection = _read(P3 / "inspection.json")
    plan = _read(P3 / "plan.json")
    flow = _read(P3 / "flow.json")
    partial = {"source_digest": plan["neutral_digest"],
               "target_digest": plan["target_digest"],
               "timing": {"status": "unavailable"},
               "power": {"status": "unavailable"}}
    method = derive_methodology(plan=plan, inspection=inspection, result=partial,
                                execution={"frontend_flow": flow})
    assert method["method"]["mapping_engine"] == "abc9"
    assert len(method["method"]["attempts"]) == 1
    assert method["method"]["seed"] == "tool_default_unrecorded"
    assert method["method"]["optimization_effort"] == "tool_default_unrecorded"
    assert method["method"]["exact_argv_sha256"] is not None
    assert method["constraint_coverage"]["timing_qualified"] is False
    assert method["memory_model_fidelity"] == "native_rtl_no_substituted_memory"
    assert method["activity_source"] is None

    flow["selected"]["mapping"] = "abc"
    with pytest.raises(MethodologyError, match="unmatched_selected_frontend"):
        derive_methodology(plan=plan, inspection=inspection, result=partial,
                           execution={"frontend_flow": flow})


def test_selected_neorv32_partial_preservation_and_source_mutation(tmp_path: Path) -> None:
    archive = ROOT / "docs/phase5/artifacts"
    inspection = archive / "neorv32_selected_inspection.json"
    source = archive / "neorv32_selected_source_receipt.json"
    synth = archive / "neorv32_selected_synth.json.gz"
    checkpoint = ROOT / "docs/phase3/artifacts/neorv32_service_run_checkpoint.json"
    args = dict(inspection_path=inspection, inspection_sha256=_sha(inspection),
                source_receipt_path=source, source_receipt_sha256=_sha(source),
                synth_json_gzip_path=synth, synth_json_gzip_sha256=_sha(synth),
                run_checkpoint_path=checkpoint, run_checkpoint_sha256=_sha(checkpoint))
    checked = qualify_neorv32_fpga_preservation(**args)
    assert checked["status"] == "verified_structural"
    assert checked["evidence"]["ordered_source_count"] == 20
    assert checked["evidence"]["mapped_flip_flops"] == 716
    assert checked["evidence"]["mapped_distributed_ram_cells"] == 41
    assert checked["evidence"]["timing"] == "unavailable"

    changed = _read(inspection)
    changed["ordered_rtl"][0]["sha256"] = "0" * 64
    changed_inspection = tmp_path / "inspection.json"
    changed_inspection.write_text(json.dumps(changed))
    changed_checkpoint = _read(checkpoint)
    changed_checkpoint["artifact_sha256"]["metrics_inspection.json"]["sha256"] = _sha(
        changed_inspection)
    changed_run = tmp_path / "checkpoint.json"
    changed_run.write_text(json.dumps(changed_checkpoint))
    args.update(inspection_path=changed_inspection,
                inspection_sha256=_sha(changed_inspection),
                run_checkpoint_path=changed_run,
                run_checkpoint_sha256=_sha(changed_run))
    with pytest.raises(MethodologyError, match="preservation_source_mismatch"):
        qualify_neorv32_fpga_preservation(**args)
