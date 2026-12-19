"""Collect fail-closed checkpoints from one exploratory ORFS synthesis run.

This reader does not execute tools or turn an intermediate checkpoint into a
completed ASIC result. The caller still decides whether the final mapped top
and structural check qualify the run.
"""

from __future__ import annotations

import hashlib
import json
import re
from pathlib import Path


_COMPLETE_LOG = "End of script."
_ZERO_PROBLEMS = "Found and reported 0 problems."
_TOP = re.compile(r"[A-Za-z_][A-Za-z0-9_$]*\Z")
_PLATFORM = re.compile(r"[A-Za-z0-9_-]+\Z")


def _sha(path: Path) -> str | None:
    if path.is_symlink() or not path.is_file():
        return None
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def _log_complete(path: Path) -> bool:
    if _sha(path) is None:
        return False
    return _COMPLETE_LOG in path.read_text(errors="replace")


def _present(path: Path) -> bool:
    return path.is_symlink() or path.exists()


def _status_from_artifacts(paths: tuple[Path, ...], complete: bool) -> str:
    if any(path.is_symlink() for path in paths):
        return "invalid"
    if complete:
        return "completed"
    return "incomplete" if any(_present(path) for path in paths) else "not_run"


def _live_stage(output: Path, canonical_sha: str | None, top: str) -> dict:
    receipt = output / "live_design.json"
    log = output / "live_design.log"
    receipt_sha, log_sha = _sha(receipt), _sha(log)
    stage = {"status": _status_from_artifacts((receipt, log), False),
             "receipt_sha256": receipt_sha, "log_sha256": log_sha}
    if stage["status"] in {"not_run", "invalid"}:
        return stage
    if receipt_sha is None or log_sha is None or canonical_sha is None:
        return stage
    try:
        data = json.loads(receipt.read_text())
    except (OSError, ValueError):
        stage["status"] = "invalid"
        return stage
    if (not isinstance(data, dict)
        or data.get("top") != top
        or data.get("rtlil_sha256") != canonical_sha
        or data.get("log_sha256") != log_sha
        or not isinstance(data.get("status"), str)
        or data["status"] not in {"live", "empty", "unsupported"}):
        stage["status"] = "invalid"
        return stage
    stage["result"] = data["status"]
    stage["reason"] = data.get("reason")
    if (data["status"] == "live" and _log_complete(log)
        and _ZERO_PROBLEMS in log.read_text(errors="replace")
        and data.get("check_zero_problems") is True
        and isinstance(data.get("generic_cells"), int)
        and not isinstance(data["generic_cells"], bool)
        and data["generic_cells"] > 0
        and isinstance(data.get("top_ports"), list)
        and any(isinstance(port, dict) and port.get("direction") in {"output", "inout"}
                for port in data["top_ports"])):
        stage["status"] = "completed"
    elif data["status"] == "empty":
        stage["status"] = "rejected"
    elif data["status"] == "unsupported":
        stage["status"] = "failed"
    else:
        stage["status"] = "invalid"
    return stage


def capture_synthesis_stages(
    output: Path, platform: str, top: str, exit_code: int | None,
) -> dict:
    """Describe observed canonical, live, mapping, check, and report stages.

    A stage is completed only when its own expected output exists and, where
    applicable, its tool log has a final completion marker. Archived runs with
    no live-design gate correctly report that stage as ``not_run``.
    """
    if not _PLATFORM.fullmatch(platform) or not _TOP.fullmatch(top):
        raise ValueError("invalid_asic_stage_path_component")
    reports = output / "reports" / platform / top / "base"
    results = output / "results" / platform / top / "base"
    logs = output / "logs" / platform / top / "base"
    canonical = results / "1_1_yosys_canonicalize.rtlil"
    canonical_log = logs / "1_1_yosys_canonicalize.log"
    mapped = results / "1_2_yosys.v"
    mapping_log = logs / "1_2_yosys.log"
    check = reports / "synth_check.txt"
    stat = reports / "synth_stat.txt"
    canonical_sha = _sha(canonical)
    canonical_log_sha = _sha(canonical_log)
    canonical_stage = {
        "status": _status_from_artifacts(
            (canonical, canonical_log),
            canonical_sha is not None and _log_complete(canonical_log)),
        "rtlil_sha256": canonical_sha, "log_sha256": canonical_log_sha,
    }
    live_stage = _live_stage(output, canonical_sha, top)
    mapped_sha = _sha(mapped)
    mapping_log_sha = _sha(mapping_log)
    memory_json_sha = _sha(results / "mem.json")
    mapping_complete = (mapped_sha is not None and mapped.stat().st_size > 0
                        and _log_complete(mapping_log))
    mapping_stage = {
        "status": _status_from_artifacts((mapped, mapping_log), mapping_complete),
        "netlist_sha256": mapped_sha, "log_sha256": mapping_log_sha,
        "memory_json_sha256": memory_json_sha,
    }
    if mapping_stage["status"] == "incomplete" and mapping_log_sha is not None:
        text = mapping_log.read_text(errors="replace")
        if "SYNTH_MEMORY_MAX_BITS" in text and "Status: FAIL" in text:
            mapping_stage.update(status="failed", substage="memory_limit")
        elif exit_code == 124:
            substage = ("abc" if "Executing ABC pass" in text
                        and "Re-integrating ABC results." not in text else "other")
            mapping_stage.update(status="timed_out", substage=substage)
        elif exit_code not in (None, 0):
            mapping_stage.update(status="failed", substage="other")
    check_sha = _sha(check)
    check_stage = {
        "status": _status_from_artifacts(
            (check,), check_sha is not None
            and _ZERO_PROBLEMS in check.read_text(errors="replace")),
        "report_sha256": check_sha,
    }
    if check_stage["status"] == "incomplete" and check_sha is not None:
        check_stage["status"] = "failed"
    if check_stage["status"] == "completed" and mapping_stage["status"] != "completed":
        check_stage["status"] = "invalid"
    stat_sha = _sha(stat)
    stat_complete = (stat_sha is not None and re.search(
        rf"(?m)^=== (?:{re.escape(top)}|design hierarchy) ===[ \t]*$",
        stat.read_text(errors="replace")) is not None)
    stat_stage = {
        "status": _status_from_artifacts((stat,), stat_complete),
        "report_sha256": stat_sha,
    }
    if stat_stage["status"] == "completed" and mapping_stage["status"] != "completed":
        stat_stage["status"] = "invalid"
    stages = {"canonicalization": canonical_stage, "live_design": live_stage,
              "cell_mapping": mapping_stage, "structural_check": check_stage,
              "mapped_report": stat_stage}
    completed = [name for name, stage in stages.items()
                 if stage["status"] == "completed"]
    stopped_at = next((name for name, stage in stages.items()
                       if stage["status"] in {"rejected", "failed", "timed_out",
                                              "invalid", "incomplete"}),
                      None)
    if stopped_at is None and exit_code not in (None, 0):
        stopped_at = "unattributed_before_canonicalization" if not completed else "unattributed"
    return {"schema_version": 1, "stages": stages,
            "last_completed_stage": completed[-1] if completed else None,
            "stopped_at": stopped_at,
            "run_log_sha256": _sha(output / "run.log")}
