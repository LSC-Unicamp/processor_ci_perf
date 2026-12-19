"""Fail-closed FPGA hardware diagnosis and reviewed replay admission.

This module does not build, program, or select a board. Callers must supply
typed boundary evidence; free-form console text alone cannot admit a repair.
"""

from __future__ import annotations

import hashlib
import json
import re
from pathlib import Path
from typing import Any, Mapping


class HardwareRepairError(ValueError):
    def __init__(self, code: str) -> None:
        self.code = code
        super().__init__(code)


_HEX = re.compile(r"[0-9a-f]{64}\Z")
_FAILURES: dict[str, tuple[str, str | None]] = {
    "missing_board": ("board_operator", None),
    "missing_tools": ("target_owner", "target"),
    "bad_wrapper_binding": ("wrapper_owner", "source"),
    "backend_option_rejected": ("target_owner", "target"),
    "unsafe_loader": ("board_profile_owner", "target"),
    "wrong_artifact": ("artifact_owner", "hardware"),
    "build_stage_failure": ("design_or_backend_review", None),
    "board_programming_failure": ("board_operator", None),
    "controller_failure": ("controller_owner", "hardware"),
    "communication_failure": ("communication_owner", "hardware"),
    "test_failure": ("test_or_design_review", None),
    "zero_test_outcome": ("test_selection_owner", None),
}
_STAGES = {"prelaunch", "synthesis", "place", "route", "pack", "load",
           "controller", "communication", "test"}
_CODE_STAGES = {
    "missing_board": {"prelaunch", "load"},
    "missing_tools": {"prelaunch"},
    "bad_wrapper_binding": {"prelaunch", "synthesis"},
    "backend_option_rejected": {"place", "route"},
    "unsafe_loader": {"prelaunch", "load"},
    "wrong_artifact": {"prelaunch", "load"},
    "build_stage_failure": {"synthesis", "place", "route", "pack"},
    "board_programming_failure": {"load"},
    "controller_failure": {"controller", "test"},
    "communication_failure": {"communication", "test"},
    "test_failure": {"test"},
    "zero_test_outcome": {"test"},
}


def _digest(value: Any) -> str:
    if not isinstance(value, str) or _HEX.fullmatch(value) is None:
        raise HardwareRepairError("invalid_hardware_identity")
    return value


def _pinned_json(path: Path, digest: str) -> dict[str, Any]:
    if not isinstance(path, Path) or not path.is_absolute() or path.is_symlink() or not path.is_file():
        raise HardwareRepairError("missing_replay_receipt")
    raw = path.read_bytes()
    if hashlib.sha256(raw).hexdigest() != _digest(digest):
        raise HardwareRepairError("changed_replay_receipt")
    try:
        value = json.loads(raw)
    except (UnicodeError, ValueError) as exc:
        raise HardwareRepairError("invalid_replay_receipt") from exc
    if not isinstance(value, dict):
        raise HardwareRepairError("invalid_replay_receipt")
    return value


def classify_hardware_failure(
    *, code: str, stage: str, plan_digest: str, source_digest: str,
    target_digest: str, hardware_digest: str | None,
    original_receipt_sha256: str,
    diagnostic: Mapping[str, Any] | None,
) -> dict[str, Any]:
    """Classify one explicit failing boundary and name its responsible owner."""
    if code not in _FAILURES or stage not in _STAGES or stage not in _CODE_STAGES[code]:
        raise HardwareRepairError("unsupported_hardware_failure")
    for value in (plan_digest, source_digest, target_digest,
                  original_receipt_sha256):
        _digest(value)
    if hardware_digest is not None:
        _digest(hardware_digest)
    if diagnostic is not None:
        if (not isinstance(diagnostic, Mapping)
                or diagnostic.get("sha256") is None
                or not isinstance(diagnostic.get("text"), str)
                or not diagnostic["text"]):
            raise HardwareRepairError("invalid_hardware_diagnostic")
        _digest(diagnostic["sha256"])
    owner, axis = _FAILURES[code]
    if axis == "hardware" and hardware_digest is None:
        raise HardwareRepairError("missing_hardware_identity")
    failing_digest = {"source": source_digest, "target": target_digest,
                      "hardware": hardware_digest}.get(axis, plan_digest)
    proposal = ({"kind": "perf-fpga-hardware-repair-proposal", "schema_version": "1.0.0",
                 "status": "candidate_only", "code": code, "owner": owner,
                 "change_axis": axis, "failing_digest": failing_digest,
                 "original_plan_digest": plan_digest,
                 "original_receipt_sha256": original_receipt_sha256,
                 "required_review": "single_axis_and_disposable_replay"}
                if axis is not None else None)
    return {"kind": "perf-fpga-hardware-classification", "schema_version": "1.0.0",
            "code": code, "first_failing_stage": stage, "owner": owner,
            "failing_digest": failing_digest,
            "original_receipt_sha256": original_receipt_sha256,
            "diagnostic": dict(diagnostic) if diagnostic is not None else None,
            "repair_proposal": proposal}


def validate_hardware_replay(
    proposal: Mapping[str, Any], *, original_receipt_path: Path,
    original_receipt_sha256: str, review_receipt_path: Path,
    review_receipt_sha256: str, candidate: Mapping[str, Any],
) -> dict[str, Any]:
    """Admit one reviewed change in a new scratch job without running it."""
    original = _pinned_json(original_receipt_path, original_receipt_sha256)
    review = _pinned_json(review_receipt_path, review_receipt_sha256)
    if (proposal.get("kind") != "perf-fpga-hardware-repair-proposal"
            or proposal.get("original_receipt_sha256") != original_receipt_sha256
            or proposal.get("original_plan_digest") != original.get("plan_digest")
            or proposal.get("status") != "candidate_only"
            or review.get("kind") != "perf-fpga-hardware-replay-review"
            or review.get("original_receipt_sha256") != original_receipt_sha256
            or review.get("original_plan_digest") != original.get("plan_digest")):
        raise HardwareRepairError("unreviewed_hardware_replay")
    axis = proposal.get("change_axis")
    fields = {"source": "source_digest", "target": "target_digest",
              "hardware": "hardware_digest"}
    if axis not in fields or not isinstance(candidate, Mapping):
        raise HardwareRepairError("invalid_hardware_replay_axis")
    selected = fields[axis]
    for key in ("source_digest", "target_digest", "plan_digest", "build_id"):
        _digest(candidate.get(key))
    if candidate.get("hardware_digest") is not None:
        _digest(candidate["hardware_digest"])
    if axis == "hardware" and (original.get("hardware_digest") is None
                               or candidate.get("hardware_digest") is None):
        raise HardwareRepairError("missing_hardware_identity")
    if (not isinstance(original.get("board_id"), str)
            or not original["board_id"]
            or original.get("variant") != "hardware"
            or candidate.get("board_id") != original["board_id"]
            or candidate.get("variant") != "hardware"):
        raise HardwareRepairError("hardware_board_identity_changed")
    if (candidate["build_id"] == original.get("build_id")
            or candidate["plan_digest"] == original.get("plan_digest")
            or any(candidate[key] != original.get(key) for key in fields.values() if key != selected)
            or candidate[selected] == original.get(selected)
            or review.get("change_axis") != axis
            or review.get("before_sha256") != original.get(selected)
            or review.get("after_sha256") != candidate[selected]
            or review.get("candidate_plan_digest") != candidate["plan_digest"]):
        raise HardwareRepairError("multiple_or_unreviewed_hardware_changes")
    scratch = candidate.get("scratch_dir")
    if (not isinstance(scratch, str) or not Path(scratch).is_absolute()
            or Path(scratch).exists()):
        raise HardwareRepairError("non_disposable_hardware_scratch")
    return {"kind": "perf-fpga-hardware-replay-admission", "schema_version": "1.0.0",
            "status": "admitted_for_disposable_replay", "change_axis": axis,
            "original_receipt_sha256": original_receipt_sha256,
            "review_receipt_sha256": review_receipt_sha256,
            "candidate_plan_digest": candidate["plan_digest"],
            "candidate_build_id": candidate["build_id"],
            "candidate_scratch_dir": scratch}
