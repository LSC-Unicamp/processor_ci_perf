"""Small structural controls for the pre-ABC liveness receipt."""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
from asic_live_design import assess_live_design  # noqa: E402


def _artifacts(tmp_path: Path, *, output: bool, cells: int,
               checked: bool = True) -> tuple[Path, Path]:
    rtlil = tmp_path / "canonical.rtlil"
    rtlil.write_text(
        "attribute \\top 1\nmodule \\Core$selected\n"
        "  wire input 1 \\clk\n"
        + ("  wire width 32 output 2 \\mem_addr\n" if output else "")
        + "end\n"
    )
    log = tmp_path / "generic.log"
    log.write_text(
        "1. Executing SYNTH pass.\n"
        "2. Executing CHECK pass (checking for obvious problems).\n"
        + ("Found and reported 0 problems.\n" if checked
           else "Found and reported 1 problems.\n")
        + "3. Printing statistics.\n"
        "=== Core$selected ===\n"
        "  1 cells\n"
        "=== design hierarchy ===\n"
        "  1 Core$selected\n"
        f"  {cells} cells\n"
        "End of script.\n"
    )
    return log, rtlil


def test_exact_special_named_top_requires_output_and_optimized_cells(tmp_path):
    log, rtlil = _artifacts(tmp_path, output=True, cells=7)
    result = assess_live_design(log, "Core$selected", rtlil)
    assert result["status"] == "live"
    assert result["generic_cells"] == 7
    assert result["top_ports"] == [
        {"name": "clk", "direction": "input", "width": 1, "position": 1},
        {"name": "mem_addr", "direction": "output", "width": 32, "position": 2},
    ]
    assert result["check_zero_problems"] is True
    assert len(result["rtlil_sha256"]) == len(result["log_sha256"]) == 64


def test_empty_or_incomplete_evidence_fails_closed(tmp_path):
    log, rtlil = _artifacts(tmp_path, output=False, cells=7)
    assert assess_live_design(log, "Core$selected", rtlil)["reason"] == "no_observable_top_port"
    log, rtlil = _artifacts(tmp_path, output=True, cells=0)
    assert assess_live_design(log, "Core$selected", rtlil)["reason"] == "zero_optimized_cells"
    log.write_text(log.read_text().replace("  0 cells\n", "  2 wires\n  2 ports\n"))
    assert assess_live_design(log, "Core$selected", rtlil)["reason"] == "zero_optimized_cells"
    log, rtlil = _artifacts(tmp_path, output=True, cells=7, checked=False)
    assert assess_live_design(log, "Core$selected", rtlil)["status"] == "unsupported"
    log.write_text(log.read_text().replace("End of script.\n", ""))
    assert assess_live_design(log, "Core$selected", rtlil)["reason"] == "incomplete_generic_synthesis"
