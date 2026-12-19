"""Source-attributed FPGA core-metrics failures and reviewed replay admission."""

from __future__ import annotations

import hashlib
import json
import re
from pathlib import Path
from typing import Any, Mapping


class FpgaRepairError(ValueError):
    def __init__(self, code: str, detail: str = "") -> None:
        self.code = code
        super().__init__(f"{code}: {detail}" if detail else code)


_RULES: tuple[tuple[str, str, str | None, re.Pattern[str]], ...] = (
    ("missing_image", "source_owner", "source", re.compile(
        r"(?:readmem[hb]|rom|image).*(?:No such file|not found|failed to open|cannot open)|"
        r"(?:No such file|not found|failed to open|cannot open|can not open).*(?:\.hex|\.mem|\.bin)", re.I)),
    ("missing_model", "target_owner", "target", re.compile(
        r"(?:primitive|device|simulation model).*(?:not found|missing|cannot open)|"
        r"(?:not found|missing).*(?:cells_sim|unisim|simprim)", re.I)),
    ("missing_constraint", "target_owner", "target", re.compile(
        r"(?:constraint|\.lpf|\.xdc).*(?:not found|No such file|cannot open)|"
        r"(?:not found|No such file|cannot open).*(?:\.lpf|\.xdc)", re.I)),
    ("missing_source", "source_owner", "source", re.compile(
        r"(?:ERROR|fatal).*(?:No such file|not found|cannot open).*(?:\.v|\.sv|\.vhd|\.vhdl)|"
        r"(?:\.v|\.sv|\.vhd|\.vhdl).*(?:No such file|not found|cannot open)", re.I)),
    ("frontend_incompatible", "frontend_profile", "target", re.compile(
        r"(?:ERROR|fatal).*(?:unknown command|unsupported syntax|parser error|syntax error|"
        r"unsupported language|unsupported frontend|failed to parse)", re.I)),
    ("latch_rejected", "target_or_design_review", "target", re.compile(
        r"(?:ERROR|fatal).*(?:latch inferred|latches? (?:are )?not (?:supported|allowed)|"
        r"latch policy)", re.I)),
    ("no_fit", "design_result", None, re.compile(
        r"(?:failed|unable) to place|design does not fit|no legal (?:location|placement)", re.I)),
    ("timing_failure", "design_result", None, re.compile(
        r"(?:failed to meet timing|timing (?:constraint|objective) (?:failed|not met)|"
        r"timing closure failed)", re.I)),
    ("resource_exhaustion", "execution_profile", None, re.compile(
        r"out of memory|cannot allocate memory|memory limit exceeded|resource exhausted|"
        r"killed by signal 9", re.I)),
    ("backend_option_rejected", "target_owner", "target", re.compile(
        r"unrecognised option|unrecognized option|unknown option.*nextpnr", re.I)),
    ("backend_crash", "target_owner", None, re.compile(
        r"std::invalid_argument|uncaught exception|terminate called after throwing", re.I)),
    ("synthesis_failure", "design_result", None, re.compile(
        r"(?:ERROR|fatal):|Found [1-9][0-9]* problems in 'check -assert'", re.I)),
)


def _pinned(path: Path, expected: str, label: str) -> bytes:
    if (not isinstance(path, Path) or not path.is_absolute() or path.is_symlink()
            or not path.is_file() or not isinstance(expected, str)
            or re.fullmatch(r"[0-9a-f]{64}", expected) is None):
        raise FpgaRepairError("missing_pinned_evidence", label)
    raw = path.read_bytes()
    if hashlib.sha256(raw).hexdigest() != expected:
        raise FpgaRepairError("changed_evidence", label)
    return raw


def same_metrics_source_for_target_repair(
    original_plan: Mapping[str, Any], candidate_plan: Mapping[str, Any],
) -> bool:
    """Allow target execution defaults to change without changing source selection."""
    old = original_plan.get("input_receipt")
    new = candidate_plan.get("input_receipt")
    if not isinstance(old, Mapping) or not isinstance(new, Mapping):
        return original_plan.get("neutral_digest") == candidate_plan.get("neutral_digest")
    if any(old.get(key) != new.get(key) for key in ("config_sha256", "source_root")):
        return False
    old_job, new_job = old.get("effective_job"), new.get("effective_job")
    old_snapshot, new_snapshot = old.get("source_snapshot"), new.get("source_snapshot")
    if not all(isinstance(value, Mapping) for value in
               (old_job, new_job, old_snapshot, new_snapshot)):
        return False
    if ({key: value for key, value in old_job.items() if key not in {"execution", "provenance"}}
            != {key: value for key, value in new_job.items() if key not in {"execution", "provenance"}}):
        return False
    for job in (old_job, new_job):
        if not isinstance(job.get("provenance"), Mapping):
            return False
    old_prov = {key: value for key, value in old_job["provenance"].items()
                if key != "execution" and not key.startswith("execution.")}
    new_prov = {key: value for key, value in new_job["provenance"].items()
                if key != "execution" and not key.startswith("execution.")}
    return (old_prov == new_prov
            and {key: value for key, value in old_snapshot.items()
                 if key != "effective_job_digest"}
            == {key: value for key, value in new_snapshot.items()
                if key != "effective_job_digest"})


def classify_fpga_failure(
    *, plan_digest: str, source_digest: str, target_digest: str,
    execution_status: str, last_stage: str,
    stdout_path: Path, stdout_sha256: str,
    stderr_path: Path, stderr_sha256: str,
    backend_failed: bool = False,
) -> dict[str, Any]:
    """Keep the first matching raw line from the selected failed stage.

    Stream ordering is not inferred. Stderr is searched first, then stdout;
    the returned stream and line index make this selection reviewable.
    """
    if (not isinstance(backend_failed, bool)
            or execution_status not in {"succeeded", "failed", "timed_out", "unsupported"}
            or last_stage not in {"prelaunch", "frontend", "synth", "place", "route", "report", "process"}
            or any(re.fullmatch(r"[0-9a-f]{64}", value or "") is None
                   for value in (plan_digest, source_digest, target_digest))):
        raise FpgaRepairError("invalid_failure_context")
    streams = (("stderr", _pinned(stderr_path, stderr_sha256, "stderr")),
               ("stdout", _pinned(stdout_path, stdout_sha256, "stdout")))
    if execution_status == "succeeded" and not backend_failed:
        return {"code": "none", "owner": None, "first_failing_stage": None,
                "first_diagnostic": None, "repair_proposal": None,
                "execution_status": execution_status}
    selected: tuple[str, str, str | None, dict[str, Any]] | None = None
    if execution_status == "timed_out":
        selected = ("timeout", "execution_profile", None,
                    {"stream": None, "line_number": None, "line": "wall time exceeded"})
    else:
        for stream, raw in streams:
            for position, line in enumerate(raw.decode("utf-8", "replace").splitlines(), 1):
                for code, owner, change, pattern in _RULES:
                    if pattern.search(line):
                        selected = (code, owner, change,
                                    {"stream": stream, "line_number": position,
                                     "line": line, "sha256": stderr_sha256 if stream == "stderr" else stdout_sha256})
                        break
                if selected:
                    break
            if selected:
                break
    if selected is None:
        code = "unclassified" if backend_failed else (
            "none" if execution_status == "succeeded" else "unclassified")
        return {"code": code, "owner": None, "first_failing_stage": None if code == "none" else last_stage,
                "first_diagnostic": None, "repair_proposal": None,
                "execution_status": execution_status}
    code, owner, change, evidence = selected
    if code == "backend_crash" and any(b"stoi" in raw.lower() for _, raw in streams):
        change = "target"
    proposal = None
    if change is not None:
        proposal = {"kind": "perf-fpga-repair-proposal", "schema_version": "1.0.0",
                    "status": "candidate_only", "failing_plan_digest": plan_digest,
                    "original_source_digest": source_digest,
                    "original_target_digest": target_digest,
                    "change_kind": change, "change_class": code,
                    "owner": owner, "required_review": "single_axis_source_or_target",
                    "evidence": evidence}
    return {"code": code, "owner": owner, "first_failing_stage": last_stage,
            "first_diagnostic": evidence, "repair_proposal": proposal,
            "execution_status": execution_status}


def validate_fpga_replay(
    proposal: Mapping[str, Any], original_plan: Mapping[str, Any],
    *, original_receipt_path: Path, original_receipt_sha256: str,
    reviewed_change: Mapping[str, Any], candidate_plan: Mapping[str, Any],
) -> dict[str, Any]:
    """Admit one reviewed change; the shared service performs the actual run."""
    if (not isinstance(proposal, Mapping)
            or proposal.get("kind") != "perf-fpga-repair-proposal"
            or proposal.get("schema_version") != "1.0.0"
            or proposal.get("status") != "candidate_only"
            or proposal.get("failing_plan_digest") != original_plan.get("plan_digest")
            or proposal.get("original_source_digest") != original_plan.get("neutral_digest")
            or proposal.get("original_target_digest") != original_plan.get("target_digest")
            or original_plan.get("stage") != "fpga_metrics"):
        raise FpgaRepairError("stale_proposal")
    receipt = _pinned(original_receipt_path, original_receipt_sha256, "original_receipt")
    try:
        original = json.loads(receipt)
    except (UnicodeError, ValueError) as exc:
        raise FpgaRepairError("invalid_original_receipt") from exc
    if (not isinstance(original, dict) or original.get("plan_digest") != original_plan["plan_digest"]
            or original.get("job_id") != original_plan.get("job_id")):
        raise FpgaRepairError("invalid_original_receipt")
    required = {"kind", "before_sha256", "after_sha256", "candidate_plan_digest",
                "review_receipt", "review_sha256"}
    if (not isinstance(reviewed_change, Mapping) or set(reviewed_change) != required
            or reviewed_change.get("kind") != proposal.get("change_kind")
            or reviewed_change["kind"] not in {"source", "target"}
            or candidate_plan.get("stage") != "fpga_metrics"
            or candidate_plan.get("plan_digest") != reviewed_change["candidate_plan_digest"]
            or candidate_plan.get("job_id") == original_plan.get("job_id")):
        raise FpgaRepairError("invalid_reviewed_change")
    axis = "neutral_digest" if reviewed_change["kind"] == "source" else "target_digest"
    other = "target_digest" if axis == "neutral_digest" else "neutral_digest"
    same_other = (same_metrics_source_for_target_repair(original_plan, candidate_plan)
                  if reviewed_change["kind"] == "target"
                  else candidate_plan.get(other) == original_plan.get(other))
    if (reviewed_change["before_sha256"] != original_plan.get(axis)
            or reviewed_change["after_sha256"] != candidate_plan.get(axis)
            or not same_other
            or any(re.fullmatch(r"[0-9a-f]{64}", reviewed_change.get(name, "")) is None
                   for name in ("before_sha256", "after_sha256", "review_sha256"))):
        raise FpgaRepairError("multiple_or_unreviewed_changes")
    if not isinstance(reviewed_change["review_receipt"], str):
        raise FpgaRepairError("invalid_review_receipt")
    review_path = Path(reviewed_change["review_receipt"])
    try:
        review = json.loads(_pinned(review_path, reviewed_change["review_sha256"], "review"))
    except (UnicodeError, ValueError) as exc:
        raise FpgaRepairError("invalid_review_receipt") from exc
    if (not isinstance(review, dict) or review.get("kind") != "perf-fpga-reviewed-change"
            or review.get("failing_plan_digest") != original_plan["plan_digest"]
            or review.get("candidate_plan_digest") != candidate_plan["plan_digest"]
            or review.get("change_kind") != reviewed_change["kind"]
            or review.get("before_sha256") != reviewed_change["before_sha256"]
            or review.get("after_sha256") != reviewed_change["after_sha256"]):
        raise FpgaRepairError("invalid_review_receipt")
    state_root = Path(candidate_plan.get("state_root", ""))
    job_id = candidate_plan.get("job_id")
    if (not state_root.is_absolute() or not isinstance(job_id, str)
            or re.fullmatch(r"[0-9a-f]{64}", job_id) is None
            or candidate_plan.get("cwd") != str(state_root / job_id / "scratch")
            or candidate_plan.get("results_dir") != str(state_root / job_id / "results")):
        raise FpgaRepairError("non_disposable_candidate")
    return {"kind": "perf-fpga-replay-admission", "schema_version": "1.0.0",
            "status": "admitted_for_disposable_replay",
            "original_receipt": {"path": str(original_receipt_path),
                                  "sha256": original_receipt_sha256},
            "failing_plan_digest": original_plan["plan_digest"],
            "candidate_plan_digest": candidate_plan["plan_digest"],
            "reviewed_change": dict(reviewed_change)}
