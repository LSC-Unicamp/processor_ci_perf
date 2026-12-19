"""One checked-job route to fixed-top ASIC and FPGA source candidates."""

from __future__ import annotations

from copy import deepcopy
import hashlib
import json
import shutil
from pathlib import Path

import pytest

from core.jobs.source_receipt import capture_source_snapshot
from core.discovery.frontend_inputs import verify_frontend_input_receipt
from core.discovery.verilog import SourceDiscoveryError
from scripts.discover_verilog_stage_deltas import discover_checked_jobs


def _job(stage: str, files: list[str], includes: list[str]) -> dict:
    job = {
        "kind": "effective-job", "stage": stage, "config_key": "fixture",
        "core_digest": "base-digest", "source_revision": "source-revision",
        "top": "top", "rtl_files": files, "source_files": [],
        "include_dirs": includes, "vhdl_libraries": {},
        "frontend": "yosys", "frontend_version": "pinned",
        "design": {"top_module": "top", "verilog_params": {},
                   "vhdl_generics": {}, "generator_inputs": {},
                   "selected_values": {}},
        "execution": {}, "tool_options": {"defines": [], "flags": []},
    }
    sources = {key: job[key] for key in
               ("rtl_files", "source_files", "include_dirs", "vhdl_libraries")}
    job["source_list_digest"] = hashlib.sha256(json.dumps(
        sources, sort_keys=True, separators=(",", ":"),
    ).encode()).hexdigest()
    return job


def test_checked_jobs_supply_fixed_top_file_pools(tmp_path: Path) -> None:
    yosys = Path(shutil.which("yosys") or "/opt/oss-cad-suite/bin/yosys")
    if not yosys.is_file():
        pytest.skip("Yosys is not installed")
    slang = Path(shutil.which("slang") or "/opt/oss-cad-suite/bin/slang")
    if not slang.is_file():
        pytest.skip("Slang is not installed")
    (tmp_path / "top.v").write_text('`include "mode.vh"\nmodule top; mem m(); endmodule\n')
    (tmp_path / "asic_mem.v").write_text("module mem; endmodule\n")
    (tmp_path / "fpga_mem.v").write_text("module mem; wire fpga = 1'b1; endmodule\n")
    for directory, label in (("asic_headers", "ASIC"), ("fpga_headers", "FPGA")):
        folder = tmp_path / directory
        folder.mkdir()
        (folder / "mode.vh").write_text(f"`define {label}\n")

    jobs = {
        "asic": _job("asic", ["top.v", "asic_mem.v"], ["asic_headers"]),
        "fpga_metrics": _job("fpga_metrics", ["top.v", "fpga_mem.v"],
                             ["fpga_headers"]),
    }
    jobs["asic"]["frontend"] = "slang"
    bundle = {
        "kind": "perf-checked-stage-jobs", "base_files": ["top.v", "asic_mem.v"],
        "stages": {stage: {"effective_job": job,
                           **({"frontend_profile": {
                               "language_standard": "1800-2017",
                               "frontend_single_unit": True}}
                              if stage == "asic" else {}),
                           "source_snapshot": capture_source_snapshot(
                               job, source_root=tmp_path)}
                   for stage, job in jobs.items()},
    }
    result = discover_checked_jobs(bundle, source_root=tmp_path, yosys=yosys, slang=slang)
    assert result["input_kind"] == "checked-effective-jobs"
    assert {entry["top"] for entry in result["stages"].values()} == {"top"}
    assert result["stages"]["asic"]["candidate_files"] == jobs["asic"]["rtl_files"]
    assert result["stages"]["fpga_metrics"]["candidate_files"] == jobs["fpga_metrics"]["rtl_files"]
    assert str(tmp_path / "fpga_headers") in result["stages"]["fpga_metrics"]["argv"][4]
    fpga = result["candidate_file_deltas"]["stages"]["fpga_metrics"]
    assert fpga["include"] == ["fpga_mem.v"]
    assert fpga["exclude"] == ["asic_mem.v"]
    assert fpga["possible_replacements"][0]["modules"] == ["mem"]
    comparison = result["asic_fpga_compile_input_comparison"]
    assert comparison["top"] == "top"
    assert comparison["common_sources"] == ["top.v"]
    assert comparison["asic_only_sources"] == ["asic_mem.v"]
    assert comparison["fpga_only_sources"] == ["fpga_mem.v"]
    assert comparison["asic_only_headers"] == ["asic_headers/mode.vh"]
    assert comparison["fpga_only_headers"] == ["fpga_headers/mode.vh"]
    assert result["checked_frontend_inputs"]["asic"]["frontend"] == "slang"
    assert result["checked_frontend_inputs"]["asic"]["single_unit"] is True
    (tmp_path / "asic_headers/mode.vh").write_text("`define CHANGED\n")
    with pytest.raises(SourceDiscoveryError, match="frontend input changed"):
        verify_frontend_input_receipt(result["checked_frontend_inputs"]["asic"],
                                      source_root=tmp_path)
    (tmp_path / "asic_headers/mode.vh").write_text("`define ASIC\n")

    (tmp_path / "fpga_mem.v").write_text("module changed; endmodule\n")
    with pytest.raises(SourceDiscoveryError, match="unchecked source job.*source_changed"):
        discover_checked_jobs(bundle, source_root=tmp_path, yosys=yosys)
    (tmp_path / "fpga_mem.v").write_text("module mem; wire fpga = 1'b1; endmodule\n")

    changed = deepcopy(bundle)
    changed_job = changed["stages"]["fpga_metrics"]["effective_job"]
    changed_job["top"] = changed_job["design"]["top_module"] = "another_top"
    changed["stages"]["fpga_metrics"]["source_snapshot"] = capture_source_snapshot(
        changed_job, source_root=tmp_path,
    )
    with pytest.raises(SourceDiscoveryError, match="disagree on core identity or top"):
        discover_checked_jobs(changed, source_root=tmp_path, yosys=yosys)

    changed = deepcopy(bundle)
    changed_job = changed["stages"]["fpga_metrics"]["effective_job"]
    changed_job["tool_options"]["flags"] = ["--unsupported-mode"]
    changed["stages"]["fpga_metrics"]["source_snapshot"] = capture_source_snapshot(
        changed_job, source_root=tmp_path,
    )
    with pytest.raises(SourceDiscoveryError, match="unsupported checked job profile"):
        discover_checked_jobs(changed, source_root=tmp_path, yosys=yosys)
