"""Pinned, unverified source candidates for config-to-stage discovery.

The lexical index narrows a later checked stage search. A declaration hint is
never an active HDL binding or evidence that a candidate is synthesizable.
"""

from __future__ import annotations

import hashlib
import posixpath
import re
import subprocess
from pathlib import Path
from typing import Any, Mapping

from processor_ci_configuration_contracts import load_core
from core.config_stage_baseline import BaselineError, _check_revision, _prepared_pin


_HDL_SUFFIXES = {".v", ".sv", ".vh", ".svh", ".vhd", ".vhdl"}
_DECL = re.compile(r"\b(module|interface|package|entity)\s+(?:(?:automatic|static)\s+)?([A-Za-z_][A-Za-z0-9_$]*)\b", re.I)
_INCLUDE = re.compile(r"(?m)^\s*`include\s+\"([^\"\n]+)\"|^\s*#\s*include\s+\"([^\"\n]+)\"")
_COMMENTS = re.compile(r"/\*.*?\*/|//[^\n]*|--[^\n]*", re.S)


class CandidateIndexError(ValueError):
    def __init__(self, code: str, detail: str):
        self.code = code
        super().__init__(f"{code}: {detail}")


def _hash(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def _git(root: Path, *args: str) -> bytes:
    run = subprocess.run(["git", "-C", str(root), *args], capture_output=True, check=False)
    if run.returncode:
        raise CandidateIndexError("git_evidence_unavailable", " ".join(args))
    return run.stdout


def _tracked(root: Path, revision: str, prepared: Mapping[str, Any] | None = None) -> list[str]:
    try:
        _check_revision(root, revision, prepared)
    except BaselineError as exc:
        raise CandidateIndexError(exc.code, str(root)) from exc
    return [name.decode("utf-8", "surrogateescape") for name in
            _git(root, "ls-files", "-z", "--cached").split(b"\0") if name]


def _checked_file(root: Path, name: str) -> Path:
    if not name or Path(name).is_absolute() or ".." in Path(name).parts:
        raise CandidateIndexError("invalid_path", name)
    given = root
    for component in Path(name).parts:
        given = given / component
        if given.is_symlink():
            raise CandidateIndexError("symlink_candidate", name)
    try:
        resolved = given.resolve(strict=True)
    except (OSError, RuntimeError) as exc:
        raise CandidateIndexError("missing_candidate", name) from exc
    if not resolved.is_relative_to(root) or not resolved.is_file():
        raise CandidateIndexError("invalid_candidate", name)
    return resolved


def _hints(text: str) -> tuple[list[dict[str, str]], list[str]]:
    # Strip comments before matching. This is still a lexical hint: macros,
    # conditional compilation and language grammar require a real frontend.
    clean = _COMMENTS.sub(lambda match: "\n" * match.group().count("\n"), text)
    declarations = [{"kind": match.group(1).lower(), "name": match.group(2)}
                    for match in _DECL.finditer(clean)]
    includes = [match.group(1) or match.group(2) for match in _INCLUDE.finditer(clean)]
    return declarations, includes


def index_config_candidates(input_receipt: Mapping[str, Any], config: Mapping[str, Any], *,
                            source_root: Path, max_files: int = 10000,
                            max_bytes: int = 256 * 1024 * 1024) -> dict[str, Any]:
    """Index tracked HDL and pin bytes without changing the selected list.

    A repository scan can add search candidates absent from every authored
    stage list. Its source order is alphabetical and never used as compile
    order. Limits fail closed rather than silently creating an incomplete pool.
    """
    if max_files < 1 or max_bytes < 1:
        raise CandidateIndexError("invalid_budget", "files or bytes")
    core = load_core(config)
    root = source_root.resolve(strict=True)
    if not root.is_dir():
        raise CandidateIndexError("missing_source_root", str(root))
    raw = core.raw
    revision = raw.get("source_revision")
    selected = core.sources("simulation", source_root=root)
    expected_pins = set([*selected["rtl_files"], *(selected["source_files"] or [])])
    if (input_receipt.get("kind") != "perf-discover-simulation-input"
            or input_receipt.get("core_digest") != core.core_digest
            or input_receipt.get("source_revision") != revision
            or input_receipt.get("prepared_source") != _prepared_pin(raw)
            or input_receipt.get("source_root") != str(root)
            or input_receipt.get("ordered_rtl") != selected["rtl_files"]
            or input_receipt.get("include_dirs") != selected["include_dirs"]
            or input_receipt.get("top") != raw["elaboration"]["top"]
            or not isinstance(input_receipt.get("source_sha256"), Mapping)
            or set(input_receipt["source_sha256"]) != expected_pins):
        raise CandidateIndexError("input_selection_mismatch", "lint-backed receipt")
    tracked = _tracked(root, revision, input_receipt.get("prepared_source"))
    tracked_set = set(tracked)
    if any(name not in tracked_set for name in expected_pins):
        raise CandidateIndexError("untracked_selected_source", "simulation files")
    for name, expected in input_receipt["source_sha256"].items():
        if _hash(_checked_file(root, name).read_bytes()) != expected:
            raise CandidateIndexError("selected_source_changed", name)

    normal = core.sources("normal", source_root=root)["rtl_files"]
    roles: dict[str, list[str]] = {name: [] for name in tracked}
    for role, names in (("simulation_selected", selected["rtl_files"]),
                        ("neutral_base", normal)):
        for name in names:
            if name not in roles:
                raise CandidateIndexError("untracked_declared_source", name)
            roles[name].append(role)
    for stage in ("asic", "fpga_metrics", "fpga_hardware"):
        if stage in raw["source_sets"].get("stages", {}):
            for name in core.sources(stage, source_root=root)["rtl_files"]:
                if name not in roles:
                    raise CandidateIndexError("untracked_declared_source", name)
                roles[name].append(f"declared_{stage}")

    names = sorted(name for name in tracked if Path(name).suffix.lower() in _HDL_SUFFIXES)
    if len(names) > max_files:
        raise CandidateIndexError("candidate_budget_exceeded", "file count")
    records: list[dict[str, Any]] = []
    byte_count = 0
    for name in names:
        path = _checked_file(root, name)
        byte_count += path.stat().st_size
        if byte_count > max_bytes:
            raise CandidateIndexError("candidate_budget_exceeded", "total bytes")
        data = path.read_bytes()
        try:
            text = data.decode("utf-8")
            declarations, includes = _hints(text)
            lexical_status = "utf8_hints_unverified"
        except UnicodeDecodeError:
            declarations, includes = [], []
            lexical_status = "non_utf8_no_hints"
        records.append({"path": name, "sha256": _hash(data), "size": len(data),
                        "provenance": ["git_tracked", *roles[name]],
                        "declarations": declarations, "include_literals": includes,
                        "lexical_status": lexical_status})

    providers: dict[str, list[dict[str, str]]] = {}
    for record in records:
        for decl in record["declarations"]:
            key = f"{decl['kind']}:{decl['name']}"
            providers.setdefault(key, []).append({"path": record["path"],
                                                    "sha256": record["sha256"]})
    by_path = {record["path"] for record in records}
    include_hints = []
    for record in records:
        for literal in record["include_literals"]:
            search = [posixpath.normpath(str(Path(record["path"]).parent / literal)),
                      *(posixpath.normpath(str(Path(directory) / literal))
                        for directory in selected["include_dirs"])]
            matches = sorted(set(name for name in search if name in by_path))
            include_hints.append({"from": record["path"], "literal": literal,
                                  "possible_tracked_paths": matches,
                                  "resolution": "unresolved" if not matches else
                                  "ambiguous" if len(matches) > 1 else "single_lexical_hint"})
    if _tracked(root, revision, input_receipt.get("prepared_source")) != tracked:
        raise CandidateIndexError("tracked_manifest_changed", str(root))
    for record in records:
        if _hash(_checked_file(root, record["path"]).read_bytes()) != record["sha256"]:
            raise CandidateIndexError("candidate_changed_during_scan", record["path"])
    return {"kind": "perf-config-candidate-index", "schema_version": "1.0.0",
            "core_digest": core.core_digest, "source_revision": revision,
            "source_root": str(root), "top": raw["elaboration"]["top"],
            "ordered_simulation_rtl": list(selected["rtl_files"]),
            "candidate_count": len(records), "candidate_bytes": byte_count,
            "candidates": records, "provider_hints": providers,
            "duplicate_provider_hints": sorted(key for key, values in providers.items()
                                               if len({entry["path"] for entry in values}) > 1),
            "textual_include_hints": include_hints,
            "scan_scope": "git_tracked_in_root_hdl_only",
            "qualification": "unverified_candidates_no_automatic_selection"}


def lookup_candidates(index: Mapping[str, Any], *, kind: str, name: str) -> dict[str, Any]:
    """Return every lexical provider hint; ambiguity never chooses a source."""
    if index.get("kind") != "perf-config-candidate-index" or not kind or not name:
        raise CandidateIndexError("invalid_index_query", f"{kind}:{name}")
    matches = index.get("provider_hints", {}).get(f"{kind}:{name}", [])
    if not isinstance(matches, list):
        raise CandidateIndexError("invalid_index", f"{kind}:{name}")
    return {"query": {"kind": kind, "name": name}, "matches": matches,
            "status": "absent" if not matches else "one_unverified_hint" if len(matches) == 1
            else "ambiguous_unverified_hints", "selected_source": None}


def verify_candidate_index(index: Mapping[str, Any], input_receipt: Mapping[str, Any],
                           config: Mapping[str, Any], *, source_root: Path) -> None:
    """Recheck the full tracked candidate set before any later search uses it."""
    if index.get("kind") != "perf-config-candidate-index":
        raise CandidateIndexError("invalid_index", "kind")
    fresh = index_config_candidates(input_receipt, config, source_root=source_root,
                                    max_files=max(1, index.get("candidate_count", 0)),
                                    max_bytes=max(1, index.get("candidate_bytes", 0)))
    if dict(index) != fresh:
        raise CandidateIndexError("candidate_index_changed", "recomputed inventory")
