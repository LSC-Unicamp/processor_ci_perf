"""Admit selected generated RTL only from a pinned Discover lineage receipt."""

from __future__ import annotations

import hashlib
import json
import re
import stat
from pathlib import Path
from typing import Any, Mapping


_HEX = re.compile(r"[0-9a-f]{64}\Z")


class DiscoverLineageError(ValueError):
    def __init__(self, code: str, path: str):
        self.code = code
        self.path = path
        super().__init__(f"{code}: {path}")


def _pin(value: Any, path: str) -> str:
    if not isinstance(value, str) or _HEX.fullmatch(value) is None:
        raise DiscoverLineageError("invalid_discover_pin", path)
    return value


def _file(root: Path, name: Any, expected: Any) -> None:
    if (not isinstance(name, str) or not name or Path(name).is_absolute()
            or name in (".", "..") or ".." in Path(name).parts):
        raise DiscoverLineageError("invalid_discover_path", str(name))
    digest = _pin(expected, name)
    given = root / name
    try:
        actual = given.resolve(strict=True)
        if not actual.is_relative_to(root) or not stat.S_ISREG(given.lstat().st_mode):
            raise DiscoverLineageError("invalid_discover_source", name)
        data = actual.read_bytes()
    except (OSError, RuntimeError) as exc:
        raise DiscoverLineageError("missing_discover_source", name) from exc
    if hashlib.sha256(data).hexdigest() != digest:
        raise DiscoverLineageError("discover_source_changed", name)


def _records(root: Path, values: Any, field: str) -> dict[str, str]:
    if not isinstance(values, list) or not values:
        raise DiscoverLineageError("invalid_discover_lineage", field)
    records: dict[str, str] = {}
    for value in values:
        if not isinstance(value, Mapping) or set(value) != {"path", "sha256"}:
            raise DiscoverLineageError("invalid_discover_lineage", field)
        name = value["path"]
        if not isinstance(name, str):
            raise DiscoverLineageError("invalid_discover_path", str(name))
        if name in records:
            raise DiscoverLineageError("duplicate_discover_source", str(name))
        _file(root, name, value["sha256"])
        records[name] = value["sha256"]
    return records


def admit_discover_lineage(
    report_path: str | Path, report_sha256: str, config_sha256: str,
    *, source_root: Path, source_revision: str, rtl_files: list[str],
    authored_files: list[str], base_rtl_files: list[str],
) -> dict[str, Any]:
    """Check immutable report bytes and every selected generated/source pin.

    The report path is supplied by a reviewed job catalog. A report never
    authorizes additional RTL beyond its exact generated_files membership.
    """
    _pin(report_sha256, "discovery_report_sha256")
    _pin(config_sha256, "admitted_config_sha256")
    given = Path(report_path)
    if not given.is_absolute():
        raise DiscoverLineageError("invalid_discover_report", str(given))
    try:
        if not stat.S_ISREG(given.lstat().st_mode):
            raise DiscoverLineageError("invalid_discover_report", str(given))
        data = given.read_bytes()
    except OSError as exc:
        raise DiscoverLineageError("missing_discover_report", str(given)) from exc
    if hashlib.sha256(data).hexdigest() != report_sha256:
        raise DiscoverLineageError("discover_report_changed", str(given))
    try:
        report = json.loads(data)
    except (UnicodeError, ValueError) as exc:
        raise DiscoverLineageError("invalid_discover_report", str(given)) from exc
    if not isinstance(report, Mapping):
        raise DiscoverLineageError("invalid_discover_report", str(given))
    artifact = report.get("canonical_config_artifact")
    provenance = report.get("provenance")
    lineage = report.get("generated_lineage")
    if (report.get("report_kind") != "discovery"
            or report.get("final_status") != "success"
            or report.get("source_revision") != source_revision
            or report.get("source_dirty") is not False
            or report.get("source_pin_reusable") is not True
            or not isinstance(artifact, Mapping)
            or artifact.get("sha256") != config_sha256
            or not isinstance(provenance, Mapping)
            or provenance.get("repository_revision") != source_revision
            or provenance.get("repository_dirty") is not False
            or not isinstance(lineage, Mapping)):
        raise DiscoverLineageError("discover_identity_mismatch", str(given))
    _pin(lineage.get("lineage_id"), "generated_lineage.lineage_id")
    tools = provenance.get("generator_tool_pins")
    if not isinstance(tools, Mapping) or not tools:
        raise DiscoverLineageError("missing_generator_tool_pins", str(given))
    for tool, digest in tools.items():
        if not isinstance(tool, str) or not tool:
            raise DiscoverLineageError("invalid_generator_tool_pin", str(tool))
        _pin(digest, tool)
    generated = _records(source_root, lineage.get("generated_files"), "generated_files")
    authored = _records(source_root, lineage.get("authored_sources"), "authored_sources")
    source_sets = report.get("source_sets")
    if (not isinstance(source_sets, Mapping)
            or not set(generated).issubset(rtl_files)
            or set(generated) & set(authored)
            or source_sets.get("files") != base_rtl_files
            or source_sets.get("source_files") != list(dict.fromkeys(authored_files))
            or not set(authored_files).issubset(authored)):
        raise DiscoverLineageError("discover_selection_mismatch", str(given))
    digests = provenance.get("source_digests")
    if not isinstance(digests, Mapping) or not digests:
        raise DiscoverLineageError("missing_discover_source_digests", str(given))
    for name, digest in digests.items():
        _file(source_root, name, digest)
    if any(digests.get(name) != digest for name, digest in generated.items()):
        raise DiscoverLineageError("discover_generated_digest_mismatch", str(given))
    return {"path": str(given), "sha256": report_sha256,
            "config_sha256": config_sha256, "lineage_id": lineage["lineage_id"],
            "generated_files": generated}
