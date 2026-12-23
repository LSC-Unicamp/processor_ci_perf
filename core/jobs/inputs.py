"""Resolve and pin a neutral Perf job before any synthesis tool is launched."""

from __future__ import annotations

import hashlib
import json
import re
import subprocess
from pathlib import Path
from typing import Any, Mapping

from processor_ci_configuration_contracts import (
    ContractError, LegacyCoreDocument, canonical_digest, load_core, resolve_job,
)

from core.discovery.baseline import BaselineError, _check_revision, _check_tracked_sources, _prepared_pin
from core.jobs.source_receipt import SourceReceiptError, capture_source_snapshot
from core.jobs.discover_lineage import DiscoverLineageError, admit_discover_lineage


_STAGE_BACKENDS = {
    "asic": {"orfs", "yosys"},
    "fpga_metrics": {"yosys", "vivado"},
    "fpga_hardware": {"yosys", "vivado"},
}
_PROFILE_KEYS = {
    "kind", "schema_version", "stage", "target_id", "platform", "backend",
    "frontend", "clock", "execution_limits", "assets", "execution_defaults",
}
_HEX = re.compile(r"[0-9a-f]{64}\Z")


class Phase1InputError(ValueError):
    def __init__(self, code: str, path: str):
        self.code = code
        self.path = path
        super().__init__(f"{code}: {path}")


def _sha(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def _json_file(path: str | Path, label: str) -> tuple[dict[str, Any], str]:
    given = Path(path)
    try:
        resolved = given.resolve(strict=True)
        if not resolved.is_file():
            raise Phase1InputError("nonregular_input", str(given))
        data = resolved.read_bytes()
    except (OSError, RuntimeError) as exc:
        raise Phase1InputError("missing_input", str(given)) from exc
    try:
        value = json.loads(data)
    except (UnicodeError, json.JSONDecodeError) as exc:
        raise Phase1InputError("invalid_json", str(given)) from exc
    if not isinstance(value, dict):
        raise Phase1InputError("invalid_document", label)
    return value, _sha(data)


def _string(value: Any, path: str) -> str:
    if not isinstance(value, str) or not value.strip():
        raise Phase1InputError("invalid_target_profile", path)
    return value


def _positive_int(value: Any, path: str) -> int:
    if type(value) is not int or value <= 0:
        raise Phase1InputError("invalid_target_profile", path)
    return value


def _profile(profile: Mapping[str, Any], stage: str) -> None:
    if profile.get("kind") != "perf-target-profile" or profile.get("schema_version") != "1.0.0":
        raise Phase1InputError("unsupported_target_profile", "$.target_profile")
    if set(profile) != _PROFILE_KEYS:
        raise Phase1InputError("invalid_target_profile", "$.target_profile.keys")
    if profile.get("stage") != stage:
        raise Phase1InputError("unsupported_target_backend", "$.target_profile.stage")
    backend = _string(profile.get("backend"), "$.target_profile.backend")
    if backend not in _STAGE_BACKENDS[stage]:
        raise Phase1InputError("unsupported_target_backend", "$.target_profile.backend")
    for key in ("target_id", "platform"):
        _string(profile.get(key), f"$.target_profile.{key}")
    frontend = profile.get("frontend")
    if not isinstance(frontend, dict) or set(frontend) != {"name", "version"}:
        raise Phase1InputError("invalid_target_profile", "$.target_profile.frontend")
    for key in ("name", "version"):
        _string(frontend.get(key), f"$.target_profile.frontend.{key}")
    clock = profile.get("clock")
    if not isinstance(clock, dict) or set(clock) != {"port", "period_ns"}:
        raise Phase1InputError("invalid_target_profile", "$.target_profile.clock")
    _string(clock.get("port"), "$.target_profile.clock.port")
    period = clock.get("period_ns")
    if type(period) not in (int, float) or not 0 < period < float("inf"):
        raise Phase1InputError("invalid_target_profile", "$.target_profile.clock.period_ns")
    limits = profile.get("execution_limits")
    if not isinstance(limits, dict) or set(limits) != {"wall_seconds", "memory_bytes", "workers"}:
        raise Phase1InputError("invalid_target_profile", "$.target_profile.execution_limits")
    for key in limits:
        _positive_int(limits[key], f"$.target_profile.execution_limits.{key}")
    if not isinstance(profile.get("execution_defaults"), dict):
        raise Phase1InputError("invalid_target_profile", "$.target_profile.execution_defaults")
    assets = profile.get("assets")
    if not isinstance(assets, list) or not assets:
        raise Phase1InputError("invalid_target_profile", "$.target_profile.assets")
    roles: set[str] = set()
    for i, item in enumerate(assets):
        path = f"$.target_profile.assets[{i}]"
        if not isinstance(item, dict) or set(item) != {"role", "path", "sha256"}:
            raise Phase1InputError("invalid_target_profile", path)
        role = _string(item["role"], f"{path}.role")
        _string(item["path"], f"{path}.path")
        if role in roles:
            raise Phase1InputError("duplicate_asset", f"{path}.role")
        roles.add(role)
        if not isinstance(item["sha256"], str) or not _HEX.fullmatch(item["sha256"]):
            raise Phase1InputError("invalid_target_profile", f"{path}.sha256")
    if "constraint" not in roles:
        raise Phase1InputError("invalid_target_profile", "$.target_profile.assets.constraint")


def _asset_paths(profile: Mapping[str, Any], target_root: Path) -> dict[str, Path]:
    try:
        root = target_root.resolve(strict=True)
    except (OSError, RuntimeError) as exc:
        raise Phase1InputError("missing_target_root", str(target_root)) from exc
    paths: dict[str, Path] = {}
    resolved_names: set[Path] = set()
    for item in profile["assets"]:
        name = item["path"]
        relative = Path(name)
        if relative.is_absolute() or ".." in relative.parts or name in (".", ""):
            raise Phase1InputError("outside_target_root", name)
        given = root / relative
        try:
            actual = given.resolve(strict=True)
        except (OSError, RuntimeError) as exc:
            raise Phase1InputError("missing_asset", name) from exc
        if not actual.is_relative_to(root):
            raise Phase1InputError("outside_target_root", name)
        if not actual.is_file():
            raise Phase1InputError("nonregular_asset", name)
        if actual in resolved_names:
            raise Phase1InputError("duplicate_asset", name)
        resolved_names.add(actual)
        if _sha(actual.read_bytes()) != item["sha256"]:
            raise Phase1InputError("target_asset_changed", name)
        paths[item["role"]] = given
    return paths


def _revision(root: Path, revision: str, prepared: Mapping[str, Any] | None) -> None:
    try:
        _check_revision(root, revision, prepared)
    except BaselineError as exc:
        path = str(exc).partition(": ")[2]
        if exc.code == "tracked_source_dirty":
            changed = subprocess.run(["git", "-C", str(root), "diff", "--name-only", "HEAD"],
                                     capture_output=True, text=True, check=False)
            if changed.returncode == 0 and changed.stdout.strip():
                path = changed.stdout.splitlines()[0]
        raise Phase1InputError(exc.code, path) from exc


def resolve_inputs(
    config_path: str | Path, target_profile_path: str | Path, stage: str, *,
    source_root: str | Path, target_root: str | Path,
    generated_files: Mapping[str, str | Path] | None = None,
    catalog_path: str | Path | None = None,
    discovery_report: str | Path | None = None,
    discovery_report_sha256: str | None = None,
    admitted_config_sha256: str | None = None,
) -> dict[str, Any]:
    """Return a JSON-serializable receipt for one stage and exact target.

    This resolves inputs only. The frontend executable and final argv are
    pinned by the next planning boundary, and no tool is launched here.
    """
    if stage not in _STAGE_BACKENDS:
        raise Phase1InputError("unsupported_stage", str(stage))
    raw, config_sha = _json_file(config_path, "$.config")
    target, target_sha = _json_file(target_profile_path, "$.target_profile")
    _profile(target, stage)
    assets = _asset_paths(target, Path(target_root))
    if raw.get("kind") != "core-config":
        raise Phase1InputError("unsupported_legacy_job", str(config_path))
    try:
        core = load_core(raw)
        if isinstance(core, LegacyCoreDocument):
            raise Phase1InputError("unsupported_legacy_job", str(config_path))
        if raw.get("schema_version") not in ("1.1.0", "1.2.0"):
            raise Phase1InputError("unsupported_neutral_version", str(config_path))
        root = Path(source_root).resolve(strict=True)
        revision = raw["source_revision"]
        prepared = _prepared_pin(raw)
        _revision(root, revision, prepared)
        catalog, catalog_sha = _json_file(catalog_path, "$.catalog") if catalog_path else (None, None)
        job = resolve_job(
            core, stage=stage, source_revision=revision, source_root=root,
            catalog=catalog, defaults=target["execution_defaults"],
            request={"frontend": target["frontend"]["name"],
                     "frontend_version": target["frontend"]["version"]},
            consumer="perf",
        )
        report_pins = (discovery_report, discovery_report_sha256, admitted_config_sha256)
        if any(pin is not None for pin in report_pins) and not all(pin is not None for pin in report_pins):
            raise Phase1InputError("incomplete_discover_pin", "$.discovery_report")
        lineage = None
        if discovery_report is not None:
            source_sets = raw.get("source_sets")
            if not isinstance(source_sets, Mapping):
                raise Phase1InputError("invalid_discover_selection", "$.source_sets")
            lineage = admit_discover_lineage(
                discovery_report, discovery_report_sha256, admitted_config_sha256,
                source_root=root, source_revision=revision,
                rtl_files=job.raw["rtl_files"],
                authored_files=job.raw.get("source_files") or [],
                base_rtl_files=source_sets.get("files"),
            )
        admitted = set(lineage["generated_files"]) if lineage else set()
        if lineage:
            listing = subprocess.run(["git", "-C", str(root), "ls-files", "-z", "--cached"],
                                     capture_output=True, check=False)
            if listing.returncode:
                raise Phase1InputError("tracked_source_listing_failed", str(root))
            tracked = set(listing.stdout.decode("utf-8", "surrogateescape").rstrip("\0").split("\0"))
            selected_untracked = set(job.raw["rtl_files"]) - tracked
            if selected_untracked != admitted:
                raise Phase1InputError("discover_selection_mismatch", "$.rtl_files")
        _check_tracked_sources(root, [name for name in job.raw["rtl_files"] if name not in admitted]
                               + (job.raw.get("source_files") or []))
        snapshot = capture_source_snapshot(
            job.raw, source_root=root, target_assets=assets,
            generated_files=generated_files,
        )
        _revision(root, revision, prepared)
    except (ContractError, BaselineError, SourceReceiptError, DiscoverLineageError,
            KeyError, OSError) as exc:
        if isinstance(exc, ContractError):
            raise Phase1InputError(exc.code, exc.path) from exc
        if isinstance(exc, (BaselineError, SourceReceiptError, DiscoverLineageError)):
            raise Phase1InputError(exc.code, getattr(exc, "path", str(exc).partition(": ")[2])) from exc
        raise Phase1InputError("invalid_neutral_job", str(config_path)) from exc
    digest_payload = {"job": job.digest, "target": canonical_digest(target), "source": snapshot}
    if lineage is not None:
        digest_payload["discover_lineage"] = lineage
    return {
        "kind": "perf-phase1-inputs", "schema_version": "1.0.0", "stage": stage,
        "config_path": str(Path(config_path).resolve()), "config_sha256": config_sha,
        "profile_path": str(Path(target_profile_path).resolve()), "profile_sha256": target_sha,
        "source_root": str(root), "target_root": str(Path(target_root).resolve()),
        "generated_files": {k: str(v) for k, v in (generated_files or {}).items()},
        "catalog_path": str(Path(catalog_path).resolve()) if catalog_path else None,
        "catalog_sha256": catalog_sha,
        **({"discover_lineage": lineage} if lineage is not None else {}),
        "effective_job": job.raw, "effective_job_digest": job.digest,
        "target_profile": target, "target_profile_digest": canonical_digest(target),
        "target_assets": {k: str(v) for k, v in assets.items()},
        "source_snapshot": snapshot,
        "input_digest": canonical_digest(digest_payload),
    }


def verify_inputs(
    saved: Mapping[str, Any], config_path: str | Path, target_profile_path: str | Path,
    stage: str, *, source_root: str | Path, target_root: str | Path,
    generated_files: Mapping[str, str | Path] | None = None,
    catalog_path: str | Path | None = None,
    discovery_report: str | Path | None = None,
    discovery_report_sha256: str | None = None,
    admitted_config_sha256: str | None = None,
) -> None:
    """Recheck all selected bytes and reject drift before a launch."""
    if not isinstance(saved, Mapping) or saved.get("kind") != "perf-phase1-inputs":
        raise Phase1InputError("invalid_input_receipt", "$.kind")
    actual = resolve_inputs(config_path, target_profile_path, stage,
                            source_root=source_root, target_root=target_root,
                            generated_files=generated_files, catalog_path=catalog_path,
                            discovery_report=discovery_report,
                            discovery_report_sha256=discovery_report_sha256,
                            admitted_config_sha256=admitted_config_sha256)
    for field, code in (("config_sha256", "neutral_config_changed"),
                        ("profile_sha256", "target_profile_changed"),
                        ("catalog_sha256", "catalog_changed"),
                        ("effective_job_digest", "neutral_job_changed"),
                        ("target_profile_digest", "target_profile_changed")):
        if saved.get(field) != actual[field]:
            affected = (catalog_path if field == "catalog_sha256" else
                        target_profile_path if "profile" in field else config_path)
            raise Phase1InputError(code, str(affected))
    old = saved.get("source_snapshot")
    new = actual["source_snapshot"]
    if not isinstance(old, Mapping):
        raise Phase1InputError("invalid_input_receipt", "$.source_snapshot")
    for field, code in (("ordered_rtl", "source_changed"),
                        ("authored_sources", "authored_source_changed"),
                        ("target_assets", "target_asset_changed"),
                        ("generated_files", "generated_file_changed")):
        if old.get(field) != new[field]:
            prior = old.get(field, [])
            current = new[field]
            name = next((a.get("path", "$") for a, b in zip(prior, current)
                         if a != b), current[0]["path"] if current else field)
            raise Phase1InputError(code, name)
    if dict(saved) != actual:
        raise Phase1InputError("input_receipt_changed", "$")
