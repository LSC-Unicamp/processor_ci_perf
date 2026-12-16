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

    paths: dict[Path, str] = {}
    hashes: dict[str, str] = {}
    for name in candidate_files:
        if (not _SAFE_TOKEN.fullmatch(name) or Path(name).is_absolute()
                or ".." in Path(name).parts):
            raise SourceDiscoveryError(f"unsafe source path: {name}")
        path = (root / name).resolve(strict=True)
        if not path.is_relative_to(root) or not path.is_file() or path in paths:
            raise SourceDiscoveryError(f"invalid source provider: {name}")
        paths[path] = name
        hashes[name] = _digest(path)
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
