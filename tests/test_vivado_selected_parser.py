"""One real selected Vivado report set and its fail-closed boundaries."""

import gzip
import hashlib
import json
from pathlib import Path

import pytest

from core.measurement.parsers.vivado_2024 import (
    Vivado2024ReportError,
    normalize_selected_vivado_2024,
)


ROOT = Path(__file__).resolve().parents[1]
MANIFEST = ROOT / "docs/phase5/vivado_selected_manifest.json"
REPORTS = ("stage", "synthesis_utilization", "routed_utilization",
           "timing", "power", "csv", "route")


def _corpus(tmp_path: Path) -> dict[str, tuple[Path, str]]:
    manifest = json.loads(MANIFEST.read_text())
    plan_record = manifest["artifacts"]["plan"]
    plan_file = ROOT / plan_record["path"]
    assert hashlib.sha256(plan_file.read_bytes()).hexdigest() == plan_record["storage_sha256"]
    plan = json.loads(plan_file.read_text())
    assert plan["job_id"] == manifest["job_id"]
    assert plan["ordered_inputs"] == [
        {"path": "picorv32.v", "sha256": manifest["source_sha256"]}]
    receipt_record = manifest["artifacts"]["receipt"]
    receipt_file = ROOT / receipt_record["path"]
    assert hashlib.sha256(receipt_file.read_bytes()).hexdigest() == receipt_record["storage_sha256"]
    receipt = json.loads(receipt_file.read_text())
    assert (receipt["job_id"], receipt["status"], receipt["exit_code"]) == (
        manifest["job_id"], "succeeded", 0)
    report_paths = {}
    for name in REPORTS:
        entry = manifest["artifacts"][name]
        stored = ROOT / entry["path"]
        encoded = stored.read_bytes()
        assert hashlib.sha256(encoded).hexdigest() == entry["storage_sha256"]
        raw = gzip.decompress(encoded) if stored.suffix == ".gz" else encoded
        assert len(raw) == entry["raw_bytes"]
        assert hashlib.sha256(raw).hexdigest() == entry["raw_sha256"]
        output = tmp_path / name
        output.write_bytes(raw)
        report_paths[name] = (output, entry["raw_sha256"])
    return report_paths


def _parse(reports: dict[str, tuple[Path, str]]) -> dict:
    return normalize_selected_vivado_2024(
        reports=reports, expected_design="picorv32",
        expected_part="xc7a100tcsg324-1", expected_clock="clk",
        expected_period_ns=10)


def test_selected_vivado_2024_reports_and_fail_closed_changes(tmp_path: Path) -> None:
    reports = _corpus(tmp_path)
    result = _parse(reports)
    assert result["stage"] == "routed_out_of_context"
    assert result["synthesis_resources"]["lut"]["used"] == 938
    assert result["routed_resources"]["lut"]["used"] == 918
    assert result["routed_resources"]["register"]["used"] == 575
    assert result["routed_resources"]["block_ram"]["used"] == 0
    assert result["timing"]["wns_ns"] == 2.906
    assert result["timing"]["clock_target_mhz"] == 100
    assert result["timing"]["unconstrained_input_ports"] == 34
    assert result["timing"]["unconstrained_output_ports"] == 201
    assert result["power"]["status"] == "vectorless_estimate"
    assert result["power"]["dynamic_w"] == 0.011

    with pytest.raises(Vivado2024ReportError, match="changed_report"):
        _parse({**reports, "power": (reports["power"][0], "0" * 64)})
    with pytest.raises(Vivado2024ReportError, match="clock_or_timing_mismatch"):
        normalize_selected_vivado_2024(
            reports=reports, expected_design="picorv32",
            expected_part="xc7a100tcsg324-1", expected_clock="clk",
            expected_period_ns=20)
    stage_path = reports["stage"][0]
    stage_path.write_text("synthesis_only\n")
    changed = {**reports, "stage": (stage_path, hashlib.sha256(stage_path.read_bytes()).hexdigest())}
    with pytest.raises(Vivado2024ReportError, match="unsupported_stage"):
        _parse(changed)
    stage_path.write_text("placed_routed\n")
    utilization_path = reports["routed_utilization"][0]
    utilization_path.write_text(utilization_path.read_text().replace(
        "Vivado v.2024.2", "Vivado v.2025.1", 1))
    changed = {**reports, "routed_utilization": (
        utilization_path, hashlib.sha256(utilization_path.read_bytes()).hexdigest())}
    with pytest.raises(Vivado2024ReportError, match="unsupported_report_profile"):
        _parse(changed)
    utilization_path.write_text(utilization_path.read_text().replace(
        "Vivado v.2025.1", "Vivado v.2024.2", 1))
    csv_path = reports["csv"][0]
    csv_path.write_text(csv_path.read_text().replace("FMAX (MHz)", "UNKNOWN", 1))
    changed = {**reports, "csv": (
        csv_path, hashlib.sha256(csv_path.read_bytes()).hexdigest())}
    with pytest.raises(Vivado2024ReportError, match="csv_timing_mismatch"):
        _parse(changed)
