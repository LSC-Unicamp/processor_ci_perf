"""Pure result receipt controls for one bounded Phase 1 job."""

from __future__ import annotations

import hashlib
import json
from pathlib import Path

import pytest

from core.phase1_results import ResultError, normalize_result


def _sha(raw: bytes) -> str:
    return hashlib.sha256(raw).hexdigest()


def _receipt(path: Path, raw: bytes) -> dict[str, str]:
    path.write_bytes(raw)
    return {"path": str(path), "sha256": _sha(raw)}


def _case(tmp_path: Path, *, stage: str = "fpga_metrics", last_stage: str = "synthesis",
          status: str = "succeeded", expected: tuple[str, ...] = ("cell_count",)):
    plan = {
        "kind": "perf-job-plan", "schema_version": "1.0.0", "job_id": "job-1",
        "stage": stage, "neutral_digest": "n" * 64, "target_digest": "t" * 64,
        "ordered_inputs": [], "top": "top", "clock": {"port": "clk", "period_ns": 10},
        "frontend": {"name": "yosys", "version": "1", "sha256": "f" * 64},
        "argv": ["yosys", "-p", "synth"], "env": {}, "cwd": str(tmp_path),
        "limits": {"wall_seconds": 5, "memory_bytes": 1000000, "workers": 1},
        "expected_outputs": [], "expected_metrics": list(expected),
    }
    raw = json.dumps(plan, sort_keys=True, separators=(",", ":"),
                     ensure_ascii=False, allow_nan=False).encode()
    plan["plan_digest"] = _sha(raw)
    stdout = _receipt(tmp_path / "stdout.log", b"done\n")
    stderr = _receipt(tmp_path / "stderr.log", b"")
    report = _receipt(tmp_path / "report.json", b'{"cell_count":0}')
    implementation = _receipt(tmp_path / "mapped.json", b"placed")
    execution = {
        "kind": "perf-job-execution", "schema_version": "1.0.0",
        "job_id": plan["job_id"], "plan_digest": plan["plan_digest"],
        "status": status, "exit_code": 0 if status == "succeeded" else 1,
        "last_stage": last_stage, "stdout": stdout, "stderr": stderr,
        "artifacts": [report, implementation],
    }
    observations = {
        "raw_report_sha256": report["sha256"], "report_complete": True,
        "report_format": "json",
        "metrics": {"cell_count": {"value": 0, "unit": "count",
                                    "report_sha256": report["sha256"]}},
        "context": {"design_boundary": "bare_core", "clock_bound": True,
                    "implementation_stage": last_stage,
                    "implementation_evidence_sha256": implementation["sha256"]},
    }
    return plan, execution, observations, Path(report["path"])


def test_synthesis_zero_is_valid_but_partial(tmp_path: Path) -> None:
    plan, execution, observations, report = _case(tmp_path)
    result = normalize_result(plan, execution, observations=observations,
                              raw_report_path=report)
    assert result["status"] == "partial"
    assert result["metrics"]["cell_count"]["value"] == 0
    assert result["context"]["corner"] is None
    assert result["raw"]["report"]["sha256"] == _sha(report.read_bytes())


def test_implementation_timing_requires_bound_evidence(tmp_path: Path) -> None:
    plan, execution, observations, report = _case(
        tmp_path, last_stage="placed", expected=("fmax_mhz",))
    observations["metrics"] = {"fmax_mhz": {"value": 97.5, "unit": "MHz",
                                               "report_sha256": _sha(report.read_bytes())}}
    result = normalize_result(plan, execution, observations=observations,
                              raw_report_path=report)
    assert result["status"] == "measured"
    observations["context"]["clock_bound"] = False
    result = normalize_result(plan, execution, observations=observations,
                              raw_report_path=report)
    assert result["status"] == "partial"
    assert result["metrics"] == {}
    assert "timing_unqualified" in result["validity_reasons"]
    observations["metrics"] = {"wns_ns": {"value": 0.0, "unit": "ns",
                                            "report_sha256": _sha(report.read_bytes())}}
    result = normalize_result(plan, execution, observations=observations,
                              raw_report_path=report)
    assert "wns_ns" not in result["metrics"]


def test_truncated_json_report_cannot_be_measured(tmp_path: Path) -> None:
    plan, execution, observations, report = _case(
        tmp_path, last_stage="process", expected=("cell_count",))
    observations["context"]["implementation_stage"] = "placed"
    report.write_bytes(b"{")
    execution["artifacts"][0]["sha256"] = _sha(report.read_bytes())
    observations["raw_report_sha256"] = _sha(report.read_bytes())
    observations["metrics"]["cell_count"]["report_sha256"] = _sha(report.read_bytes())
    result = normalize_result(plan, execution, observations=observations,
                              raw_report_path=report)
    assert result["status"] == "partial"
    assert result["metrics"] == {}
    assert "malformed_report" in result["validity_reasons"]
    report.write_bytes(b'{"cell_count":5}')
    execution["artifacts"][0]["sha256"] = _sha(report.read_bytes())
    observations["raw_report_sha256"] = _sha(report.read_bytes())
    observations["metrics"]["cell_count"]["report_sha256"] = _sha(report.read_bytes())
    result = normalize_result(plan, execution, observations=observations,
                              raw_report_path=report)
    assert result["status"] == "partial"
    assert "contradictory_metric:cell_count" in result["validity_reasons"]


def test_missing_malformed_and_changed_evidence_fail_closed(tmp_path: Path) -> None:
    plan, execution, observations, report = _case(tmp_path)
    for value in (None, "N/A", float("nan"), float("inf")):
        observations["metrics"]["cell_count"]["value"] = value
        result = normalize_result(plan, execution, observations=observations,
                                  raw_report_path=report)
        assert result["status"] == "partial"
        assert result["metrics"] == {}
    observations["metrics"].clear()
    result = normalize_result(plan, execution, observations=observations,
                              raw_report_path=report)
    assert "empty_measurements" in result["validity_reasons"]
    report.write_bytes(b"truncated")
    with pytest.raises(ResultError, match="raw_evidence_changed"):
        normalize_result(plan, execution, observations=observations,
                         raw_report_path=report)
    plan["top"] = "changed"
    with pytest.raises(ResultError, match="invalid_plan"):
        normalize_result(plan, execution, observations=observations)


def test_exact_failure_attribution_and_unsupported(tmp_path: Path) -> None:
    plan, execution, observations, report = _case(tmp_path, status="failed")
    execution["stderr"] = _receipt(tmp_path / "stderr.log", b"ERROR: missing module ram32\n")
    result = normalize_result(plan, execution, observations=observations,
                              raw_report_path=report)
    assert result["status"] == "failed"
    assert result["diagnosis"]["code"] == "source_closure"
    proposal = result["repair_proposal"]
    assert proposal["owner"] == "Discover"
    assert proposal["original_plan_digest"] == plan["plan_digest"]
    assert proposal["evidence"]["log_sha256"] == execution["stderr"]["sha256"]
    assert proposal["status"] == "candidate_only"
    execution["status"] = "unsupported"
    result = normalize_result(plan, execution, observations=observations,
                              raw_report_path=report)
    assert result["status"] == "unsupported"
    assert result["repair_proposal"] is None
