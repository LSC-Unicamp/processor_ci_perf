"""The production pre-ABC gate requires a checked, observable top."""

from __future__ import annotations

import json
from pathlib import Path
from types import SimpleNamespace

import pytest

from core.backends.asic.live_gate import LiveDesignGateError, run_live_design_gate


def _canonical(tmp_path: Path) -> Path:
    path = tmp_path / "canonical.rtlil"
    path.write_text(
        "attribute \\top 1\nmodule \\core_top\n"
        "  wire input 1 \\clk\n"
        "  wire width 32 output 2 \\addr\nend\n"
    )
    return path


def test_production_gate_saves_live_receipt_and_rejects_empty_top(tmp_path, monkeypatch):
    canonical = _canonical(tmp_path)
    calls = []

    def yosys(argv, **kwargs):
        calls.append(argv)
        kwargs["stdout"].write(
            b"Executing CHECK pass\nFound and reported 0 problems.\n"
            b"Printing statistics.\n=== core_top ===\n  7 cells\n"
            b"=== design hierarchy ===\n  7 cells\nEnd of script.\n"
        )
        return SimpleNamespace(returncode=0)

    monkeypatch.setattr("core.backends.asic.live_gate.subprocess.run", yosys)
    receipt = run_live_design_gate(
        top="core_top", canonical_rtlil=canonical, output_dir=tmp_path,
    )
    assert calls == [["yosys", "-p",
                      f"read_rtlil {canonical}; synth -top core_top -noabc; check; stat"]]
    assert receipt["status"] == "live"
    assert json.loads((tmp_path / "live_design.json").read_text()) == receipt

    def empty_yosys(argv, **kwargs):
        kwargs["stdout"].write(
            b"Executing CHECK pass\nFound and reported 0 problems.\n"
            b"Printing statistics.\n=== core_top ===\n  0 cells\n"
            b"=== design hierarchy ===\n  0 cells\nEnd of script.\n"
        )
        return SimpleNamespace(returncode=0)

    monkeypatch.setattr("core.backends.asic.live_gate.subprocess.run", empty_yosys)
    with pytest.raises(LiveDesignGateError, match="zero_optimized_cells"):
        run_live_design_gate(top="core_top", canonical_rtlil=canonical,
                             output_dir=tmp_path)
    assert json.loads((tmp_path / "live_design.json").read_text())["status"] == "empty"


def test_gate_fails_closed_before_launch_for_missing_or_symlink_rtlil(tmp_path, monkeypatch):
    calls = []
    monkeypatch.setattr("core.backends.asic.live_gate.subprocess.run",
                        lambda *args, **kwargs: calls.append(args))
    with pytest.raises(LiveDesignGateError, match="missing_canonical_rtlil"):
        run_live_design_gate(top="core_top", canonical_rtlil=tmp_path / "missing",
                             output_dir=tmp_path)
    source = _canonical(tmp_path)
    alias = tmp_path / "alias.rtlil"
    alias.symlink_to(source)
    with pytest.raises(LiveDesignGateError, match="missing_canonical_rtlil"):
        run_live_design_gate(top="core_top", canonical_rtlil=alias,
                             output_dir=tmp_path)
    assert calls == []


def test_yosys_failure_records_unsupported_gate(tmp_path, monkeypatch):
    canonical = _canonical(tmp_path)

    def failed_yosys(argv, **kwargs):
        kwargs["stdout"].write(b"ERROR: frontend failed\n")
        return SimpleNamespace(returncode=1)

    monkeypatch.setattr("core.backends.asic.live_gate.subprocess.run", failed_yosys)
    with pytest.raises(LiveDesignGateError, match="yosys_failed"):
        run_live_design_gate(top="core_top", canonical_rtlil=canonical,
                             output_dir=tmp_path)
    receipt = json.loads((tmp_path / "live_design.json").read_text())
    assert receipt["status"] == "unsupported"
    assert receipt["yosys_exit_code"] == 1
