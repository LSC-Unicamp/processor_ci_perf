"""Bounded, backend-neutral Phase 1 result and failure receipts.

Backend-specific parsers supply observations. This module validates their
provenance and claims; a successful process alone is never a measurement.
"""

from __future__ import annotations

import hashlib
import json
import math
import re
from pathlib import Path
from typing import Any, Mapping


_SHA = re.compile(r"[0-9a-f]{64}\Z")
_NAME = re.compile(r"[A-Za-z][A-Za-z0-9_]*\Z")
_UNIT = re.compile(r"[A-Za-z0-9][A-Za-z0-9_/%^.-]*\Z")
_MAX_LOG = 16 * 1024 * 1024
_MAX_REPORT = 32 * 1024 * 1024
_TERMINAL = {"succeeded", "failed", "timed_out", "unsupported"}
_IMPLEMENTED = {"placement", "placed", "routing", "routed", "finish", "bitstream"}
_TIMING = re.compile(r"(?:fmax|frequency|wns|tns|slack|delay|critical_path|achieved_period)(?:_|$)", re.I)
_CONTEXT = ("design_boundary", "target", "corner", "constraint_coverage",
            "activity_source", "memory_model_fidelity", "mapping_provenance")


class ResultError(ValueError):
    def __init__(self, code: str, detail: str):
        self.code = code
        self.detail = detail
        super().__init__(f"{code}: {detail}")


def _sha(raw: bytes) -> str:
    return hashlib.sha256(raw).hexdigest()


def _canonical(value: Any) -> str:
    try:
        raw = json.dumps(value, sort_keys=True, separators=(",", ":"),
                         ensure_ascii=False, allow_nan=False).encode("utf-8")
    except (TypeError, ValueError) as exc:
        raise ResultError("invalid_plan", "noncanonical value") from exc
    return _sha(raw)


def _identity(plan: Mapping[str, Any], execution: Mapping[str, Any]) -> None:
    if (plan.get("kind") != "perf-job-plan" or plan.get("schema_version") != "1.0.0"
            or not isinstance(plan.get("plan_digest"), str)
            or not _SHA.fullmatch(plan["plan_digest"])
            or _canonical({key: value for key, value in plan.items()
                           if key != "plan_digest"}) != plan["plan_digest"]
            or plan.get("stage") not in {"asic", "fpga_metrics", "fpga_hardware"}
            or not isinstance(plan.get("argv"), list)
            or not plan["argv"] or any(not isinstance(arg, str) for arg in plan["argv"])):
        raise ResultError("invalid_plan", "identity or command")
    if (execution.get("kind") != "perf-job-execution"
            or execution.get("schema_version") != "1.0.0"
            or execution.get("job_id") != plan.get("job_id")
            or execution.get("plan_digest") != plan["plan_digest"]
            or execution.get("status") not in _TERMINAL):
        raise ResultError("execution_mismatch", "identity or terminal status")
    code = execution.get("exit_code")
    if code is not None and (type(code) is not int or code < 0):
        raise ResultError("invalid_execution", "exit_code")
    if execution["status"] == "succeeded" and code != 0:
        raise ResultError("contradictory_execution", "successful status requires exit zero")
    if execution["status"] == "failed" and code == 0:
        raise ResultError("contradictory_execution", "failed status with exit zero")


def _read_pinned(record: Any, *, max_bytes: int, name: str) -> tuple[bytes, dict[str, Any]]:
    if (not isinstance(record, Mapping) or not isinstance(record.get("path"), str)
            or not isinstance(record.get("sha256"), str)
            or not _SHA.fullmatch(record["sha256"])):
        raise ResultError("invalid_raw_reference", name)
    path = Path(record["path"])
    if not path.is_absolute() or path.is_symlink() or not path.is_file():
        raise ResultError("missing_raw_evidence", name)
    try:
        size = path.stat().st_size
        if size > max_bytes:
            raise ResultError("raw_evidence_too_large", name)
        raw = path.read_bytes()
    except OSError as exc:
        raise ResultError("unreadable_raw_evidence", name) from exc
    if len(raw) != size or _sha(raw) != record["sha256"]:
        raise ResultError("raw_evidence_changed", name)
    return raw, {"path": str(path), "sha256": record["sha256"], "bytes": size}


def _report(execution: Mapping[str, Any], path: Path | None) -> tuple[bytes | None, dict[str, Any] | None]:
    if path is None:
        return None, None
    try:
        given = path.resolve(strict=True)
    except OSError as exc:
        raise ResultError("missing_raw_evidence", "report") from exc
    artifacts = execution.get("artifacts", [])
    if not isinstance(artifacts, list):
        raise ResultError("invalid_artifacts", "artifacts")
    matches = [item for item in artifacts if isinstance(item, Mapping)
               and item.get("path") == str(given)]
    if len(matches) != 1:
        raise ResultError("unbound_raw_report", str(given))
    raw, receipt = _read_pinned(matches[0], max_bytes=_MAX_REPORT, name="report")
    return raw, receipt


_FAILURES = (
    (re.compile(r"(?:cannot|can't|could not)\s+(?:open|find|read)\s+(?:source|file|include)|missing\s+(?:module|package)|unknown\s+module|duplicate\s+(?:module|definition)", re.I),
     "source_closure", "Discover", "new_neutral_source_review"),
    (re.compile(r"(?:syntax|parse|elaboration)\s+error|unsupported\s+(?:construct|syntax)|cannot\s+synthesize", re.I),
     "frontend", "Perf", "same_stage_frontend_replay"),
    (re.compile(r"missing\s+(?:macro|liberty|constraint)|unconstrained\s+(?:clock|path)|placement\s+failed|routing\s+failed|timing\s+failed", re.I),
     "target_or_physical", "Perf", "review_target_profile_and_replay"),
    (re.compile(r"out of memory|memory limit|resource exhausted|no space left|disk quota|timed?\s*out", re.I),
     "resource", "execution_profile", "bounded_resource_replay"),
    (re.compile(r"command not found|cannot load plugin|missing executable|permission denied|docker daemon", re.I),
     "environment", "execution_profile", "environment_preflight_replay"),
    (re.compile(r"(?:undriven|multiple drivers|port mismatch|width mismatch).*?(?:wrapper|controller)|wrapper.*?(?:undriven|port mismatch)", re.I),
     "integration", "Wrapper", "wrapper_behavior_review"),
)


def classify_failure(plan: Mapping[str, Any], execution: Mapping[str, Any], *,
                     stdout: bytes, stderr: bytes) -> dict[str, Any]:
    """Classify one exact failed command and its saved logs; propose no edits."""
    _identity(plan, execution)
    for name, raw in (("stdout", stdout), ("stderr", stderr)):
        ref = execution.get(name)
        if (not isinstance(raw, bytes) or not isinstance(ref, Mapping)
                or ref.get("sha256") != _sha(raw)):
            raise ResultError("raw_evidence_changed", name)
    if execution["status"] == "succeeded":
        return {"code": None, "owner": None, "first_match": None,
                "repair_proposal": None}
    if execution["status"] == "unsupported":
        return {"code": "unsupported", "owner": None, "first_match": None,
                "repair_proposal": None}
    for stream_name, raw in (("stderr", stderr), ("stdout", stdout)):
        for line_number, line in enumerate(raw.decode("utf-8", "replace").splitlines(), 1):
            for pattern, code, owner, gate in _FAILURES:
                if pattern.search(line):
                    finding = {"stream": stream_name, "line": line_number,
                               "text": line[:1000], "log_sha256": _sha(raw)}
                    return {"code": code, "owner": owner,
                            "first_match": finding,
                            "repair_proposal": {
                                "status": "candidate_only", "owner": owner,
                                "original_plan_digest": plan["plan_digest"],
                                "original_input_digest": plan.get("neutral_digest"),
                                "stage": plan["stage"], "argv": list(plan["argv"]),
                                "evidence": finding, "required_replay_gate": gate}}
    if execution["status"] == "timed_out":
        return {"code": "resource", "owner": "execution_profile", "first_match": None,
                "repair_proposal": {"status": "candidate_only",
                                    "owner": "execution_profile",
                                    "original_plan_digest": plan["plan_digest"],
                                    "original_input_digest": plan.get("neutral_digest"),
                                    "stage": plan["stage"], "argv": list(plan["argv"]),
                                    "evidence": {"status": "timed_out"},
                                    "required_replay_gate": "bounded_resource_replay"}}
    return {"code": "unclassified", "owner": None, "first_match": None,
            "repair_proposal": None}


def _metrics(observations: Mapping[str, Any] | None, *, raw_report: bytes | None,
             plan: Mapping[str, Any], execution: Mapping[str, Any]) -> tuple[dict[str, Any], list[str]]:
    if observations is None:
        return {}, ["no_backend_observations"]
    if not isinstance(observations, Mapping):
        raise ResultError("invalid_observations", "type")
    supplied = observations.get("metrics", {})
    if not isinstance(supplied, Mapping):
        raise ResultError("invalid_observations", "metrics")
    reasons: list[str] = []
    if not supplied:
        reasons.append("empty_measurements")
    raw_sha = _sha(raw_report) if raw_report else None
    if raw_sha is None or observations.get("raw_report_sha256") != raw_sha:
        return {}, [*reasons, "unbound_or_changed_report"]
    if observations.get("report_complete") is not True:
        return {}, [*reasons, "incomplete_report"]
    parsed: Any = None
    if observations.get("report_format") == "json":
        try:
            parsed = json.loads(raw_report)
        except (ValueError, UnicodeDecodeError):
            return {}, [*reasons, "malformed_report"]
        if not isinstance(parsed, (dict, list)) or not parsed:
            return {}, [*reasons, "empty_report"]
    artifacts = execution.get("artifacts", [])
    artifact_hashes = {entry.get("sha256") for entry in artifacts
                       if isinstance(entry, Mapping)} if isinstance(artifacts, list) else set()
    metrics: dict[str, Any] = {}
    for name, record in supplied.items():
        if not isinstance(name, str) or not _NAME.fullmatch(name):
            reasons.append("invalid_metric_name")
            continue
        if not isinstance(record, Mapping):
            reasons.append(f"invalid_metric:{name}")
            continue
        value, unit = record.get("value"), record.get("unit")
        if (type(value) not in (int, float) or not math.isfinite(value)
                or value < 0 or not isinstance(unit, str) or not _UNIT.fullmatch(unit)
                or record.get("report_sha256") != raw_sha):
            reasons.append(f"invalid_metric:{name}")
            continue
        if isinstance(parsed, Mapping) and name in parsed and parsed[name] != value:
            reasons.append(f"contradictory_metric:{name}")
            continue
        if _TIMING.match(name):
            context = observations.get("context", {})
            clock = plan.get("clock")
            implementation_hash = context.get("implementation_evidence_sha256") if isinstance(context, Mapping) else None
            if (not isinstance(clock, Mapping) or not clock.get("port")
                    or type(clock.get("period_ns")) not in (int, float)
                    or not math.isfinite(clock["period_ns"]) or clock["period_ns"] <= 0
                    or not isinstance(context, Mapping)
                    or context.get("clock_bound") is not True
                    or context.get("implementation_stage") not in _IMPLEMENTED
                    or implementation_hash not in artifact_hashes):
                reasons.append("timing_unqualified")
                continue
        metrics[name] = {"value": value, "unit": unit, "report_sha256": raw_sha}
    return metrics, list(dict.fromkeys(reasons))


def normalize_result(plan: Mapping[str, Any], execution: Mapping[str, Any], *,
                     observations: Mapping[str, Any] | None = None,
                     raw_report_path: Path | None = None) -> dict[str, Any]:
    """Bind backend observations to one terminal job without inferring success."""
    _identity(plan, execution)
    stdout, stdout_ref = _read_pinned(execution.get("stdout"), max_bytes=_MAX_LOG, name="stdout")
    stderr, stderr_ref = _read_pinned(execution.get("stderr"), max_bytes=_MAX_LOG, name="stderr")
    report, report_ref = _report(execution, raw_report_path)
    metrics, reasons = _metrics(observations, raw_report=report,
                                plan=plan, execution=execution)
    expected = plan.get("expected_metrics", [])
    if not isinstance(expected, list) or any(not isinstance(x, str) or not _NAME.fullmatch(x)
                                             for x in expected) or len(expected) != len(set(expected)):
        raise ResultError("invalid_plan", "expected_metrics")
    missing = [name for name in expected if name not in metrics]
    if missing:
        reasons.append("missing_expected_metrics:" + ",".join(missing))
    if execution["status"] == "unsupported":
        status = "unsupported"
    elif execution["status"] != "succeeded":
        status = "failed"
    elif (expected and not missing and not reasons
          and isinstance(observations, Mapping)
          and isinstance(observations.get("context"), Mapping)
          and observations["context"].get("implementation_stage") in _IMPLEMENTED):
        status = "measured"
    else:
        status = "partial"
    observed_context = observations.get("context", {}) if isinstance(observations, Mapping) else {}
    if not isinstance(observed_context, Mapping):
        raise ResultError("invalid_observations", "context")
    context = {key: observed_context.get(key) for key in _CONTEXT}
    measurement_stage = observed_context.get("implementation_stage")
    if not isinstance(measurement_stage, str):
        measurement_stage = None
    context.update({"clock": plan.get("clock"), "clock_bound": observed_context.get("clock_bound"),
                    "implementation_stage": measurement_stage,
                    "frontend": plan.get("frontend"),
                    "neutral_digest": plan.get("neutral_digest"),
                    "target_digest": plan.get("target_digest")})
    diagnosis = classify_failure(plan, execution, stdout=stdout, stderr=stderr)
    artifact_refs = execution.get("artifacts", [])
    if (not isinstance(artifact_refs, list)
            or any(not isinstance(item, Mapping) or not isinstance(item.get("path"), str)
                   or not isinstance(item.get("sha256"), str)
                   or not _SHA.fullmatch(item["sha256"]) for item in artifact_refs)):
        raise ResultError("invalid_artifacts", "artifact references")
    return {"kind": "perf-job-result", "schema_version": "1.0.0",
            "job_id": plan["job_id"], "plan_digest": plan["plan_digest"],
            "stage": plan["stage"], "status": status,
            "execution_status": execution["status"],
            "last_stage": measurement_stage or execution.get("last_stage"),
            "execution_stage": execution.get("last_stage"),
            "metrics": metrics, "validity_reasons": list(dict.fromkeys(reasons)),
            "context": context,
            "raw": {"stdout": stdout_ref, "stderr": stderr_ref,
                    "report": report_ref, "artifacts": [dict(item) for item in artifact_refs]},
            "diagnosis": {key: value for key, value in diagnosis.items()
                          if key != "repair_proposal"},
            "repair_proposal": diagnosis["repair_proposal"]}
