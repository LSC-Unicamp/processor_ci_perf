"""Regression for byte-exact frontend receipts from non-UTF8 Verilog."""

import hashlib
import shutil
import subprocess
from pathlib import Path

import pytest

from core.frontend_input_capture import capture_frontend_inputs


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
