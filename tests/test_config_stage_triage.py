"""One real lint-to-candidate triage path across the public modules."""

from __future__ import annotations

import json
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

from core.config_stage_baseline import adapt_discover_input, probe_stage_baselines


def test_missing_stage_provider_is_search_candidate_only(tmp_path: Path) -> None:
    verilator = shutil.which("verilator")
    yosys = Path(shutil.which("yosys") or "/opt/oss-cad-suite/bin/yosys")
    if not verilator or not yosys.is_file():
        pytest.skip("Verilator and Yosys Slang are required")
    (tmp_path / "top.v").write_text(
        "module top(input clk, output reg q);\n"
        "`ifdef FPGA\n candidate c();\n`endif\n"
        "always @(posedge clk) q <= ~q;\nendmodule\n", encoding="utf-8")
    (tmp_path / "candidate.v").write_text("module candidate; endmodule\n", encoding="utf-8")
    subprocess.run(["git", "init", "-q", str(tmp_path)], check=True)
    subprocess.run(["git", "-C", str(tmp_path), "add", "top.v", "candidate.v"], check=True)
    subprocess.run(["git", "-C", str(tmp_path), "-c", "user.name=Test", "-c",
                    "user.email=test@example.invalid", "commit", "-qm", "candidate fixture"], check=True)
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
    assert baseline["stages"]["asic"]["disposition"] == "no_delta_candidate"
    assert baseline["stages"]["fpga_metrics"]["disposition"] == "blocked_ambiguous"
    receipt = tmp_path / "baseline.json"
    authored = tmp_path / "config.json"
    output = tmp_path / "triage.json"
    receipt.write_text(json.dumps({"discover_input": selected, "baselines": baseline}), encoding="utf-8")
    authored.write_text(json.dumps(config), encoding="utf-8")
    subprocess.run([sys.executable, "-m", "scripts.triage_config_stage_baselines",
                    str(receipt), str(authored), str(tmp_path), str(output)],
                   cwd=Path(__file__).resolve().parents[1], check=True)
    triage = json.loads(output.read_text(encoding="utf-8"))
    fpga = triage["diagnostics"]["stages"]["fpga_metrics"]
    assert fpga["disposition"] == "source_delta_candidate"
    assert fpga["candidate_matches"]["module:candidate"]["matches"][0]["path"] == "candidate.v"
    assert triage["candidate_index"]["qualification"] == "unverified_candidates_no_automatic_selection"
    assert triage["qualification"] == "none_source_candidates_and_diagnostics_only"
