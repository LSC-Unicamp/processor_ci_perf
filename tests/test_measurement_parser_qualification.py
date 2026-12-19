"""A small, real-report conformance corpus for the selected ASIC/ECP5 parsers."""

from __future__ import annotations

import gzip
import hashlib
import json
from pathlib import Path

import pytest

from core.backends.asic.results import AsicReportError, normalize_ordinary_asic
from core.backends.fpga.metrics_results import FpgaMetricsError, normalize_fpga_metrics
from core.measurement.parsers.vivado_2021 import VivadoReportError, normalize_vivado_optimized_utilization


ROOT = Path(__file__).resolve().parents[1]
CORPUS = ROOT / "docs/phase5/parser_corpus.json"
SHA = lambda raw: hashlib.sha256(raw).hexdigest()
CLOCK = {"verified": True, "source_port": "clk", "sdc_period": 10,
         "period_ns": 0.01, "period_unit": "ps"}


def _raw(entry: dict[str, object]) -> bytes:
    selected = ROOT / str(entry["path"])
    stored = selected.read_bytes()
    assert SHA(stored) == entry["storage_sha256"]
    raw = gzip.decompress(stored) if selected.suffix == ".gz" else stored
    assert SHA(raw) == entry["raw_sha256"]
    assert len(raw) == entry["raw_bytes"]
    return raw


def _entries() -> dict[str, dict[str, object]]:
    corpus = json.loads(CORPUS.read_text())
    assert corpus["schema_version"] == 1
    return corpus["reports"]


def test_selected_real_asic_finish_fields_and_report_identity(tmp_path: Path) -> None:
    entries = _entries()
    area, finish = tmp_path / "area.csv", tmp_path / "finish.rpt"
    area.write_bytes(_raw(entries["orfs_area"]))
    finish.write_bytes(_raw(entries["orfs_finish"]))
    stdout = _raw(entries["orfs_stdout"]).decode()
    assert entries["orfs_openroad_version"] in stdout
    assert entries["orfs_yosys_version"] in stdout
    args = {"source_digest": "a" * 64, "target_digest": "b" * 64,
            "clock_binding": CLOCK, "assumptions": {},
            "area_sha256": SHA(area.read_bytes()),
            "finish_sha256": SHA(finish.read_bytes())}
    result = normalize_ordinary_asic(area, finish, **args)
    assert result["area"]["standard_cell_area"] == 1529.52948
    assert result["area"]["macro_area"] is None
    assert result["timing"]["clock_target_mhz"] == 100000.0
    assert result["timing"]["fmax_mhz"] == 1135.66
    assert result["timing"]["tns"] == -696555.81
    assert result["timing"]["wns"] == -870.54
    assert result["timing"]["timing_objective"] == "failed"
    assert result["power"]["status"] == "unavailable"
    with pytest.raises(AsicReportError, match="changed_report"):
        normalize_ordinary_asic(area, finish, **{**args, "finish_sha256": "0" * 64})


def test_asic_truncation_and_frequency_contradiction_fail_closed(tmp_path: Path) -> None:
    entries = _entries()
    area, finish = tmp_path / "area.csv", tmp_path / "finish.rpt"
    area.write_bytes(_raw(entries["orfs_area"]))
    original = _raw(entries["orfs_finish"]).decode()
    common = {"source_digest": "a" * 64, "target_digest": "b" * 64,
              "clock_binding": CLOCK, "assumptions": {},
              "area_sha256": SHA(area.read_bytes())}
    finish.write_text(original.split("finish report_power\n")[0])
    with pytest.raises(AsicReportError, match="truncated_finish_report"):
        normalize_ordinary_asic(area, finish, **common)
    finish.write_text(original.replace("fmax = 1135.66", "fmax = 1235.66"))
    with pytest.raises(AsicReportError, match="Fmax versus period"):
        normalize_ordinary_asic(area, finish, **common)
    partial = normalize_ordinary_asic(area, None, **common, last_stage="synth")
    assert partial["area"]["status"] == "measured"
    assert partial["timing"]["status"] == "unavailable"
    assert partial["power"]["status"] == "unavailable"


def test_selected_real_ecp5_report_separates_fmax_from_utilization(tmp_path: Path) -> None:
    entries = _entries()
    csv_path = tmp_path / "utilization.csv"
    csv_path.write_bytes(_raw(entries["ecp5_csv"]))
    pnr_path = ROOT / str(entries["ecp5_pnr"]["path"])
    _raw(entries["ecp5_pnr"])
    flow = json.loads(_raw(entries["ecp5_flow"]))
    assert flow["selected"]["parser"] == "read_verilog_sv"
    assert flow["selected"]["mapping"] == "abc9"
    assert len(flow["attempts"]) == 1 and flow["attempts"][0]["return_code"] == 0
    args = {"report_path": csv_path.resolve(), "report_sha256": SHA(csv_path.read_bytes()),
            "pnr_path": pnr_path.resolve(), "pnr_sha256": SHA(pnr_path.read_bytes()),
            "source_digest": "a" * 64, "target_digest": "b" * 64,
            "target_clock_mhz": 25, "clock_binding": {"port": "clk",
            "source_verified": True, "constraint_verified": True}, "last_stage": "route"}
    result = normalize_fpga_metrics(**args)
    assert "FMAX" not in result["resources"]
    assert result["summary"]["lut"]["used"] == 1826
    assert result["timing"]["clock_target_mhz"] == 25
    assert result["timing"]["fmax_mhz"] == pytest.approx(101.55377197)
    assert result["timing"]["wns_ns"] is None
    assert result["power"]["status"] == "unavailable"
    with pytest.raises(FpgaMetricsError, match="changed_report"):
        normalize_fpga_metrics(**{**args, "pnr_sha256": "0" * 64})


def test_ecp5_truncated_or_zero_frequency_is_not_qualified(tmp_path: Path) -> None:
    entries = _entries()
    csv_path = tmp_path / "utilization.csv"
    csv_path.write_bytes(_raw(entries["ecp5_csv"]))
    pnr_path = tmp_path / "pnr.json"
    pnr_path.write_bytes(_raw(entries["ecp5_pnr"]))
    args = {"report_path": csv_path.resolve(), "report_sha256": SHA(csv_path.read_bytes()),
            "pnr_path": pnr_path.resolve(), "pnr_sha256": SHA(pnr_path.read_bytes()),
            "source_digest": "a" * 64, "target_digest": "b" * 64,
            "target_clock_mhz": 25, "clock_binding": {"port": "clk",
            "source_verified": True, "constraint_verified": True}, "last_stage": "route"}
    pnr_path.write_text(pnr_path.read_text()[:-5])
    with pytest.raises(FpgaMetricsError, match="invalid_implementation_report"):
        normalize_fpga_metrics(**{**args, "pnr_sha256": SHA(pnr_path.read_bytes())})
    pnr = json.loads(_raw(entries["ecp5_pnr"]))
    pnr["fmax"]["clk"]["achieved"] = 0
    pnr_path.write_text(json.dumps(pnr))
    with pytest.raises(FpgaMetricsError, match="invalid_metric"):
        normalize_fpga_metrics(**{**args, "pnr_sha256": SHA(pnr_path.read_bytes())})


def test_genuine_vivado_optimized_report_is_partial_and_version_bound(tmp_path: Path) -> None:
    entries = _entries()
    log = tmp_path / "vivado.log"
    log.write_bytes(_raw(entries["vivado_log"]))
    args = {"log_path": log.resolve(), "log_sha256": SHA(log.read_bytes()),
            "expected_design": "picorv32", "expected_part": "xc7k70tfbg676-3"}
    result = normalize_vivado_optimized_utilization(**args)
    assert result["measurement_status"] == "partial_optimized_unplaced"
    assert result["resources"]["lut"]["used"] == 991
    assert result["resources"]["register"]["used"] == 564
    assert result["resources"]["block_ram"]["used"] == 0
    assert result["omitted_positive_resources"] == [
        {"name": "Bonded IOB", "used": 342}, {"name": "BUFGCTRL", "used": 1}]
    assert result["timing"]["status"] == "unavailable"
    with pytest.raises(VivadoReportError, match="unsupported_report_profile"):
        normalize_vivado_optimized_utilization(**{**args, "expected_part": "xc7k70tfbg676-2"})
    with pytest.raises(VivadoReportError, match="changed_report"):
        normalize_vivado_optimized_utilization(**{**args, "log_sha256": "0" * 64})
    log.write_text(log.read_text().replace("| Slice LUTs*                |  991 |",
                                          "| Slice LUTs*                |  999 |"))
    with pytest.raises(VivadoReportError, match="resource_ratio_mismatch"):
        normalize_vivado_optimized_utilization(**{**args, "log_sha256": SHA(log.read_bytes())})
