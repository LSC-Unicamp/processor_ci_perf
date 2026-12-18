"""Real lint-to-baseline control and fail-closed source evidence."""

from __future__ import annotations

import base64
import gzip
import hashlib
import shutil
import subprocess
from pathlib import Path

import pytest

from core.config_stage_baseline import BaselineError, adapt_discover_input, probe_stage_baselines
from core.config_stage_candidates import CandidateIndexError, index_config_candidates


def _fixture(root: Path) -> tuple[dict, dict]:
    (root / "top.v").write_text(
        "module top(input clk, output reg bit_out);\n"
        "`ifdef FPGA\n missing_provider missing();\n`endif\n"
        "always @(posedge clk) bit_out <= ~bit_out;\nendmodule\n",
        encoding="utf-8",
    )
    subprocess.run(["git", "init", "-q", str(root)], check=True)
    subprocess.run(["git", "-C", str(root), "add", "top.v"], check=True)
    subprocess.run(["git", "-C", str(root), "-c", "user.name=Test", "-c",
                    "user.email=test@example.invalid", "commit", "-qm", "fixture"], check=True)
    revision = subprocess.check_output(["git", "-C", str(root), "rev-parse", "HEAD"], text=True).strip()
    config = {"kind": "core-config", "schema_version": "1.1.0", "config_key": "top",
              "name": "top", "folder": "top", "repository": "https://example.invalid/top",
              "source_revision": revision,
              "source_sets": {"files": ["top.v"], "stages": {
                  "asic": {"include": [], "exclude": []},
                  "fpga_metrics": {"include": [], "exclude": []}}},
              "elaboration": {"top": "top"}}
    argv = [shutil.which("verilator") or "/usr/bin/verilator", "--lint-only",
            "--top-module", "top", "top.v"]
    run = subprocess.run(argv, cwd=root, capture_output=True)
    assert run.returncode == 0, run.stderr.decode("utf-8", "replace")
    report = {"report_kind": "discovery", "final_status": "success",
              "source_revision": revision, "source_dirty": False, "report_id": "fixture-lint",
              "tool_versions": {"verilator": "fixture-verilator"},
              "successful_candidate": {
                  "status": "compilation_success", "validation_level": "lint",
                  "top_module": "top", "files": ["top.v"], "include_dirs": [],
                  "invocations": [{"command": "verilator", "argv": argv,
                                   "source_files": ["top.v"], "include_dirs": [],
                                   "exit_code": 0, "outcome": "success",
                                   "invocation_id": "fixture-invocation"}]}}
    return config, report


def test_lint_backed_baselines_keep_fixed_top_and_failed_stage(tmp_path: Path) -> None:
    yosys = Path(shutil.which("yosys") or "/opt/oss-cad-suite/bin/yosys")
    if not yosys.is_file() or not shutil.which("verilator"):
        pytest.skip("Yosys and Verilator are required")
    config, report = _fixture(tmp_path)
    selected = adapt_discover_input(config, report, source_root=tmp_path)
    assert selected["lint_origin"] == "discover_report"
    selected = adapt_discover_input(config, None, source_root=tmp_path,
                                    verilator=Path(shutil.which("verilator")))
    assert selected["lint_origin"] == "perf_exact_config_replay"
    profile = {"schema_version": "1.0.0", "stages": {
        "asic": {"frontend": "yosys", "defines": [], "target": "generic-asic"},
        "fpga_metrics": {"frontend": "slang", "defines": ["FPGA"], "target": "generic-fpga"}}}
    receipt = probe_stage_baselines(selected, config, profile, source_root=tmp_path,
                                    yosys=yosys, timeout_seconds=30)
    assert receipt["stages"]["asic"]["disposition"] == "no_delta_candidate"
    assert receipt["stages"]["asic"]["structural"]["exit_code"] == 0
    assert receipt["stages"]["asic"]["synthesis"]["exit_code"] == 0
    structural = receipt["stages"]["asic"]["structural"]
    assert hashlib.sha256(gzip.decompress(base64.b64decode(
        structural["stdout_gzip_base64"]))).hexdigest() == structural["stdout_sha256"]
    assert receipt["stages"]["fpga_metrics"]["disposition"] == "blocked_ambiguous"
    assert receipt["stages"]["fpga_metrics"]["structural"]["exit_code"] != 0
    assert receipt["stages"]["fpga_metrics"]["synthesis"] is None
    assert receipt["stages"]["fpga_metrics"]["structural"]["argv"][1:3] == ["-m", "slang"]
    assert all(stage["top"] == "top" and stage["ordered_rtl"] == ["top.v"]
               for stage in receipt["stages"].values())
    assert receipt["qualification"] == "none_baseline_probes_only"


def test_adapter_rejects_unmatched_lint_and_source_drift(tmp_path: Path) -> None:
    if not shutil.which("verilator"):
        pytest.skip("Verilator is required")
    config, report = _fixture(tmp_path)
    report["successful_candidate"]["files"] = ["other.v"]
    with pytest.raises(BaselineError, match="lint_selection_mismatch"):
        adapt_discover_input(config, report, source_root=tmp_path)
    report["successful_candidate"]["files"] = ["top.v"]
    report["successful_candidate"]["invocations"][0]["argv"].insert(1, "-DEXTRA")
    with pytest.raises(BaselineError, match="lint_option_mismatch"):
        adapt_discover_input(config, report, source_root=tmp_path)
    report["successful_candidate"]["invocations"][0]["argv"].remove("-DEXTRA")
    selected = adapt_discover_input(config, report, source_root=tmp_path)
    omitted = dict(selected, source_sha256={})
    with pytest.raises(BaselineError, match="selection_changed"):
        probe_stage_baselines(omitted, config, {"schema_version": "1.0.0", "stages": {}},
                              source_root=tmp_path, yosys=Path("/opt/oss-cad-suite/bin/yosys"))
    (tmp_path / "top.v").write_text("module changed; endmodule\n", encoding="utf-8")
    with pytest.raises(BaselineError, match="tracked_source_dirty"):
        adapt_discover_input(config, report, source_root=tmp_path)
    with pytest.raises(BaselineError, match="tracked_source_dirty"):
        probe_stage_baselines(selected, config, {"schema_version": "1.0.0", "stages": {
            "asic": {"frontend": "yosys", "defines": [], "target": "asic"},
            "fpga_metrics": {"frontend": "yosys", "defines": [], "target": "fpga"}}},
            source_root=tmp_path, yosys=Path("/opt/oss-cad-suite/bin/yosys"))


def test_reviewed_prepared_tree_requires_exact_diff_and_byte_pins(tmp_path: Path) -> None:
    verilator = shutil.which("verilator")
    if not verilator:
        pytest.skip("Verilator is required")
    config, report = _fixture(tmp_path)
    source = tmp_path / "top.v"
    source.write_text("module top(input logic clk); endmodule\n", encoding="utf-8")
    patch = subprocess.check_output(["git", "-C", str(tmp_path), "diff", "--binary", "HEAD"])
    prior = subprocess.check_output(["git", "-C", str(tmp_path), "show", "HEAD:top.v"])
    digest = hashlib.sha256(source.read_bytes()).hexdigest()
    pin = {"kind": "reviewed_external_patch", "review_status": "approved",
           "base_revision": config["source_revision"], "diff": patch.decode(),
           "diff_sha256": hashlib.sha256(patch).hexdigest(),
           "allowed_paths": ["top.v"], "touched_paths": ["top.v"],
           "before_sha256": {"top.v": hashlib.sha256(prior).hexdigest()},
           "after_sha256": {"top.v": digest},
           "selected_source_sha256": {"top.v": digest},
           "consumed_headers": [], "source_budget": {"max_bytes": 1024 * 1024,
                                                     "max_files": 10}}
    config["preparation"] = {"reviewed_patches": [pin]}
    receipt = adapt_discover_input(config, None, source_root=tmp_path,
                                   verilator=Path(verilator))
    assert receipt["prepared_source"] == pin
    assert index_config_candidates(receipt, config, source_root=tmp_path)["candidate_count"] == 1
    with pytest.raises(BaselineError, match="prepared_report_replay_required"):
        adapt_discover_input(config, report, source_root=tmp_path)

    source.write_text("module top(input logic clk, rst); endmodule\n", encoding="utf-8")
    with pytest.raises(BaselineError, match="prepared_patch_changed"):
        adapt_discover_input(config, None, source_root=tmp_path,
                             verilator=Path(verilator))
    with pytest.raises(CandidateIndexError, match="prepared_patch_changed"):
        index_config_candidates(receipt, config, source_root=tmp_path)
    with pytest.raises(BaselineError, match="prepared_patch_changed"):
        probe_stage_baselines(receipt, config, {"schema_version": "1.0.0", "stages": {
            "asic": {"frontend": "yosys", "defines": [], "target": "asic"},
            "fpga_metrics": {"frontend": "yosys", "defines": [], "target": "fpga"}}},
            source_root=tmp_path, yosys=Path("/nonexistent/yosys"))

    source.write_text("module top(input logic clk); endmodule\n", encoding="utf-8")
    config["preparation"]["reviewed_patches"][0] = {**pin, "review_status": "pending"}
    with pytest.raises(BaselineError, match="invalid_prepared_source_pin"):
        adapt_discover_input(config, None, source_root=tmp_path,
                             verilator=Path(verilator))
    config["preparation"]["reviewed_patches"][0] = {
        "sha256": pin["diff_sha256"], "review_status": "approved"}
    with pytest.raises(BaselineError, match="invalid_prepared_source_pin"):
        adapt_discover_input(config, None, source_root=tmp_path,
                             verilator=Path(verilator))
