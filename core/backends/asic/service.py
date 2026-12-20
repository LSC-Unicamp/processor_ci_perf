"""ASIC-specific operations over the selected Phase 1 job service."""

from __future__ import annotations

import hashlib
import json
import math
import os
import re
from pathlib import Path
from typing import Any, Mapping

from core.jobs.service import Phase1Service, Phase1ServiceError, _path
from core.jobs.runner import start_job as start_planned_job
from core.backends.asic.repair import classify_asic_failure, validate_replay
from core.backends.asic.results import normalize_ordinary_asic
from core.backends.asic.production_stages import (
    capture_production_synthesis_stages, expected_stage_outputs)


def _profiled_asic_result(value: Mapping[str, Any], plan: Mapping[str, Any],
                          execution: Mapping[str, Any],
                          inspection: Mapping[str, Any]) -> dict[str, Any]:
    from core.measurement.profile import build_measurement_profile
    from core.measurement.methodology import derive_methodology

    measured = value.get("asic")
    method = derive_methodology(plan=plan, inspection=inspection,
                                result=measured, execution=execution)
    return {**value, "measurement_profile": build_measurement_profile(
        plan=plan, inspection=inspection, result=measured,
        execution=execution, methodology=method)}


_MACRO_INVENTORY_SHA256 = "dd9ee71d2335be4527f3121c9ee8dc8749986427625fbda2beb2aecc978c5ded"


def _selected_macro_area(stat_path: Path) -> dict[str, Any]:
    """Read the selected top-level Yosys area; no timing or behavior claim."""
    stat = stat_path.read_text(encoding="utf-8")
    matches = list(re.finditer(
        r"(?m)^\s*Chip area for top module '\\riscv': ([0-9.]+)\s*$", stat))
    if len(matches) != 1:
        raise Phase1ServiceError("ambiguous_macro_area", str(stat_path))
    area = float(matches[0].group(1))
    tail = stat[matches[0].end():]
    seq = re.findall(
        r"(?m)^\s*of which used for sequential elements: ([0-9.]+)(?: \([^\n]*\))?\s*$", tail)
    section = stat.rfind("Count including submodules.", 0, matches[0].start())
    if len(seq) != 1 or section < 0:
        raise Phase1ServiceError("ambiguous_macro_area", "summary")
    sequential = float(seq[0])
    counts = re.findall(r"(?m)^\s*(\d+)\s+[0-9.E+]+\s+fakeram7_1024x8\s*$",
                        stat[section:matches[0].start()])
    if (len(counts) != 1 or int(counts[0]) != 8 or not math.isfinite(area)
            or area <= 0 or not math.isfinite(sequential)
            or sequential < 0 or sequential > area):
        raise Phase1ServiceError("invalid_macro_area", str(stat_path))
    return {"status": "measured_synthesis_only",
            "total_hierarchical_cell_area": area,
            "sequential_cell_area": sequential,
            "unit": "library_area_unit", "macro_count": 8,
            "macro_area": None, "physical_footprint_area": None}


def _pinned_log(record: Mapping[str, Any], name: str) -> bytes:
    path, expected = record.get("path"), record.get("sha256")
    if not isinstance(path, str) or not isinstance(expected, str):
        raise Phase1ServiceError("invalid_log_receipt", name)
    given = Path(path)
    if not given.is_absolute() or given.is_symlink() or not given.is_file():
        raise Phase1ServiceError("missing_log", name)
    raw = given.read_bytes()
    if hashlib.sha256(raw).hexdigest() != expected:
        raise Phase1ServiceError("changed_log", name)
    return raw


def _pinned_artifact(plan: Mapping[str, Any], execution: Mapping[str, Any],
                     suffix: str) -> Path | None:
    matches = [item for item in execution.get("artifacts", [])
               if isinstance(item, Mapping) and isinstance(item.get("path"), str)
               and item["path"].endswith(suffix)]
    if not matches:
        return None
    if len(matches) != 1:
        raise Phase1ServiceError("ambiguous_asic_artifact", suffix)
    path = Path(matches[0]["path"])
    try:
        relative = path.relative_to(plan["results_dir"])
    except ValueError as exc:
        raise Phase1ServiceError("unbound_asic_artifact", suffix) from exc
    if str(relative) not in plan["expected_outputs"]:
        raise Phase1ServiceError("unbound_asic_artifact", suffix)
    _pinned_log(matches[0], suffix)
    return path


def _pinned_relative_artifact(plan: Mapping[str, Any],
                              execution: Mapping[str, Any], name: str) -> Path | None:
    if name not in plan["expected_outputs"]:
        raise Phase1ServiceError("unbound_asic_artifact", name)
    expected = Path(plan["results_dir"]) / name
    matches = [item for item in execution.get("artifacts", [])
               if isinstance(item, Mapping) and item.get("path") == str(expected)]
    if not matches:
        return None
    if len(matches) != 1:
        raise Phase1ServiceError("ambiguous_asic_artifact", name)
    _pinned_log(matches[0], name)
    return expected


def _write_json(path: Path, value: Mapping[str, Any]) -> None:
    encoded = (json.dumps(value, sort_keys=True, allow_nan=False, indent=2)
               + "\n").encode("utf-8")
    temporary = path.with_name(f"{path.name}.{os.getpid()}.tmp")
    try:
        with temporary.open("xb") as stream:
            stream.write(encoded)
            stream.flush()
            os.fsync(stream.fileno())
        os.replace(temporary, path)
    finally:
        temporary.unlink(missing_ok=True)


class AsicService(Phase1Service):
    def plan_job(self, stage: str, target_id: str) -> dict[str, Any]:
        record = self._selection(stage, target_id)
        if stage != "asic" or record.get("asic_inspection_kind") in {
                "selected_macro_area", "selected_corpus_synth"}:
            return super().plan_job(stage, target_id)
        inputs = self._resolve_inputs(stage, target_id)
        profile = inputs["target_profile"]
        outputs = list(record["expected_outputs"])
        for name in expected_stage_outputs(profile["platform"], inputs["effective_job"]["top"]):
            if name not in outputs:
                outputs.append(name)
        return super().plan_job(stage, target_id, expected_outputs=outputs)

    def inspect_asic_job(self, target_id: str) -> dict[str, Any]:
        from core.backends.asic.inspect import inspect_asic_job

        record = self._selection("asic", target_id)
        if record.get("asic_inspection_kind") == "selected_macro_area":
            from core.backends.asic.macro_plan import inspect_selected_macro_plan

            return inspect_selected_macro_plan(
                record, self.plan_job("asic", target_id), self._state_root)
        if record.get("asic_inspection_kind") == "selected_corpus_synth":
            from core.backends.asic.selected_corpus import inspect_selected_plan
            return inspect_selected_plan(record, self.plan_job("asic", target_id),
                                         self._state_root)
        if any(key not in record for key in ("asic_manifest", "phase0_receipt",
                                              "asic_manifest_sha256",
                                              "phase0_receipt_sha256")):
            raise Phase1ServiceError("missing_asic_evidence", target_id)
        for field, digest_field in (("asic_manifest", "asic_manifest_sha256"),
                                    ("phase0_receipt", "phase0_receipt_sha256")):
            path = _path(record[field], field)
            if (not path.is_file() or path.is_symlink()
                    or hashlib.sha256(path.read_bytes()).hexdigest()
                    != record[digest_field]):
                raise Phase1ServiceError("asic_evidence_changed", field)
        inputs = self._resolve_inputs("asic", target_id)
        plan = self.plan_job("asic", target_id)
        return inspect_asic_job(
            inputs, plan,
            manifest_path=_path(record["asic_manifest"], "asic_manifest"),
            phase0_receipt_path=_path(record["phase0_receipt"], "phase0_receipt"),
        )

    def plan_asic(self, target_id: str) -> dict[str, Any]:
        inspection = self.inspect_asic_job(target_id)
        if inspection.get("status") != "supported":
            raise Phase1ServiceError("unsupported_asic_target", target_id)
        plan = self.plan_job("asic", target_id)
        if plan["plan_digest"] != inspection.get("plan_digest"):
            raise Phase1ServiceError("inspection_plan_changed", target_id)
        return {"inspection": inspection, "plan": plan}

    def start_asic_job(self, target_id: str) -> dict[str, Any]:
        selected = self.plan_asic(target_id)
        return start_planned_job(selected["plan"], prelaunch_receipts={
            "asic_inspection.json": selected["inspection"]})

    def status_asic(self, job_id: str) -> dict[str, Any]:
        state = self.get_job(job_id)
        if state.get("plan", {}).get("stage") != "asic":
            raise Phase1ServiceError("not_asic_job", job_id)
        return state

    def get_asic_result(self, job_id: str) -> dict[str, Any]:
        """Bind stage-specific ASIC measurements to a saved inspection."""
        neutral = self.get_result(job_id)
        state = self.get_job(job_id)
        plan, execution = state.get("plan"), state.get("receipt")
        if (not isinstance(plan, Mapping) or plan.get("stage") != "asic"
                or not isinstance(execution, Mapping)):
            raise Phase1ServiceError("not_asic_job", job_id)
        inspection_path = self._state_root / job_id / "asic_inspection.json"
        try:
            inspection = json.loads(inspection_path.read_text(encoding="utf-8"))
        except (OSError, ValueError) as exc:
            raise Phase1ServiceError("missing_asic_inspection", job_id) from exc
        if (not isinstance(inspection, Mapping)
                or inspection.get("status") != "supported"
                or inspection.get("plan_digest") != plan["plan_digest"]):
            raise Phase1ServiceError("asic_inspection_mismatch", job_id)
        try:
            target_id = plan["input_receipt"]["target_profile"]["target_id"]
            current_inspection = self.inspect_asic_job(target_id)
        except (KeyError, TypeError) as exc:
            raise Phase1ServiceError("asic_inspection_mismatch", job_id) from exc
        if inspection != current_inspection:
            raise Phase1ServiceError("asic_inspection_changed", job_id)
        if inspection.get("asic_inspection_kind") == "selected_macro_area":
            return _profiled_asic_result(
                self._selected_macro_result(neutral, plan, execution, inspection),
                plan, execution, inspection)
        if inspection.get("asic_inspection_kind") == "selected_corpus_synth":
            return _profiled_asic_result(
                self._selected_corpus_result(neutral, plan, execution, inspection),
                plan, execution, inspection)
        stages = capture_production_synthesis_stages(plan, execution)
        filelist = _pinned_artifact(plan, execution, "rtl.f")
        filelist_evidence = inspection.get("filelist_evidence", {})
        filelist_qualified = (isinstance(filelist_evidence, Mapping)
                              and isinstance(filelist, Path)
                              and hashlib.sha256(filelist.read_bytes()).hexdigest()
                              == filelist_evidence.get("expected_sha256"))
        if not filelist_qualified and execution.get("status") == "succeeded":
            raise Phase1ServiceError("final_filelist_mismatch", job_id)
        area = _pinned_artifact(plan, execution, "reports/asap7_report.csv")
        finish = _pinned_artifact(plan, execution, "6_finish.rpt")
        if finish is not None and area is None:
            raise Phase1ServiceError("finish_without_area", job_id)
        stage = "finish" if finish is not None else "synth"
        measured = normalize_ordinary_asic(
            area, finish, source_digest=plan["neutral_digest"],
            target_digest=plan["target_digest"],
            clock_binding=inspection.get("clock_binding", {}),
            assumptions=inspection.get("assumptions", {}), last_stage=stage,
        )
        qualified = (stages["qualified"] and filelist_qualified
                     and measured["area"]["status"] == "measured")
        return _profiled_asic_result({"job": neutral, "asic": measured,
                "measurement_status": "qualified_stage_result" if qualified else "partial_or_failed",
                "final_filelist_qualified": bool(filelist_qualified),
                "synthesis_stages": stages,
                "inspection": dict(inspection)}, plan, execution, inspection)

    def _selected_macro_result(self, neutral: Mapping[str, Any],
                               plan: Mapping[str, Any], execution: Mapping[str, Any],
                               inspection: Mapping[str, Any]) -> dict[str, Any]:
        """Qualify the one reviewed macro synthesis as area only."""
        if execution.get("status") != "succeeded":
            return {"job": dict(neutral), "asic": None,
                    "measurement_status": "partial_or_failed",
                    "final_filelist_qualified": False,
                    "inspection": dict(inspection)}
        names = ("rtl.f", "openroad.mk", "synth.log", "synth.time",
                 "reports/asap7/riscv/base/synth_stat.txt",
                 "reports/asap7/riscv/base/synth_check.txt",
                 "logs/asap7/riscv/base/1_synth.log",
                 "results/asap7/riscv/base/1_synth.odb",
                 "results/asap7/riscv/base/1_2_yosys.v",
                 "results/asap7/riscv/base/mem.json")
        artifacts = {name: _pinned_relative_artifact(plan, execution, name)
                     for name in names}
        if any(path is None for path in artifacts.values()):
            raise Phase1ServiceError("missing_macro_output", plan["job_id"])
        from core.backends.asic.memory import diagnose_riscv_fpga_area_macro_netlist
        from scripts.run_selected_macro_asic import prepare

        ready = prepare(Path(plan["cwd"]))
        if (hashlib.sha256(artifacts["rtl.f"].read_bytes()).hexdigest()
                != ready["filelist_sha256"]
                or hashlib.sha256(artifacts["openroad.mk"].read_bytes()).hexdigest()
                != ready["make_sha256"]):
            raise Phase1ServiceError("final_macro_inputs_changed", plan["job_id"])
        time_text = artifacts["synth.time"].read_text(encoding="utf-8")
        check_text = artifacts["reports/asap7/riscv/base/synth_check.txt"].read_text(
            encoding="utf-8")
        openroad = artifacts["logs/asap7/riscv/base/1_synth.log"].read_text(
            encoding="utf-8")
        if (len(re.findall(r"(?m)^\s*Exit status: 0\s*$", time_text)) != 1
                or len(re.findall(r"(?m)^Found and reported 0 problems\.\s*$",
                                  check_text)) != 1
                or "fakeram7_1024x8.lef, created 1 library cells" not in openroad
                or "write_db ./results/asap7/riscv/base/1_synth.odb" not in openroad):
            raise Phase1ServiceError("macro_synthesis_unqualified", plan["job_id"])
        memory_path = artifacts["results/asap7/riscv/base/mem.json"]
        memory = diagnose_riscv_fpga_area_macro_netlist(
            memory_path, sha256=hashlib.sha256(memory_path.read_bytes()).hexdigest(),
            inventory_path=Path(plan["cwd"]) / "review/inventory.json",
            inventory_sha256=_MACRO_INVENTORY_SHA256)
        if memory["disposition"] != "area_structure_candidate":
            raise Phase1ServiceError("macro_binding_unqualified", plan["job_id"])
        area = _selected_macro_area(
            artifacts["reports/asap7/riscv/base/synth_stat.txt"])
        measured = {"status": "measured_area_only", "stage": "synth",
                    "area": area, "memory": memory,
                    "timing": {"status": "unavailable",
                               "reason": "synthesis_only_mixed_liberty_units"},
                    "power": {"status": "unavailable",
                              "reason": "no_qualified_activity_or_report"},
                    "functional_equivalence": "unqualified"}
        return {"job": dict(neutral), "asic": measured,
                "measurement_status": "qualified_stage_result",
                "final_filelist_qualified": True,
                "inspection": dict(inspection)}

    def _selected_corpus_result(self, neutral: Mapping[str, Any],
                                plan: Mapping[str, Any], execution: Mapping[str, Any],
                                inspection: Mapping[str, Any]) -> dict[str, Any]:
        """Qualify only a nonempty, zero-problem selected synthesis result."""
        if execution.get("status") != "succeeded":
            return {"job": dict(neutral), "asic": None,
                    "measurement_status": "partial_or_failed",
                    "final_filelist_qualified": False,
                    "inspection": dict(inspection)}
        top = inspection["top"]
        names = ("rtl.f", "openroad.mk", "synth.log", "synth.time",
                 f"reports/asap7/{top}/base/synth_check.txt",
                 f"reports/asap7/{top}/base/synth_stat.txt",
                 f"results/asap7/{top}/base/1_2_yosys.v")
        artifacts = {name: _pinned_relative_artifact(plan, execution, name)
                     for name in names}
        if any(path is None for path in artifacts.values()):
            raise Phase1ServiceError("missing_selected_synthesis_output", plan["job_id"])
        from scripts.run_selected_corpus_asic import prepare
        prepare(Path(plan["cwd"]))
        check = artifacts[names[4]].read_text(encoding="utf-8")
        stat = artifacts[names[5]].read_text(encoding="utf-8")
        timing = artifacts["synth.time"].read_text(encoding="utf-8")
        counts = re.findall(r"(?m)^\s*(\d+)\s+[0-9.E+]+ cells\s*$", stat)
        if (len(re.findall(r"(?m)^Found and reported 0 problems\.\s*$", check)) != 1
                or not counts or int(counts[-1]) <= 0
                or len(re.findall(r"(?m)^\s*Exit status: 0\s*$", timing)) != 1):
            raise Phase1ServiceError("selected_synthesis_unqualified", plan["job_id"])
        measured = {"status": "measured_synthesis_only", "stage": "synth",
                    "mapped_cells": int(counts[-1]),
                    "timing": {"status": "unavailable", "reason": "synthesis_only"},
                    "power": {"status": "unavailable", "reason": "no_activity"},
                    "functional_equivalence": "unqualified"}
        return {"job": dict(neutral), "asic": measured,
                "measurement_status": "qualified_stage_result",
                "final_filelist_qualified": True,
                "inspection": dict(inspection)}

    def classify_job(self, job_id: str) -> dict[str, Any]:
        state = self.get_job(job_id)
        if state.get("status") not in {"succeeded", "failed", "timed_out", "unsupported"}:
            raise Phase1ServiceError("job_not_terminal", job_id)
        plan, execution = state.get("plan"), state.get("execution")
        if (not isinstance(plan, Mapping) or not isinstance(execution, Mapping)
                or plan.get("stage") != "asic"):
            raise Phase1ServiceError("not_asic_job", job_id)
        self.get_result(job_id)  # Verify all plan, log and report references first.
        last_stage = execution["last_stage"]
        stages = None
        saved_logs = None
        inspection = self._state_root / job_id / "asic_inspection.json"
        if inspection.is_file():
            saved = json.loads(inspection.read_text(encoding="utf-8"))
            if saved.get("asic_inspection_kind") in {
                    "selected_macro_area", "selected_corpus_synth"}:
                macro_log = _pinned_relative_artifact(plan, execution, "synth.log")
                if macro_log is not None:
                    macro_record = next(item for item in execution["artifacts"]
                                        if isinstance(item, Mapping)
                                        and item.get("path") == str(macro_log))
                    saved_logs = {"synth.log": _pinned_log(macro_record, "synth.log")}
            else:
                stages = capture_production_synthesis_stages(plan, execution)
                if stages["coverage"] == "complete":
                    last_stage = (stages["stages"]["stopped_at"]
                                  or stages["stages"]["last_completed_stage"]
                                  or last_stage)
        diagnosis = classify_asic_failure(
            plan_digest=plan["plan_digest"], input_digest=plan["neutral_digest"],
            argv=plan["argv"], last_stage=last_stage,
            stdout=_pinned_log(execution["stdout"], "stdout"),
            stderr=_pinned_log(execution["stderr"], "stderr"),
            execution_status=execution["status"],
            saved_logs=saved_logs,
        )
        if stages is not None:
            diagnosis["synthesis_stages"] = stages
        return diagnosis

    def replay_job(self, job_id: str, target_id: str, *,
                   candidate_catalog: str | Path | None = None) -> dict[str, Any]:
        """Start one catalogued, reviewed candidate in its own job directory."""
        original = self.get_job(job_id)
        original_plan = original.get("plan")
        if not isinstance(original_plan, Mapping) or original_plan.get("stage") != "asic":
            raise Phase1ServiceError("not_asic_job", job_id)
        proposed = self.classify_job(job_id).get("repair_proposal")
        if not isinstance(proposed, Mapping):
            raise Phase1ServiceError("no_repair_proposal", job_id)
        candidate_service = (self if candidate_catalog is None else
                             type(self).from_file(candidate_catalog))
        if candidate_service._state_root != self._state_root:
            raise Phase1ServiceError("asic_replay_state_mismatch", target_id)
        record = candidate_service._selection("asic", target_id)
        if record.get("replay_of") != job_id:
            raise Phase1ServiceError("unreviewed_replay", target_id)
        reviewed = record.get("reviewed_change")
        candidate = candidate_service.plan_job("asic", target_id)
        admission = validate_replay(proposed, original_plan,
                                    reviewed_change=reviewed,
                                    candidate_plan=candidate)
        kind = reviewed["kind"]
        expected_after = candidate.get({"target": "target_digest",
                                        "source": "neutral_digest",
                                        "memory": "memory_profile_digest"}[kind])
        if expected_after != reviewed["after_sha256"]:
            raise Phase1ServiceError("candidate_digest_mismatch", target_id)
        if (kind == "target" and candidate.get("neutral_digest") != original_plan.get("neutral_digest")
                or kind == "source" and candidate.get("target_digest") != original_plan.get("target_digest")):
            raise Phase1ServiceError("multiple_replay_changes", target_id)
        selected = candidate_service.plan_asic(target_id)
        if selected["plan"] != candidate:
            raise Phase1ServiceError("candidate_plan_changed", target_id)
        status = start_planned_job(selected["plan"], prelaunch_receipts={
            "asic_inspection.json": selected["inspection"],
            "replay_admission.json": {**admission,
                                      "candidate_plan_digest": candidate["plan_digest"]},
        })
        return {"original_job_id": job_id, "candidate_job_id": candidate["job_id"],
                "original_receipt_path": str(self._state_root / job_id / "receipt.json"),
                "candidate_receipt_path": str(self._state_root / candidate["job_id"] / "receipt.json"),
                "admission": admission, "status": status}
