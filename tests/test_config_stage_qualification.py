"""One pinned active source candidate through exact generic stage synthesis."""

from __future__ import annotations

import shutil
import subprocess
from pathlib import Path

import pytest

from core.config_stage_baseline import adapt_discover_input, probe_stage_baselines
from core.config_stage_candidates import index_config_candidates
from core.config_stage_candidate_proof import prove_candidate
from core.config_stage_diagnostics import classify_stage_diagnostics
from core.config_stage_qualification import QualificationError, qualify_stage_candidate


def test_proven_candidate_generic_stage_and_source_drift(tmp_path: Path) -> None:
    verilator = shutil.which("verilator")
    yosys = Path(shutil.which("yosys") or "/opt/oss-cad-suite/bin/yosys")
    if not verilator or not yosys.is_file():
        pytest.skip("Verilator and Yosys Slang required")
    (tmp_path / "top.v").write_text(
        "module top(input clk, output reg [7:0] out);\n"
        "`ifdef FPGA\n candidate c(.clk(clk), .q(out));\n"
        "`else\n always @(posedge clk) out <= out + 1'b1;\n`endif\nendmodule\n",
        encoding="utf-8")
    (tmp_path / "candidate.v").write_text(
        "module candidate(input clk, output reg [7:0] q);\n"
        "always @(posedge clk) q <= q + 1'b1;\nendmodule\n", encoding="utf-8")
    subprocess.run(["git", "init", "-q", str(tmp_path)], check=True)
    subprocess.run(["git", "-C", str(tmp_path), "add", "top.v", "candidate.v"], check=True)
    subprocess.run(["git", "-C", str(tmp_path), "-c", "user.name=Test", "-c",
                    "user.email=test@example.invalid", "commit", "-qm", "fixture"], check=True)
    revision = subprocess.check_output(["git", "-C", str(tmp_path), "rev-parse", "HEAD"], text=True).strip()
    config = {"kind": "core-config", "schema_version": "1.1.0", "config_key": "top",
              "name": "top", "folder": "top", "repository": "https://example.invalid/top",
              "source_revision": revision, "source_sets": {"files": ["top.v"]},
              "elaboration": {"top": "top"}}
    profile = {"schema_version": "1.0.0", "stages": {
        "asic": {"frontend": "yosys", "defines": [], "target": "generic-asic"},
        "fpga_metrics": {"frontend": "slang", "defines": ["FPGA"], "target": "generic-fpga"}}}
    selected = adapt_discover_input(config, None, source_root=tmp_path, verilator=Path(verilator))
    baseline = probe_stage_baselines(selected, config, profile, source_root=tmp_path, yosys=yosys)
    assert baseline["stages"]["fpga_metrics"]["disposition"] == "blocked_ambiguous"
    index = index_config_candidates(selected, config, source_root=tmp_path)
    diagnostics = classify_stage_diagnostics(baseline, candidate_index=index)
    triage = {"kind": "perf-config-stage-triage", "candidate_index": index,
              "diagnostics": diagnostics}
    proof = prove_candidate(selected, baseline, triage, config, stage="fpga_metrics",
                            candidate_path="candidate.v", source_root=tmp_path, yosys=yosys)
    result = qualify_stage_candidate(proof, selected, baseline, config, profile,
                                     source_root=tmp_path, yosys=yosys)
    assert result["outcome"] == "generic_frontend_candidate_passed"
    assert result["generic_frontend_qualification"] == "candidate_pending_independent_review"
    assert result["final_frontend_inputs"]["ordered_design_files"] == ["top.v", "candidate.v"]
    assert result["pre_synthesis_structure"]["state_bits"] > 0
    assert result["post_synthesis_structure"]["state_bits"] > 0
    assert result["pre_synthesis_structure"]["top_ports"] == result["post_synthesis_structure"]["top_ports"]
    assert result["target_qualification"] == "not_run"
    assert result["independent_review"] == "pending"

    changed = {**proof, "proposed_patch": {"include": [], "exclude": []}}
    with pytest.raises(QualificationError, match="proof_patch_mismatch"):
        qualify_stage_candidate(changed, selected, baseline, config, profile,
                                source_root=tmp_path, yosys=yosys)
    sparse = {**proof, "active_witness": {"exit_code": 0, "top_instance_count": 1,
                                         "candidate_source_sha256": proof["candidate_sha256"]}}
    with pytest.raises(QualificationError, match="proof_witness_incomplete"):
        qualify_stage_candidate(sparse, selected, baseline, config, profile,
                                source_root=tmp_path, yosys=yosys)
    wrong_ports = {**proof, "interface": {**proof["interface"], "ports": []}}
    with pytest.raises(QualificationError, match="active_binding_replay_mismatch"):
        qualify_stage_candidate(wrong_ports, selected, baseline, config, profile,
                                source_root=tmp_path, yosys=yosys)

    (tmp_path / "candidate.v").write_text("module candidate; endmodule\n", encoding="utf-8")
    with pytest.raises(QualificationError, match="proposed_source_changed|tracked_source_dirty"):
        qualify_stage_candidate(proof, selected, baseline, config, profile,
                                source_root=tmp_path, yosys=yosys)
