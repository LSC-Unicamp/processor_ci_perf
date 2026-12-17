"""One conditional source-closure control for the Phase 0 discovery backend."""

from __future__ import annotations

import shutil
import hashlib
import subprocess
from pathlib import Path

import pytest

from core.verilog_source_discovery import (
    SourceDiscoveryError, discover_verilog_sources,
)
from core.frontend_input_capture import capture_frontend_inputs
from scripts.discover_verilog_stage_deltas import discover


def test_conditional_provider_discovery_and_missing_provider(tmp_path: Path) -> None:
    yosys = shutil.which("yosys") or "/opt/oss-cad-suite/bin/yosys"
    if not Path(yosys).is_file():
        pytest.skip("Yosys is not installed")
    (tmp_path / "top.v").write_text(
        "module top; `ifdef FPGA fpga_mem m(); `else asic_mem m(); `endif endmodule\n"
    )
    (tmp_path / "asic.v").write_text("module asic_mem; endmodule\n")
    (tmp_path / "fpga.v").write_text("module fpga_mem; endmodule\n")
    (tmp_path / "unused.v").write_text("module unused; endmodule\n")
    files = ["top.v", "asic.v", "fpga.v", "unused.v"]
    def discover(defines: list[str]) -> dict:
        return discover_verilog_sources(
            source_root=tmp_path, candidate_files=files, include_dirs=[],
            defines=defines, top="top", yosys=Path(yosys),
        )

    assert discover([])["selected_files"] == ["top.v", "asic.v"]
    assert discover(["FPGA"])["selected_files"] == ["top.v", "fpga.v"]
    (tmp_path / "fpga.v").write_text("module other; endmodule\n")
    with pytest.raises(SourceDiscoveryError, match="hierarchy failed"):
        discover(["FPGA"])


def test_fixed_top_stage_pools_find_same_module_replacement(tmp_path: Path) -> None:
    yosys = Path(shutil.which("yosys") or "/opt/oss-cad-suite/bin/yosys")
    if not yosys.is_file():
        pytest.skip("Yosys is not installed")
    sources = {
        "top.v": "module top; mem m(); helper h(); endmodule\n",
        "asic_mem.v": "module mem; endmodule\n",
        "fpga_mem.v": "module mem; wire fpga_only = 1'b1; endmodule\n",
        "helper.v": "module helper; endmodule\n",
        "unused.v": "module unused; endmodule\n",
    }
    for name, body in sources.items():
        (tmp_path / name).write_text(body)
    spec = {
        "source_revision": "pinned", "prepared_patch_sha256": "none",
        "top": "top", "candidate_files": list(sources),
        "candidate_sha256": {name: hashlib.sha256(body.encode()).hexdigest()
                             for name, body in sources.items()},
        "base_files": ["top.v", "asic_mem.v"], "include_dirs": [],
        "stages": {
            "asic": {"defines": [], "candidate_files": ["top.v", "asic_mem.v", "helper.v"]},
            "fpga_metrics": {"defines": [], "candidate_files": ["top.v", "fpga_mem.v", "helper.v"]},
            "fpga_hardware": {"defines": [], "candidate_files": ["top.v", "fpga_mem.v", "helper.v"]},
        },
    }
    result = discover(spec, source_root=tmp_path, yosys=yosys)
    assert {entry["top"] for entry in result["stages"].values()} == {"top"}
    candidate = result["candidate_file_deltas"]
    assert candidate["fixed_top"] == "top"
    assert candidate["stages"]["asic"]["include"] == ["helper.v"]
    assert candidate["requires_discover_base_review"] is True
    fpga = candidate["stages"]["fpga_metrics"]
    assert fpga["include"] == ["fpga_mem.v", "helper.v"]
    assert fpga["exclude"] == ["asic_mem.v"]
    assert fpga["common_source_additions"] == ["helper.v"]
    assert fpga["stage_only_additions"] == []
    assert fpga["possible_replacements"][0]["replaces"] == "asic_mem.v"
    assert fpga["possible_replacements"][0]["modules"] == ["mem"]
    assert candidate["stages"]["fpga_hardware"] == fpga

    (tmp_path / "unused.v").write_text("module changed; endmodule\n")
    with pytest.raises(SourceDiscoveryError, match="candidate source bytes changed"):
        discover(spec, source_root=tmp_path, yosys=yosys)
    (tmp_path / "unused.v").write_text(sources["unused.v"])

    spec["stages"]["fpga_metrics"]["candidate_files"] = [
        "top.v", "asic_mem.v", "fpga_mem.v", "helper.v",
    ]
    with pytest.raises(SourceDiscoveryError, match="hierarchy failed"):
        discover(spec, source_root=tmp_path, yosys=yosys)
    spec["stages"]["fpga_metrics"]["candidate_files"] = ["top.v", "fpga_mem.v", "helper.v"]
    spec["stages"]["fpga_metrics"]["top"] = "alternate_top"
    with pytest.raises(SourceDiscoveryError, match="invalid stage mode"):
        discover(spec, source_root=tmp_path, yosys=yosys)


def test_spaced_path_and_textual_module_provider(tmp_path: Path) -> None:
    yosys = Path(shutil.which("yosys") or "/opt/oss-cad-suite/bin/yosys")
    if not yosys.is_file():
        pytest.skip("Yosys is not installed")
    directory = tmp_path / "Other Units"
    directory.mkdir()
    (directory / "top.v").write_text(
        '`include "ram.v"\nmodule top; ram r(); endmodule\n')
    (directory / "ram.v").write_text("module ram; endmodule\n")
    receipt = discover_verilog_sources(
        source_root=tmp_path, candidate_files=["Other Units/top.v"],
        include_dirs=["Other Units"], defines=[], top="top", yosys=yosys,
    )
    assert receipt["selected_files"] == ["Other Units/top.v"]
    assert set(receipt["module_provider_includes"].values()) == {"Other Units/ram.v"}
    assert receipt["included_provider_sha256"]["Other Units/ram.v"] == hashlib.sha256(
        (directory / "ram.v").read_bytes()).hexdigest()
    checked = capture_frontend_inputs(
        source_root=tmp_path,
        job={"top": "top", "frontend": "yosys",
             "rtl_files": ["Other Units/top.v"],
             "include_dirs": ["Other Units"], "tool_options": {"defines": []}},
        selected_files=["Other Units/top.v"], yosys=yosys,
        slang=Path("/opt/oss-cad-suite/bin/slang"),
    )
    assert checked["consumed_headers"] == ["Other Units/ram.v"]
    (directory / "ram.v").unlink()
    with pytest.raises(SourceDiscoveryError, match="hierarchy failed"):
        discover_verilog_sources(
            source_root=tmp_path, candidate_files=["Other Units/top.v"],
            include_dirs=["Other Units"], defines=[], top="top", yosys=yosys,
        )


def test_slang_graph_selects_package_and_rejects_unused_source(tmp_path: Path) -> None:
    yosys = Path(shutil.which("yosys") or "/opt/oss-cad-suite/bin/yosys")
    slang = Path(shutil.which("slang") or "/opt/oss-cad-suite/bin/slang")
    if not yosys.is_file() or not slang.is_file():
        pytest.skip("Slang graph tools are not installed")
    (tmp_path / "types.sv").write_text("package types; parameter int WIDTH = 4; endpackage\n")
    (tmp_path / "top.sv").write_text(
        "module top; import types::*; logic [WIDTH-1:0] value; endmodule\n")
    (tmp_path / "unused.sv").write_text("module unused; endmodule\n")
    receipt = discover_verilog_sources(
        source_root=tmp_path,
        candidate_files=["types.sv", "top.sv", "unused.sv"],
        include_dirs=[], defines=[], top="top", yosys=yosys, slang=slang,
        graph_frontend="slang", language_standard="1800-2017",
    )
    assert receipt["selected_files"] == ["types.sv", "top.sv"]
    assert receipt["unreachable_files"] == ["unused.sv"]
    assert receipt["selection_precision"] == "trimmed_module_dependencies"


def test_slang_graph_retains_explicit_pinned_library(tmp_path: Path) -> None:
    yosys = Path(shutil.which("yosys") or "/opt/oss-cad-suite/bin/yosys")
    slang = Path(shutil.which("slang") or "/opt/oss-cad-suite/bin/slang")
    if not yosys.is_file() or not slang.is_file():
        pytest.skip("Slang graph tools are not installed")
    (tmp_path / "top.sv").write_text("module top; endmodule\n")
    (tmp_path / "cells.sv").write_text("module cell_model; endmodule\n")
    files = ["top.sv", "cells.sv"]
    result = discover_verilog_sources(
        source_root=tmp_path, candidate_files=files, include_dirs=[],
        defines=[], top="top", yosys=yosys, slang=slang,
        graph_frontend="slang", required_library_files=["cells.sv"],
    )
    assert result["dependency_trimmed_files"] == ["top.sv"]
    assert result["selected_files"] == files
    assert result["selection_precision"] == "trimmed_plus_required_library"
    assert result["provider_mapping_complete"] is False
    assert result["required_library_provenance"]["cells.sv"]["sha256"] == hashlib.sha256(
        (tmp_path / "cells.sv").read_bytes()).hexdigest()
    with pytest.raises(SourceDiscoveryError, match="invalid graph frontend profile"):
        discover_verilog_sources(
            source_root=tmp_path, candidate_files=files, include_dirs=[],
            defines=[], top="top", yosys=yosys, slang=slang,
            graph_frontend="slang", required_library_files=["unknown.sv"],
        )


def test_hierarchy_source_selection_survives_process_lowering_error(tmp_path: Path) -> None:
    yosys = Path(shutil.which("yosys") or "/opt/oss-cad-suite/bin/yosys")
    if not yosys.is_file():
        pytest.skip("Yosys is not installed")
    (tmp_path / "top.v").write_text(
        "module top(input clk, rstn, flush, output reg q); "
        "always @(posedge clk or negedge rstn) "
        "if (!rstn || flush) q <= 0; else q <= 1; endmodule\n")
    result = discover_verilog_sources(
        source_root=tmp_path, candidate_files=["top.v"],
        include_dirs=[], defines=[], top="top", yosys=yosys,
    )
    assert result["selected_files"] == ["top.v"]
    assert result["selection_precision"] == "rtlil_hierarchy_processes_unlowered"
    assert "Multiple edge sensitive events" in result["json_lowering_error"]


def test_slang_ast_maps_providers_when_yosys_plugin_fails(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch,
) -> None:
    yosys = Path(shutil.which("yosys") or "/opt/oss-cad-suite/bin/yosys")
    slang = Path(shutil.which("slang") or "/opt/oss-cad-suite/bin/slang")
    if not yosys.is_file() or not slang.is_file():
        pytest.skip("Slang graph tools are not installed")
    (tmp_path / "types.sv").write_text("package types; parameter int W = 4; endpackage\n")
    (tmp_path / "helper.sv").write_text("module helper; endmodule\n")
    (tmp_path / "top.sv").write_text(
        "module top; import types::*; logic [W-1:0] data; helper h(); endmodule\n")
    (tmp_path / "unused.sv").write_text("module unused; endmodule\n")
    original_run = subprocess.run

    def without_plugin(argv, **kwargs):
        if argv[0] == str(yosys) and "-p" in argv:
            return subprocess.CompletedProcess(argv, 1, b"", b"plugin unavailable")
        return original_run(argv, **kwargs)

    monkeypatch.setattr("core.verilog_source_discovery.subprocess.run", without_plugin)
    receipt = discover_verilog_sources(
        source_root=tmp_path,
        candidate_files=["types.sv", "helper.sv", "top.sv", "unused.sv"],
        include_dirs=[], defines=[], top="top", yosys=yosys, slang=slang,
        graph_frontend="slang",
    )
    assert receipt["selected_files"] == ["types.sv", "helper.sv", "top.sv"]
    assert receipt["module_providers"] == {"helper": "helper.sv", "top": "top.sv"}
    assert receipt["provider_mapping_complete"] is True
    assert receipt["provider_mapping_basis"] == "standalone_slang_compiled_ast"


def test_single_unit_reduction_requires_same_elaborated_design(tmp_path: Path) -> None:
    yosys = Path(shutil.which("yosys") or "/opt/oss-cad-suite/bin/yosys")
    slang = Path(shutil.which("slang") or "/opt/oss-cad-suite/bin/slang")
    if not yosys.is_file() or not slang.is_file():
        pytest.skip("Slang graph tools are not installed")
    (tmp_path / "defs.sv").write_text("`define WIDTH 4\n")
    (tmp_path / "helper.sv").write_text("module helper; endmodule\n")
    (tmp_path / "top.sv").write_text(
        "`include \"defs.sv\"\n"
        "module top; logic [`WIDTH-1:0] data; helper h(); endmodule\n")
    (tmp_path / "unused.sv").write_text("module unused; endmodule\n")
    receipt = discover_verilog_sources(
        source_root=tmp_path,
        candidate_files=["defs.sv", "helper.sv", "top.sv", "unused.sv"],
        include_dirs=[], defines=[], top="top", yosys=yosys, slang=slang,
        graph_frontend="slang", single_unit=True,
    )
    assert receipt["selected_files"] == ["helper.sv", "top.sv"]
    assert receipt["selection_precision"] == "single_unit_ast_equivalent_subset"
    assert receipt["module_providers"]["top"] == "top.sv"
    assert set(receipt["module_providers"].values()) == {"helper.sv", "top.sv"}
    assert receipt["provider_mapping_complete"] is True
    assert receipt["consumed_header_sha256"]["defs.sv"] == hashlib.sha256(
        (tmp_path / "defs.sv").read_bytes()).hexdigest()
