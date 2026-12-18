"""Equivalent CLI and MCP planning through one fixed selection catalog."""

from __future__ import annotations

import json
import os
import subprocess
import sys
import time
import types
from pathlib import Path

import pytest

from core.phase1_service import Phase1Service, Phase1ServiceError

ROOT = Path(__file__).resolve().parents[1]
TARGET_ROOT = ROOT / "tests" / "fixtures" / "phase1"
TARGET_PROFILE = TARGET_ROOT / "fpga_metrics_target.json"


def _catalog(tmp_path: Path) -> Path:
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
            "fpga_metrics": {"include": [], "exclude": []}}},
        "elaboration": {"top": "top"},
    }))
    tool = os.path.realpath(sys.executable)
    catalog = tmp_path / "catalog.json"
    catalog.write_text(json.dumps({
        "kind": "perf-phase1-catalog", "schema_version": "1.0.0",
        "state_root": str(tmp_path / "state"),
        "selections": {"fpga_metrics:fixture-fpga": {
            "config": str(config), "target_profile": str(TARGET_PROFILE),
            "source_root": str(source), "target_root": str(TARGET_ROOT),
            "tool_path": tool, "argv": [tool, "-c", "print('selected')"],
            "environment": {}, "expected_outputs": [],
        }},
    }))
    return catalog


def test_cli_and_mcp_use_same_fixed_plan(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    catalog = _catalog(tmp_path)
    direct = Phase1Service.from_file(catalog).plan_job("fpga_metrics", "fixture-fpga")
    command = [sys.executable, "main.py", "job", "--catalog", str(catalog), "plan",
               "--stage", "fpga_metrics", "--target", "fixture-fpga"]
    completed = subprocess.run(command, cwd=ROOT, capture_output=True, text=True, check=True)
    assert json.loads(completed.stdout)["plan_digest"] == direct["plan_digest"]

    class FakeMCP:
        def __init__(self, name: str):
            self.tools = {}

        def tool(self, function):
            self.tools[function.__name__] = function
            return function

    monkeypatch.setitem(sys.modules, "fastmcp", types.SimpleNamespace(FastMCP=FakeMCP))
    from phase1_mcp import create_server

    server = create_server(catalog=str(catalog),
                           cli_argv=[sys.executable, "main.py", "job"])
    mcp_plan = json.loads(server.tools["plan_job"]("fpga_metrics", "fixture-fpga"))
    assert mcp_plan["plan_digest"] == direct["plan_digest"]
    with pytest.raises(ValueError, match="unsupported stage"):
        server.tools["start_job"]("invalid", "fixture-fpga")
    with pytest.raises(Phase1ServiceError) as error:
        Phase1Service.from_file(catalog).plan_job("fpga_metrics", "other")
    assert error.value.code == "unsupported_target"
    catalog.write_text(catalog.read_text() + "\n")
    with pytest.raises(ValueError, match="selection catalog changed"):
        server.tools["plan_job"]("fpga_metrics", "fixture-fpga")


def test_selected_cli_returns_durable_partial_result(tmp_path: Path) -> None:
    catalog = _catalog(tmp_path)
    prefix = [sys.executable, "main.py", "job", "--catalog", str(catalog)]
    started = subprocess.run([*prefix, "start", "--stage", "fpga_metrics",
                              "--target", "fixture-fpga"], cwd=ROOT,
                             capture_output=True, text=True, check=True)
    job_id = json.loads(started.stdout)["job_id"]
    until = time.monotonic() + 10
    while time.monotonic() < until:
        status = subprocess.run([*prefix, "status", "--job-id", job_id], cwd=ROOT,
                                capture_output=True, text=True, check=True)
        if json.loads(status.stdout)["status"] in {"succeeded", "failed", "timed_out"}:
            break
        time.sleep(0.05)
    else:
        pytest.fail("selected job did not reach a terminal state")
    result = subprocess.run([*prefix, "result", "--job-id", job_id], cwd=ROOT,
                            capture_output=True, text=True, check=True)
    normalized = json.loads(result.stdout)
    assert normalized["execution_status"] == "succeeded"
    assert normalized["status"] == "partial"  # No backend report means no measurement.
    saved = tmp_path / "state" / job_id / "result.json"
    assert json.loads(saved.read_text()) == normalized
