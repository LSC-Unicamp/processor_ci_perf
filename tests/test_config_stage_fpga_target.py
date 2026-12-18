"""One exact stage addition through pinned ECP5 synthesis and routing."""

from __future__ import annotations

import base64
import gzip
import hashlib
import shutil
import subprocess
from pathlib import Path

import pytest

from core.config_stage_baseline import adapt_discover_input, probe_stage_baselines
from core.config_stage_candidate_proof import prove_candidate
from core.config_stage_candidates import index_config_candidates
from core.config_stage_diagnostics import classify_stage_diagnostics
from core.config_stage_fpga_target import (
    TargetReplayError, _classified_warnings, _executable, replay_fpga_target,
)
from core.config_stage_qualification import qualify_stage_candidate


def _sha(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def test_pinned_target_route_and_warning_classification(tmp_path: Path) -> None:
    verilator = shutil.which("verilator")
    yosys = Path("/opt/oss-cad-suite/bin/yosys")
    nextpnr = Path("/opt/oss-cad-suite/bin/nextpnr-ecp5")
    if not verilator or not yosys.is_file() or not nextpnr.is_file():
        pytest.skip("Verilator and OSS CAD Suite ECP5 tools required")
    (tmp_path / "top.v").write_text(
        "module top(input clk, output reg [7:0] out);\n"
        + chr(96) + "ifdef FPGA\n candidate c(.clk(clk), .q(out));\n"
        + chr(96) + "else\n always @(posedge clk) out <= out + 1'b1;\n"
        + chr(96) + "endif\nendmodule\n", encoding="utf-8")
    (tmp_path / "candidate.v").write_text(
        "module candidate(input clk, output reg [7:0] q);\n"
        "always @(posedge clk) q <= q + 1'b1;\nendmodule\n", encoding="utf-8")
    pins = ["J16", "L5", "M4", "R3", "J18", "P16", "L4", "N4"]
    lpf = ['LOCATE COMP "clk" SITE "P3";', 'IOBUF PORT "clk" IO_TYPE=LVCMOS33;']
    for bit, site in enumerate(pins):
        lpf.extend([f'LOCATE COMP "out[{7-bit}]" SITE "{site}";',
                    f'IOBUF PORT "out[{7-bit}]" IO_TYPE=LVCMOS33;'])
    (tmp_path / "target.lpf").write_text("\n".join(lpf) + "\n", encoding="utf-8")
    subprocess.run(["git", "init", "-q", str(tmp_path)], check=True)
    subprocess.run(["git", "-C", str(tmp_path), "add", "top.v", "candidate.v", "target.lpf"], check=True)
    subprocess.run(["git", "-C", str(tmp_path), "-c", "user.name=Test", "-c",
                    "user.email=test@example.invalid", "commit", "-qm", "fixture"], check=True)
    revision = subprocess.check_output(["git", "-C", str(tmp_path), "rev-parse", "HEAD"],
                                       text=True).strip()
    config = {"kind": "core-config", "schema_version": "1.1.0", "config_key": "top",
              "name": "top", "folder": "top", "repository": "https://example.invalid/top",
              "source_revision": revision, "source_sets": {"files": ["top.v"]},
              "elaboration": {"top": "top"}}
    profile = {"schema_version": "1.0.0", "stages": {
        "asic": {"frontend": "yosys", "defines": [], "target": "generic-asic"},
        "fpga_metrics": {"frontend": "slang", "defines": ["FPGA"], "target": "generic-fpga"}}}
    selected = adapt_discover_input(config, None, source_root=tmp_path,
                                    verilator=Path(verilator))
    baseline = probe_stage_baselines(selected, config, profile, source_root=tmp_path,
                                     yosys=yosys)
    index = index_config_candidates(selected, config, source_root=tmp_path)
    triage = {"kind": "perf-config-stage-triage", "candidate_index": index,
              "diagnostics": classify_stage_diagnostics(baseline, candidate_index=index)}
    proof = prove_candidate(selected, baseline, triage, config, stage="fpga_metrics",
                            candidate_path="candidate.v", source_root=tmp_path, yosys=yosys)
    generic = qualify_stage_candidate(proof, selected, baseline, config, profile,
                                      source_root=tmp_path, yosys=yosys)
    target = {
        "kind": "perf-fpga-metrics-target-profile", "schema_version": "1.0.0",
        "stage": "fpga_metrics", "technology": "ecp5", "device": "45k",
        "package": "CABGA381", "speed": "6", "frontend": "slang",
        "clock_port": "clk", "frequency_mhz": 25, "seed": 1,
        "constraint_path": "target.lpf",
        "constraint_sha256": _sha(tmp_path / "target.lpf"),
        "yosys_launcher_sha256": _sha(yosys),
        "yosys_executable_sha256": _sha(_executable(yosys)),
        "nextpnr_launcher_sha256": _sha(nextpnr),
        "nextpnr_executable_sha256": _sha(_executable(nextpnr)),
        "yosys_abc9_map_sha256": _sha(
            yosys.parent.parent / "share/yosys/abc9_map.v"),
        "max_wall_seconds": 60, "max_memory_mib": 2048, "workers": 1,
    }
    out = tmp_path.parent / (tmp_path.name + "-route")
    result = replay_fpga_target(proof, generic, target, source_root=tmp_path,
                                output_dir=out, yosys=yosys, nextpnr=nextpnr)
    assert result["outcome"] == "mapped_target_candidate_passed"
    assert result["final_opened_inputs"]["ordered_design_files"] == ["top.v", "candidate.v"]
    assert result["mapped_structure"]["trellis_ff"] == 8
    assert result["route_artifacts"]["utilization_trellis_ff"] == 8
    assert result["route_artifacts"]["achieved_mhz"] >= 25
    assert result["classified_synthesis_warning_count"] == 2
    assert {entry["class"] for entry in result["classified_synthesis_warnings"]} == {
        "pinned_internal_abc9_lexer", "abc_combinational_network"}
    assert result["config_publication"] == "blocked"
    bad = {**target, "constraint_sha256": "0" * 64}
    with pytest.raises(TargetReplayError, match="constraint_changed"):
        replay_fpga_target(proof, generic, bad, source_root=tmp_path,
                           output_dir=tmp_path.parent / (tmp_path.name + "-bad"),
                           yosys=yosys, nextpnr=nextpnr)
    altered = dict(result["synthesis"])
    raw = gzip.decompress(base64.b64decode(altered["stdout_gzip_base64"]))
    raw += b"\nWarning: DUT width mismatch\n"
    altered["stdout_gzip_base64"] = base64.b64encode(gzip.compress(raw, mtime=0)).decode()
    altered["stdout_sha256"] = hashlib.sha256(raw).hexdigest()
    with pytest.raises(TargetReplayError, match="unexpected_tool_warning"):
        _classified_warnings(altered, yosys=yosys,
                             abc9_map_sha256=target["yosys_abc9_map_sha256"])
