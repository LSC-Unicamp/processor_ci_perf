"""The explicit riscv_fpga native candidate uses only its approved patch."""

from __future__ import annotations

import csv
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
from asic_published_riscv_fpga import (  # noqa: E402
    MEMORY_LIMIT, ROM_SHA, prepare_published_riscv_fpga,
)

SIBLINGS = ROOT.parent if (ROOT.parent / "RV-Bench").is_dir() else Path(
    "/home/gabcro/Code/Processor_CI")
BENCH = SIBLINGS / "RV-Bench"
NEUTRAL = SIBLINGS / "processor_ci_discover/published/core-config/perf/v1/riscv_fpga.json"
EVIDENCE = ROOT / "docs/phase0/artifacts"


def _row() -> dict:
    with (ROOT / "docs/corpus/real_core_30_selection.csv").open(newline="") as stream:
        return next(row for row in csv.DictReader(stream)
                    if row["config_key"] == "riscv_fpga")


def test_approved_patch_and_rom_are_exact(tmp_path: Path) -> None:
    if not BENCH.is_dir() or not NEUTRAL.is_file():
        pytest.skip("pinned RV-Bench and Discover checkouts are required")
    profile = prepare_published_riscv_fpga(_row(), BENCH, NEUTRAL, EVIDENCE, tmp_path)
    assert len(profile["ordered_sources"]) == 9
    assert profile["native_files"] == profile["ordered_sources"]
    assert profile["synth_memory_max_bits"] == MEMORY_LIMIT
    assert profile["clock_port"] == "raw_clk"
    assert profile["staged_image"]["sha256"] == ROM_SHA
    assert (tmp_path / "rom.txt").read_bytes() == (
        Path(profile["source_root"]) / "rom.txt").read_bytes()


def test_changed_audited_identity_fails_closed(tmp_path: Path) -> None:
    row = _row()
    row["source_revision"] = "0" * 40
    with pytest.raises(ValueError, match="unreviewed_published_riscv_fpga_row"):
        prepare_published_riscv_fpga(row, BENCH, NEUTRAL, EVIDENCE, tmp_path)
    assert not list(tmp_path.iterdir())
