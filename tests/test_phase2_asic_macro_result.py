"""The selected macro report has one top area and an exact artifact path."""

from __future__ import annotations

import gzip
from pathlib import Path

import pytest

from core.phase2_asic_service import (_pinned_relative_artifact,
                                      _selected_macro_area)
from core.phase1_service import Phase1ServiceError


def test_selected_macro_area_and_exact_artifact(tmp_path: Path) -> None:
    archive = (Path(__file__).resolve().parents[1] / "docs/phase2c/artifacts"
               / "riscv_fpga_synth_stat.txt.gz")
    stat = tmp_path / "synth_stat.txt"
    stat.write_bytes(gzip.decompress(archive.read_bytes()))
    area = _selected_macro_area(stat)
    assert (area["total_hierarchical_cell_area"], area["sequential_cell_area"],
            area["macro_count"]) == (5056.135216, 626.94, 8)
    changed = stat.read_text().replace("        8 2.75E+03   fakeram7_1024x8",
                                     "        7 2.75E+03   fakeram7_1024x8")
    stat.write_text(changed)
    with pytest.raises(Phase1ServiceError, match="invalid_macro_area"):
        _selected_macro_area(stat)

    exact = tmp_path / "synth.log"
    other = tmp_path / "1_synth.log"
    exact.write_text("selected\n")
    other.write_text("other\n")
    import hashlib
    receipt = {"artifacts": [
        {"path": str(path), "sha256": hashlib.sha256(path.read_bytes()).hexdigest()}
        for path in (exact, other)]}
    plan = {"results_dir": str(tmp_path),
            "expected_outputs": ["synth.log", "1_synth.log"]}
    assert _pinned_relative_artifact(plan, receipt, "synth.log") == exact
