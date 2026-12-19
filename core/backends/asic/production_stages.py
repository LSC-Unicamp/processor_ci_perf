"""Bind ASIC synthesis checkpoints to one production job's pinned outputs."""

from __future__ import annotations

import hashlib
import json
from pathlib import Path
from typing import Any, Mapping

from scripts.asic_synthesis_stages import capture_synthesis_stages


def _stage_names(platform: str, top: str) -> tuple[str, ...]:
    base = f"{platform}/{top}/base"
    return (
        f"results/{base}/1_1_yosys_canonicalize.rtlil",
        f"logs/{base}/1_1_yosys_canonicalize.log",
        "live_design.json",
        "live_design.log",
        f"results/{base}/1_2_yosys.v",
        f"logs/{base}/1_2_yosys.log",
        f"reports/{base}/synth_check.txt",
        f"reports/{base}/synth_stat.txt",
    )


def expected_stage_outputs(platform: str, top: str) -> tuple[str, ...]:
    """Output names a selected ORFS production plan must pin for this gate."""
    from scripts.asic_synthesis_stages import _PLATFORM, _TOP
    if not _PLATFORM.fullmatch(platform) or not _TOP.fullmatch(top):
        raise ValueError("invalid_asic_stage_target")
    return (*_stage_names(platform, top),
            f"results/{platform}/{top}/base/mem.json",
            "synthesis_stages.json")


def _sha(path: Path) -> str:
    if path.is_symlink() or not path.is_file():
        raise ValueError("changed_asic_stage_artifact")
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def capture_production_synthesis_stages(
    plan: Mapping[str, Any], execution: Mapping[str, Any],
) -> dict[str, Any]:
    """Report stages using only files named in the plan and hashed by the run.

    A legacy plan without a gate remains readable, but cannot qualify the new
    production stage contract. This reader neither executes tools nor promotes
    an intermediate checkpoint into a completed ASIC result.
    """
    if (plan.get("stage") != "asic"
        or execution.get("plan_digest") != plan.get("plan_digest")
        or execution.get("job_id") != plan.get("job_id")):
        raise ValueError("asic_stage_plan_mismatch")
    profile = plan.get("input_receipt", {}).get("target_profile", {})
    platform, top = profile.get("platform"), plan.get("top")
    if not isinstance(platform, str) or not isinstance(top, str):
        raise ValueError("invalid_asic_stage_target")
    # Validate path components through the same strict parser used for the
    # exploratory receipt before constructing paths from them.
    from scripts.asic_synthesis_stages import _PLATFORM, _TOP
    if not _PLATFORM.fullmatch(platform) or not _TOP.fullmatch(top):
        raise ValueError("invalid_asic_stage_target")
    output = Path(plan["results_dir"])
    if not output.is_dir() or output.is_symlink():
        raise ValueError("invalid_asic_stage_results")
    expected = plan.get("expected_outputs")
    records = execution.get("artifacts")
    if not isinstance(expected, list) or not isinstance(records, list):
        raise ValueError("invalid_asic_stage_receipt")
    planned = set(expected)
    if len(planned) != len(expected):
        raise ValueError("invalid_asic_stage_receipt")
    recognized = set(_stage_names(platform, top))
    recognized.update({f"results/{platform}/{top}/base/mem.json", "run.log",
                       "synthesis_stages.json"})
    pinned: dict[str, str] = {}
    for record in records:
        if not isinstance(record, Mapping):
            raise ValueError("invalid_asic_stage_receipt")
        path, digest = record.get("path"), record.get("sha256")
        if not isinstance(path, str) or not isinstance(digest, str):
            raise ValueError("invalid_asic_stage_receipt")
        try:
            name = Path(path).relative_to(output).as_posix()
        except ValueError as exc:
            raise ValueError("unbound_asic_stage_artifact") from exc
        if name not in recognized:
            continue
        if name not in planned or name in pinned or path != str(output / name):
            raise ValueError("unbound_asic_stage_artifact")
        file = output / name
        if file.is_symlink() or not file.is_file() or _sha(file) != digest:
            raise ValueError("changed_asic_stage_artifact")
        pinned[name] = digest
    # The stage parser must not see any unpinned file under a recognized name.
    for name in recognized:
        file = output / name
        if (file.exists() or file.is_symlink()) and name not in pinned:
            raise ValueError("unbound_asic_stage_artifact")
    code = 124 if execution.get("status") == "timed_out" else execution.get("exit_code")
    if code is not None and (type(code) is not int):
        raise ValueError("invalid_asic_stage_exit_code")
    stages = capture_synthesis_stages(output, platform, top, code)
    # Rehash after parsing so an artifact cannot be changed between pin check
    # and stage capture without making the result fail closed.
    if any(_sha(output / name) != digest for name, digest in pinned.items()):
        raise ValueError("changed_asic_stage_artifact")
    mandatory = set(_stage_names(platform, top)) | {"synthesis_stages.json"}
    coverage = "complete" if mandatory <= planned else "legacy_or_incomplete"
    saved_receipt = pinned.get("synthesis_stages.json")
    if saved_receipt is not None:
        try:
            saved = json.loads((output / "synthesis_stages.json").read_text())
        except (OSError, ValueError) as exc:
            raise ValueError("invalid_asic_stage_receipt") from exc
        if saved != stages:
            raise ValueError("asic_stage_receipt_mismatch")
    qualified = (coverage == "complete" and saved_receipt is not None
                 and execution.get("status") == "succeeded"
                 and execution.get("exit_code") == 0
                 and all(stage["status"] == "completed"
                         for stage in stages["stages"].values()))
    reason = ("qualified" if qualified else
              "legacy_or_incomplete_plan" if coverage != "complete" else
              "missing_stage_receipt" if saved_receipt is None else
              "execution_not_succeeded" if (execution.get("status") != "succeeded"
                                            or execution.get("exit_code") != 0) else
              "stage_not_completed")
    return {
        "kind": "perf-asic-production-synthesis-stages",
        "schema_version": 1,
        "plan_digest": plan["plan_digest"],
        "execution_status": execution.get("status"),
        "coverage": coverage,
        "qualified": qualified,
        "reason": reason,
        "stages": stages,
        "artifact_sha256": {name: pinned[name] for name in sorted(pinned)},
    }
