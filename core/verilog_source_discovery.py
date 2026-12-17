"""Discover reachable Verilog source files from a pinned frontend graph.

The caller supplies a candidate file universe and stage defines.  This
backend discovers the selected top's sources with Yosys or Slang; it does not
infer stage defines, target-specific models, or a complete include closure.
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
_SAFE_PATH = re.compile(r"^[A-Za-z0-9_./+\- ]+$")
_DEFINE = re.compile(r"^[A-Za-z_][A-Za-z0-9_]*(?:=[A-Za-z0-9_.+\-]+)?$")
_SRC = re.compile(r"^(.*?):[0-9]+\.[0-9]+-[0-9]+\.[0-9]+$")
_FILE_PUSH = re.compile(r'^`file_push "([^"]+)"$')
_SLANG_SRC = re.compile(r"^(.*?):[0-9]+\.[0-9]+$")
_RTLIL_MODULE = re.compile(r"((?:^attribute [^\n]+\n)+)^module [^\n]+", re.M)
_RTLIL_SRC = re.compile(r'^attribute \\src "([^"]+)"$', re.M)
_RTLIL_HDLNAME = re.compile(r'^attribute \\hdlname "([^"]+)"$', re.M)
_AST_POINTER = re.compile(r"^\d+ (?=\S|$)")
_AST_POINTER_FIELDS = {"symbol", "internalSymbol", "target", "definition",
                       "package", "block", "body", "type"}
_STANDARDS = {"1364-2005", "1800-2017", "1800-2023"}


class SourceDiscoveryError(ValueError):
    pass


def _digest(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def _rtlil_module_sources(text: str, *, root: Path, top: str) -> dict[str, Path]:
    """Read retained module provenance without lowering source processes."""
    sources: dict[str, Path] = {}
    for block in _RTLIL_MODULE.findall(text):
        src = _RTLIL_SRC.search(block)
        hdlname = _RTLIL_HDLNAME.search(block)
        if src is None or hdlname is None or hdlname.group(1) in sources:
            raise SourceDiscoveryError("ambiguous RTLIL module provenance")
        match = _SRC.fullmatch(src.group(1))
        if match is None:
            raise SourceDiscoveryError("ambiguous RTLIL source location")
        sources[hdlname.group(1)] = (root / match.group(1)).resolve(strict=True)
    if top not in sources:
        raise SourceDiscoveryError(f"top not retained: {top}")
    return sources


def _slang_design_fingerprint(tree: dict) -> str:
    """Compare elaborated ASTs while ignoring process-local pointer addresses."""
    def stable(value: object) -> object:
        if isinstance(value, dict):
            return {key: (_AST_POINTER.sub("", member)
                          if key in _AST_POINTER_FIELDS and isinstance(member, str)
                          else stable(member))
                    for key, member in value.items() if key != "addr"}
        if isinstance(value, list):
            return [stable(member) for member in value]
        return value

    design = tree.get("design")
    if not isinstance(design, dict):
        raise SourceDiscoveryError("Slang compiled AST has no design")
    encoded = json.dumps(stable(design), sort_keys=True, separators=(",", ":"))
    return hashlib.sha256(encoded.encode()).hexdigest()


def yosys_path_arguments(*, temporary_root: Path, sources: Sequence[Path],
                         includes: Sequence[Path]) -> tuple[list[str], list[str]]:
    """Give Yosys's unquotable command lexer safe aliases for spaced paths."""
    if not any(" " in str(path) for path in (*sources, *includes)):
        return [str(path) for path in sources], [str(path) for path in includes]
    parents: dict[Path, Path] = {}
    def alias_dir(directory: Path) -> Path:
        if directory not in parents:
            link = temporary_root / f"directory_{len(parents)}"
            link.symlink_to(directory, target_is_directory=True)
            parents[directory] = link
        return parents[directory]
    source_args = []
    spaced_basename_parents: list[Path] = []
    for index, path in enumerate(sources):
        parent = alias_dir(path.parent)
        if " " in path.name:
            link = temporary_root / f"source_{index}{path.suffix}"
            link.symlink_to(path)
            source_args.append(str(link))
            if parent not in spaced_basename_parents:
                spaced_basename_parents.append(parent)
        else:
            source_args.append(str(parent / path.name))
    include_args = [str(alias_dir(path)) for path in includes]
    include_args.extend(str(path) for path in spaced_basename_parents
                        if str(path) not in include_args)
    return source_args, include_args


def _checked_sources(root: Path, candidate_files: Sequence[str]) -> tuple[dict[Path, str], dict[str, str]]:
    paths: dict[Path, str] = {}
    hashes: dict[str, str] = {}
    for name in candidate_files:
        if (not isinstance(name, str) or not _SAFE_PATH.fullmatch(name)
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


def _slang_graph(*, root: Path, paths: dict[Path, str], hashes: dict[str, str],
                 includes: list[Path], defines: Sequence[str], top: str,
                 slang: Path, yosys: Path, language_standard: str,
                 single_unit: bool, required_library_files: Sequence[str],
                 timeout_seconds: int) -> dict:
    """Select elaborated Slang inputs; retain full pool for single-unit jobs.

    Slang forbids --depfile-trim with --single-unit. In that mode excluding any
    candidate would be speculation, so the result explicitly requires review.
    """
    tool = slang.resolve(strict=True)
    version_run = subprocess.run([str(tool), "--version"], cwd=root,
                                 capture_output=True, timeout=timeout_seconds)
    if version_run.returncode:
        raise SourceDiscoveryError("Slang version failed")
    with tempfile.TemporaryDirectory(prefix="perf-slang-graph-") as temp:
        deps = Path(temp) / "modules.d"
        argv = [str(tool), "--std", language_standard,
                *(["--single-unit"] if single_unit else []),
                "--top", top, "--Mmodule", str(deps),
                *([] if single_unit else ["--depfile-trim"]),
                *(f"-I{path}" for path in includes),
                *(f"-D{value}" for value in defines),
                *(str(path) for path in paths)]
        try:
            run = subprocess.run(argv, cwd=root, capture_output=True,
                                 timeout=timeout_seconds)
        except subprocess.TimeoutExpired as exc:
            raise SourceDiscoveryError("Slang graph timed out") from exc
        if run.returncode or not deps.is_file():
            raise SourceDiscoveryError(
                f"Slang graph failed ({run.returncode}): "
                f"{run.stderr[-400:].decode('utf-8', errors='replace')}")
        dependency_sha256 = _digest(deps)
        if single_unit:
            selected = list(paths.values())
        else:
            used = set()
            for name in deps.read_text(encoding="utf-8").splitlines():
                path = (root / name).resolve(strict=True)
                if path not in paths:
                    raise SourceDiscoveryError(f"Slang module source outside candidates: {name}")
                used.add(paths[path])
            selected = [name for name in paths.values() if name in used]
        if not selected:
            raise SourceDiscoveryError("Slang selected no source files")
        trimmed_files = list(selected)
        selected_set = set(selected) | set(required_library_files)
        selected = [name for name in paths.values() if name in selected_set]

        def compiled_ast(names: list[str]) -> tuple[dict, str, str] | None:
            ast = Path(temp) / "compiled_ast.json"
            ast.unlink(missing_ok=True)
            ast_argv = [str(tool), "--std", language_standard,
                        *(["--single-unit"] if single_unit else []),
                        "--top", top, "--ast-json", str(ast),
                        "--ast-json-source-info",
                        *(f"-I{path}" for path in includes),
                        *(f"-D{value}" for value in defines),
                        *(str(root / name) for name in names)]
            try:
                ast_run = subprocess.run(ast_argv, cwd=root, capture_output=True,
                                         timeout=timeout_seconds)
            except subprocess.TimeoutExpired:
                return None
            if ast_run.returncode or not ast.is_file():
                return None
            try:
                tree = json.loads(ast.read_text(encoding="utf-8"))
                if not isinstance(tree, dict):
                    return None
                fingerprint = _slang_design_fingerprint(tree)
            except (ValueError, SourceDiscoveryError):
                return None
            return tree, _digest(ast), fingerprint

        ast_evidence = None
        selection_precision = ("conservative_full_pool" if single_unit
                               else "trimmed_plus_required_library"
                               if required_library_files
                               else "trimmed_module_dependencies")
        if single_unit and not required_library_files and len(selected) <= 48:
            # Slang disallows --depfile-trim with --single-unit. A serial
            # removal is accepted only if the fixed-top elaborated design is
            # byte-equivalent after normalization of AST pointer identities.
            baseline = compiled_ast(selected)
            repeat = compiled_ast(selected) if baseline is not None else None
            if (baseline is not None and repeat is not None
                    and baseline[2] == repeat[2] and any(
                    isinstance(member, dict) and member.get("kind") == "Instance"
                    and member.get("name") == top
                    for member in baseline[0]["design"].get("members", []))):
                ast_evidence = repeat
                original = list(selected)
                for name in original:
                    candidate = [entry for entry in selected if entry != name]
                    if not candidate:
                        continue
                    trial = compiled_ast(candidate)
                    if trial is not None and trial[2] == baseline[2]:
                        selected = candidate
                        ast_evidence = trial
                if selected != original:
                    selection_precision = "single_unit_ast_equivalent_subset"
        include_deps = Path(temp) / "includes.d"
        include_argv = [str(tool), "--std", language_standard,
                        *(["--single-unit"] if single_unit else []),
                        "--top", top, "--Minclude", str(include_deps),
                        *(f"-I{path}" for path in includes),
                        *(f"-D{value}" for value in defines),
                        *(str(root / name) for name in selected)]
        try:
            include_run = subprocess.run(include_argv, cwd=root, capture_output=True,
                                         timeout=timeout_seconds)
        except subprocess.TimeoutExpired as exc:
            raise SourceDiscoveryError("Slang include capture timed out") from exc
        if include_run.returncode or not include_deps.is_file():
            raise SourceDiscoveryError("Slang selected-source include capture failed")
        header_hashes: dict[str, str] = {}
        for name in include_deps.read_text(encoding="utf-8").splitlines():
            path = (root / name).resolve(strict=True)
            if not path.is_relative_to(root) or not path.is_file():
                raise SourceDiscoveryError("Slang include outside source root")
            relative = path.relative_to(root).as_posix()
            if relative not in selected:
                header_hashes[relative] = _digest(path)
        # The keep-hierarchy plugin can provide replacement hints when it
        # succeeds. Standalone Slang's trimmed dependency list remains the
        # authority for selected files; plugin failures cannot erase it.
        providers: dict[str, str] = {}
        provider_complete = False
        provider_basis = None
        provider_evidence_sha256 = None
        output = Path(temp) / "hierarchy.json"
        script = " ".join(["read_slang", "--keep-hierarchy",
                           "--std", language_standard,
                           *(["--single-unit"] if single_unit else []),
                           "--top", top,
                           *(f"-I{path}" for path in includes),
                           *(f"-D{value}" for value in defines),
                           *(str(path) for path in paths)])
        script += f"; write_json {output}"
        try:
            plugin = subprocess.run([str(yosys), "-Q", "-T", "-p", script],
                                    cwd=root, capture_output=True,
                                    timeout=timeout_seconds)
        except subprocess.TimeoutExpired:
            plugin = None
        if plugin is not None and plugin.returncode == 0 and output.is_file():
            records = json.loads(output.read_text(encoding="utf-8"))["modules"]
            parsed: dict[str, str] = {}
            for module, record in records.items():
                source = record.get("attributes", {}).get("src")
                match = _SLANG_SRC.fullmatch(source) if isinstance(source, str) else None
                if match is None:
                    break
                path = (root / match.group(1)).resolve(strict=True)
                if path not in paths or paths[path] not in selected:
                    break
                parsed[module] = paths[path]
            else:
                providers = parsed
                provider_complete = (not required_library_files
                                     and set(parsed.values()) == set(selected))
                provider_basis = "yosys_slang_keep_hierarchy"
                provider_evidence_sha256 = _digest(output)
        if not provider_complete and not required_library_files:
            # The Yosys Slang plugin can fail on otherwise valid standalone
            # Slang input. Its compiled AST still records definition origins.
            # Keep the dependency trim as the source-selection authority.
            ast_result = ast_evidence or compiled_ast(selected)
            if ast_result is not None:
                tree = ast_result[0]
                definitions = tree.get("definitions")
                design = tree.get("design")
                if isinstance(definitions, list) and isinstance(design, dict):
                    parsed = {}
                    covered: set[str] = set()
                    ambiguous = False
                    for record in definitions:
                        if not isinstance(record, dict) or record.get("kind") != "Definition":
                            ambiguous = True
                            break
                        name, source = record.get("name"), record.get("source_file")
                        if not isinstance(name, str) or not isinstance(source, str):
                            ambiguous = True
                            break
                        path = (root / source).resolve()
                        if path not in paths:
                            continue
                        filename = paths[path]
                        if filename not in selected:
                            continue
                        if name in parsed and parsed[name] != filename:
                            ambiguous = True
                            break
                        parsed[name] = filename
                        covered.add(filename)
                    units = design.get("members")
                    if isinstance(units, list):
                        for unit in units:
                            if not isinstance(unit, dict) or unit.get("kind") != "CompilationUnit":
                                continue
                            for record in unit.get("members", []):
                                if not isinstance(record, dict) or record.get("kind") != "Package":
                                    continue
                                source = record.get("source_file")
                                if isinstance(source, str):
                                    path = (root / source).resolve()
                                    if path in paths and paths[path] in selected:
                                        covered.add(paths[path])
                    if not ambiguous and top in parsed and covered == set(selected):
                        providers = parsed
                        provider_complete = True
                        provider_basis = "standalone_slang_compiled_ast"
                        provider_evidence_sha256 = ast_result[1]
    if any(_digest(root / name) != digest for name, digest in hashes.items()):
        raise SourceDiscoveryError("candidate source bytes changed during discovery")
    return {
        "top": top, "defines": list(defines), "candidate_files": list(paths.values()),
        "candidate_sha256": hashes, "selected_files": selected,
        "unreachable_files": [name for name in paths.values() if name not in selected],
        "module_providers": providers,
        "provider_mapping_complete": provider_complete,
        "provider_mapping_basis": provider_basis,
        "provider_mapping_evidence_sha256": provider_evidence_sha256,
        "selection_precision": selection_precision,
        "dependency_trimmed_files": trimmed_files,
        "required_library_provenance": {
            name: {"sha256": hashes[name], "basis": "caller_required_pinned_candidate"}
            for name in required_library_files
        },
        "consumed_header_sha256": header_hashes,
        "graph_frontend": "slang", "language_standard": language_standard,
        "single_unit": single_unit,
        "slang_version": version_run.stdout.decode('utf-8', errors='replace').strip(),
        "slang_sha256": _digest(tool), "argv": argv,
        "module_dependency_sha256": dependency_sha256,
        "stdout_sha256": hashlib.sha256(run.stdout).hexdigest(),
        "stderr_sha256": hashlib.sha256(run.stderr).hexdigest(),
    }


def discover_verilog_sources(
    *, source_root: Path, candidate_files: Sequence[str],
    include_dirs: Sequence[str], defines: Sequence[str], top: str,
    yosys: Path, timeout_seconds: int = 120,
    graph_frontend: str = "yosys", slang: Path | None = None,
    language_standard: str = "1800-2017", single_unit: bool = False,
    required_library_files: Sequence[str] = (),
) -> dict:
    """Return the active module-provider subset in candidate order.

    Fail closed on missing/duplicate providers, unsafe paths, hierarchy errors,
    or ambiguous source attributes. Textual includes that define selected
    modules are attributed to one checked candidate and pinned separately.
    """
    root = source_root.resolve(strict=True)
    tool = yosys.resolve(strict=True)
    if not _SAFE_PATH.fullmatch(str(root)):
        raise SourceDiscoveryError("source root contains unsupported path characters")
    if (not candidate_files or len(candidate_files) != len(set(candidate_files))
            or not _SAFE_TOKEN.fullmatch(top)
            or not isinstance(timeout_seconds, int) or timeout_seconds <= 0):
        raise SourceDiscoveryError("invalid discovery input")
    if len(defines) != len(set(defines)) or any(not _DEFINE.fullmatch(x) for x in defines):
        raise SourceDiscoveryError("invalid stage defines")
    if (graph_frontend not in {"yosys", "slang"}
            or language_standard not in _STANDARDS
            or type(single_unit) is not bool
            or (graph_frontend == "slang" and slang is None)
            or (graph_frontend == "yosys" and single_unit)
            or (graph_frontend == "yosys" and required_library_files)
            or not isinstance(required_library_files, (list, tuple))
            or any(not isinstance(name, str) or name not in candidate_files
                   for name in required_library_files)
            or len(required_library_files) != len(set(required_library_files))):
        raise SourceDiscoveryError("invalid graph frontend profile")

    paths, hashes = _checked_sources(root, candidate_files)
    includes: list[Path] = []
    for name in include_dirs:
        if (not isinstance(name, str) or not _SAFE_PATH.fullmatch(name)
                or Path(name).is_absolute()
                or ".." in Path(name).parts):
            raise SourceDiscoveryError(f"unsafe include path: {name}")
        path = (root / name).resolve(strict=True)
        if not path.is_relative_to(root) or not path.is_dir():
            raise SourceDiscoveryError(f"invalid include path: {name}")
        includes.append(path)

    if graph_frontend == "slang":
        assert slang is not None
        return _slang_graph(
            root=root, paths=paths, hashes=hashes, includes=includes,
            defines=defines, top=top, slang=slang, yosys=tool,
            language_standard=language_standard, single_unit=single_unit,
            required_library_files=required_library_files,
            timeout_seconds=timeout_seconds,
        )

    version = subprocess.run([str(tool), "-V"], capture_output=True, text=True,
                             check=True, timeout=timeout_seconds).stdout.strip()
    with tempfile.TemporaryDirectory(prefix="perf-verilog-discovery-") as temp:
        output = Path(temp) / "hierarchy.json"
        source_args, include_args = yosys_path_arguments(
            temporary_root=Path(temp), sources=list(paths), includes=includes)
        path_aliases = {
            argument: str(Path(argument).resolve(strict=True))
            for argument in (*source_args, *include_args)
            if argument != str(Path(argument).resolve(strict=True))
        }
        prefix = ["read_verilog", "-defer",
                  *([] if language_standard == "1364-2005" else ["-sv"])]
        script = " ".join([*prefix,
                           *(f"-I{x}" for x in include_args),
                           *(f"-D{x}" for x in defines),
                           *source_args])
        script += f"; hierarchy -check -top {top}; proc; write_json {output}"
        argv = [str(tool), "-Q", "-T", "-p", script]
        try:
            run = subprocess.run(argv, cwd=root, capture_output=True, text=True,
                                 timeout=timeout_seconds)
        except subprocess.TimeoutExpired as exc:
            raise SourceDiscoveryError("hierarchy timed out") from exc
        lowering_error = None
        if run.returncode != 0 or not output.is_file():
            lowering_error = run.stderr.strip()[-400:]
            rtlil = Path(temp) / "hierarchy.il"
            script = script.replace(
                f"; proc; write_json {output}", f"; write_rtlil {rtlil}")
            argv = [str(tool), "-Q", "-T", "-p", script]
            try:
                run = subprocess.run(argv, cwd=root, capture_output=True,
                                     text=True, timeout=timeout_seconds)
            except subprocess.TimeoutExpired as exc:
                raise SourceDiscoveryError("RTLIL hierarchy timed out") from exc
            if run.returncode or not rtlil.is_file():
                raise SourceDiscoveryError(
                    f"hierarchy failed ({run.returncode}): {run.stderr.strip()[-400:]}")
            module_sources = _rtlil_module_sources(
                rtlil.read_text(encoding="utf-8"), root=root, top=top)
        else:
            modules = json.loads(output.read_text(encoding="utf-8"))["modules"]
            module_sources: dict[str, Path] = {}
            for module, record in modules.items():
                source = record.get("attributes", {}).get("src")
                match = _SRC.fullmatch(source) if isinstance(source, str) else None
                if match is None:
                    raise SourceDiscoveryError(f"module source is ambiguous: {module}")
                module_sources[module] = (root / match.group(1)).resolve(strict=True)
        outside = set(module_sources.values()) - set(paths)
        included_by: dict[Path, set[Path]] = {}
        include_hashes: dict[Path, str] = {}
        if outside:
            if any(not path.is_relative_to(root) or not path.is_file()
                   for path in outside):
                raise SourceDiscoveryError("module provider outside source root")
            before = {path: _digest(path) for path in outside}
            pp_script = script.replace(" ".join(prefix),
                                       " ".join([*prefix, "-ppdump"]), 1)
            pp_run = subprocess.run([str(tool), "-Q", "-T", "-p", pp_script],
                                    cwd=root, capture_output=True, text=True,
                                    errors="replace", timeout=timeout_seconds)
            if pp_run.returncode:
                raise SourceDiscoveryError("provider include provenance failed")
            stack: list[Path] = []
            for line in pp_run.stdout.splitlines():
                match = _FILE_PUSH.fullmatch(line)
                if match:
                    path = (root / match.group(1)).resolve(strict=True)
                    if not path.is_relative_to(root) or not path.is_file():
                        raise SourceDiscoveryError("include outside source root")
                    parent = next((entry for entry in stack if entry in paths), None)
                    if path not in paths and parent is not None:
                        included_by.setdefault(path, set()).add(parent)
                        include_hashes[path] = _digest(path)
                    stack.append(path)
                elif line == "`file_pop":
                    if not stack:
                        raise SourceDiscoveryError("malformed include provenance")
                    stack.pop()
            if stack or any(before[path] != _digest(path) for path in outside):
                raise SourceDiscoveryError("include provider changed during discovery")
    if top not in module_sources:
        raise SourceDiscoveryError(f"top not retained: {top}")
    if any(_digest(root / name) != digest for name, digest in hashes.items()):
        raise SourceDiscoveryError("candidate source bytes changed during discovery")
    providers: dict[str, str] = {}
    provider_includes: dict[str, str] = {}
    for module, path in module_sources.items():
        if path in paths:
            providers[module] = paths[path]
        elif path in included_by and len(included_by[path]) == 1:
            parent = next(iter(included_by[path]))
            providers[module] = paths[parent]
            provider_includes[module] = path.relative_to(root).as_posix()
        else:
            raise SourceDiscoveryError(f"module provider outside candidates: {module}")
    active_paths = set(providers.values())
    selected = [name for name in candidate_files if name in active_paths]
    return {
        "top": top, "defines": list(defines), "candidate_files": list(candidate_files),
        "candidate_sha256": hashes, "selected_files": selected,
        "unreachable_files": [name for name in candidate_files if name not in selected],
        "module_providers": providers, "yosys_version": version,
        "provider_mapping_complete": True,
        "selection_precision": ("rtlil_hierarchy_processes_unlowered"
                                if lowering_error is not None
                                else "hierarchy_module_providers"),
        "json_lowering_error": lowering_error,
        "graph_frontend": "yosys", "language_standard": language_standard,
        "single_unit": False,
        "module_provider_includes": provider_includes,
        "included_provider_sha256": {
            path.relative_to(root).as_posix(): include_hashes[path]
            for path in sorted(set(module_sources.values()) - set(paths))
            if path in include_hashes
        },
        "yosys_sha256": _digest(tool), "argv": argv,
        "path_aliases": path_aliases,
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
            "requires_provider_review": any(
                receipt.get("provider_mapping_complete") is False
                for receipt in stages.values()),
            "requires_selection_review": any(
                receipt.get("selection_precision") in {
                    "conservative_full_pool", "trimmed_plus_required_library",
                    "rtlil_hierarchy_processes_unlowered",
                    "single_unit_ast_equivalent_subset"}
                for receipt in stages.values()),
            "stages": result}
