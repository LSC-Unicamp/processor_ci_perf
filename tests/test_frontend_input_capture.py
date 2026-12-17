"""Regression for byte-exact frontend receipts from non-UTF8 Verilog."""

import hashlib
import shutil
import subprocess
from pathlib import Path

import pytest

from core.frontend_input_capture import capture_frontend_inputs
from core.verilog_source_discovery import SourceDiscoveryError


def test_yosys_preprocessor_receipt_hashes_raw_output(tmp_path: Path) -> None:
    yosys = Path(shutil.which("yosys") or "/opt/oss-cad-suite/bin/yosys")
    if not yosys.is_file():
        pytest.skip("Yosys is not installed")
    (tmp_path / "top.v").write_bytes(b"// legacy non-UTF8 comment: \xff\nmodule top; endmodule\n")
    job = {"top": "top", "frontend": "yosys", "rtl_files": ["top.v"],
           "include_dirs": [], "tool_options": {"defines": []}}
    receipt = capture_frontend_inputs(
        source_root=tmp_path, job=job, selected_files=["top.v"],
        yosys=yosys, slang=Path("/opt/oss-cad-suite/bin/slang"),
    )
    run = subprocess.run(receipt["argv"], cwd=tmp_path, capture_output=True, check=True)
    assert b"\xff" in run.stdout
    assert receipt["stdout_sha256"] == hashlib.sha256(run.stdout).hexdigest()
    assert receipt["selected_files"] == ["top.v"]


def test_checked_verilog_2005_single_unit_profile(tmp_path: Path) -> None:
    yosys = Path(shutil.which("yosys") or "/opt/oss-cad-suite/bin/yosys")
    slang = Path(shutil.which("slang") or "/opt/oss-cad-suite/bin/slang")
    if not slang.is_file():
        pytest.skip("Slang is not installed")
    (tmp_path / "defines.v").write_text("`define WIDTH 4\n")
    (tmp_path / "top.v").write_text(
        "module top; reg type; wire [`WIDTH-1:0] value; endmodule\n")
    job = {"top": "top", "frontend": "slang",
           "rtl_files": ["defines.v", "top.v"], "include_dirs": [],
           "tool_options": {"defines": []}}
    with pytest.raises(SourceDiscoveryError, match="final frontend failed"):
        capture_frontend_inputs(
            source_root=tmp_path, job=job, selected_files=job["rtl_files"],
            yosys=yosys, slang=slang, language_standard="1364-2005",
        )
    receipt = capture_frontend_inputs(
        source_root=tmp_path, job=job, selected_files=job["rtl_files"],
        yosys=yosys, slang=slang, language_standard="1364-2005",
        single_unit=True,
    )
    assert receipt["exit_code"] == 0
    assert receipt["language_standard"] == "1364-2005"
    assert receipt["single_unit"] is True
