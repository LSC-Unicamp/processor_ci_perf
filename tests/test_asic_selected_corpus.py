"""Finite selected real-core ASIC repair boundaries."""

from pathlib import Path

import pytest

from core.backends.asic.repair import classify_asic_failure
from core.backends.asic.selected_corpus import build_catalog
from core.backends.asic.service import AsicService


ROOT = Path(__file__).resolve().parents[1]


def test_selected_real_core_replay_axes(tmp_path: Path) -> None:
    state = tmp_path / "state"
    plans = {}
    for variant in ("riscuinho_missing_image", "riscuinho_with_image",
                    "e603_hbird_low_limit", "e603_hbird_reviewed_limit"):
        catalog = build_catalog(ROOT, state, variant)
        target = next(iter(catalog["selections"])).split(":", 1)[1]
        plans[variant] = AsicService(catalog).plan_asic(target)["plan"]
    missing, image = plans["riscuinho_missing_image"], plans["riscuinho_with_image"]
    assert missing["neutral_digest"] == image["neutral_digest"]
    assert missing["memory_profile_digest"] == image["memory_profile_digest"]
    assert missing["target_digest"] != image["target_digest"]
    low, reviewed = plans["e603_hbird_low_limit"], plans["e603_hbird_reviewed_limit"]
    assert low["neutral_digest"] == reviewed["neutral_digest"]
    assert low["target_digest"] == reviewed["target_digest"]
    assert low["memory_profile_digest"] != reviewed["memory_profile_digest"]


def test_selected_catalog_rejects_changed_runner_output(tmp_path: Path) -> None:
    catalog = build_catalog(ROOT, tmp_path / "state", "riscuinho_missing_image")
    record = catalog["selections"]["asic:riscuinho-asap7-selected"]
    record["expected_outputs"].remove("synth.log")
    with pytest.raises(ValueError, match="selected catalog changed"):
        AsicService(catalog).plan_asic("riscuinho-asap7-selected")


def test_selected_readmem_error_is_target_repair() -> None:
    diagnosis = classify_asic_failure(
        plan_digest="a" * 64, input_digest="b" * 64,
        argv=["pinned-runner"], last_stage="process", stdout=b"", stderr=b"",
        execution_status="failed", saved_logs={
            "synth.log": b"../source/src/ProgramMemory.v:37: ERROR: failed to open file '../memory/prog_32.hex'\n"})
    assert diagnosis["code"] == "readmem_image"
    assert diagnosis["repair_proposal"]["change_kind"] == "target"
