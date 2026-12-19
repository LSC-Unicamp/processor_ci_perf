"""Pinned prelaunch check for the selected FPGA metrics CLI profile.

This builds and verifies an explicit argv without launching synthesis.  It is
kept separate from the legacy CLI until a later reviewed consumer migration.
"""

from __future__ import annotations

from pathlib import Path
from typing import Any, Mapping, Sequence

from processor_ci_configuration_contracts import canonical_digest

from core.jobs.source_receipt import capture_source_snapshot, verify_source_snapshot


class MetricsPrelaunchError(ValueError):
    def __init__(self, code: str, path: str):
        self.code = code
        self.path = path
        super().__init__(f"{code}: {path}")


_TOOL_ROLES = ("python", "yosys", "nextpnr")


def _selection(job: Mapping[str, Any], profile: Mapping[str, Any]) -> None:
    if (not isinstance(job, Mapping) or not isinstance(profile, Mapping)):
        raise MetricsPrelaunchError("invalid_selection", "job/profile")
    if (job.get("kind") != "effective-job" or job.get("stage") != "fpga_metrics"
            or job.get("frontend") != "yosys"):
        raise MetricsPrelaunchError("invalid_job", "job")
    if (profile.get("kind") != "phase0-unpublished-fpga-metrics-target-candidate"
            or profile.get("stage") != "fpga_metrics"
            or profile.get("backend") != "yosys"
            or profile.get("mapping") != "abc9"
            or profile.get("bitstream") is not False):
        raise MetricsPrelaunchError("invalid_profile", "profile")
    if (job.get("top") != profile.get("core_top")
            or job.get("frontend_version") != profile.get("frontend_version")
            or profile.get("top_parameters") != job.get("design", {}).get("verilog_params")
            or profile.get("defines") != job.get("tool_options", {}).get("defines")
            or profile.get("include_dirs") != job.get("include_dirs")
            or job.get("tool_options", {}).get("flags")
            or job.get("vhdl_libraries")
            or job.get("include_dirs")):
        raise MetricsPrelaunchError("selection_mismatch", "job/profile")
    if (not isinstance(profile.get("nextpnr_timeout_seconds"), int)
            or isinstance(profile["nextpnr_timeout_seconds"], bool)
            or profile["nextpnr_timeout_seconds"] <= 0):
        raise MetricsPrelaunchError("invalid_profile", "nextpnr_timeout_seconds")
    if (not isinstance(profile.get("board"), str) or not profile["board"]
            or not isinstance(profile.get("constraint"), Mapping)
            or not isinstance(profile["constraint"].get("path"), str)
            or not isinstance(profile["constraint"].get("sha256"), str)):
        raise MetricsPrelaunchError("invalid_profile", "constraint")


def _paths(perf_root: Path, profile: Mapping[str, Any],
           tool_paths: Mapping[str, Path]) -> dict[str, Path]:
    if not isinstance(tool_paths, Mapping) or set(tool_paths) != set(_TOOL_ROLES):
        raise MetricsPrelaunchError("invalid_tool_paths", "tool_paths")
    constraint_name = Path(profile["constraint"]["path"])
    try:
        resolved_constraint = (perf_root / constraint_name).resolve(strict=True)
    except (OSError, RuntimeError) as exc:
        raise MetricsPrelaunchError("missing_constraint", str(constraint_name)) from exc
    if (constraint_name.is_absolute() or ".." in constraint_name.parts
            or not resolved_constraint.is_relative_to(perf_root)):
        raise MetricsPrelaunchError("invalid_constraint_path", str(constraint_name))
    return {
        "constraint": perf_root / constraint_name,
        "perf_main": perf_root / "main.py",
        "perf_fpga": perf_root / "core" / "fpga.py",
        "yosys_template": perf_root / "templates" / "yosys.j2",
        "board_defines_generator": perf_root / "core" / "board_defines.py",
        **{role: Path(path) for role, path in tool_paths.items()},
    }


def capture_metrics_prelaunch(
    job: Mapping[str, Any], profile: Mapping[str, Any], *, source_root: Path,
    perf_root: Path, tool_paths: Mapping[str, Path], report_path: str,
) -> dict[str, Any]:
    """Seal the selected job, target/tool bytes, and exact prospective argv."""
    _selection(job, profile)
    if not isinstance(report_path, str) or not report_path:
        raise MetricsPrelaunchError("invalid_report_path", "report_path")
    source_root = Path(source_root).resolve(strict=True)
    perf_root = Path(perf_root).resolve(strict=True)
    assets = _paths(perf_root, profile, tool_paths)
    snapshot = capture_source_snapshot(job, source_root=source_root,
                                       target_assets=assets)
    pinned_constraint = profile["constraint"]["sha256"]
    checked_constraint = next(x for x in snapshot["target_assets"]
                              if x["role"] == "constraint")
    if checked_constraint["sha256"] != pinned_constraint:
        raise MetricsPrelaunchError("changed_constraint", checked_constraint["path"])
    sources = snapshot["ordered_rtl"]
    if not sources or any(Path(x["path"]).suffix not in {".v", ".sv"} for x in sources):
        raise MetricsPrelaunchError("unsupported_source", "rtl_files")
    argv = [str(assets["python"].resolve(strict=True)),
            str(assets["perf_main"].resolve(strict=True)),
            "--flow", "fpga", "--technology", profile["board"],
            "--top", job["top"], "--reports", "--report-path", report_path,
            "--no-bitstream", "--fpga-frontend", "yosys",
            "--nextpnr-timeout", str(profile["nextpnr_timeout_seconds"]),
            "--files", *(str(source_root / x["resolved_path"]) for x in sources)]
    return {"kind": "perf-fpga-metrics-prelaunch", "schema_version": "1.0.0",
            "profile_digest": canonical_digest(dict(profile)),
            "source_snapshot": snapshot, "argv": argv}


def verify_metrics_prelaunch(
    saved: Mapping[str, Any], job: Mapping[str, Any], profile: Mapping[str, Any],
    *, source_root: Path, perf_root: Path, tool_paths: Mapping[str, Path],
    report_path: str, actual_argv: Sequence[str],
) -> None:
    """Reject selected-input, target, tool or argv drift immediately prelaunch."""
    if (not isinstance(saved, Mapping)
            or saved.get("kind") != "perf-fpga-metrics-prelaunch"
            or saved.get("schema_version") != "1.0.0"
            or not isinstance(saved.get("source_snapshot"), Mapping)):
        raise MetricsPrelaunchError("invalid_receipt", "saved")
    if canonical_digest(dict(profile)) != saved.get("profile_digest"):
        raise MetricsPrelaunchError("profile_changed", "profile")
    _selection(job, profile)
    assets = _paths(Path(perf_root).resolve(strict=True), profile, tool_paths)
    verify_source_snapshot(saved["source_snapshot"], job,
                           source_root=source_root, target_assets=assets)
    fresh = capture_metrics_prelaunch(
        job, profile, source_root=source_root, perf_root=perf_root,
        tool_paths=tool_paths, report_path=report_path,
    )
    if saved != fresh or list(actual_argv) != fresh["argv"]:
        raise MetricsPrelaunchError("argv_or_receipt_changed", "argv")
