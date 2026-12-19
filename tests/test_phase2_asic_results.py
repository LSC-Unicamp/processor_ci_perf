"""Real Phase 0 OpenROAD reports and contradictory result controls."""

from __future__ import annotations

import gzip
import re
from pathlib import Path

import pytest

from core.backends.asic.results import AsicReportError, normalize_ordinary_asic

ROOT = Path(__file__).resolve().parents[1]
ARTIFACTS = ROOT / "docs" / "phase0" / "artifacts"
FINISH = ARTIFACTS / "picorv32_asic_highmem_finish.rpt"
SHA = "a" * 64
CLOCK = {"verified": True, "source_port": "clk", "sdc_port": "clk",
         "sdc_period": 10, "period_ns": 0.01, "period_unit": "ps"}


def _area(tmp_path: Path) -> Path:
    path = tmp_path / "area.csv"
    path.write_bytes(gzip.decompress(
        (ARTIFACTS / "picorv32_asic_highmem_report.csv.gz").read_bytes()))
    return path


def test_real_finish_separates_area_timing_and_unqualified_power(tmp_path: Path) -> None:
    result = normalize_ordinary_asic(_area(tmp_path), FINISH, source_digest=SHA,
                                     target_digest=SHA, clock_binding=CLOCK,
                                     assumptions={"platform": "asap7"})
    assert result["area"]["standard_cell_area"] == 1529.52948
    assert result["area"]["sequential_cell_area"] == 582.1065
    assert result["area"]["macro_area"] is None
    assert result["area"]["physical_footprint_area"] is None
    assert result["timing"]["requested_period_ns"] == 0.01
    assert result["timing"]["wns"] == -870.54
    assert result["timing"]["setup_violations"] == 1597
    assert result["timing"]["timing_objective"] == "failed"
    assert result["power"]["status"] == "unavailable"
    assert result["power"]["raw_reported_value_w"] == 1.02
    weak_power = normalize_ordinary_asic(_area(tmp_path), FINISH, source_digest=SHA,
                                         target_digest=SHA, clock_binding=CLOCK,
                                         assumptions={"voltage_v": 0.77, "corner": "FF",
                                                      "activity": {"kind": "vectorless"}})
    assert weak_power["power"]["status"] == "unavailable"
    no_power = tmp_path / "no_power.rpt"
    no_power.write_text(re.sub(r"^Total\s+.*100\.0%\s*$", "", FINISH.read_text(), flags=re.M))
    missing_power = normalize_ordinary_asic(_area(tmp_path), no_power,
                                            source_digest=SHA, target_digest=SHA,
                                            clock_binding=CLOCK, assumptions={})
    assert missing_power["power"]["reason"] == "power_report_missing"


def test_missing_finish_preserves_partial_area_and_unbound_clock(tmp_path: Path) -> None:
    area = _area(tmp_path)
    with pytest.raises(AsicReportError, match="missing_final_report"):
        normalize_ordinary_asic(area, None, source_digest=SHA,
                                target_digest=SHA, clock_binding=CLOCK, assumptions={})
    partial = normalize_ordinary_asic(area, None, source_digest=SHA,
                                      target_digest=SHA, clock_binding=CLOCK,
                                      assumptions={}, last_stage="synth")
    assert partial["area"]["status"] == "measured"
    assert partial["timing"]["reason"] == "finish_not_reached"
    assert partial["power"]["value_w"] is None
    unbound = normalize_ordinary_asic(area, FINISH, source_digest=SHA,
                                      target_digest=SHA, clock_binding={"verified": False},
                                      assumptions={})
    assert unbound["timing"]["reason"] == "unbound_clock"


def test_zero_area_and_contradictory_clock_fail_closed(tmp_path: Path) -> None:
    area = _area(tmp_path)
    area.write_text(area.read_text().replace("Chip,Total,,1529.52948", "Chip,Total,,0"))
    with pytest.raises(AsicReportError, match="invalid_measurement: cell area"):
        normalize_ordinary_asic(area, FINISH, source_digest=SHA, target_digest=SHA,
                                clock_binding=CLOCK, assumptions={})
    area = _area(tmp_path)
    wrong = {**CLOCK, "sdc_period": 100}
    with pytest.raises(AsicReportError, match="contradictory_measurement"):
        normalize_ordinary_asic(area, FINISH, source_digest=SHA, target_digest=SHA,
                                clock_binding=wrong, assumptions={})
