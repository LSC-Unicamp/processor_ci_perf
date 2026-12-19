"""Focused persistence and launch-boundary checks for Phase 1 jobs."""

from __future__ import annotations

import hashlib
import json
import subprocess
import sys
import tempfile
import time
from pathlib import Path

import pytest

from core.phase1_jobs import JobError, _run_worker, get_job, plan_job, start_job
from core.phase1_inputs import resolve_inputs
from core.phase1_results import normalize_result


def fixture_inputs(root: Path):
    sources = root / "sources"
    sources.mkdir()
    (sources / "top.v").write_text("module top(input clk); endmodule\n")
    subprocess.run(["git", "init", "-q", str(sources)], check=True)
    subprocess.run(["git", "-C", str(sources), "add", "top.v"], check=True)
    subprocess.run(["git", "-C", str(sources), "-c", "user.name=Test", "-c",
                    "user.email=test@example.invalid", "commit", "-qm", "fixture"], check=True)
    revision = subprocess.check_output(["git", "-C", str(sources), "rev-parse", "HEAD"],
                                       text=True).strip()
    config = root / "config.json"
    config.write_text(json.dumps({
        "kind": "core-config", "schema_version": "1.1.0", "config_key": "top",
        "name": "top", "folder": "top", "repository": "https://example.invalid/top",
        "source_revision": revision,
        "source_sets": {"files": ["top.v"], "stages": {"fpga_metrics": {
            "include": [], "exclude": []}}},
        "elaboration": {"top": "top"},
    }))
    fixture_root = Path(__file__).parent / "fixtures" / "phase1"
    return resolve_inputs(config, fixture_root / "fpga_metrics_target.json",
                          "fpga_metrics", source_root=sources, target_root=fixture_root)


def wait_terminal(job_id: str, root: Path):
    until = time.monotonic() + 10
    while time.monotonic() < until:
        status = get_job(job_id, state_root=root)
        if status["status"] in {"succeeded", "failed", "timed_out", "unsupported"}:
            return status
        time.sleep(0.05)
    pytest.fail("detached fixture did not finish")


def test_detached_jobs_are_durable_and_isolated():
    cache = Path.home() / ".cache" / "processorci-perf" / "test-scratch"
    cache.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=cache) as name:
        root = Path(name)
        inputs = fixture_inputs(root)
        store = root / "jobs"
        tool = Path(sys.executable).resolve()
        command = "from pathlib import Path; Path('result.txt').write_text(str(Path.cwd()))"
        first = plan_job(inputs, tool_path=tool,
                         argv=[str(tool), "-c", command], environment={},
                         expected_outputs=["result.txt"], state_root=store)
        second = plan_job(inputs, tool_path=tool,
                          argv=[str(tool), "-c", command + "; print('#2')"],
                          environment={}, expected_outputs=["result.txt"], state_root=store)
        assert first["job_id"] != second["job_id"]
        assert not store.exists()  # planning has no execution side effects
        start_job(first)
        start_job(second)
        one = wait_terminal(first["job_id"], store)
        two = wait_terminal(second["job_id"], store)
        assert one["status"] == two["status"] == "succeeded"
        assert one["receipt"]["stdout"]["sha256"] == hashlib.sha256(b"").hexdigest()
        assert one["receipt"]["artifacts"][0]["path"] != two["receipt"]["artifacts"][0]["path"]
        assert get_job(first["job_id"], state_root=store) == one
        assert start_job(first) == one  # stable ID after process completion


def test_changed_source_fails_before_queue():
    cache = Path.home() / ".cache" / "processorci-perf" / "test-scratch"
    cache.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=cache) as name:
        root = Path(name)
        inputs = fixture_inputs(root)
        store = root / "jobs"
        tool = Path(sys.executable).resolve()
        plan = plan_job(inputs, tool_path=tool,
                        argv=[str(tool), "-c", "print('unused')"],
                        environment={}, expected_outputs=[], state_root=store)
        (root / "sources" / "top.v").write_text("module changed; endmodule\n")
        with pytest.raises(JobError, match="input_changed"):
            start_job(plan)
        assert not store.exists()


def test_optional_memory_profile_changes_identity_without_changing_legacy_plan(tmp_path: Path):
    inputs = fixture_inputs(tmp_path)
    tool = Path(sys.executable).resolve()
    kwargs = dict(tool_path=tool, argv=[str(tool), "-c", "print('selected')"],
                  environment={}, expected_outputs=[], state_root=tmp_path / "jobs")
    legacy = plan_job(inputs, **kwargs)
    assert legacy == plan_job(inputs, memory_profile_digest=None, **kwargs)
    assert "memory_profile_digest" not in legacy
    reviewed = plan_job(inputs, memory_profile_digest="a" * 64, **kwargs)
    assert reviewed["memory_profile_digest"] == "a" * 64
    assert reviewed["job_id"] != legacy["job_id"]
    assert reviewed["plan_digest"] != legacy["plan_digest"]
    with pytest.raises(JobError, match="invalid_memory_profile_digest"):
        plan_job(inputs, memory_profile_digest="unreviewed", **kwargs)


def test_optional_staged_input_is_private_pinned_and_rejects_drift(tmp_path: Path):
    inputs = fixture_inputs(tmp_path)
    tool = Path(sys.executable).resolve()
    source = tmp_path / "prepared.txt"
    source.write_text("reviewed input\n")
    digest = hashlib.sha256(source.read_bytes()).hexdigest()
    command = ("from pathlib import Path; "
               "Path('result.txt').write_bytes(Path('assets/input.txt').read_bytes())")
    kwargs = dict(tool_path=tool, argv=[str(tool), "-c", command], environment={},
                  expected_outputs=["result.txt"], state_root=tmp_path / "jobs")
    legacy = plan_job(inputs, **kwargs)
    assert legacy == plan_job(inputs, staged_inputs=[], **kwargs)
    selected = {"source_path": str(source), "source_sha256": digest,
                "scratch_path": "assets/input.txt"}
    plan = plan_job(inputs, staged_inputs=[selected], **kwargs)
    assert plan["job_id"] != legacy["job_id"]
    assert plan["staged_inputs"] == [selected]
    assert wait_terminal(start_job(plan)["job_id"], tmp_path / "jobs")["status"] == "succeeded"
    assert (Path(plan["cwd"]) / "assets/input.txt").read_bytes() == source.read_bytes()
    assert (Path(plan["results_dir"]) / "result.txt").read_bytes() == source.read_bytes()

    for changed in ({**selected, "scratch_path": "../escape"},
                    {**selected, "scratch_path": "assets//input.txt"},
                    {**selected, "source_path": str(tmp_path / "linked.txt")}):
        if changed["source_path"].endswith("linked.txt"):
            (tmp_path / "linked.txt").symlink_to(source)
        with pytest.raises(JobError):
            plan_job(inputs, staged_inputs=[changed], **kwargs)
    with pytest.raises(JobError, match="duplicate_staged_destination"):
        plan_job(inputs, staged_inputs=[selected, {**selected, "scratch_path": "assets"}],
                 **kwargs)
    marker = tmp_path / "worker_launched"
    pending = plan_job(inputs, staged_inputs=[selected],
                       **{**kwargs, "argv": [str(tool), "-c",
                                              f"from pathlib import Path; Path({str(marker)!r}).touch()"]})
    source.write_text("changed input\n")
    with pytest.raises(JobError, match="staged_input_changed"):
        start_job(pending)
    directory = tmp_path / "jobs" / pending["job_id"]
    directory.mkdir(mode=0o700)
    (directory / "scratch").mkdir(mode=0o700)
    (directory / "results").mkdir(mode=0o700)
    (directory / "plan.json").write_text(json.dumps(pending))
    (directory / "status.json").write_text(json.dumps({
        "job_id": pending["job_id"], "plan_digest": pending["plan_digest"],
        "status": "queued", "last_stage": "queued", "receipt": None}))
    _run_worker(directory / "plan.json")
    terminal = get_job(pending["job_id"], state_root=tmp_path / "jobs")
    assert terminal["status"] == "failed" and terminal["last_stage"] == "prelaunch"
    assert not marker.exists()


def test_queued_worker_rechecks_inputs_before_tool_launch():
    cache = Path.home() / ".cache" / "processorci-perf" / "test-scratch"
    cache.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=cache) as name:
        root = Path(name)
        inputs = fixture_inputs(root)
        store = root / "jobs"
        tool = Path(sys.executable).resolve()
        marker = root / "launched"
        plan = plan_job(inputs, tool_path=tool,
                        argv=[str(tool), "-c", f"from pathlib import Path; Path({str(marker)!r}).touch()"],
                        environment={}, expected_outputs=[], state_root=store)
        directory = store / plan["job_id"]
        directory.mkdir(parents=True, mode=0o700)
        (directory / "scratch").mkdir(mode=0o700)
        (directory / "results").mkdir(mode=0o700)
        (directory / "plan.json").write_text(json.dumps(plan))
        (directory / "status.json").write_text(json.dumps({
            "job_id": plan["job_id"], "plan_digest": plan["plan_digest"],
            "status": "queued", "last_stage": "queued", "receipt": None,
        }))
        Path(inputs["config_path"]).write_text("{}\n")
        _run_worker(directory / "plan.json")
        terminal = get_job(plan["job_id"], state_root=store)
        assert terminal["status"] == "failed"
        assert terminal["last_stage"] == "prelaunch"
        assert not marker.exists()


def test_process_group_memory_cap_stops_bounded_job(monkeypatch):
    cache = Path.home() / ".cache" / "processorci-perf" / "test-scratch"
    cache.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=cache) as name:
        root = Path(name)
        inputs = fixture_inputs(root)
        store = root / "jobs"
        tool = Path(sys.executable).resolve()
        plan = plan_job(inputs, tool_path=tool,
                        argv=[str(tool), "-c", "import time; time.sleep(2)"],
                        environment={}, expected_outputs=[], state_root=store)
        directory = store / plan["job_id"]
        directory.mkdir(parents=True, mode=0o700)
        (directory / "scratch").mkdir(mode=0o700)
        (directory / "results").mkdir(mode=0o700)
        (directory / "plan.json").write_text(json.dumps(plan))
        (directory / "status.json").write_text(json.dumps({
            "job_id": plan["job_id"], "plan_digest": plan["plan_digest"],
            "status": "queued", "last_stage": "queued", "receipt": None,
        }))
        monkeypatch.setattr("core.phase1_jobs._process_group_rss",
                            lambda _pid: plan["limits"]["memory_bytes"] + 1)
        _run_worker(directory / "plan.json")
        terminal = get_job(plan["job_id"], state_root=store)
        assert terminal["status"] == "failed"
        assert terminal["execution"]["error"] == "memory_limit_exceeded"
        result = normalize_result(terminal["plan"], terminal["execution"])
        assert result["status"] == "failed"
        assert result["diagnosis"]["code"] == "resource"
