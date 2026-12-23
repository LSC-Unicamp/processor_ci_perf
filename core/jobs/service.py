"""One selected Perf job service for the CLI and optional MCP facade.

The service is deliberately driven by an operator-owned selection catalog.
Clients select a stage and target ID; they cannot supply a command line to an
MCP operation. The catalog itself is a pinned local input, not a repair
proposal or a neutral core document.
"""

from __future__ import annotations

import json
import os
from pathlib import Path
from typing import Any, Mapping

from core.jobs.inputs import resolve_inputs, verify_inputs
from core.jobs.runner import get_job, plan_job, start_job
from core.jobs.results import normalize_result

STAGES = frozenset({"asic", "fpga_metrics", "fpga_hardware"})


class Phase1ServiceError(ValueError):
    def __init__(self, code: str, detail: str = ""):
        self.code = code
        self.detail = detail
        super().__init__(f"{code}: {detail}" if detail else code)


def _path(value: Any, field: str) -> Path:
    if not isinstance(value, str) or not value:
        raise Phase1ServiceError("invalid_catalog", field)
    path = Path(value)
    if not path.is_absolute():
        raise Phase1ServiceError("relative_catalog_path", field)
    return path


class Phase1Service:
    """Serve only stage/target pairs enumerated by a local fixed catalog."""

    def __init__(self, catalog: Mapping[str, Any]):
        if (not isinstance(catalog, Mapping)
                or catalog.get("kind") != "perf-phase1-catalog"
                or catalog.get("schema_version") != "1.0.0"
                or not isinstance(catalog.get("selections"), Mapping)):
            raise Phase1ServiceError("invalid_catalog", "$")
        self._catalog = dict(catalog)
        self._state_root = _path(catalog.get("state_root"), "state_root")

    @classmethod
    def from_file(cls, path: str | Path) -> "Phase1Service":
        catalog_path = Path(path).resolve(strict=True)
        with catalog_path.open(encoding="utf-8") as stream:
            return cls(json.load(stream))

    def _selection(self, stage: str, target_id: str) -> Mapping[str, Any]:
        if stage not in STAGES:
            raise Phase1ServiceError("unsupported_stage", str(stage))
        if not isinstance(target_id, str) or not target_id:
            raise Phase1ServiceError("unsupported_target", str(target_id))
        record = self._catalog["selections"].get(f"{stage}:{target_id}")
        if not isinstance(record, Mapping):
            raise Phase1ServiceError("unsupported_target", target_id)
        required = {"config", "target_profile", "source_root", "target_root",
                    "tool_path", "argv", "environment", "expected_outputs"}
        if required - record.keys():
            raise Phase1ServiceError("invalid_catalog", f"{stage}:{target_id}")
        if (not isinstance(record["argv"], list)
                or not record["argv"]
                or any(not isinstance(arg, str) or not arg for arg in record["argv"])):
            raise Phase1ServiceError("invalid_catalog", "argv")
        if (not isinstance(record["environment"], Mapping)
                or not isinstance(record["expected_outputs"], list)):
            raise Phase1ServiceError("invalid_catalog", "environment/expected_outputs")
        return record

    def _resolve_inputs(self, stage: str, target_id: str) -> dict[str, Any]:
        record = self._selection(stage, target_id)
        receipt = resolve_inputs(
            _path(record["config"], "config"),
            _path(record["target_profile"], "target_profile"),
            stage,
            source_root=_path(record["source_root"], "source_root"),
            target_root=_path(record["target_root"], "target_root"),
            generated_files=record.get("generated_files"),
            catalog_path=_path(record["source_catalog"], "source_catalog")
            if record.get("source_catalog") else None,
            discovery_report=_path(record["discovery_report"], "discovery_report")
            if record.get("discovery_report") else None,
            discovery_report_sha256=record.get("discovery_report_sha256"),
            admitted_config_sha256=record.get("admitted_config_sha256"),
        )
        if receipt.get("target_profile", {}).get("target_id") != target_id:
            raise Phase1ServiceError("target_id_mismatch", target_id)
        return receipt

    def plan_job(self, stage: str, target_id: str, *,
                 expected_outputs: list[str] | None = None) -> dict[str, Any]:
        record = self._selection(stage, target_id)
        inputs = self._resolve_inputs(stage, target_id)
        return plan_job(
            inputs,
            tool_path=_path(record["tool_path"], "tool_path"),
            argv=record["argv"],
            environment=record["environment"],
            expected_outputs=(record["expected_outputs"] if expected_outputs is None
                              else expected_outputs),
            expected_metrics=record.get("expected_metrics", []),
            memory_profile_digest=record.get("memory_profile_digest"),
            staged_inputs=record.get("staged_inputs"),
            state_root=self._state_root,
        )

    def inspect_job(self, stage: str, target_id: str) -> dict[str, Any]:
        return self.plan_job(stage, target_id)

    def start_job(self, stage: str, target_id: str) -> dict[str, Any]:
        record = self._selection(stage, target_id)
        plan = self.plan_job(stage, target_id)
        verify_inputs(
            plan["input_receipt"],
            _path(record["config"], "config"),
            _path(record["target_profile"], "target_profile"),
            stage,
            source_root=_path(record["source_root"], "source_root"),
            target_root=_path(record["target_root"], "target_root"),
            generated_files=record.get("generated_files"),
            catalog_path=_path(record["source_catalog"], "source_catalog")
            if record.get("source_catalog") else None,
            discovery_report=_path(record["discovery_report"], "discovery_report")
            if record.get("discovery_report") else None,
            discovery_report_sha256=record.get("discovery_report_sha256"),
            admitted_config_sha256=record.get("admitted_config_sha256"),
        )
        return start_job(plan)

    def get_job(self, job_id: str) -> dict[str, Any]:
        if not isinstance(job_id, str) or not job_id:
            raise Phase1ServiceError("invalid_job_id")
        return get_job(job_id, state_root=self._state_root)

    def get_result(self, job_id: str) -> dict[str, Any]:
        state = self.get_job(job_id)
        if state.get("status") not in {"succeeded", "failed", "timed_out", "unsupported"}:
            raise Phase1ServiceError("job_not_terminal", job_id)
        plan_path = self._state_root / job_id / "plan.json"
        try:
            with plan_path.open(encoding="utf-8") as stream:
                plan = json.load(stream)
        except (OSError, ValueError) as exc:
            raise Phase1ServiceError("missing_plan", job_id) from exc
        execution = state.get("receipt")
        if not isinstance(plan, Mapping) or not isinstance(execution, Mapping):
            raise Phase1ServiceError("missing_receipt", job_id)
        report_candidates = [Path(item["path"])
                             for item in execution.get("artifacts", [])
                             if isinstance(item, Mapping)
                             and isinstance(item.get("path"), str)
                             and Path(item["path"]).suffix in {".csv", ".rpt"}]
        raw_report = report_candidates[0] if len(report_candidates) == 1 else None
        result = normalize_result(plan, execution, raw_report_path=raw_report)
        result_path = self._state_root / job_id / "result.json"
        encoded = (json.dumps(result, sort_keys=True, allow_nan=False, indent=2)
                   + "\n").encode("utf-8")
        temporary = result_path.with_name(f"result.{os.getpid()}.tmp")
        try:
            with temporary.open("xb") as stream:
                stream.write(encoded)
                stream.flush()
                os.fsync(stream.fileno())
            os.replace(temporary, result_path)
        finally:
            temporary.unlink(missing_ok=True)
        return result

    def get_repair(self, job_id: str) -> dict[str, Any] | None:
        return self.get_result(job_id).get("repair_proposal")
