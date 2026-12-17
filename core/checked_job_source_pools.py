"""Derive fixed-top Verilog candidate pools from verified Perf effective jobs."""

from __future__ import annotations

import hashlib
import json
import re
from pathlib import Path
from typing import Any, Mapping

from core.source_receipt import SourceReceiptError, verify_source_snapshot
from core.verilog_source_discovery import SourceDiscoveryError


_REQUIRED_STAGES = {"asic", "fpga_metrics"}
_STAGES = _REQUIRED_STAGES | {"fpga_hardware"}


def _digest(value: Any) -> str:
    return hashlib.sha256(json.dumps(
        value, sort_keys=True, separators=(",", ":"), ensure_ascii=False,
        allow_nan=False,
    ).encode()).hexdigest()


def _saved_assets(snapshot: Mapping[str, Any], field: str) -> dict[str, Path]:
    entries = snapshot.get(field)
    if not isinstance(entries, list):
        raise SourceDiscoveryError(f"invalid checked asset list: {field}")
    result: dict[str, Path] = {}
    for entry in entries:
        if (not isinstance(entry, dict) or not isinstance(entry.get("role"), str)
                or not entry["role"] or not isinstance(entry.get("path"), str)
                or entry["role"] in result):
            raise SourceDiscoveryError(f"invalid checked asset: {field}")
        result[entry["role"]] = Path(entry["path"])
    return result


def build_discovery_spec_from_checked_jobs(
    bundle: Mapping[str, Any], *, source_root: Path,
) -> tuple[dict[str, Any], dict[str, Any]]:
    """Verify saved jobs/snapshots and derive stage pools without choosing a top.

    The base list must come from an independently reviewed Discover source set.
    A base path absent from every checked job cannot be pinned here and fails.
    """
    if not isinstance(bundle, Mapping) or bundle.get("kind") != "perf-checked-stage-jobs":
        raise SourceDiscoveryError("invalid checked job bundle")
    stages = bundle.get("stages")
    base = bundle.get("base_files")
    if (not isinstance(stages, dict) or not _REQUIRED_STAGES.issubset(stages)
            or set(stages) - _STAGES or not isinstance(base, list) or not base
            or any(not isinstance(name, str) for name in base)
            or len(base) != len(set(base))):
        raise SourceDiscoveryError("invalid checked stages or base files")
    patch_sha = bundle.get("prepared_patch_sha256")
    if patch_sha is not None and (not isinstance(patch_sha, str)
                                  or not re.fullmatch(r"[0-9a-f]{64}", patch_sha)):
        raise SourceDiscoveryError("invalid optional preparation patch pin")

    identity: tuple[str, str, str, str] | None = None
    candidates: list[str] = []
    hashes: dict[str, str] = {}
    modes: dict[str, dict[str, Any]] = {}
    pins: dict[str, Any] = {}
    for stage in ("asic", "fpga_metrics", "fpga_hardware"):
        if stage not in stages:
            continue
        entry = stages[stage]
        if (not isinstance(entry, dict)
                or not {"effective_job", "source_snapshot"}.issubset(entry)
                or set(entry) - {"effective_job", "source_snapshot", "frontend_profile"}):
            raise SourceDiscoveryError(f"invalid checked stage entry: {stage}")
        profile = entry.get("frontend_profile", {})
        if (not isinstance(profile, dict)
                or set(profile) - {"graph_frontend", "language_standard",
                                   "single_unit", "frontend_single_unit",
                                   "required_library_files"}
                or profile.get("graph_frontend", "yosys") not in {"yosys", "slang"}
                or profile.get("language_standard", "1800-2017") not in {
                    "1364-2005", "1800-2017", "1800-2023"}
                or type(profile.get("single_unit", False)) is not bool
                or type(profile.get("frontend_single_unit", False)) is not bool
                or not isinstance(profile.get("required_library_files", []), list)
                or any(not isinstance(name, str) for name in
                       profile.get("required_library_files", []))):
            raise SourceDiscoveryError(f"invalid checked frontend profile: {stage}")
        job = entry["effective_job"]
        snapshot = entry["source_snapshot"]
        if not isinstance(job, dict) or not isinstance(snapshot, dict):
            raise SourceDiscoveryError(f"invalid checked job or snapshot: {stage}")
        if (profile.get("frontend_single_unit", False)
                and job.get("frontend") != "slang"):
            raise SourceDiscoveryError(f"invalid checked frontend profile: {stage}")
        try:
            verify_source_snapshot(
                snapshot, job, source_root=source_root,
                target_assets=_saved_assets(snapshot, "target_assets"),
                generated_files=_saved_assets(snapshot, "generated_files"),
            )
        except SourceReceiptError as exc:
            raise SourceDiscoveryError(f"unchecked source job: {stage}: {exc.code}") from exc

        design = job.get("design")
        options = job.get("tool_options")
        if (job.get("stage") != stage or not isinstance(design, dict)
                or design.get("top_module") != job.get("top")
                or not isinstance(options, dict)
                or not isinstance(options.get("defines"), list)
                or any(not isinstance(value, str) for value in options["defines"])
                or options.get("flags") != []
                or any(design.get(field) not in ({}, None)
                       for field in ("verilog_params", "vhdl_generics",
                                     "generator_inputs", "selected_values"))
                or job.get("vhdl_libraries") != {}
                or job.get("execution") not in ({}, None)):
            raise SourceDiscoveryError(f"unsupported checked job profile: {stage}")
        files = job["rtl_files"]
        if not files or any(Path(name).suffix.lower() not in {".v", ".sv"}
                            for name in files):
            raise SourceDiscoveryError(f"non-Verilog checked source pool: {stage}")
        selected_identity = tuple(job.get(key) for key in
                                  ("config_key", "core_digest", "source_revision", "top"))
        if (any(not isinstance(value, str) or not value for value in selected_identity)
                or (identity is not None and selected_identity != identity)):
            raise SourceDiscoveryError("checked jobs disagree on core identity or top")
        identity = selected_identity
        for record in snapshot["ordered_rtl"]:
            name = record["path"]
            digest = record["sha256"]
            if name in hashes and hashes[name] != digest:
                raise SourceDiscoveryError(f"checked jobs disagree on source bytes: {name}")
            if name not in hashes:
                candidates.append(name)
                hashes[name] = digest
        modes[stage] = {
            "defines": options["defines"], "candidate_files": files,
            "include_dirs": job["include_dirs"],
            **profile,
        }
        pins[stage] = {
            "effective_job_digest": snapshot["effective_job_digest"],
            "source_snapshot_sha256": _digest(snapshot),
            "stage_digest": snapshot["stage_digest"],
            "frontend": job["frontend"],
            "frontend_profile": profile,
        }

    if any(name not in hashes for name in base):
        raise SourceDiscoveryError("base source absent from checked jobs")
    assert identity is not None
    spec = {
        "source_revision": identity[2],
        "prepared_patch_sha256": patch_sha,
        "top": identity[3], "base_files": base,
        "candidate_files": candidates, "candidate_sha256": hashes,
        "include_dirs": [], "stages": modes,
    }
    return spec, {
        "checked_job_bundle_sha256": _digest(bundle),
        "core_digest": identity[1], "config_key": identity[0],
        "stage_pins": pins,
    }
