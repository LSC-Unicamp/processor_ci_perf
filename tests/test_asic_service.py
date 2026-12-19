"""One reviewed ASIC replay keeps the failed job and its inputs intact."""

from __future__ import annotations

import hashlib
import json
import os
import subprocess
import sys
import time
from pathlib import Path

import pytest

from core.backends.asic.service import AsicService


class FixtureAsicService(AsicService):
    def inspect_asic_job(self, target_id: str):
        return {"status": "supported",
                "plan_digest": self.plan_job("asic", target_id)["plan_digest"]}


def _sha(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def _fixture(tmp_path: Path) -> Path:
    source = tmp_path / "source"
    source.mkdir()
    (source / "top.v").write_text("module top(input clk); endmodule\n")
    subprocess.run(["git", "init", "-q", str(source)], check=True)
    subprocess.run(["git", "-C", str(source), "add", "top.v"], check=True)
    subprocess.run(["git", "-C", str(source), "-c", "user.name=Test", "-c",
                    "user.email=test@example.invalid", "commit", "-qm", "fixture"], check=True)
    revision = subprocess.check_output(["git", "-C", str(source), "rev-parse", "HEAD"],
                                       text=True).strip()
    config = tmp_path / "core.json"
    config.write_text(json.dumps({
        "kind": "core-config", "schema_version": "1.1.0", "config_key": "top",
        "name": "top", "folder": "top", "repository": "https://example.invalid/top",
        "source_revision": revision,
        "source_sets": {"files": ["top.v"], "stages": {
            "asic": {"include": [], "exclude": []}}},
        "elaboration": {"top": "top"},
    }))
    target = tmp_path / "target"
    target.mkdir()
    constraint = target / "clock.sdc"
    constraint.write_text("create_clock -name core -period 10 [get_ports clk]\n")
    profiles = {}
    for target_id, wall in (("original", 30), ("replay", 40)):
        path = tmp_path / f"{target_id}.json"
        path.write_text(json.dumps({
            "kind": "perf-target-profile", "schema_version": "1.0.0",
            "stage": "asic", "target_id": target_id,
            "platform": "fixture-pdk", "backend": "orfs",
            "frontend": {"name": "slang", "version": "1"},
            "clock": {"port": "clk", "period_ns": 10},
            "execution_limits": {"wall_seconds": wall,
                                 "memory_bytes": 1024 * 1024 * 1024, "workers": 1},
            "assets": [{"role": "constraint", "path": "clock.sdc",
                        "sha256": _sha(constraint.read_bytes())}],
            "execution_defaults": {},
        }))
        profiles[target_id] = path
    tool = os.path.realpath(sys.executable)
    argv = [tool, "-c", "import sys; sys.stderr.write('ERROR: resource exhausted\\n'); sys.exit(1)"]
    selections = {f"asic:{target_id}": {
        "config": str(config), "target_profile": str(path),
        "source_root": str(source), "target_root": str(target),
        "tool_path": tool, "argv": argv, "environment": {},
        "expected_outputs": [],
    } for target_id, path in profiles.items()}
    catalog = tmp_path / "catalog.json"
    catalog.write_text(json.dumps({"kind": "perf-phase1-catalog", "schema_version": "1.0.0",
                                   "state_root": str(tmp_path / "state"), "selections": selections}))
    return catalog


def _terminal(service: AsicService, job_id: str):
    until = time.monotonic() + 10
    while time.monotonic() < until:
        state = service.get_job(job_id)
        if state["status"] in {"succeeded", "failed", "timed_out", "unsupported"}:
            return state
        time.sleep(0.05)
    raise AssertionError("job did not finish")


def test_asic_repair_replay_is_one_reviewed_target_change(tmp_path: Path):
    catalog = _fixture(tmp_path)
    service = FixtureAsicService.from_file(catalog)
    original = service.start_job("asic", "original")
    failed = _terminal(service, original["job_id"])
    assert failed["status"] == "failed"
    diagnosis = service.classify_job(original["job_id"])
    assert diagnosis["code"] == "resource"

    candidate_plan = service.plan_job("asic", "replay")
    review_path = tmp_path / "review.json"
    review_path.write_text(json.dumps({
        "kind": "perf-asic-reviewed-change",
        "failing_plan_digest": failed["plan"]["plan_digest"],
        "change_kind": "target",
        "before_sha256": failed["plan"]["target_digest"],
        "after_sha256": candidate_plan["target_digest"],
        "candidate_plan_digest": candidate_plan["plan_digest"],
    }))
    document = json.loads(catalog.read_text())
    document["selections"]["asic:replay"].update({
        "replay_of": original["job_id"],
        "reviewed_change": {"kind": "target",
                            "before_sha256": failed["plan"]["target_digest"],
                            "after_sha256": candidate_plan["target_digest"],
                            "candidate_plan_digest": candidate_plan["plan_digest"],
                            "review_receipt": str(review_path),
                            "review_sha256": _sha(review_path.read_bytes())},
    })
    catalog.write_text(json.dumps(document))
    reviewed = FixtureAsicService.from_file(catalog)
    assert "synthesis_stages.json" in reviewed.plan_job(
        "asic", "replay")["expected_outputs"]
    replay = reviewed.replay_job(original["job_id"], "replay")
    assert replay["candidate_job_id"] != original["job_id"]
    assert _terminal(reviewed, replay["candidate_job_id"])["status"] == "failed"
    assert reviewed.get_job(original["job_id"])["execution"] == failed["execution"]
    assert (reviewed.get_asic_result(replay["candidate_job_id"])
            ["asic"]["timing"]["reason"] == "finish_not_reached")
    replay_result = reviewed.get_asic_result(replay["candidate_job_id"])
    assert replay_result["final_filelist_qualified"] is False
    assert replay_result["synthesis_stages"]["qualified"] is False
    assert replay_result["synthesis_stages"]["reason"] == "missing_stage_receipt"
    inspection_path = (tmp_path / "state" / replay["candidate_job_id"]
                       / "asic_inspection.json")
    inspection = json.loads(inspection_path.read_text())
    inspection["clock_binding"] = {"verified": True, "source_port": "ghost"}
    inspection_path.write_text(json.dumps(inspection))
    with pytest.raises(ValueError, match="asic_inspection_changed"):
        reviewed.get_asic_result(replay["candidate_job_id"])
