"""A checked stage-only module provider, with source drift rejection."""

from __future__ import annotations

import shutil
import subprocess
from pathlib import Path

import pytest

from core.config_stage_baseline import adapt_discover_input, probe_stage_baselines
from core.config_stage_candidates import CandidateIndexError, index_config_candidates
from core.config_stage_diagnostics import classify_stage_diagnostics
from core.config_stage_candidate_proof import prove_candidate


def test_active_stage_module_interface_and_pin(tmp_path: Path) -> None:
    verilator = shutil.which("verilator")
    yosys = Path(shutil.which("yosys") or "/opt/oss-cad-suite/bin/yosys")
    if not verilator or not yosys.is_file():
        pytest.skip("Verilator and Yosys Slang are required")
    (tmp_path / "top.v").write_text(
        "module top(input clk, output [7:0] q);\n"
        "`ifdef FPGA\n stage_mem m(.clk(clk), .q(q));\n"
        "`else\n assign q = 8'h5a;\n `endif\nendmodule\n", encoding="utf-8")
    (tmp_path / "stage_mem.v").write_text(
        "module stage_mem(input clk, output reg [7:0] q);\n"
        "always @(posedge clk) q <= q + 8'd1;\nendmodule\n", encoding="utf-8")
    subprocess.run(["git", "init", "-q", str(tmp_path)], check=True)
    subprocess.run(["git", "-C", str(tmp_path), "add", "top.v", "stage_mem.v"], check=True)
    subprocess.run(["git", "-C", str(tmp_path), "-c", "user.name=Test", "-c",
                    "user.email=test@example.invalid", "commit", "-qm", "provider"], check=True)
    revision = subprocess.check_output(["git", "-C", str(tmp_path), "rev-parse", "HEAD"], text=True).strip()
    config = {"kind": "core-config", "schema_version": "1.1.0", "config_key": "top",
              "name": "top", "folder": "top", "repository": "https://example.invalid/top",
              "source_revision": revision, "source_sets": {"files": ["top.v"]},
              "elaboration": {"top": "top"}}
    profile = {"schema_version": "1.0.0", "stages": {
        "asic": {"frontend": "yosys", "defines": [], "target": "generic-asic"},
        "fpga_metrics": {"frontend": "slang", "defines": ["FPGA"], "target": "generic-fpga"}}}
    selected = adapt_discover_input(config, None, source_root=tmp_path,
                                    verilator=Path(verilator))
    baseline = probe_stage_baselines(selected, config, profile,
                                     source_root=tmp_path, yosys=yosys)
    index = index_config_candidates(selected, config, source_root=tmp_path)
    diagnostics = classify_stage_diagnostics(baseline, candidate_index=index)
    triage = {"kind": "perf-config-stage-triage", "candidate_index": index,
              "diagnostics": diagnostics}
    assert diagnostics["stages"]["fpga_metrics"]["disposition"] == "source_delta_candidate"
    proof = prove_candidate(selected, baseline, triage, config, stage="fpga_metrics",
                            candidate_path="stage_mem.v", source_root=tmp_path, yosys=yosys)
    assert proof["proof_status"] == "active_interface_proven"
    assert proof["qualification"] == "none"
    assert proof["proposed_patch"] == {"include": ["stage_mem.v"], "exclude": []}
    assert proof["proposed_ordered_rtl"] == ["top.v", "stage_mem.v"]
    assert proof["patch_base"] == "neutral_source_sets_files"
    assert proof["interface"]["ports"] == [
        {"name": "clk", "direction": "input", "width": 1},
        {"name": "q", "direction": "output", "width": 8}]
    assert proof["active_witness"]["top_instance_count"] == 1
    assert proof["active_witness"]["source"].startswith("stage_mem.v:")
    (tmp_path / "stage_mem.v").write_text("module changed; endmodule\n", encoding="utf-8")
    with pytest.raises(CandidateIndexError, match="tracked_source_dirty"):
        prove_candidate(selected, baseline, triage, config, stage="fpga_metrics",
                        candidate_path="stage_mem.v", source_root=tmp_path, yosys=yosys)
