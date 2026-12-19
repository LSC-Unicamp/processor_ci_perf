"""Hardware MCP classification and replay bind saved execution and review bytes."""

from __future__ import annotations

import hashlib
import json
from pathlib import Path

import pytest

from core.jobs.service import Phase1ServiceError
from core.backends.fpga.hardware_service import FpgaHardwareService, _axis_digest


def _write(path: Path, value: dict) -> str:
    raw = (json.dumps(value, sort_keys=True) + "\n").encode()
    path.write_bytes(raw)
    return hashlib.sha256(raw).hexdigest()


def test_terminal_failure_and_reviewed_source_replay(tmp_path: Path, monkeypatch) -> None:
    old_id, new_id = "1" * 64, "2" * 64
    old_dir = tmp_path / old_id
    old_dir.mkdir()
    stderr = old_dir / "stderr.log"
    stderr.write_text("ERROR: selected Wrapper binding rejected\n")
    stderr_sha = hashlib.sha256(stderr.read_bytes()).hexdigest()
    stdout = old_dir / "stdout.log"
    stdout.write_text("frontend started\n")
    stdout_sha = hashlib.sha256(stdout.read_bytes()).hexdigest()
    old_plan = {
        "job_id": old_id, "plan_digest": "3" * 64,
        "neutral_digest": "4" * 64, "target_digest": "5" * 64,
        "input_receipt": {"target_profile": {
            "target_id": "selected", "platform": "colorlight_i9"}},
    }
    execution = {"status": "failed", "stdout": {"path": str(stdout),
                 "sha256": stdout_sha}, "stderr": {"path": str(stderr),
                 "sha256": stderr_sha}}
    execution_sha = _write(old_dir / "receipt.json", execution)
    service = FpgaHardwareService({"kind": "perf-phase1-catalog",
                                   "schema_version": "1.0.0",
                                   "state_root": str(tmp_path),
                                   "selections": {}})
    monkeypatch.setattr(service, "get_hardware_result", lambda _: {
        "measurement_status": "partial_or_failed", "artifact": None,
        "stages": {"synthesis": "unavailable", "place": "unavailable",
                   "route": "unavailable", "pack": "unavailable"}})
    monkeypatch.setattr(service, "status_hardware", lambda _: {
        "plan": old_plan, "receipt": execution})
    review = {"build_id": old_id, "execution_receipt_sha256": execution_sha,
              "code": "bad_wrapper_binding", "stage": "synthesis",
              "diagnostic": {"text": "ERROR: selected Wrapper binding rejected",
                             "sha256": stderr_sha}}
    monkeypatch.setattr(service, "_selection", lambda _stage, _target: {
        "hardware_failure_review": review})
    classified = service.classify_hardware_job(old_id)
    assert classified["code"] == "bad_wrapper_binding"
    assert classified["owner"] == "wrapper_owner"
    assert classified["failing_digest"] == _axis_digest(old_plan, "source")
    assert classified["execution_receipt_sha256"] == execution_sha
    identity = Path(classified["boundary_receipt_path"])
    assert hashlib.sha256(identity.read_bytes()).hexdigest() == classified[
        "boundary_receipt_sha256"]
    review["diagnostic"] = {**review["diagnostic"], "text": "ERROR: other"}
    with pytest.raises(Phase1ServiceError, match="unreviewed_hardware_failure"):
        service.classify_hardware_job(old_id)
    review["diagnostic"]["text"] = "ERROR: selected Wrapper binding rejected"

    candidate_plan = {
        "job_id": new_id, "plan_digest": "6" * 64,
        "neutral_digest": "7" * 64,
        "target_digest": old_plan["target_digest"],
        "input_receipt": {"target_profile": {"platform": "colorlight_i9"}},
        "cwd": str(tmp_path / new_id / "scratch")}
    review_path = tmp_path / "review.json"
    review_sha = _write(review_path, {
        "kind": "perf-fpga-hardware-replay-review",
        "original_receipt_sha256": classified["boundary_receipt_sha256"],
        "original_plan_digest": old_plan["plan_digest"],
        "candidate_plan_digest": candidate_plan["plan_digest"],
        "change_axis": "source", "before_sha256": _axis_digest(old_plan, "source"),
        "after_sha256": _axis_digest(candidate_plan, "source")})
    monkeypatch.setattr(service, "_selection", lambda _stage, _target: {
        "replay_of": old_id, "replay_review_receipt": str(review_path),
        "replay_review_receipt_sha256": review_sha})
    monkeypatch.setattr(service, "classify_hardware_job", lambda _: classified)
    monkeypatch.setattr(service, "plan_hardware", lambda _: {
        "inspection": {"status": "supported"}, "plan": candidate_plan})
    monkeypatch.setattr("core.backends.fpga.hardware_service.start_planned_job",
                        lambda _plan, prelaunch_receipts: {
                            "status": "queued", "receipts": prelaunch_receipts})
    replay = service.replay_hardware_job(old_id, "candidate")
    assert replay["candidate_job_id"] == new_id
    assert replay["admission"]["change_axis"] == "source"
    assert replay["status"]["receipts"]["hardware_replay_admission.json"] == replay[
        "admission"]
