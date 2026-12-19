"""Exact selected macro plan and private input rendering, without synthesis."""

from __future__ import annotations

import json
import shutil
from pathlib import Path

import pytest

from core.jobs.inputs import resolve_inputs
from core.jobs.runner import plan_job
from core.backends.asic.macro_plan import (TARGET_ID, MacroPlanError, build_selected_catalog,
                                    inspect_selected_macro_plan)
from scripts.run_selected_macro_asic import SelectedMacroError, prepare


REPO = Path(__file__).resolve().parents[1]


def _selected(tmp_path: Path) -> tuple[dict, dict, Path]:
    catalog = build_selected_catalog(REPO, tmp_path / "state")
    record = catalog["selections"][f"asic:{TARGET_ID}"]
    inputs = resolve_inputs(record["config"], record["target_profile"], "asic",
                            source_root=record["source_root"],
                            target_root=record["target_root"])
    plan = plan_job(inputs, tool_path=Path(record["tool_path"]), argv=record["argv"],
                    environment=record["environment"],
                    expected_outputs=record["expected_outputs"],
                    expected_metrics=record["expected_metrics"],
                    memory_profile_digest=record["memory_profile_digest"],
                    staged_inputs=record["staged_inputs"], state_root=tmp_path / "state")
    scratch = tmp_path / "scratch"
    scratch.mkdir()
    for staged in plan["staged_inputs"]:
        destination = scratch / staged["scratch_path"]
        destination.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(staged["source_path"], destination)
    return record, plan, scratch


def test_selected_macro_plan_renders_only_reviewed_sources(tmp_path: Path) -> None:
    record, plan, scratch = _selected(tmp_path)
    inspected = inspect_selected_macro_plan(record, plan, tmp_path / "state")
    assert inspected["plan_digest"] == plan["plan_digest"]
    assert inspected["profile"] == "area_estimation_only"
    with pytest.raises(MacroPlanError, match="plan changed"):
        inspect_selected_macro_plan(record, {**plan, "top": "wrong"}, tmp_path / "state")
    ready = prepare(scratch)
    assert len(plan["ordered_inputs"]) == 9
    assert len(plan["staged_inputs"]) == 11
    assert (scratch / "review/inventory.json").is_file()
    assert plan["clock"] == {"port": "raw_clk", "period_ns": 0.01}
    assert ready["source_count"] == 9
    manifest = json.loads((scratch / "selected-inputs.json").read_text())
    lines = (scratch / "rtl.f").read_text().splitlines()
    assert lines == [str(scratch / "replacements/ram.v") if item["path"] == "src/ram.v"
                     else str(scratch / "replacements/mandelbrot.v")
                     if item["path"] == "src/mandelbrot.v"
                     else str(Path(manifest["source_root"]) / item["path"])
                     for item in manifest["ordered_sources"]]
    make = (scratch / "openroad.mk").read_text()
    for setting in (f"VERILOG_FILES_FILE = {scratch / 'rtl.f'}",
                    f"ADDITIONAL_LEFS = {scratch / 'views/fakeram7_1024x8.lef'}",
                    f"ADDITIONAL_LIBS = {scratch / 'views/fakeram7_1024x8.lib'}",
                    f"SDC_FILE      = {scratch / 'constraints/openroad.sdc'}"):
        assert setting in make
    for old_path in manifest["template_paths"].values():
        assert old_path not in make


def test_selected_macro_preflight_rejects_candidate_drift(tmp_path: Path) -> None:
    _, _, scratch = _selected(tmp_path)
    candidate = scratch / "replacements/mandelbrot.v"
    reviewed = candidate.read_bytes()
    candidate.write_bytes(reviewed.replace(b"state <= STATE_LAST;",
                                           b"state = STATE_LAST;"))
    with pytest.raises(SelectedMacroError, match="mandelbrot"):
        prepare(scratch)
    candidate.write_bytes(reviewed)
    prepare(scratch)
    for name in ("rtl.f", "openroad.mk"):
        generated = scratch / name
        same_bytes = scratch / f"same-{name}"
        generated.rename(same_bytes)
        generated.symlink_to(same_bytes)
        with pytest.raises(SelectedMacroError, match=f"invalid generated {name}"):
            prepare(scratch)
        generated.unlink()
        same_bytes.rename(generated)
