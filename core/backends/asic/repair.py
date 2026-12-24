"""ASIC-specific diagnosis and bounded, reviewable replay proposals.

The first matching diagnostic is retained with its raw-log hash. A proposal
does not change the job, target profile or prepared source tree.
"""

from __future__ import annotations

import hashlib
import json
import re
from pathlib import Path
from typing import Any, Mapping


class AsicRepairError(ValueError):
    def __init__(self, code: str, detail: str):
        self.code = code
        self.detail = detail
        super().__init__(f"{code}: {detail}")


_RULES: tuple[tuple[re.Pattern[str], str, str, str], ...] = (
    (re.compile(r"(?:can\s*not|cannot|failed to)\s+open\s+file.*(?:\$(?:readmemh|readmemb)|\.hex\b)|\$(?:readmemh|readmemb).*?(?:missing|not found|no such file)", re.I),
     "readmem_image", "Perf", "stage_pinned_image_and_replay"),
    (re.compile(r"(?:unknown macro or compiler directive|duplicate definition of .*_pkg|top-level module .*unconnected interface port)", re.I),
     "frontend_profile", "Perf", "review_compilation_unit_and_source_profile"),
    (re.compile(r"['\"]/source/.*?['\"]:\s+No such file or directory", re.I),
     "filelist_encoding", "Perf", "quote_filelist_path_and_replay"),
    (re.compile(r"(?:cannot|can not|could not|failed to)\s+(?:open|read|find)\s+(?:source|file|include)|unknown\s+module|missing\s+(?:module|package)|duplicate\s+(?:module|definition)", re.I),
     "source_closure", "Discover", "publish_and_replay_neutral_source"),
    (re.compile(r"(?:syntax|parse|elaboration)\s+error|unsupported\s+(?:syntax|construct)|cannot\s+synthesize|(?:non-)?blocking assignment.*not supported after previous (?:non-)?blocking assignment|non-blocking assignments unsupported in design initialization|internal frontend error|unsynthesizable timing control", re.I),
     "frontend", "Perf", "same_stage_frontend_replay"),
    (re.compile(r"(?:memory|mem)\s+(?:size|bit|cell|array).*?(?:limit|exceed|too large)|(?:limit|exceed).*?(?:memory size|memory bits)|memory_map.*?(?:failed|limit)", re.I),
     "memory_size_limit", "Perf", "memory_organization_review"),
    (re.compile(r"(?:missing|no|cannot find).*?(?:macro|memory view)|(?:macro|memory).*?(?:unbound|not bound|blackbox|black box|missing.*(?:liberty|lef))|LEF master.*(?:not found|missing)|Liberty cell.*has no LEF master", re.I),
     "missing_macro_binding", "Perf", "macro_binding_and_memdiag_replay"),
    (re.compile(r"(?:pdn|power grid|power strap|power ring).*?(?:error|fail|violation|missing)|(?:error|fail).*?(?:pdn|power grid)", re.I),
     "pdn", "Perf", "target_power_grid_review"),
    (re.compile(r"(?:floorplan|die area|core area|placement density).*?(?:error|fail|invalid|overflow)|(?:error|fail).*?(?:floorplan|die area|core area)", re.I),
     "floorplan", "Perf", "target_floorplan_review"),
    (re.compile(r"(?:cts|clock tree|route|routing|drc).*?(?:error|fail|violation|congestion)|(?:error|fail).*?(?:cts|clock tree|route|routing)", re.I),
     "cts_or_route", "Perf", "physical_stage_replay"),
    (re.compile(r"(?:out of memory|memory limit exceeded|resource exhausted|no space left|disk quota|timed? out|killed by signal)", re.I),
     "resource", "execution_profile", "bounded_resource_replay"),
    (re.compile(r"(?:toolchain path is not set|command not found|missing executable|cannot load plugin|permission denied|docker daemon)", re.I),
     "environment", "execution_profile", "environment_preflight_replay"),
    (re.compile(r"(?:undriven|multiple drivers|port mismatch|width mismatch).*?(?:wrapper|controller)|wrapper.*?(?:undriven|port mismatch)", re.I),
     "integration", "Wrapper", "wrapper_behavior_review"),
)

_CHANGE_KIND = {"source_closure": "source", "integration": "source",
                "readmem_image": "target", "filelist_encoding": "target",
                "frontend_profile": "target", "frontend": "target",
                "memory_size_limit": "memory",
                "missing_macro_binding": "memory", "pdn": "target",
                "floorplan": "target", "cts_or_route": "target",
                "resource": "target", "environment": "target"}


def classify_asic_failure(*, plan_digest: str, input_digest: str,
                          argv: list[str], last_stage: str,
                          stdout: bytes, stderr: bytes,
                          execution_status: str,
                          saved_logs: Mapping[str, bytes] | None = None) -> dict[str, Any]:
    """Return the first classified line from one exact failed ASIC command."""
    if (not isinstance(plan_digest, str) or not re.fullmatch(r"[0-9a-f]{64}", plan_digest)
            or not isinstance(input_digest, str) or not re.fullmatch(r"[0-9a-f]{64}", input_digest)
            or not isinstance(argv, list) or not argv
            or any(not isinstance(x, str) or not x for x in argv)
            or not isinstance(last_stage, str) or not last_stage
            or type(stdout) is not bytes or type(stderr) is not bytes
            or execution_status not in {"succeeded", "failed", "timed_out", "unsupported"}):
        raise AsicRepairError("invalid_evidence", "plan, command or log")
    if execution_status == "succeeded":
        return {"code": None, "owner": None, "first_match": None,
                "repair_proposal": None}
    if execution_status == "unsupported":
        return {"code": "unsupported", "owner": None, "first_match": None,
                "repair_proposal": None}
    if saved_logs is not None and (not isinstance(saved_logs, Mapping)
            or any(not isinstance(name, str) or not name
                   or type(raw) is not bytes for name, raw in saved_logs.items())):
        raise AsicRepairError("invalid_evidence", "saved logs")
    streams = [("stderr", stderr), ("stdout", stdout),
               *((name, raw) for name, raw in (saved_logs or {}).items())]
    # A failed OpenROAD job can emit a matching warning immediately before its
    # fatal error. Attribute the error when present, retaining warning-only
    # failures as a fallback for other toolchains.
    for warnings_only in (False, True):
        for stream_name, raw in streams:
            lines = raw.decode("utf-8", "replace").splitlines()
            for number, line in enumerate(lines, 1):
                # A Python launcher's exception includes the entire make argv.
                # Words such as floorplan and route in that argv describe
                # requested stages, not the stage which failed.  Use the
                # underlying tool log to classify the failure instead.
                if line.startswith("subprocess.CalledProcessError:"):
                    continue
                if bool(re.search(r"\bWARNING\b", line, re.I)) != warnings_only:
                    continue
                for pattern, code, owner, gate in _RULES:
                    if not pattern.search(line):
                        continue
                    match = {"stream": stream_name, "line": number,
                             "text": line[:1000],
                             "log_sha256": hashlib.sha256(raw).hexdigest()}
                    proposal = {"kind": "perf-asic-repair-proposal",
                                "schema_version": "1.0.0", "status": "candidate_only",
                                "failing_plan_digest": plan_digest,
                                "original_input_digest": input_digest,
                                "last_stage": last_stage,
                                "argv": list(argv), "owner": owner,
                                "change_class": code,
                                "change_kind": _CHANGE_KIND[code],
                                "required_replay_gate": gate,
                                "evidence": match}
                    return {"code": code, "owner": owner,
                            "first_match": match, "repair_proposal": proposal}
    if execution_status == "timed_out":
        return {"code": "resource", "owner": "execution_profile",
                "first_match": None,
                "repair_proposal": {"kind": "perf-asic-repair-proposal",
                                    "schema_version": "1.0.0", "status": "candidate_only",
                                    "failing_plan_digest": plan_digest,
                                    "original_input_digest": input_digest,
                                    "last_stage": last_stage, "argv": list(argv),
                                    "owner": "execution_profile",
                                    "change_class": "resource",
                                    "change_kind": "target",
                                    "required_replay_gate": "bounded_resource_replay",
                                    "evidence": {"status": "timed_out"}}}
    return {"code": "unclassified", "owner": None, "first_match": None,
            "repair_proposal": None}


def validate_replay(proposal: Mapping[str, Any], original_plan: Mapping[str, Any],
                    *, reviewed_change: Mapping[str, Any],
                    candidate_plan: Mapping[str, Any]) -> dict[str, Any]:
    """Admit one explicit reviewed delta to disposable replay planning.

    The caller creates a new target/source/memory candidate and runs its own
    owner-specific review gate; this function never edits that input.
    """
    if (not isinstance(proposal, Mapping)
            or proposal.get("kind") != "perf-asic-repair-proposal"
            or proposal.get("schema_version") != "1.0.0"
            or proposal.get("status") != "candidate_only"
            or original_plan.get("stage") != "asic"
            or proposal.get("failing_plan_digest") != original_plan.get("plan_digest")
            or proposal.get("original_input_digest") != original_plan.get("neutral_digest")):
        raise AsicRepairError("stale_proposal", "plan or input digest")
    if (not isinstance(reviewed_change, Mapping)
            or set(reviewed_change) != {"kind", "before_sha256", "after_sha256",
                                        "candidate_plan_digest",
                                        "review_receipt", "review_sha256"}
            or reviewed_change.get("kind") not in {"target", "source", "memory"}
            or reviewed_change["before_sha256"] == reviewed_change["after_sha256"]
            or any(not isinstance(reviewed_change.get(key), str) or not reviewed_change[key]
                   for key in ("before_sha256", "after_sha256", "candidate_plan_digest",
                               "review_receipt", "review_sha256"))):
        raise AsicRepairError("invalid_reviewed_change", "exactly one reviewed delta")
    if (candidate_plan.get("stage") != "asic"
            or candidate_plan.get("plan_digest") != reviewed_change["candidate_plan_digest"]
            or candidate_plan.get("plan_digest") == original_plan.get("plan_digest")):
        raise AsicRepairError("candidate_plan_mismatch", "reviewed full command")
    if (proposal.get("change_kind") != _CHANGE_KIND.get(proposal.get("change_class"))
            or reviewed_change["kind"] != proposal["change_kind"]):
        raise AsicRepairError("wrong_change_owner", reviewed_change["kind"])
    expected_before = {
        "target": original_plan.get("target_digest"),
        "source": original_plan.get("neutral_digest"),
        "memory": original_plan.get("memory_profile_digest"),
    }[reviewed_change["kind"]]
    if (reviewed_change["before_sha256"] != expected_before
            or not re.fullmatch(r"[0-9a-f]{64}", reviewed_change["after_sha256"])):
        raise AsicRepairError("change_digest_mismatch", reviewed_change["kind"])
    fields = {"target": "target_digest", "source": "neutral_digest",
              "memory": "memory_profile_digest"}
    selected = fields[reviewed_change["kind"]]
    if candidate_plan.get(selected) != reviewed_change["after_sha256"]:
        raise AsicRepairError("candidate_change_mismatch", selected)
    for kind, field in fields.items():
        if kind != reviewed_change["kind"] and candidate_plan.get(field) != original_plan.get(field):
            raise AsicRepairError("multiple_changes", field)
    review_path = Path(reviewed_change["review_receipt"])
    if (not review_path.is_absolute() or review_path.is_symlink()
            or not review_path.is_file()
            or not re.fullmatch(r"[0-9a-f]{64}", reviewed_change["review_sha256"])):
        raise AsicRepairError("missing_review_receipt", str(review_path))
    raw_review = review_path.read_bytes()
    if hashlib.sha256(raw_review).hexdigest() != reviewed_change["review_sha256"]:
        raise AsicRepairError("changed_review_receipt", str(review_path))
    try:
        review = json.loads(raw_review)
    except (UnicodeError, ValueError) as exc:
        raise AsicRepairError("invalid_review_receipt", str(review_path)) from exc
    if (not isinstance(review, dict)
            or review.get("kind") != "perf-asic-reviewed-change"
            or review.get("failing_plan_digest") != proposal["failing_plan_digest"]
            or review.get("change_kind") != reviewed_change["kind"]
            or review.get("before_sha256") != reviewed_change["before_sha256"]
            or review.get("after_sha256") != reviewed_change["after_sha256"]
            or review.get("candidate_plan_digest") != candidate_plan["plan_digest"]):
        raise AsicRepairError("invalid_review_receipt", str(review_path))
    return {"kind": "perf-asic-replay-admission", "schema_version": "1.0.0",
            "status": "admitted_for_disposable_replay",
            "original_job_id": original_plan.get("job_id"),
            "failing_plan_digest": proposal["failing_plan_digest"],
            "change": dict(reviewed_change),
            "required_replay_gate": proposal.get("required_replay_gate")}
