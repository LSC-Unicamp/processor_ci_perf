"""Artifact-bound synthesis stages for a fresh exploratory ASIC run."""

import hashlib
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
from asic_synthesis_stages import capture_synthesis_stages  # noqa: E402


def _write(path: Path, text: str) -> str:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text)
    return hashlib.sha256(path.read_bytes()).hexdigest()


def test_mapping_timeout_and_completed_report_are_distinct(tmp_path):
    empty = capture_synthesis_stages(tmp_path, "asap7", "Core", None)
    assert empty["schema_version"] == 1
    assert all(stage["status"] == "not_run" for stage in empty["stages"].values())
    assert empty["last_completed_stage"] is None
    assert capture_synthesis_stages(tmp_path, "asap7", "Core", 124)[
        "stopped_at"] == "unattributed_before_canonicalization"

    canonical = tmp_path / "results/asap7/Core/base/1_1_yosys_canonicalize.rtlil"
    canonical_log = tmp_path / "logs/asap7/Core/base/1_1_yosys_canonicalize.log"
    mapping_log = tmp_path / "logs/asap7/Core/base/1_2_yosys.log"
    mapped = tmp_path / "results/asap7/Core/base/1_2_yosys.v"
    _write(canonical, "module \\Core\nend\n")
    _write(canonical_log, "14. Executing RTLIL backend.\nEnd of script.\n")
    _write(mapping_log, "17. Executing ABC pass.\n17.1. Extracting gate netlist.\n")
    _write(mapped, "module Core; endmodule\n")  # An orphan file is not proof.
    timeout = capture_synthesis_stages(tmp_path, "asap7", "Core", 124)
    assert timeout["stages"]["canonicalization"]["status"] == "completed"
    assert timeout["stages"]["live_design"]["status"] == "not_run"
    assert timeout["stages"]["cell_mapping"]["status"] == "timed_out"
    assert timeout["stages"]["cell_mapping"]["substage"] == "abc"
    assert timeout["last_completed_stage"] == "canonicalization"
    assert timeout["stopped_at"] == "cell_mapping"

    _write(mapping_log, "17. Executing ABC pass.\n17.2. Re-integrating ABC results.\nEnd of script.\n")
    _write(tmp_path / "reports/asap7/Core/base/synth_check.txt",
           "Checking module Core...\nFound and reported 0 problems.\n")
    _write(tmp_path / "reports/asap7/Core/base/synth_stat.txt", "=== Core ===\n  42 cells\n")
    complete = capture_synthesis_stages(tmp_path, "asap7", "Core", 0)
    assert all(stage["status"] == "completed" for name, stage in complete["stages"].items()
               if name != "live_design")
    assert complete["stages"]["live_design"]["status"] == "not_run"
    assert complete["last_completed_stage"] == "mapped_report"
    assert complete["stopped_at"] is None


def test_live_receipt_is_bound_to_log_and_canonical_input(tmp_path):
    canonical = tmp_path / "results/asap7/Core/base/1_1_yosys_canonicalize.rtlil"
    canonical_sha = _write(canonical, "module \\Core\nend\n")
    _write(tmp_path / "logs/asap7/Core/base/1_1_yosys_canonicalize.log",
           "End of script.\n")
    log_sha = _write(tmp_path / "live_design.log", "Found and reported 0 problems.\nEnd of script.\n")
    receipt = {"status": "live", "reason": "live_output",
               "top": "Core", "generic_cells": 15,
               "top_ports": [{"name": "out", "direction": "output", "width": 1}],
               "check_zero_problems": True, "rtlil_sha256": canonical_sha,
               "log_sha256": log_sha}
    receipt_path = tmp_path / "live_design.json"
    _write(receipt_path, json.dumps(receipt))
    assert capture_synthesis_stages(tmp_path, "asap7", "Core", 0)[
        "stages"]["live_design"]["status"] == "completed"
    receipt["log_sha256"] = "0" * 64
    _write(receipt_path, json.dumps(receipt))
    assert capture_synthesis_stages(tmp_path, "asap7", "Core", 0)[
        "stages"]["live_design"]["status"] == "invalid"


def test_memory_limit_failure_precedes_mapping(tmp_path):
    _write(tmp_path / "results/asap7/Core/base/1_1_yosys_canonicalize.rtlil", "Core")
    _write(tmp_path / "logs/asap7/Core/base/1_1_yosys_canonicalize.log", "End of script.\n")
    _write(tmp_path / "logs/asap7/Core/base/1_2_yosys.log",
           "- SYNTH_MEMORY_MAX_BITS: 4096\n- Status: FAIL\n")
    receipt = capture_synthesis_stages(tmp_path, "asap7", "Core", 2)
    assert receipt["stages"]["cell_mapping"]["status"] == "failed"
    assert receipt["stages"]["cell_mapping"]["substage"] == "memory_limit"
    assert receipt["stages"]["mapped_report"]["status"] == "not_run"
