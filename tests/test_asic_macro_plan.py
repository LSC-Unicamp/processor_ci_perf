"""Exact selected macro plan and private input rendering, without synthesis."""

from __future__ import annotations

import json
import hashlib
import shutil
from pathlib import Path

import pytest

from core.jobs.inputs import resolve_inputs
from core.jobs.runner import plan_job
from core.backends.asic.macro_plan import (TARGET_ID, MacroPlanError, build_missing_lef_catalog,
                                    build_selected_catalog, inspect_selected_macro_plan)
from core.backends.asic.repair import classify_asic_failure
from core.backends.asic.service import AsicService, Phase1ServiceError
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


def test_missing_master_catalog_changes_only_reviewed_memory_inputs(tmp_path: Path) -> None:
    original = build_missing_lef_catalog(REPO, tmp_path / "state")["selections"][f"asic:{TARGET_ID}"]
    repaired = build_selected_catalog(REPO, tmp_path / "state")["selections"][f"asic:{TARGET_ID}"]
    assert original["memory_profile_digest"] != repaired["memory_profile_digest"]
    assert {key: value for key, value in original.items()
            if key not in {"memory_profile_digest", "staged_inputs"}} == {
                key: value for key, value in repaired.items()
                if key not in {"memory_profile_digest", "staged_inputs"}}
    changed = {before["scratch_path"] for before, after in zip(
        original["staged_inputs"], repaired["staged_inputs"], strict=True) if before != after}
    assert changed == {"selected-inputs.json", "views/fakeram7_1024x8.lef"}
    inputs = resolve_inputs(original["config"], original["target_profile"], "asic",
                            source_root=original["source_root"], target_root=original["target_root"])
    plan = plan_job(inputs, tool_path=Path(original["tool_path"]), argv=original["argv"],
                    environment=original["environment"],
                    expected_outputs=original["expected_outputs"],
                    expected_metrics=original["expected_metrics"],
                    memory_profile_digest=original["memory_profile_digest"],
                    staged_inputs=original["staged_inputs"], state_root=tmp_path / "state")
    assert inspect_selected_macro_plan(original, plan, tmp_path / "state")["status"] == "supported"
    with pytest.raises(MacroPlanError, match="unreviewed macro memory selection"):
        inspect_selected_macro_plan({**original, "memory_profile_digest": "a" * 64},
                                    plan, tmp_path / "state")


def test_reviewed_memory_candidate_uses_separate_catalog(tmp_path: Path, monkeypatch) -> None:
    state = tmp_path / "state"
    failing_service = AsicService(build_missing_lef_catalog(REPO, state))
    original = failing_service.plan_asic(TARGET_ID)["plan"]
    candidate_catalog = build_selected_catalog(REPO, state)
    candidate = AsicService(candidate_catalog).plan_asic(TARGET_ID)["plan"]
    proposal = classify_asic_failure(
        plan_digest=original["plan_digest"], input_digest=original["neutral_digest"],
        argv=original["argv"], last_stage="synth", stdout=b"", stderr=b"",
        saved_logs={"synth.log": b"[ERROR ORD-2013] LEF master fakeram not found.\n"},
        execution_status="failed")["repair_proposal"]
    review = {"kind": "perf-asic-reviewed-change",
              "failing_plan_digest": original["plan_digest"], "change_kind": "memory",
              "before_sha256": original["memory_profile_digest"],
              "after_sha256": candidate["memory_profile_digest"],
              "candidate_plan_digest": candidate["plan_digest"]}
    review_path = tmp_path / "review.json"
    review_path.write_text(json.dumps(review))
    candidate_catalog["selections"][f"asic:{TARGET_ID}"].update({
        "replay_of": original["job_id"],
        "reviewed_change": {"kind": "memory",
                            "before_sha256": original["memory_profile_digest"],
                            "after_sha256": candidate["memory_profile_digest"],
                            "candidate_plan_digest": candidate["plan_digest"],
                            "review_receipt": str(review_path),
                            "review_sha256": hashlib.sha256(review_path.read_bytes()).hexdigest()}})
    catalog_path = tmp_path / "candidate.json"
    catalog_path.write_text(json.dumps(candidate_catalog))
    monkeypatch.setattr(failing_service, "get_job", lambda _: {"plan": original})
    monkeypatch.setattr(failing_service, "classify_job",
                        lambda _: {"repair_proposal": proposal})
    monkeypatch.setattr("core.backends.asic.service.start_planned_job",
                        lambda plan, prelaunch_receipts: {
                            "job_id": plan["job_id"], "status": "queued",
                            "admission": prelaunch_receipts["replay_admission.json"]})
    result = failing_service.replay_job(original["job_id"], TARGET_ID,
                                        candidate_catalog=catalog_path)
    assert result["candidate_job_id"] == candidate["job_id"]
    assert result["admission"]["status"] == "admitted_for_disposable_replay"
    candidate_catalog["state_root"] = str(tmp_path / "other-state")
    catalog_path.write_text(json.dumps(candidate_catalog))
    with pytest.raises(Phase1ServiceError, match="asic_replay_state_mismatch"):
        failing_service.replay_job(original["job_id"], TARGET_ID,
                                   candidate_catalog=catalog_path)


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
