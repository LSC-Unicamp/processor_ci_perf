"""Selected board-build service over the shared isolated Perf runner.

Only a successful synthesis, placement, route and pack may publish a
bitstream receipt. A source-only or partial job has no loadable artifact.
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
from core.jobs.service import Phase1Service, Phase1ServiceError


def _sha(raw: bytes) -> str:
    return hashlib.sha256(raw).hexdigest()


def _axis_digest(plan: Mapping[str, Any], axis: str) -> str:
    """Bind neutral/target identity to the exact staged files for that axis."""
    if axis not in {"source", "target"}:
        raise Phase1ServiceError("invalid_hardware_axis", axis)
    base = plan["neutral_digest" if axis == "source" else "target_digest"]
    if axis == "source":
        receipt = plan.get("input_receipt")
        if isinstance(receipt, Mapping):
            job = receipt.get("effective_job")
            snapshot = receipt.get("source_snapshot")
            if isinstance(job, Mapping) and isinstance(snapshot, Mapping):
                provenance = job.get("provenance")
                if not isinstance(provenance, Mapping):
                    raise Phase1ServiceError("invalid_hardware_source_provenance", "source")
                source_identity = {
                    "config_sha256": receipt.get("config_sha256"),
                    "source_root": receipt.get("source_root"),
                    "effective_job": {key: value for key, value in job.items()
                                      if key not in {"execution", "provenance"}},
                    "provenance": {key: value for key, value in provenance.items()
                                   if key != "execution" and not key.startswith("execution.")},
                    "source_snapshot": {key: value for key, value in snapshot.items()
                                        if key not in {"effective_job_digest", "target_assets"}},
                }
                base = _sha(json.dumps(source_identity, sort_keys=True,
                                       separators=(",", ":"), allow_nan=False).encode())
    staged = plan.get("staged_inputs", [])
    if not isinstance(staged, list):
        raise Phase1ServiceError("invalid_hardware_staging", axis)
    if any(not isinstance(item, Mapping) or
           not isinstance(item.get("scratch_path"), str)
           for item in staged):
        raise Phase1ServiceError("invalid_hardware_staging", axis)
    selected = [item for item in staged if item["scratch_path"].startswith("target/")
                == (axis == "target")]
    raw = json.dumps({"base_digest": base, "staged_inputs": selected},
                     sort_keys=True, separators=(",", ":"), allow_nan=False).encode()
    return _sha(raw)


def _pinned(path: Path, expected: str, label: str) -> bytes:
    if (not path.is_absolute() or path.is_symlink() or not path.is_file()
            or re.fullmatch(r"[0-9a-f]{64}", expected or "") is None):
        raise Phase1ServiceError("missing_hardware_evidence", label)
    raw = path.read_bytes()
    if _sha(raw) != expected:
        raise Phase1ServiceError("changed_hardware_evidence", label)
    return raw


def _artifact(plan: Mapping[str, Any], execution: Mapping[str, Any],
              name: str) -> tuple[Path, str] | None:
    if name not in plan.get("expected_outputs", []):
        raise Phase1ServiceError("unbound_hardware_artifact", name)
    path = Path(plan["results_dir"]) / name
    rows = [item for item in execution.get("artifacts", [])
            if isinstance(item, Mapping) and item.get("path") == str(path)]
    if not rows:
        return None
    if len(rows) != 1 or not isinstance(rows[0].get("sha256"), str):
        raise Phase1ServiceError("ambiguous_hardware_artifact", name)
    digest = rows[0]["sha256"]
    _pinned(path, digest, name)
    return path, digest


def _commands(raw: bytes) -> list[list[str]]:
    lines = re.sub(rb"\x1b\[[0-9;]*m", b"", raw).decode("utf-8", "replace").splitlines()
    return [shlex.split(line.split("Running command:", 1)[1].strip())
            for line in lines if "Running command:" in line]


def _save(root: Path, job_id: str, name: str, value: Mapping[str, Any]) -> tuple[Path, str]:
    directory = root / job_id
    if directory.is_symlink() or not directory.is_dir():
        raise Phase1ServiceError("invalid_hardware_state", job_id)
    target = directory / name
    if target.is_symlink():
        raise Phase1ServiceError("invalid_hardware_state", name)
    raw = (json.dumps(value, sort_keys=True, indent=2, allow_nan=False) + "\n").encode()
    temporary = directory / f".{name}.{os.getpid()}.{uuid.uuid4().hex}.tmp"
    try:
        with temporary.open("xb") as stream:
            stream.write(raw)
            stream.flush()
            os.fsync(stream.fileno())
        os.replace(temporary, target)
    finally:
        temporary.unlink(missing_ok=True)
    return target, _sha(raw)


def normalize_hardware_build(plan: Mapping[str, Any], execution: Mapping[str, Any],
                             inspection: Mapping[str, Any], *,
                             execution_receipt_sha256: str) -> dict[str, Any]:
    """Admit a bitstream only from pinned complete backend evidence."""
    if (plan.get("stage") != "fpga_hardware" or plan.get("kind") != "perf-job-plan"
            or execution.get("kind") != "perf-job-execution"
            or execution.get("plan_digest") != plan.get("plan_digest")
            or inspection.get("status") != "supported"
            or inspection.get("plan_digest") != plan.get("plan_digest")):
        raise Phase1ServiceError("hardware_identity_mismatch", str(plan.get("job_id")))
    if re.fullmatch(r"[0-9a-f]{64}", execution_receipt_sha256 or "") is None:
        raise Phase1ServiceError("invalid_hardware_execution_receipt", str(plan.get("job_id")))
    records = {name: _artifact(plan, execution, name) for name in (
        "processor_ci_defines.vh", "reports/colorlight_i9_flow.json",
        "reports/colorlight_i9_synthesis.log", "reports/colorlight_i9_place_route.json",
        "reports/colorlight_i9_report.csv", "build/colorlight_i9.synth.json",
        "build/colorlight_i9.config", "colorlight_i9.bit")}
    stdout = execution.get("stdout", {})
    stderr = execution.get("stderr", {})
    out = _pinned(Path(stdout["path"]), stdout["sha256"], "stdout")
    err = _pinned(Path(stderr["path"]), stderr["sha256"], "stderr")
    commands = _commands(out)
    tool_files = {item["role"]: item for item in inspection.get("tool_files", [])}
    selected_flow = None
    flow = records["reports/colorlight_i9_flow.json"]
    if flow is not None:
        try:
            parsed = json.loads(flow[0].read_bytes())
        except ValueError as exc:
            raise Phase1ServiceError("invalid_hardware_flow", str(flow[0])) from exc
        attempts = parsed.get("attempts") if isinstance(parsed, dict) else None
        selected_flow = parsed.get("selected") if isinstance(parsed, dict) else None
        if (not isinstance(attempts, list) or not attempts
                or parsed.get("requested_frontend") != "yosys"
                or (selected_flow is None and
                    (execution.get("status") != "failed"
                     or any(not isinstance(item, dict)
                            or item.get("return_code") == 0
                            or item.get("executable") != tool_files.get("yosys", {}).get("path")
                            for item in attempts)))
                or (selected_flow is not None and
                    (not isinstance(selected_flow, dict)
                     or selected_flow.get("executable") != tool_files.get("yosys", {}).get("path")
                     or selected_flow.get("mapping") not in {"abc9", "abc"}
                     or selected_flow.get("parser") not in {"read_verilog_sv", "read_verilog_2005"}
                     or not any(item.get("return_code") == 0 and
                                all(item.get(key) == selected_flow.get(key)
                                    for key in ("parser", "mapping", "executable", "script"))
                                for item in attempts if isinstance(item, dict))))):
            raise Phase1ServiceError("unbound_hardware_flow", str(flow[0]))
    names = {role: [command for command in commands if command and
                    command[0] == item["path"]]
             for role, item in tool_files.items()}
    expected_lpf = str(Path(plan["cwd"]) / "target/colorlight_i9.lpf")
    nextpnr = names.get("nextpnr-ecp5", [])
    packer = names.get("ecppack", [])
    yosys = names.get("yosys", [])
    nextpnr_ok = (nextpnr == [[
        tool_files.get("nextpnr-ecp5", {}).get("path"),
        "--json", "build/colorlight_i9.synth.json",
        "--lpf", expected_lpf, "--45k", "--package", "CABGA381",
        "--speed", "6", "--lpf-allow-unconstrained",
        "--report", "reports/colorlight_i9_place_route.json",
        "--textcfg", "build/colorlight_i9.config",
    ]])
    packer_ok = (len(packer) == 1 and packer[0][1:] == [
        "--compress", "--input", "build/colorlight_i9.config",
        "--bit", "colorlight_i9.bit"])
    synth = (len(yosys) >= 1 and selected_flow is not None
             and yosys[-1] == [tool_files.get("yosys", {}).get("path"),
                                "-l", "reports/colorlight_i9_synthesis.log",
                                "-c", selected_flow["script"]]
             and records["reports/colorlight_i9_synthesis.log"] is not None
             and records["build/colorlight_i9.synth.json"] is not None)
    routed = b"Routing complete." in err
    implemented = (synth and nextpnr_ok and routed
                   and records["reports/colorlight_i9_place_route.json"] is not None
                   and records["build/colorlight_i9.config"] is not None)
    packed = (implemented and packer_ok and records["colorlight_i9.bit"] is not None
              and records["colorlight_i9.bit"][0].stat().st_size > 0
              and execution.get("status") == "succeeded" and execution.get("exit_code") == 0)
    stages = {"synthesis": "complete" if synth else "unavailable",
              "place": "complete" if implemented else "unavailable",
              "route": "complete" if implemented else "unavailable",
              "pack": "complete" if packed else "unavailable"}
    artifact = None
    if packed:
        bit = records["colorlight_i9.bit"]
        artifact = {
            "kind": "perf-fpga-hardware-artifact", "schema_version": "1.0.0",
            "status": "succeeded", "build_id": plan["job_id"],
            "bitstream_path": str(bit[0]), "bitstream_sha256": bit[1],
            "board_id": "colorlight_i9", "variant": "hardware",
            "config_key": plan["input_receipt"]["effective_job"]["config_key"],
            "source_digest": plan["neutral_digest"],
            "target_digest": plan["target_digest"],
            "plan_digest": plan["plan_digest"],
            "execution_receipt_sha256": execution_receipt_sha256,
            "source_and_asset_pins": list(plan.get("staged_inputs", [])),
        }
    return {
        "kind": "perf-fpga-hardware-result", "schema_version": "1.0.0",
        "build_id": plan["job_id"], "plan_digest": plan["plan_digest"],
        "source_digest": plan["neutral_digest"], "target_digest": plan["target_digest"],
        "execution_status": execution.get("status"),
        "measurement_status": "qualified_build" if packed else "partial_or_failed",
        "stages": stages,
        "frontend": ({**selected_flow,
                      "tool_version": tool_files["yosys"].get("version")}
                     if selected_flow is not None else None),
        "fallback_reason": ("first_mapping_attempt_failed"
                            if flow and len(parsed["attempts"]) > 1 else None),
        "frontend_attempts": parsed["attempts"] if flow else [],
        "actual_commands": commands,
        "raw_stdout_sha256": stdout["sha256"],
        "raw_stderr_sha256": stderr["sha256"],
        "execution_receipt_sha256": execution_receipt_sha256,
        "artifact": artifact,
    }


class FpgaHardwareService(Phase1Service):
    """Inspect, plan, execute and retrieve one explicitly selected board build."""

    def inspect_hardware_job(self, target_id: str) -> dict[str, Any]:
        from core.backends.fpga.hardware_inspect import inspect_picorv32_hardware
        from core.backends.fpga.hardware_probe_inspect import inspect_vexriscv_hardware_probe

        record = self._selection("fpga_hardware", target_id)
        inputs = self._resolve_inputs("fpga_hardware", target_id)
        plan = self.plan_job("fpga_hardware", target_id)
        if target_id == "vexriscv-colorlight-i9-hardware-probe-v1":
            return inspect_vexriscv_hardware_probe(record, inputs, plan)
        return inspect_picorv32_hardware(record, inputs, plan)

    def plan_hardware(self, target_id: str) -> dict[str, Any]:
        inspection = self.inspect_hardware_job(target_id)
        if inspection.get("status") != "supported":
            raise Phase1ServiceError("unsupported_hardware_target", inspection.get("reason", target_id))
        plan = self.plan_job("fpga_hardware", target_id)
        if inspection.get("plan_digest") != plan["plan_digest"]:
            raise Phase1ServiceError("hardware_inspection_plan_changed", target_id)
        return {"inspection": inspection, "plan": plan}

    def start_hardware_job(self, target_id: str) -> dict[str, Any]:
        selection = self.plan_hardware(target_id)
        return start_planned_job(selection["plan"], prelaunch_receipts={
            "hardware_inspection.json": selection["inspection"]})

    def status_hardware(self, job_id: str) -> dict[str, Any]:
        state = self.get_job(job_id)
        if state.get("plan", {}).get("stage") != "fpga_hardware":
            raise Phase1ServiceError("not_hardware_job", job_id)
        return state

    def get_hardware_result(self, job_id: str) -> dict[str, Any]:
        state = self.status_hardware(job_id)
        plan, execution = state.get("plan"), state.get("receipt")
        if not isinstance(plan, Mapping) or not isinstance(execution, Mapping):
            raise Phase1ServiceError("hardware_job_not_terminal", job_id)
        inspection_path = self._state_root / job_id / "hardware_inspection.json"
        try:
            inspection = json.loads(inspection_path.read_text(encoding="utf-8"))
        except (OSError, ValueError) as exc:
            raise Phase1ServiceError("missing_hardware_inspection", job_id) from exc
        target_id = plan["input_receipt"]["target_profile"]["target_id"]
        if inspection != self.inspect_hardware_job(target_id):
            raise Phase1ServiceError("hardware_inspection_changed", job_id)
        receipt_path = self._state_root / job_id / "receipt.json"
        raw = receipt_path.read_bytes()
        if json.loads(raw) != dict(execution):
            raise Phase1ServiceError("hardware_execution_changed", job_id)
        result = normalize_hardware_build(
            plan, execution, inspection, execution_receipt_sha256=_sha(raw))
        if result["artifact"] is not None:
            receipt, digest = _save(self._state_root, job_id, "hardware_artifact.json",
                                    result["artifact"])
            result["artifact_receipt"] = {"path": str(receipt), "sha256": digest}
        else:
            result["artifact_receipt"] = None
        _save(self._state_root, job_id, "hardware_result.json", result)
        return result

    def classify_hardware_job(self, job_id: str) -> dict[str, Any]:
        """Bind one build failure to its terminal receipt and pinned raw logs."""
        from core.backends.fpga.hardware_repair import classify_hardware_failure

        result = self.get_hardware_result(job_id)
        state = self.status_hardware(job_id)
        plan, execution = state["plan"], state["receipt"]
        receipt_path = self._state_root / job_id / "receipt.json"
        if receipt_path.is_symlink() or not receipt_path.is_file():
            raise Phase1ServiceError("missing_hardware_execution", job_id)
        receipt_raw = receipt_path.read_bytes()
        if json.loads(receipt_raw) != dict(execution):
            raise Phase1ServiceError("hardware_execution_changed", job_id)
        streams = {}
        for name in ("stderr", "stdout"):
            item = execution.get(name)
            if not isinstance(item, Mapping):
                raise Phase1ServiceError("missing_hardware_log", name)
            streams[name] = _pinned(Path(item["path"]), item["sha256"], name)
        identity = {
            "kind": "perf-fpga-hardware-boundary", "schema_version": "1.0.0",
            "build_id": job_id, "plan_digest": plan["plan_digest"],
            "source_digest": _axis_digest(plan, "source"),
            "target_digest": _axis_digest(plan, "target"),
            "hardware_digest": (result["artifact"]["bitstream_sha256"]
                                if result["artifact"] is not None else None),
            "board_id": "colorlight_i9", "variant": "hardware",
            "execution_receipt_sha256": _sha(receipt_raw),
            "stdout_sha256": execution["stdout"]["sha256"],
            "stderr_sha256": execution["stderr"]["sha256"],
        }
        identity_path, identity_sha = _save(self._state_root, job_id,
                                            "hardware_boundary.json", identity)
        if result["measurement_status"] == "qualified_build":
            return {"status": "no_failure", "boundary_receipt_path": str(identity_path),
                    "boundary_receipt_sha256": identity_sha,
                    "repair_proposal": None}
        first_stage = next((name for name in ("synthesis", "place", "route", "pack")
                            if result["stages"][name] != "complete"), "pack")
        code = "build_stage_failure"
        diagnostic = None
        for stream_name in ("stderr", "stdout"):
            for line in streams[stream_name].decode("utf-8", "replace").splitlines():
                if re.search(r"\b(ERROR|FATAL|failed|timed out|unrecognised option|unrecognized option)\b",
                             line, re.I):
                    diagnostic = {"text": line[:1000],
                                  "sha256": execution[stream_name]["sha256"]}
                    break
            if diagnostic is not None:
                break
        if (first_stage == "place" and diagnostic is not None
                and "unrecognised option '--processorci-hardware-repair-probe-invalid'"
                in diagnostic["text"]):
            code = "backend_option_rejected"
        target_id = plan["input_receipt"]["target_profile"]["target_id"]
        reviewed = self._selection("fpga_hardware", target_id).get("hardware_failure_review")
        if reviewed is not None:
            if (not isinstance(reviewed, Mapping) or reviewed.get("build_id") != job_id
                    or reviewed.get("execution_receipt_sha256") != _sha(receipt_raw)
                    or reviewed.get("code") not in {"bad_wrapper_binding", "build_stage_failure"}
                    or reviewed.get("stage") != first_stage
                    or reviewed.get("diagnostic") != diagnostic):
                raise Phase1ServiceError("unreviewed_hardware_failure", job_id)
            code = reviewed["code"]
        classification = classify_hardware_failure(
            code=code, stage=first_stage,
            plan_digest=plan["plan_digest"],
            source_digest=identity["source_digest"],
            target_digest=identity["target_digest"],
            hardware_digest=identity["hardware_digest"],
            original_receipt_sha256=identity_sha, diagnostic=diagnostic)
        classified = {**classification, "status": "classified",
                      "boundary_receipt_path": str(identity_path),
                      "boundary_receipt_sha256": identity_sha,
                      "execution_receipt_sha256": _sha(receipt_raw)}
        _save(self._state_root, job_id, "hardware_classification.json", classified)
        return classified

    def replay_hardware_job(self, job_id: str, target_id: str, *,
                            candidate_catalog: str | Path | None = None) -> dict[str, Any]:
        """Start one catalogued, reviewed source or target correction in new scratch."""
        from core.backends.fpga.hardware_repair import validate_hardware_replay

        classification = self.classify_hardware_job(job_id)
        proposal = classification.get("repair_proposal")
        if not isinstance(proposal, Mapping):
            raise Phase1ServiceError("no_hardware_repair_proposal", job_id)
        candidate_service = (self if candidate_catalog is None else
                             type(self).from_file(candidate_catalog))
        if candidate_service._state_root != self._state_root:
            raise Phase1ServiceError("hardware_replay_state_mismatch", target_id)
        record = candidate_service._selection("fpga_hardware", target_id)
        if record.get("replay_of") != job_id:
            raise Phase1ServiceError("unreviewed_hardware_replay", target_id)
        reviewed_path = record.get("replay_review_receipt")
        reviewed_sha = record.get("replay_review_receipt_sha256")
        if not isinstance(reviewed_path, str) or not isinstance(reviewed_sha, str):
            raise Phase1ServiceError("missing_hardware_replay_review", target_id)
        selection = candidate_service.plan_hardware(target_id)
        plan = selection["plan"]
        original = self.status_hardware(job_id)["plan"]
        if (plan["job_id"] == job_id
                or plan["input_receipt"]["target_profile"].get("platform") != "colorlight_i9"
                or original["input_receipt"]["target_profile"].get("platform") != "colorlight_i9"):
            raise Phase1ServiceError("hardware_replay_identity_changed", target_id)
        candidate = {
            "build_id": plan["job_id"], "plan_digest": plan["plan_digest"],
            "source_digest": _axis_digest(plan, "source"),
            "target_digest": _axis_digest(plan, "target"),
            "hardware_digest": None,
            "board_id": "colorlight_i9", "variant": "hardware",
            "scratch_dir": plan["cwd"],
        }
        admission = validate_hardware_replay(
            proposal,
            original_receipt_path=Path(classification["boundary_receipt_path"]),
            original_receipt_sha256=classification["boundary_receipt_sha256"],
            review_receipt_path=Path(reviewed_path),
            review_receipt_sha256=reviewed_sha, candidate=candidate)
        status = start_planned_job(plan, prelaunch_receipts={
            "hardware_inspection.json": selection["inspection"],
            "hardware_replay_admission.json": admission})
        return {"original_job_id": job_id, "candidate_job_id": plan["job_id"],
                "admission": admission, "status": status}
