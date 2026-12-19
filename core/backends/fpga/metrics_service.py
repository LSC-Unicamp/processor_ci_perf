"""Selected FPGA metrics operations over the shared neutral job runner.

Every operation uses a catalogued effective job. A saved inspection and raw
artifact hashes bind a result to the source, target, command, and run.
"""

from __future__ import annotations

import hashlib
import json
import os
import re
import shlex
import uuid
from pathlib import Path
from typing import Any, Mapping

from core.jobs.runner import start_job as start_planned_job
from core.jobs.service import Phase1Service, Phase1ServiceError, _path


def _pinned_file(path: Path, digest: str, name: str) -> bytes:
    if not path.is_absolute() or path.is_symlink() or not path.is_file():
        raise Phase1ServiceError("missing_metrics_evidence", name)
    raw = path.read_bytes()
    if hashlib.sha256(raw).hexdigest() != digest:
        raise Phase1ServiceError("changed_metrics_evidence", name)
    return raw


def _artifact(plan: Mapping[str, Any], execution: Mapping[str, Any],
              name: str) -> tuple[Path, str] | None:
    if name not in plan.get("expected_outputs", []):
        raise Phase1ServiceError("unbound_metrics_artifact", name)
    path = Path(plan["results_dir"]) / name
    rows = [item for item in execution.get("artifacts", [])
            if isinstance(item, Mapping) and item.get("path") == str(path)]
    if not rows:
        return None
    if len(rows) != 1:
        raise Phase1ServiceError("ambiguous_metrics_artifact", name)
    digest = rows[0].get("sha256")
    if not isinstance(digest, str):
        raise Phase1ServiceError("invalid_metrics_artifact", name)
    _pinned_file(path, digest, name)
    return path, digest


def _flow_record(plan: Mapping[str, Any], execution: Mapping[str, Any]) -> dict[str, Any] | None:
    pinned = _artifact(plan, execution, "reports/colorlight_i9_flow.json")
    if pinned is None:
        return None
    try:
        flow = json.loads(pinned[0].read_text(encoding="utf-8"))
    except (OSError, ValueError) as exc:
        raise Phase1ServiceError("invalid_metrics_flow", str(pinned[0])) from exc
    if (not isinstance(flow, dict) or flow.get("schema_version") != 1
            or flow.get("requested_frontend") != "yosys"
            or not isinstance(flow.get("attempts"), list)
            or not flow["attempts"]):
        raise Phase1ServiceError("invalid_metrics_flow", str(pinned[0]))
    for attempt in flow["attempts"]:
        if (not isinstance(attempt, dict)
                or attempt.get("mapping") not in {"abc9", "abc"}
                or attempt.get("parser") not in {"read_verilog_sv", "read_systemverilog",
                                                  "read_slang", "read_verilog_2005"}
                or type(attempt.get("return_code")) is not int
                or not isinstance(attempt.get("read_completed"), bool)
                or not isinstance(attempt.get("executable"), str)
                or not isinstance(attempt.get("script"), str)):
            raise Phase1ServiceError("invalid_metrics_flow_attempt", str(pinned[0]))
    selected = flow.get("selected")
    if selected is not None and (not isinstance(selected, dict)
                                 or not any(all(attempt.get(k) == selected.get(k)
                                                for k in ("parser", "executable", "mapping",
                                                          "script"))
                                            and attempt["return_code"] == 0
                                            for attempt in flow["attempts"])):
        raise Phase1ServiceError("invalid_metrics_flow_selection", str(pinned[0]))
    return {"path": str(pinned[0]), "sha256": pinned[1],
            "requested_frontend": flow["requested_frontend"],
            "attempts": flow["attempts"], "selected": selected}


def _bound_frontend_flow(flow: dict[str, Any] | None,
                         inspection: Mapping[str, Any]) -> dict[str, Any] | None:
    if flow is None:
        return None
    versions = {item["path"]: item["version"] for item in inspection["tool_files"]
                if item["role"] == "yosys"}
    attempts = []
    for row in flow["attempts"]:
        version = versions.get(row["executable"])
        if version is None:
            raise Phase1ServiceError("unreviewed_frontend_executable", row["executable"])
        attempts.append({**row, "tool_version": version,
                         "failure_stage": (None if row["return_code"] == 0 else
                                           "mapping" if row["read_completed"] else "frontend")})
    reason = None
    if flow["selected"] is not None and len(attempts) > 1:
        failed = [row for row in attempts if row["return_code"] != 0]
        if failed:
            reason = failed[-1]["failure_stage"] + "_failure"
    return {**flow, "attempts": attempts, "fallback_reason": reason}


def _nextpnr_command(plan: Mapping[str, Any], execution: Mapping[str, Any],
                     inspection: Mapping[str, Any]) -> dict[str, Any] | None:
    stdout = execution.get("stdout")
    if not isinstance(stdout, Mapping):
        raise Phase1ServiceError("missing_metrics_stdout", plan["job_id"])
    raw = _pinned_file(Path(stdout["path"]), stdout["sha256"], "stdout")
    lines = re.sub(rb"\x1b\[[0-9;]*m", b"", raw).decode("utf-8", "replace").splitlines()
    commands = []
    for line in lines:
        if "Running command:" in line and "nextpnr-ecp5" in line:
            commands.append(shlex.split(line.split("Running command:", 1)[1].strip()))
    if not commands:
        return None
    if len(commands) != 1:
        raise Phase1ServiceError("ambiguous_nextpnr_command", plan["job_id"])
    argv = commands[0]
    actual = {key: [argv[i + 1] for i, item in enumerate(argv[:-1]) if item == key]
              for key in ("--lpf", "--package", "--speed", "--json", "--report")}
    expected_lpf = plan["input_receipt"]["target_assets"]["constraint"]
    expected_tool = [item["path"] for item in inspection["tool_files"]
                     if item["role"] == "nextpnr-ecp5"]
    target = inspection["target"]
    if (len(expected_tool) != 1 or argv[0] != expected_tool[0]
            or actual["--lpf"] != [expected_lpf]
            or actual["--package"] != [target["package"]]
            or actual["--speed"] != [target["speed"]]
            or actual["--json"] != ["build/colorlight_i9.synth.json"]
            or actual["--report"] != ["reports/colorlight_i9_place_route.json"]
            or "--out-of-context" not in argv or "--45k" not in argv):
        raise Phase1ServiceError("effective_nextpnr_target_mismatch", plan["job_id"])
    return {"argv": argv, "stdout_sha256": stdout["sha256"]}


def _implementation_evidence(execution: Mapping[str, Any],
                             *, pnr_present: bool,
                             flow: Mapping[str, Any] | None,
                             synth_present: bool) -> dict[str, Any]:
    streams = []
    for label in ("stderr", "stdout"):
        item = execution.get(label)
        if not isinstance(item, Mapping):
            raise Phase1ServiceError("missing_metrics_log", label)
        raw = _pinned_file(Path(item["path"]), item["sha256"], label)
        streams.append((label, item["sha256"], raw.decode("utf-8", "replace").splitlines()))
    routed = any("Routing complete." in line for _, _, lines in streams for line in lines)
    if not synth_present:
        attempted = ("synth" if flow and any(row.get("read_completed")
                                             for row in flow.get("attempts", []))
                     else "frontend")
        return {"last_qualified_stage": None, "attempted_stage": attempted,
                "first_diagnostic": None}
    if pnr_present:
        return {"last_qualified_stage": "route" if routed else "place",
                "attempted_stage": "route" if routed else "place",
                "first_diagnostic": None}
    pattern = re.compile(r"unrecognised option|std::invalid_argument|timed? out|"
                         r"(?:failed|unable) to (?:place|route)|ERROR:.*nextpnr", re.I)
    diagnostic = None
    for label, digest, lines in streams:
        for index, line in enumerate(lines, 1):
            if pattern.search(line):
                diagnostic = {"stream": label, "line_number": index,
                              "text": line[:1000], "sha256": digest}
                break
        if diagnostic is not None:
            break
    return {"last_qualified_stage": "synth",
            "attempted_stage": "route" if routed else "place",
            "first_diagnostic": diagnostic}


def _save_derived(root: Path, job_id: str, name: str,
                  value: Mapping[str, Any]) -> dict[str, Any]:
    directory = root / job_id
    if directory.is_symlink() or not directory.is_dir():
        raise Phase1ServiceError("invalid_metrics_state", job_id)
    path = directory / name
    if path.is_symlink():
        raise Phase1ServiceError("invalid_metrics_state", name)
    raw = (json.dumps(value, sort_keys=True, indent=2, allow_nan=False)
           + "\n").encode("utf-8")
    temporary = directory / f".{name}.{os.getpid()}.{uuid.uuid4().hex}.tmp"
    try:
        with temporary.open("xb") as stream:
            stream.write(raw)
            stream.flush()
            os.fsync(stream.fileno())
        os.replace(temporary, path)
    finally:
        temporary.unlink(missing_ok=True)
    return dict(value)


def _profiled_metrics_result(value: Mapping[str, Any], plan: Mapping[str, Any],
                             execution: Mapping[str, Any],
                             inspection: Mapping[str, Any],
                             flow: Mapping[str, Any] | None) -> dict[str, Any]:
    from core.measurement.profile import build_measurement_profile
    from core.measurement.methodology import (
        derive_methodology, qualify_pico_fpga_preservation)

    measured = value.get("fpga_metrics")
    bound_execution = {**execution, "frontend_flow": flow}
    if (measured is not None and plan.get("top") == "picorv32"
            and "build/colorlight_i9.synth.json" in plan.get("expected_outputs", [])):
        source_graph = (Path(__file__).resolve().parents[3]
                        / "docs/phase0/artifacts/picorv32_metrics_graph_receipt.json")
        source_graph_sha = "a4ea254cf974a6c94ffe0640a218652281c42fb90e6188124028818c02bd1e02"
        if (source_graph.is_file() and not source_graph.is_symlink()
                and hashlib.sha256(source_graph.read_bytes()).hexdigest() == source_graph_sha):
            mapped = _artifact(plan, execution, "build/colorlight_i9.synth.json")
            if mapped is not None:
                bound_execution["preservation_evidence"] = qualify_pico_fpga_preservation(
                    inspection=inspection, source_graph_path=source_graph,
                    source_graph_sha256=source_graph_sha,
                    synth_json_path=mapped[0], synth_json_sha256=mapped[1],
                    synth_json_compressed=False)
    method = derive_methodology(plan=plan, inspection=inspection,
                                result=measured, execution=bound_execution)
    return {**value, "measurement_profile": build_measurement_profile(
        plan=plan, inspection=inspection, result=measured,
        execution=bound_execution, methodology=method)}


class FpgaMetricsService(Phase1Service):
    """Phase 3 metrics admission, execution, and typed result facade."""

    def inspect_metrics_job(self, target_id: str) -> dict[str, Any]:
        from core.backends.fpga.metrics_inspect import inspect_fpga_metrics

        record = self._selection("fpga_metrics", target_id)
        if record.get("metrics_inspection_profile") == "neorv32-published-vhdl-v1":
            from core.backends.fpga.vhdl_service import inspect_neorv32_service

            inputs = self._resolve_inputs("fpga_metrics", target_id)
            plan = self.plan_job("fpga_metrics", target_id)
            return inspect_neorv32_service(record, inputs, plan,
                                           state_root=self._state_root)
        fields = (("fpga_manifest", "fpga_manifest_sha256"),
                  ("phase0_receipt", "phase0_receipt_sha256"))
        for field, digest_field in fields:
            if field not in record or digest_field not in record:
                raise Phase1ServiceError("missing_metrics_evidence", field)
            _pinned_file(_path(record[field], field), record[digest_field], field)
        inputs = self._resolve_inputs("fpga_metrics", target_id)
        plan = self.plan_job("fpga_metrics", target_id)
        return inspect_fpga_metrics(
            inputs, plan,
            manifest_path=_path(record["fpga_manifest"], "fpga_manifest"),
            phase0_receipt_path=_path(record["phase0_receipt"], "phase0_receipt"),
            reviewed_source_probe=(
                record.get("metrics_inspection_profile") == "picorv32-reviewed-source-probe-v1"
            ),
        )

    def plan_metrics(self, target_id: str) -> dict[str, Any]:
        inspection = self.inspect_metrics_job(target_id)
        if inspection.get("status") != "supported":
            raise Phase1ServiceError("unsupported_metrics_target", target_id)
        plan = self.plan_job("fpga_metrics", target_id)
        if plan["plan_digest"] != inspection.get("plan_digest"):
            raise Phase1ServiceError("metrics_inspection_plan_changed", target_id)
        return {"inspection": inspection, "plan": plan}

    def start_metrics_job(self, target_id: str) -> dict[str, Any]:
        selected = self.plan_metrics(target_id)
        return start_planned_job(selected["plan"], prelaunch_receipts={
            "metrics_inspection.json": selected["inspection"]})

    def status_metrics(self, job_id: str) -> dict[str, Any]:
        state = self.get_job(job_id)
        if state.get("plan", {}).get("stage") != "fpga_metrics":
            raise Phase1ServiceError("not_metrics_job", job_id)
        return state

    def _verified_state(self, job_id: str) -> tuple[dict[str, Any], Mapping[str, Any],
                                                    Mapping[str, Any], Mapping[str, Any]]:
        state = self.status_metrics(job_id)
        plan = state.get("plan")
        execution = state.get("receipt")
        if not isinstance(plan, Mapping) or not isinstance(execution, Mapping):
            raise Phase1ServiceError("metrics_job_not_terminal", job_id)
        path = self._state_root / job_id / "metrics_inspection.json"
        try:
            inspection = json.loads(path.read_text(encoding="utf-8"))
        except (OSError, ValueError) as exc:
            raise Phase1ServiceError("missing_metrics_inspection", job_id) from exc
        if (not isinstance(inspection, Mapping)
                or inspection.get("status") != "supported"
                or inspection.get("plan_digest") != plan.get("plan_digest")):
            raise Phase1ServiceError("metrics_inspection_mismatch", job_id)
        try:
            target_id = plan["input_receipt"]["target_profile"]["target_id"]
        except (KeyError, TypeError) as exc:
            raise Phase1ServiceError("metrics_inspection_mismatch", job_id) from exc
        if dict(inspection) != self.inspect_metrics_job(target_id):
            raise Phase1ServiceError("metrics_inspection_changed", job_id)
        return state, plan, execution, inspection

    def get_metrics_result(self, job_id: str) -> dict[str, Any]:
        from core.backends.fpga.metrics_results import normalize_fpga_metrics

        neutral = self.get_result(job_id)
        _, plan, execution, inspection = self._verified_state(job_id)
        flow = _bound_frontend_flow(_flow_record(plan, execution), inspection)
        synth_log = (_artifact(plan, execution, "reports/colorlight_i9_synthesis.log")
                     if "vhdl_execution_plan" not in inspection else None)
        report = _artifact(plan, execution, "reports/colorlight_i9_report.csv")
        pnr = _artifact(plan, execution, "reports/colorlight_i9_place_route.json")
        synth_json = (_artifact(plan, execution, "build/colorlight_i9.synth.json")
                      if pnr is None else None)
        conversion = None
        if "vhdl_execution_plan" in inspection:
            conversion_plan = _artifact(plan, execution, "vhdl_execution_plan.json")
            conversion_log = _artifact(plan, execution, "vhdl_conversion.log")
            converted = _artifact(plan, execution, "vhdl_converted.v")
            if conversion_plan is not None and conversion_log is not None and converted is not None:
                try:
                    observed_plan = json.loads(conversion_plan[0].read_text(encoding="utf-8"))
                except (OSError, ValueError) as exc:
                    raise Phase1ServiceError("invalid_vhdl_execution_plan", job_id) from exc
                if (observed_plan != inspection["vhdl_execution_plan"]
                        or re.search(rb"(?m)^module\s+neorv32_cpu\s*\(", converted[0].read_bytes()) is None):
                    raise Phase1ServiceError("vhdl_conversion_mismatch", job_id)
                conversion = {"plan_sha256": conversion_plan[1],
                              "log_sha256": conversion_log[1],
                              "netlist_sha256": converted[1],
                              "source_stage_receipt_sha256": inspection["source_stage_receipt_sha256"]}
        nextpnr = _nextpnr_command(plan, execution, inspection)
        synth_evidence = synth_log is not None or conversion is not None
        implementation = _implementation_evidence(
            execution, pnr_present=pnr is not None,
            flow=flow, synth_present=bool(flow and flow.get("selected") and synth_evidence))
        if execution.get("status") == "succeeded" and (flow is None or not synth_evidence
                                                      or flow["selected"] is None
                                                      or nextpnr is None):
            raise Phase1ServiceError("missing_metrics_synthesis_evidence", job_id)
        if report is None:
            typed = _profiled_metrics_result({
                "job": neutral, "fpga_metrics": None,
                "measurement_status": "partial_or_failed",
                "reason": "missing_metrics_report", "inspection": dict(inspection),
                "frontend_flow": flow, "effective_nextpnr": nextpnr,
                "implementation": implementation,
                "vhdl_conversion": conversion}, plan, execution, inspection, flow)
            return _save_derived(self._state_root, job_id, "metrics_result.json", typed)
        measured = normalize_fpga_metrics(
            report_path=report[0], report_sha256=report[1],
            source_digest=plan["neutral_digest"],
            target_digest=plan["target_digest"],
            target_clock_mhz=1000.0 / plan["clock"]["period_ns"],
            clock_binding=inspection.get("clock_binding", {}),
            last_stage=implementation["last_qualified_stage"],
            pnr_path=pnr[0] if pnr else None,
            pnr_sha256=pnr[1] if pnr else None,
            synth_json_path=synth_json[0] if synth_json else None,
            synth_json_sha256=synth_json[1] if synth_json else None,
            mapped_top=plan["top"] if synth_json else None,
            backend="ecp5-nextpnr",
        )
        qualified = (execution.get("status") == "succeeded" and pnr is not None
                     and implementation["last_qualified_stage"] == "route")
        partial_reason = ("reviewed_nextpnr_rejection_after_synthesis"
                          if pnr is None and inspection.get("intentional_failure_injection")
                          else "implementation_report_missing" if pnr is None else None)
        typed = _profiled_metrics_result({
            "job": neutral, "fpga_metrics": measured,
            "measurement_status": ("qualified_stage_result" if qualified
                                   else "partial_or_failed"),
            "partial_reason": partial_reason,
            "implementation": implementation,
            "inspection": dict(inspection), "frontend_flow": flow,
            "effective_nextpnr": nextpnr,
            "vhdl_conversion": conversion,
            "synthesis_log": ({"path": str(synth_log[0]), "sha256": synth_log[1]}
                              if synth_log else None)}, plan, execution, inspection, flow)
        return _save_derived(self._state_root, job_id, "metrics_result.json", typed)

    def classify_metrics_job(self, job_id: str) -> dict[str, Any]:
        from core.backends.fpga.metrics_repair import classify_fpga_failure

        _, plan, execution, _ = self._verified_state(job_id)
        result = self.get_metrics_result(job_id)
        stdout = execution.get("stdout", {})
        stderr = execution.get("stderr", {})
        _pinned_file(Path(stdout["path"]), stdout["sha256"], "stdout")
        _pinned_file(Path(stderr["path"]), stderr["sha256"], "stderr")
        failed_stage = execution["last_stage"]
        implementation = result["implementation"]
        backend_failed = (
            execution["status"] == "succeeded"
            and result["frontend_flow"] is not None
            and result["frontend_flow"]["selected"] is not None
            and implementation["last_qualified_stage"] == "synth"
            and implementation["attempted_stage"] in {"place", "route"}
            and implementation["first_diagnostic"] is not None
            and result["fpga_metrics"] is not None
            and result["fpga_metrics"]["measurement_status"] == "partial_synthesis"
        )
        if backend_failed:
            failed_stage = implementation["attempted_stage"]
        if execution["status"] != "succeeded" and failed_stage == "process":
            flow = _flow_record(plan, execution)
            if flow is None:
                failed_stage = "frontend"
            elif flow["selected"] is None:
                failed_stage = ("synth" if any(attempt["read_completed"]
                                               for attempt in flow["attempts"])
                                else "frontend")
            elif _artifact(plan, execution, "reports/colorlight_i9_place_route.json") is None:
                failed_stage = "place"
            else:
                failed_stage = "report"
        classification = classify_fpga_failure(
            plan_digest=plan["plan_digest"], source_digest=plan["neutral_digest"],
            target_digest=plan["target_digest"], last_stage=failed_stage,
            stdout_path=Path(stdout["path"]), stdout_sha256=stdout["sha256"],
            stderr_path=Path(stderr["path"]), stderr_sha256=stderr["sha256"],
            execution_status=execution["status"], backend_failed=backend_failed)
        receipt_path = self._state_root / job_id / "receipt.json"
        if receipt_path.is_symlink() or not receipt_path.is_file():
            raise Phase1ServiceError("missing_metrics_execution", job_id)
        receipt_raw = receipt_path.read_bytes()
        if json.loads(receipt_raw) != dict(execution):
            raise Phase1ServiceError("metrics_execution_changed", job_id)
        _save_derived(self._state_root, job_id, "metrics_diagnostic_receipt.json", {
            "kind": "perf-fpga-diagnostic-receipt", "schema_version": "1.0.0",
            "job_id": job_id, "plan_digest": plan["plan_digest"],
            "execution_receipt_sha256": hashlib.sha256(receipt_raw).hexdigest(),
            "outer_execution_status": execution["status"],
            "outer_exit_code": execution.get("exit_code"),
            "first_failing_stage": classification["first_failing_stage"],
            "first_diagnostic": classification["first_diagnostic"],
            "classification": classification,
        })
        return classification

    def replay_metrics_job(self, job_id: str, target_id: str, *,
                           candidate_catalog: str | Path | None = None) -> dict[str, Any]:
        """Admit a reviewed candidate in a new job directory without editing inputs."""
        from core.backends.fpga.metrics_repair import (
            same_metrics_source_for_target_repair, validate_fpga_replay,
        )

        original = self.status_metrics(job_id)
        old = original.get("plan")
        if not isinstance(old, Mapping):
            raise Phase1ServiceError("not_metrics_job", job_id)
        proposal = self.classify_metrics_job(job_id).get("repair_proposal")
        if not isinstance(proposal, Mapping):
            raise Phase1ServiceError("no_metrics_repair_proposal", job_id)
        candidate_service = (self if candidate_catalog is None else
                             type(self).from_file(candidate_catalog))
        if candidate_service._state_root != self._state_root:
            raise Phase1ServiceError("metrics_replay_state_mismatch", target_id)
        record = candidate_service._selection("fpga_metrics", target_id)
        review = record.get("reviewed_change")
        if record.get("replay_of") != job_id or not isinstance(review, Mapping):
            raise Phase1ServiceError("unreviewed_metrics_replay", target_id)
        candidate = candidate_service.plan_metrics(target_id)
        plan = candidate["plan"]
        kind = review.get("kind")
        field = {"source": "neutral_digest", "target": "target_digest"}.get(kind)
        if (field is None or kind != proposal.get("change_kind")
                or review.get("before_sha256") != old.get(field)
                or review.get("after_sha256") != plan.get(field)
                or review.get("candidate_plan_digest") != plan.get("plan_digest")
                or plan.get("plan_digest") == old.get("plan_digest")
                or (kind == "target" and not same_metrics_source_for_target_repair(old, plan))
                or (kind == "source" and old.get("target_digest") != plan.get("target_digest"))):
            raise Phase1ServiceError("metrics_replay_mismatch", target_id)
        receipt = self._state_root / job_id / "receipt.json"
        if not receipt.is_file() or receipt.is_symlink():
            raise Phase1ServiceError("missing_metrics_execution", job_id)
        admission = validate_fpga_replay(
            proposal, old, original_receipt_path=receipt,
            original_receipt_sha256=hashlib.sha256(receipt.read_bytes()).hexdigest(),
            reviewed_change=review, candidate_plan=plan)
        status = start_planned_job(plan, prelaunch_receipts={
            "metrics_inspection.json": candidate["inspection"],
            "metrics_replay_admission.json": admission})
        return {"original_job_id": job_id, "candidate_job_id": plan["job_id"],
                "status": status}
