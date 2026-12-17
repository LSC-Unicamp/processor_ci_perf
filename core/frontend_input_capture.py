"""Capture the inputs opened by checked Verilog synthesis frontends."""

from __future__ import annotations

import hashlib
import re
import subprocess
import tempfile
from pathlib import Path

from core.verilog_source_discovery import SourceDiscoveryError, yosys_path_arguments


_TOKEN = re.compile(r"[A-Za-z0-9_./+ -]+")
_SYMBOL = re.compile(r"[A-Za-z_][A-Za-z0-9_]*")
_DEFINE = re.compile(r"[A-Za-z_][A-Za-z0-9_]*(?:=[A-Za-z0-9_]+)?")
_PUSH = re.compile(rb'`file_push "([^"]+)"')


def _hash(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def _path(root: Path, name: str, *, directory: bool = False) -> Path:
    if (not isinstance(name, str) or not _TOKEN.fullmatch(name)
            or Path(name).is_absolute() or ".." in Path(name).parts):
        raise SourceDiscoveryError(f"unsafe frontend input: {name}")
    try:
        unresolved = root / name
        if any(parent.is_symlink() for parent in (unresolved, *unresolved.parents)
               if parent != root and parent.is_relative_to(root)):
            raise SourceDiscoveryError(f"symlink frontend input: {name}")
        path = (root / name).resolve(strict=True)
    except OSError as exc:
        raise SourceDiscoveryError(f"missing frontend input: {name}") from exc
    if (not path.is_relative_to(root)
            or (not path.is_dir() if directory else not path.is_file())):
        raise SourceDiscoveryError(f"invalid frontend input: {name}")
    return path


def verify_frontend_input_receipt(receipt: dict, *, source_root: Path) -> None:
    """Reject changed selected source or consumed header bytes."""
    root = source_root.resolve(strict=True)
    for field in ("source_sha256", "consumed_header_sha256"):
        pins = receipt.get(field)
        if not isinstance(pins, dict):
            raise SourceDiscoveryError(f"invalid frontend receipt: {field}")
        for name, expected in pins.items():
            if not isinstance(expected, str) or _hash(_path(root, name)) != expected:
                raise SourceDiscoveryError(f"frontend input changed: {name}")


def capture_frontend_inputs(*, source_root: Path, job: dict, selected_files: list[str],
                            yosys: Path, slang: Path, timeout_seconds: int = 120,
                            language_standard: str | None = None,
                            single_unit: bool = False) -> dict:
    """Run the checked job's frontend on graph-selected sources and pin includes."""
    root = source_root.resolve(strict=True)
    top = job.get("top")
    frontend = job.get("frontend")
    defines = job["tool_options"]["defines"]
    includes = job["include_dirs"]
    if (frontend not in ("yosys", "slang") or not isinstance(top, str)
            or not _SYMBOL.fullmatch(top) or not selected_files
            or len(selected_files) != len(set(selected_files))
            or any(not _DEFINE.fullmatch(x) for x in defines)
            or language_standard not in {None, "1364-2005", "1800-2017", "1800-2023"}
            or type(single_unit) is not bool
            or (frontend != "slang" and single_unit)):
        raise SourceDiscoveryError("unsupported final frontend profile")
    sources = {name: _hash(_path(root, name)) for name in selected_files}
    for name in includes:
        _path(root, name, directory=True)
    tool = (yosys if frontend == "yosys" else slang).resolve(strict=True)
    if not tool.is_file():
        raise SourceDiscoveryError("frontend executable missing")
    version_arg = "-V" if frontend == "yosys" else "--version"
    try:
        version_run = subprocess.run([str(tool), version_arg], cwd=root,
                                     capture_output=True, text=True, timeout=timeout_seconds)
        if version_run.returncode:
            raise SourceDiscoveryError("frontend version failed")
        path_aliases: dict[str, str] = {}
        if frontend == "yosys":
            with tempfile.TemporaryDirectory(prefix="perf-yosys-inputs-") as temp:
                if any(" " in str(root / name)
                       for name in (*selected_files, *includes)):
                    source_args, include_args = yosys_path_arguments(
                        temporary_root=Path(temp),
                        sources=[_path(root, name) for name in selected_files],
                        includes=[_path(root, name, directory=True) for name in includes],
                    )
                else:
                    source_args, include_args = list(selected_files), list(includes)
                path_aliases = {
                    argument: str(Path(argument).resolve(strict=True))
                    for argument in (*source_args, *include_args)
                    if Path(argument).is_absolute()
                    and argument != str(Path(argument).resolve(strict=True))
                }
                script = " ".join(["read_verilog",
                                   *([] if language_standard == "1364-2005" else ["-sv"]),
                                   "-ppdump",
                                   *(f"-I{x}" for x in include_args),
                                   *(f"-D{x}" for x in defines), *source_args])
                script += f"; hierarchy -check -top {top}; proc; check -assert; stat"
                argv = [str(tool), "-Q", "-T", "-p", script]
                run = subprocess.run(argv, cwd=root, capture_output=True,
                                     timeout=timeout_seconds)
                push_lines = [line for line in run.stdout.splitlines()
                              if line.startswith(b"`file_push")]
                if any(_PUSH.fullmatch(line) is None for line in push_lines):
                    raise SourceDiscoveryError("malformed frontend include record")
                try:
                    opened = []
                    for line in push_lines:
                        name = _PUSH.fullmatch(line).group(1).decode("ascii")
                        path = Path(name)
                        path = (path if path.is_absolute() else root / path).resolve(strict=True)
                        if not path.is_relative_to(root) or not path.is_file():
                            raise SourceDiscoveryError("frontend opened input outside source root")
                        opened.append(path.relative_to(root).as_posix())
                except UnicodeDecodeError as exc:
                    raise SourceDiscoveryError("non-ASCII frontend input path") from exc
            if run.returncode or not opened:
                raise SourceDiscoveryError(
                    f"final frontend failed: yosys {run.returncode}: "
                    f"{run.stderr[-300:].decode('utf-8', errors='replace')}")
        else:
            with tempfile.TemporaryDirectory(prefix="perf-slang-includes-") as temp:
                dependency_file = Path(temp) / "includes.d"
                argv = [str(tool),
                        *(["--std", language_standard]
                          if language_standard is not None else []),
                        *(["--single-unit"] if single_unit else []),
                        "--top", top, "--Minclude", str(dependency_file),
                        *(f"-I{x}" for x in includes),
                        *(f"-D{x}" for x in defines), *selected_files]
                run = subprocess.run(argv, cwd=root, capture_output=True,
                                     timeout=timeout_seconds)
                if run.returncode or not dependency_file.is_file():
                    raise SourceDiscoveryError(
                        f"final frontend failed: slang {run.returncode}: "
                        f"{run.stderr[-300:].decode('utf-8', errors='replace')}")
                opened = dependency_file.read_text(encoding="utf-8").splitlines()
    except subprocess.TimeoutExpired as exc:
        raise SourceDiscoveryError("final frontend timed out") from exc
    # An empty Slang dependency file is valid when no includes are consumed.
    normalized = []
    for name in opened:
        path = _path(root, name)
        relative = path.relative_to(root).as_posix()
        if relative not in normalized:
            normalized.append(relative)
    source_paths = {str(_path(root, name).relative_to(root)) for name in selected_files}
    if frontend == "yosys" and not source_paths.issubset(normalized):
        raise SourceDiscoveryError("frontend did not open every selected source")
    headers = [name for name in normalized if name not in source_paths]
    receipt = {
        "kind": "perf-checked-frontend-inputs", "frontend": frontend,
        "top": top, "selected_files": list(selected_files),
        "unselected_job_files": [name for name in job["rtl_files"]
                                 if name not in selected_files],
        "source_sha256": sources, "defines": list(defines),
        "language_standard": language_standard or "tool_default",
        "single_unit": single_unit,
        "include_dirs": list(includes), "consumed_headers": headers,
        "consumed_header_sha256": {name: _hash(root / name) for name in headers},
        "tool_version": version_run.stdout.strip(), "tool_sha256": _hash(tool),
        "argv": argv, "exit_code": run.returncode,
        "path_aliases": path_aliases,
        "stdout_sha256": hashlib.sha256(run.stdout).hexdigest(),
        "stderr_sha256": hashlib.sha256(run.stderr).hexdigest(),
    }
    verify_frontend_input_receipt(receipt, source_root=root)
    return receipt


def compare_compile_inputs(receipts: dict[str, dict]) -> dict:
    """Compare the verified ASIC and FPGA frontend inputs at one fixed top."""
    asic, fpga = receipts["asic"], receipts["fpga_metrics"]
    if asic["top"] != fpga["top"]:
        raise SourceDiscoveryError("final frontends disagree on top")
    a, f = set(asic["selected_files"]), set(fpga["selected_files"])
    ah, fh = set(asic["consumed_headers"]), set(fpga["consumed_headers"])
    for name in a & f:
        if asic["source_sha256"][name] != fpga["source_sha256"][name]:
            raise SourceDiscoveryError(f"final frontends disagree on source bytes: {name}")
    for name in ah & fh:
        if asic["consumed_header_sha256"][name] != fpga["consumed_header_sha256"][name]:
            raise SourceDiscoveryError(f"final frontends disagree on header bytes: {name}")
    return {
        "top": asic["top"], "common_sources": sorted(a & f),
        "asic_only_sources": sorted(a - f), "fpga_only_sources": sorted(f - a),
        "common_headers": sorted(ah & fh), "asic_only_headers": sorted(ah - fh),
        "fpga_only_headers": sorted(fh - ah),
        "stage_frontends": {s: r["frontend"] for s, r in receipts.items()},
        "stage_defines": {s: r["defines"] for s, r in receipts.items()},
        "stage_include_dirs": {s: r["include_dirs"] for s, r in receipts.items()},
    }
