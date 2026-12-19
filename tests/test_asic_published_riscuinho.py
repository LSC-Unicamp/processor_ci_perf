"""The explicit RISCuinho replay keeps published inputs separate from the audit."""

from __future__ import annotations

import csv
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
from asic_published_riscuinho import (  # noqa: E402
    IMAGE_SHA, MEMORY_LIMIT, NEUTRAL_SHA, prepare_published_riscuinho,
)

SIBLINGS = ROOT.parent if (ROOT.parent / "RV-Bench").is_dir() else Path(
    "/home/gabcro/Code/Processor_CI")
BENCH = SIBLINGS / "RV-Bench"
NEUTRAL = SIBLINGS / "processor_ci_discover/published/core-config/perf/v1/riscuinho.json"
EVIDENCE = ROOT / "docs/phase0/artifacts"


def _row() -> dict:
    with (ROOT / "docs/corpus/real_core_30_selection.csv").open(newline="") as stream:
        return next(row for row in csv.DictReader(stream)
                    if row["config_key"] == "RISCuinho")


def test_exact_published_preparation_and_image_mount(tmp_path: Path) -> None:
    if not BENCH.is_dir() or not NEUTRAL.is_file():
        pytest.skip("pinned RV-Bench and Discover checkouts are required")
    profile = prepare_published_riscuinho(_row(), BENCH, NEUTRAL, EVIDENCE, tmp_path)
    assert len(profile["ordered_sources"]) == 8
    assert profile["published_neutral_sha256"] == NEUTRAL_SHA
    assert profile["synth_memory_max_bits"] == MEMORY_LIMIT
    assert profile["staged_image"]["sha256"] == IMAGE_SHA
    assert profile["image_mount_target"] == "/memory"
    assert (tmp_path / "memory/prog_32.hex").read_bytes() == (
        tmp_path / "published-prepared/memory/prog_32.hex").read_bytes()


def test_changed_identity_fails_before_preparation(tmp_path: Path) -> None:
    row = _row()
    row["source_revision"] = "0" * 40
    with pytest.raises(ValueError, match="unreviewed_published_riscuinho_row"):
        prepare_published_riscuinho(row, BENCH, NEUTRAL, EVIDENCE, tmp_path)
    assert not list(tmp_path.iterdir())
    if not NEUTRAL.is_file():
        pytest.skip("pinned Discover publication is required")
    row = _row()
    changed_neutral = tmp_path / "changed.json"
    changed_neutral.write_bytes(NEUTRAL.read_bytes() + b"\n")
    with pytest.raises(ValueError, match="published_riscuinho_evidence_changed"):
        prepare_published_riscuinho(row, BENCH, changed_neutral, EVIDENCE, tmp_path)
    assert list(tmp_path.iterdir()) == [changed_neutral]
