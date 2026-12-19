"""Production stage reporting uses only declared, execution-pinned outputs."""

from __future__ import annotations

import hashlib
import json
from pathlib import Path

import pytest

from core.backends.asic.production_stages import (
    capture_production_synthesis_stages, expected_stage_outputs)
from scripts.asic_synthesis_stages import capture_synthesis_stages


def _write(root: Path, name: str, content: str) -> str:
    path = root / name
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(content)
    return hashlib.sha256(path.read_bytes()).hexdigest()


def _job(tmp_path: Path, *, gate: bool = True):
    out = tmp_path / "results"
    out.mkdir()
    prefix = "asap7/Core/base"
    canonical = f"results/{prefix}/1_1_yosys_canonicalize.rtlil"
    names = {
        canonical: "module \\Core\n  wire output 1 \\result\nend\n",
        f"logs/{prefix}/1_1_yosys_canonicalize.log": "End of script.\n",
        f"results/{prefix}/1_2_yosys.v": "module Core(output result); assign result = 1'b1; endmodule\n",
        f"logs/{prefix}/1_2_yosys.log": "End of script.\n",
        f"reports/{prefix}/synth_check.txt": "Found and reported 0 problems.\n",
        f"reports/{prefix}/synth_stat.txt": "=== Core ===\n  2 cells\n",
    }
    if gate:
        generic = ("Executing CHECK pass\nFound and reported 0 problems.\n"
                   "Printing statistics.\n=== Core ===\n  2 cells\nEnd of script.\n")
        generic_sha = hashlib.sha256(generic.encode()).hexdigest()
        canonical_sha = hashlib.sha256(names[canonical].encode()).hexdigest()
        names["live_design.log"] = generic
        names["live_design.json"] = json.dumps({
            "status": "live", "reason": "observable_optimized_top", "top": "Core",
            "generic_cells": 2, "check_zero_problems": True,
            "top_ports": [{"name": "result", "direction": "output", "width": 1}],
            "rtlil_sha256": canonical_sha, "log_sha256": generic_sha,
        })
    artifacts = [{"path": str(out / name), "sha256": _write(out, name, content)}
                 for name, content in names.items()]
    if gate:
        receipt = capture_synthesis_stages(out, "asap7", "Core", 0)
        encoded = json.dumps(receipt, sort_keys=True) + "\n"
        artifacts.append({"path": str(out / "synthesis_stages.json"),
                          "sha256": _write(out, "synthesis_stages.json", encoded)})
        names["synthesis_stages.json"] = encoded
    plan = {"stage": "asic", "job_id": "job", "plan_digest": "digest",
            "top": "Core", "results_dir": str(out),
            "expected_outputs": list(names),
            "input_receipt": {"target_profile": {"platform": "asap7"}}}
    execution = {"job_id": "job", "plan_digest": "digest", "status": "succeeded",
                 "exit_code": 0, "artifacts": artifacts}
    return plan, execution, out


def test_complete_production_stages_are_bound_to_plan_and_artifact_hashes(tmp_path):
    plan, execution, out = _job(tmp_path)
    saved = capture_production_synthesis_stages(plan, execution)
    assert saved["coverage"] == "complete"
    assert saved["qualified"] is True
    assert all(stage["status"] == "completed" for stage in saved["stages"]["stages"].values())

    (out / "live_design.log").write_text("changed\n")
    with pytest.raises(ValueError, match="changed_asic_stage_artifact"):
        capture_production_synthesis_stages(plan, execution)


def test_historical_synthesis_cannot_qualify_without_gate(tmp_path):
    plan, execution, out = _job(tmp_path, gate=False)
    saved = capture_production_synthesis_stages(plan, execution)
    assert saved["coverage"] == "legacy_or_incomplete"
    assert saved["qualified"] is False
    assert saved["stages"]["stages"]["live_design"]["status"] == "not_run"

    _write(out, "live_design.json", "{}")
    with pytest.raises(ValueError, match="unbound_asic_stage_artifact"):
        capture_production_synthesis_stages(plan, execution)


def test_saved_receipt_must_match_pinned_stage_files(tmp_path):
    plan, execution, out = _job(tmp_path)
    saved = json.loads((out / "synthesis_stages.json").read_text())
    saved["stages"]["cell_mapping"]["status"] = "not_run"
    altered = json.dumps(saved).encode()
    (out / "synthesis_stages.json").write_bytes(altered)
    for artifact in execution["artifacts"]:
        if artifact["path"] == str(out / "synthesis_stages.json"):
            artifact["sha256"] = hashlib.sha256(altered).hexdigest()
    with pytest.raises(ValueError, match="asic_stage_receipt_mismatch"):
        capture_production_synthesis_stages(plan, execution)


def test_failed_planned_gate_can_report_partial_stages_without_receipt(tmp_path):
    plan, execution, out = _job(tmp_path)
    assert set(plan["expected_outputs"]) <= set(expected_stage_outputs("asap7", "Core"))
    (out / "synthesis_stages.json").unlink()
    execution["artifacts"] = [item for item in execution["artifacts"]
                              if not item["path"].endswith("synthesis_stages.json")]
    execution.update(status="failed", exit_code=2)
    saved = capture_production_synthesis_stages(plan, execution)
    assert saved["coverage"] == "complete"
    assert saved["qualified"] is False
    assert saved["reason"] == "missing_stage_receipt"
