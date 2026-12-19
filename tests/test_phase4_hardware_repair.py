"""Hardware failure boundaries require explicit identity and reviewed replay."""

from __future__ import annotations

import hashlib
import json
from pathlib import Path

import pytest

from core.backends.fpga.hardware_repair import (
    HardwareRepairError, classify_hardware_failure, validate_hardware_replay,
)


def _write(path: Path, value: dict) -> str:
    raw = (json.dumps(value, sort_keys=True) + "\n").encode()
    path.write_bytes(raw)
    return hashlib.sha256(raw).hexdigest()


def test_wrong_artifact_requires_reviewed_single_axis_replay(tmp_path: Path) -> None:
    original = {"build_id": "1" * 64, "plan_digest": "2" * 64,
                "source_digest": "3" * 64, "target_digest": "4" * 64,
                "hardware_digest": "5" * 64,
                "board_id": "colorlight_i9", "variant": "hardware"}
    receipt = tmp_path / "original.json"
    receipt_sha = _write(receipt, original)
    classification = classify_hardware_failure(
        code="wrong_artifact", stage="prelaunch",
        original_receipt_sha256=receipt_sha, plan_digest=original["plan_digest"],
        source_digest=original["source_digest"],
        target_digest=original["target_digest"],
        hardware_digest=original["hardware_digest"], diagnostic=None)
    assert classification["owner"] == "artifact_owner"
    assert classification["failing_digest"] == original["hardware_digest"]
    candidate = {**original, "build_id": "6" * 64, "plan_digest": "7" * 64,
                 "hardware_digest": "8" * 64,
                 "scratch_dir": str(tmp_path / "new-build-scratch")}
    review = tmp_path / "review.json"
    review_sha = _write(review, {
        "kind": "perf-fpga-hardware-replay-review",
        "original_receipt_sha256": receipt_sha,
        "original_plan_digest": original["plan_digest"],
        "candidate_plan_digest": candidate["plan_digest"],
        "change_axis": "hardware", "before_sha256": original["hardware_digest"],
        "after_sha256": candidate["hardware_digest"]})
    args = {"original_receipt_path": receipt.resolve(),
            "original_receipt_sha256": receipt_sha,
            "review_receipt_path": review.resolve(),
            "review_receipt_sha256": review_sha, "candidate": candidate}
    admitted = validate_hardware_replay(classification["repair_proposal"], **args)
    assert admitted["status"] == "admitted_for_disposable_replay"
    assert admitted["original_receipt_sha256"] == receipt_sha
    with pytest.raises(HardwareRepairError, match="multiple_or_unreviewed_hardware_changes"):
        validate_hardware_replay(classification["repair_proposal"],
                                 **{**args, "candidate": {**candidate,
                                      "source_digest": "9" * 64}})
    with pytest.raises(HardwareRepairError, match="hardware_board_identity_changed"):
        validate_hardware_replay(classification["repair_proposal"],
                                 **{**args, "candidate": {**candidate,
                                      "board_id": "other_board"}})
    with pytest.raises(HardwareRepairError, match="changed_replay_receipt"):
        validate_hardware_replay(classification["repair_proposal"],
                                 **{**args, "original_receipt_sha256": "0" * 64})
    with pytest.raises(HardwareRepairError, match="unsupported_hardware_failure"):
        classify_hardware_failure(
            code="zero_test_outcome", stage="synthesis",
            original_receipt_sha256=receipt_sha, plan_digest=original["plan_digest"],
            source_digest=original["source_digest"],
            target_digest=original["target_digest"],
            hardware_digest=original["hardware_digest"], diagnostic=None)


def test_pre_artifact_source_replay_preserves_null_hardware(tmp_path: Path) -> None:
    original = {"build_id": "1" * 64, "plan_digest": "2" * 64,
                "source_digest": "3" * 64, "target_digest": "4" * 64,
                "hardware_digest": None, "board_id": "colorlight_i9",
                "variant": "hardware"}
    receipt = tmp_path / "original.json"
    receipt_sha = _write(receipt, original)
    proposal = classify_hardware_failure(
        code="bad_wrapper_binding", stage="synthesis",
        plan_digest=original["plan_digest"],
        source_digest=original["source_digest"],
        target_digest=original["target_digest"], hardware_digest=None,
        original_receipt_sha256=receipt_sha, diagnostic=None)["repair_proposal"]
    candidate = {**original, "build_id": "5" * 64, "plan_digest": "6" * 64,
                 "source_digest": "7" * 64,
                 "scratch_dir": str(tmp_path / "unused-scratch")}
    review = tmp_path / "review.json"
    review_sha = _write(review, {
        "kind": "perf-fpga-hardware-replay-review",
        "original_receipt_sha256": receipt_sha,
        "original_plan_digest": original["plan_digest"],
        "candidate_plan_digest": candidate["plan_digest"],
        "change_axis": "source", "before_sha256": original["source_digest"],
        "after_sha256": candidate["source_digest"]})
    args = {"original_receipt_path": receipt.resolve(),
            "original_receipt_sha256": receipt_sha,
            "review_receipt_path": review.resolve(),
            "review_receipt_sha256": review_sha, "candidate": candidate}
    assert validate_hardware_replay(proposal, **args)["change_axis"] == "source"
    with pytest.raises(HardwareRepairError, match="multiple_or_unreviewed_hardware_changes"):
        validate_hardware_replay(proposal, **{**args, "candidate": {
            **candidate, "hardware_digest": "8" * 64}})
