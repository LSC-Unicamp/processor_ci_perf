"""One conditional source-closure control for the Phase 0 discovery backend."""

from __future__ import annotations

import shutil
from pathlib import Path

import pytest

from core.verilog_source_discovery import (
    SourceDiscoveryError, discover_verilog_sources,
)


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
