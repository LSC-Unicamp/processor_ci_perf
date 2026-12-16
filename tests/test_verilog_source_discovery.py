"""One conditional source-closure control for the Phase 0 discovery backend."""

from __future__ import annotations

import shutil
import hashlib
from pathlib import Path

import pytest

from core.verilog_source_discovery import (
    SourceDiscoveryError, discover_verilog_sources,
)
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
