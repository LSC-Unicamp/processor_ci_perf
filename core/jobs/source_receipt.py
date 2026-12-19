"""Fail-closed file snapshot for a proposed Perf synthesis stage.

This is a pre-promotion input guard, not proof that the source graph is
complete or that any frontend has compiled the selected design.
"""

from __future__ import annotations

import hashlib
import json
import stat
from pathlib import Path
from typing import Any, Mapping


STAGES = {"asic", "fpga_metrics", "fpga_hardware"}


class SourceReceiptError(ValueError):
    def __init__(self, code: str, path: str):
        self.code = code
        self.path = path
        super().__init__(f"{code}: {path}")


def _digest(value: Any) -> str:
    try:
        encoded = json.dumps(value, sort_keys=True, separators=(",", ":"),
                             ensure_ascii=False, allow_nan=False).encode("utf-8")
    except (TypeError, ValueError) as exc:
        raise SourceReceiptError("invalid_job", "$") from exc
    return hashlib.sha256(encoded).hexdigest()


def _required_string(value: Any, path: str) -> str:
    if not isinstance(value, str) or not value:
        raise SourceReceiptError("invalid_job", path)
    return value


def _paths(value: Any, path: str, *, unique: bool = True) -> list[str]:
    if not isinstance(value, list) or any(not isinstance(p, str) or not p for p in value):
        raise SourceReceiptError("invalid_job", path)
    if unique and len(value) != len(set(value)):
        raise SourceReceiptError("duplicate_path", path)
    return value


def _inside(root: Path, name: str, *, directory: bool) -> tuple[Path, str]:
    try:
        resolved = (root / name).resolve(strict=True)
    except (OSError, RuntimeError) as exc:
        raise SourceReceiptError("missing_source", name) from exc
    if not resolved.is_relative_to(root):
        raise SourceReceiptError("outside_source_root", name)
    try:
        mode = resolved.stat().st_mode
    except OSError as exc:
        raise SourceReceiptError("missing_source", name) from exc
    if directory and not stat.S_ISDIR(mode):
        raise SourceReceiptError("not_directory", name)
    if not directory and not stat.S_ISREG(mode):
        raise SourceReceiptError("nonregular_source", name)
    return resolved, str(resolved.relative_to(root))


def _hash_file(path: Path) -> str:
    digest = hashlib.sha256()
    try:
        with path.open("rb") as source:
            for chunk in iter(lambda: source.read(1024 * 1024), b""):
                digest.update(chunk)
    except OSError as exc:
        raise SourceReceiptError("unreadable_file", str(path)) from exc
    return digest.hexdigest()


def _source_file(root: Path, name: str) -> dict[str, Any]:
    path, resolved_name = _inside(root, name, directory=False)
    return {"path": name, "resolved_path": resolved_name,
            "sha256": _hash_file(path), "size": path.stat().st_size}


def _assets(values: Mapping[str, str | Path], kind: str) -> list[dict[str, Any]]:
    if not isinstance(values, Mapping):
        raise SourceReceiptError("invalid_assets", kind)
    records = []
    if any(not isinstance(role, str) or not role for role in values):
        raise SourceReceiptError("invalid_asset_role", kind)
    for role in sorted(values):
        try:
            given = Path(values[role])
        except TypeError as exc:
            raise SourceReceiptError("invalid_assets", role) from exc
        if not given.is_absolute():
            raise SourceReceiptError("relative_asset", role)
        try:
            path = given.resolve(strict=True)
        except (OSError, RuntimeError) as exc:
            raise SourceReceiptError("missing_asset", role) from exc
        try:
            mode = path.stat().st_mode
        except OSError as exc:
            raise SourceReceiptError("missing_asset", role) from exc
        if not stat.S_ISREG(mode):
            raise SourceReceiptError("nonregular_asset", role)
        records.append({"role": role, "path": str(given),
                        "resolved_path": str(path), "sha256": _hash_file(path),
                        "size": path.stat().st_size})
    return records


def capture_source_snapshot(
    job: Mapping[str, Any], *, source_root: Path,
    target_assets: Mapping[str, str | Path] | None = None,
    generated_files: Mapping[str, str | Path] | None = None,
) -> dict[str, Any]:
    """Pin an already-resolved effective job and its selected input bytes.

    The neutral contract resolver owns stage membership and VHDL libraries.
    Assets use absolute paths because board/PDK files are outside core sources.
    Headers reachable only through include directories need separate graph
    evidence; this snapshot deliberately does not claim their completeness.
    """
    if not isinstance(job, Mapping) or job.get("kind") != "effective-job":
        raise SourceReceiptError("invalid_job", "$.kind")
    stage = _required_string(job.get("stage"), "$.stage")
    if stage not in STAGES:
        raise SourceReceiptError("unsupported_stage", stage)
    try:
        root = Path(source_root).resolve(strict=True)
    except (OSError, TypeError, RuntimeError) as exc:
        raise SourceReceiptError("missing_source_root", str(source_root)) from exc
    if not root.is_dir():
        raise SourceReceiptError("not_directory", str(root))
    rtl = _paths(job.get("rtl_files"), "$.rtl_files")
    authored = _paths(job.get("source_files", []), "$.source_files", unique=False)
    includes = _paths(job.get("include_dirs"), "$.include_dirs")
    for field in ("core_digest", "source_list_digest", "source_revision", "top",
                  "frontend", "frontend_version"):
        _required_string(job.get(field), f"$.{field}")
    libraries = job.get("vhdl_libraries")
    if not isinstance(libraries, dict) or any(p not in rtl for p in libraries):
        raise SourceReceiptError("invalid_job", "$.vhdl_libraries")
    sources = {"rtl_files": rtl, "source_files": job.get("source_files"),
               "include_dirs": includes, "vhdl_libraries": libraries}
    if _digest(sources) != job["source_list_digest"]:
        raise SourceReceiptError("stage_digest_mismatch", "$.source_list_digest")

    include_records = []
    for name in includes:
        _, resolved_name = _inside(root, name, directory=True)
        include_records.append({"path": name, "resolved_path": resolved_name})
    return {
        "kind": "perf-source-snapshot", "schema_version": "1.0.0",
        "effective_job_digest": _digest(job),
        "base_digest": job["core_digest"],
        "stage_digest": job["source_list_digest"],
        "source_revision": job["source_revision"],
        "source_root": str(root), "stage": stage, "top": job["top"],
        "frontend": job["frontend"], "frontend_version": job["frontend_version"],
        "ordered_rtl": [_source_file(root, name) for name in rtl],
        "authored_sources": [_source_file(root, name) for name in authored],
        "include_dirs": include_records,
        "vhdl_libraries": libraries,
        "target_assets": _assets(target_assets or {}, "target_assets"),
        "generated_files": _assets(generated_files or {}, "generated_files"),
        "include_closure": "unverified",
        "compile_outcome": "not_run",
    }


def verify_source_snapshot(
    snapshot: Mapping[str, Any], job: Mapping[str, Any], *, source_root: Path,
    target_assets: Mapping[str, str | Path] | None = None,
    generated_files: Mapping[str, str | Path] | None = None,
) -> None:
    """Reject changed job membership, file bytes, assets or path resolutions."""
    if not isinstance(snapshot, Mapping) or snapshot.get("kind") != "perf-source-snapshot":
        raise SourceReceiptError("invalid_snapshot", "$.kind")
    actual = capture_source_snapshot(job, source_root=source_root,
                                     target_assets=target_assets,
                                     generated_files=generated_files)
    for field, code in (("effective_job_digest", "job_changed"),
                        ("source_root", "source_root_changed"),
                        ("ordered_rtl", "source_changed"),
                        ("authored_sources", "source_changed"),
                        ("include_dirs", "include_dir_changed"),
                        ("target_assets", "target_asset_changed"),
                        ("generated_files", "generated_file_changed")):
        if snapshot.get(field) != actual[field]:
            raise SourceReceiptError(code, field)
    if dict(snapshot) != actual:
        raise SourceReceiptError("snapshot_changed", "$")
