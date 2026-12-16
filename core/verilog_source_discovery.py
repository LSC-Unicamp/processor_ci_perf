"""Discover reachable Verilog source files from a pinned Yosys hierarchy.

The caller supplies a candidate file universe and stage defines.  This
backend discovers which candidates provide modules in the selected top; it
does not infer defines, textual include closure, or target-specific models.
"""

from __future__ import annotations

import hashlib
import json
import re
import subprocess
import tempfile
from pathlib import Path
from typing import Sequence


_SAFE_TOKEN = re.compile(r"^[A-Za-z0-9_./+\-]+$")
_DEFINE = re.compile(r"^[A-Za-z_][A-Za-z0-9_]*(?:=[A-Za-z0-9_.+\-]+)?$")
_SRC = re.compile(r"^(.*?):[0-9]+\.[0-9]+-[0-9]+\.[0-9]+$")


class SourceDiscoveryError(ValueError):
    pass


def _digest(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def _checked_sources(root: Path, candidate_files: Sequence[str]) -> tuple[dict[Path, str], dict[str, str]]:
    paths: dict[Path, str] = {}
    hashes: dict[str, str] = {}
    for name in candidate_files:
        if (not isinstance(name, str) or not _SAFE_TOKEN.fullmatch(name)
                or Path(name).is_absolute() or ".." in Path(name).parts):
            raise SourceDiscoveryError(f"unsafe source path: {name}")
        try:
            path = (root / name).resolve(strict=True)
        except (OSError, RuntimeError) as exc:
            raise SourceDiscoveryError(f"missing source provider: {name}") from exc
        if not path.is_relative_to(root) or not path.is_file() or path in paths:
            raise SourceDiscoveryError(f"invalid source provider: {name}")
        paths[path] = name
        hashes[name] = _digest(path)
    return paths, hashes


def verify_candidate_hashes(*, source_root: Path, candidate_files: Sequence[str],
                            expected_sha256: dict[str, str]) -> None:
    """Pin the full candidate universe, including stage-ineligible files."""
    if (not candidate_files or any(not isinstance(name, str) for name in candidate_files)
            or len(candidate_files) != len(set(candidate_files))
            or not isinstance(expected_sha256, dict)):
        raise SourceDiscoveryError("invalid candidate universe")
    root = source_root.resolve(strict=True)
    _, observed = _checked_sources(root, candidate_files)
    if observed != expected_sha256:
        raise SourceDiscoveryError("candidate source bytes changed")


def discover_verilog_sources(
    *, source_root: Path, candidate_files: Sequence[str],
    include_dirs: Sequence[str], defines: Sequence[str], top: str,
    yosys: Path, timeout_seconds: int = 120,
) -> dict:
    """Return the active module-provider subset in candidate order.

    Fail closed on missing/duplicate providers, unsafe paths, hierarchy errors,
    or an unexpected Yosys source attribute.  A source file that only provides
    a textual include is outside this module-provider result.
    """
    root = source_root.resolve(strict=True)
    tool = yosys.resolve(strict=True)
    if not _SAFE_TOKEN.fullmatch(str(root)):
        raise SourceDiscoveryError("source root cannot be encoded safely for Yosys")
    if (not candidate_files or len(candidate_files) != len(set(candidate_files))
            or not _SAFE_TOKEN.fullmatch(top)
            or not isinstance(timeout_seconds, int) or timeout_seconds <= 0):
        raise SourceDiscoveryError("invalid discovery input")
    if len(defines) != len(set(defines)) or any(not _DEFINE.fullmatch(x) for x in defines):
        raise SourceDiscoveryError("invalid stage defines")

    paths, hashes = _checked_sources(root, candidate_files)
    includes: list[Path] = []
    for name in include_dirs:
        if (not _SAFE_TOKEN.fullmatch(name) or Path(name).is_absolute()
                or ".." in Path(name).parts):
            raise SourceDiscoveryError(f"unsafe include path: {name}")
        path = (root / name).resolve(strict=True)
        if not path.is_relative_to(root) or not path.is_dir():
            raise SourceDiscoveryError(f"invalid include path: {name}")
        includes.append(path)

    version = subprocess.run([str(tool), "-V"], capture_output=True, text=True,
                             check=True, timeout=timeout_seconds).stdout.strip()
    with tempfile.TemporaryDirectory(prefix="perf-verilog-discovery-") as temp:
        output = Path(temp) / "hierarchy.json"
        script = " ".join(["read_verilog", "-defer", "-sv",
                           *(f"-I{x}" for x in includes),
                           *(f"-D{x}" for x in defines),
                           *(str(path) for path in paths)])
        script += f"; hierarchy -check -top {top}; proc; write_json {output}"
        argv = [str(tool), "-Q", "-T", "-p", script]
        try:
            run = subprocess.run(argv, cwd=root, capture_output=True, text=True,
                                 timeout=timeout_seconds)
        except subprocess.TimeoutExpired as exc:
            raise SourceDiscoveryError("hierarchy timed out") from exc
        if run.returncode != 0 or not output.is_file():
            raise SourceDiscoveryError(
                f"hierarchy failed ({run.returncode}): {run.stderr.strip()[-400:]}"
            )
        modules = json.loads(output.read_text(encoding="utf-8"))["modules"]
    if top not in modules:
        raise SourceDiscoveryError(f"top not retained: {top}")
    if any(_digest(root / name) != digest for name, digest in hashes.items()):
        raise SourceDiscoveryError("candidate source bytes changed during discovery")
    providers: dict[str, str] = {}
    for module, record in modules.items():
        source = record.get("attributes", {}).get("src")
        match = _SRC.fullmatch(source) if isinstance(source, str) else None
        if match is None:
            raise SourceDiscoveryError(f"module source is ambiguous: {module}")
        path = Path(match.group(1)).resolve(strict=True)
        if path not in paths:
            raise SourceDiscoveryError(f"module provider outside candidates: {module}")
        providers[module] = paths[path]
    active_paths = set(providers.values())
    selected = [name for name in candidate_files if name in active_paths]
    return {
        "top": top, "defines": list(defines), "candidate_files": list(candidate_files),
        "candidate_sha256": hashes, "selected_files": selected,
        "unreachable_files": [name for name in candidate_files if name not in selected],
        "module_providers": providers, "yosys_version": version,
        "yosys_sha256": _digest(tool), "argv": argv,
        "stdout_sha256": hashlib.sha256(run.stdout.encode()).hexdigest(),
        "stderr_sha256": hashlib.sha256(run.stderr.encode()).hexdigest(),
    }


def derive_stage_file_deltas(
    *, top: str, base_files: Sequence[str], candidate_sha256: dict[str, str],
    stages: dict[str, dict],
) -> dict:
    """Derive source-only candidates from fixed-top stage graph receipts.

    A possible same-module replacement is identified across stage graphs, but
    neither that relationship nor a changed compile order is approved here.
    """
    base = tuple(base_files)
    if (not base or len(base) != len(set(base))
            or any(name not in candidate_sha256 for name in base)
            or not stages):
        raise SourceDiscoveryError("invalid base source list")
    for stage, receipt in stages.items():
        selected = receipt.get("selected_files")
        providers = receipt.get("module_providers")
        candidates = receipt.get("candidate_files")
        if (receipt.get("top") != top or not isinstance(selected, list)
                or len(selected) != len(set(selected)) or not selected
                or not isinstance(candidates, list)
                or any(name not in candidates for name in selected)
                or receipt.get("candidate_sha256") != {
                    name: candidate_sha256[name] for name in candidates
                    if name in candidate_sha256
                }
                or any(name not in candidate_sha256 for name in selected)
                or not isinstance(providers, dict)
                or any(name not in selected for name in providers.values())):
            raise SourceDiscoveryError(f"invalid fixed-top graph: {stage}")

    selected_sets = [set(receipt["selected_files"]) for receipt in stages.values()]
    common_additions = set.intersection(*selected_sets) - set(base)
    result: dict[str, dict] = {}
    for stage, receipt in stages.items():
        selected = receipt["selected_files"]
        selected_set = set(selected)
        removed = [name for name in base if name not in selected_set]
        added = [name for name in selected if name not in base]
        replacements: list[dict[str, object]] = []
        stage_only: list[str] = []
        replaced: set[str] = set()
        for name in added:
            if name in common_additions:
                continue
            modules = sorted(module for module, path in receipt["module_providers"].items()
                             if path == name)
            old = {other["module_providers"][module]
                   for other_stage, other in stages.items() if other_stage != stage
                   for module in modules if module in other["module_providers"]
                   and other["module_providers"][module] in removed}
            if len(old) > 1 or old & replaced:
                raise SourceDiscoveryError(f"ambiguous replacement: {stage}: {name}")
            if old:
                prior = old.pop()
                replaced.add(prior)
                shared_modules = sorted(
                    module for module in modules
                    if any(other_stage != stage
                           and other["module_providers"].get(module) == prior
                           for other_stage, other in stages.items())
                )
                replacements.append({"file": name, "replaces": prior,
                                     "modules": shared_modules,
                                     "sha256": candidate_sha256[name]})
            else:
                stage_only.append(name)
        expected_order = [name for name in base if name in selected_set] + added
        result[stage] = {
            "include": added, "exclude": removed,
            "changed_sha256": {name: candidate_sha256[name]
                               for name in (*removed, *added)},
            "possible_replacements": replacements,
            "stage_only_additions": stage_only,
            "common_source_additions": [name for name in added
                                        if name in common_additions],
            "order_review_required": selected != expected_order,
            "selected_files": selected,
        }
    return {"status": "candidate_requires_frontend_and_review",
            "fixed_top": top,
            "requires_discover_base_review": bool(common_additions),
            "stages": result}
