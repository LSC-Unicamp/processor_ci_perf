"""Prove the pinned e603 ASIC source delta without promoting a config.

This is deliberately fixture-specific: the prepared source tree has archived
revision, patch and byte receipts, but is not itself a Git checkout.
"""

from __future__ import annotations

import base64
import gzip
import hashlib
import json
import os
import re
import shutil
import subprocess
import tempfile
from pathlib import Path
from typing import Any, Mapping


ARTIFACTS = Path(__file__).resolve().parents[2] / "docs/phase0/artifacts"
CORE_RAM = "design/tech/e603_gnrl_tech_ram.v"
TARGET_LIBRARY = "syn/techlib/library/std_lvt/verilog/std_lvt.v"
HEADER = "design/core/global.v"
TOP = "e603_core_rams"
_ARTIFACT_PINS = {
    "e603_pinned_discovery_inputs.json": "64e52651859c1d052fd2014909eca45cdc1da4e10bdf80a1ac1c5a60527ae564",
    "e603_final_asic_compile_input_review.json": "43d50a7f6229a9395341aec51110d7a9b36b6ca00c46983daa9b398dcbdce21c",
    "e603_corrected_asic_synth.json": "850d00d75a1653543834601fa07001bb523535664f01a8f65d0651399a28c70e",
    "e603_technology_library_provenance_rerun.json": "3d3bbf6880b20d18f4cb0394e7b9e9bbaa6273f037486b6feafc639170464835",
    "e603_model_assisted_delta_result.json": "7c9dd5ec351f9f10104b9609adb106df0112c648be81c919cabc9a4694446930",
}
_PARSED = re.compile(r"^Parsing (design|include) file '([^']+)'\.$")
_WARNING = re.compile(
    r"^design/core/e603_core_wrapper\.v:(\d+): Warning: shift count of '1' "
    r"overflows 1-bit operand \[-Wshift-count-overflow\]$"
)
_WARNING_LINES = {17368, 21769, 61016, 61206, 61403, 61602, 63042,
                  97621, 113698, 152848}


class E603DeltaError(ValueError):
    def __init__(self, code: str, detail: str = "") -> None:
        self.code = code
        super().__init__(f"{code}: {detail}")


def _scratch_parent() -> Path:
    """Use disk-backed cache space for the large elaborated JSON witness."""
    configured = os.environ.get("PERF_E603_SCRATCH_ROOT")
    if configured:
        parent = Path(configured).expanduser()
    else:
        cache = Path(os.environ.get("XDG_CACHE_HOME", Path.home() / ".cache"))
        parent = cache / "processorci-perf" / "e603-scratch"
    parent.mkdir(parents=True, exist_ok=True)
    if parent.is_symlink() or not parent.is_dir() or shutil.disk_usage(parent).free < 1024 ** 3:
        raise E603DeltaError("insufficient_scratch_space", str(parent))
    return parent.resolve(strict=True)


def _sha(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def _load(directory: Path, name: str) -> tuple[dict[str, Any], str]:
    path = directory / name
    raw = path.read_bytes()
    digest = hashlib.sha256(raw).hexdigest()
    if digest != _ARTIFACT_PINS.get(name):
        raise E603DeltaError("archived_receipt_hash_mismatch", name)
    try:
        document = json.loads(raw)
    except (ValueError, UnicodeDecodeError) as exc:
        raise E603DeltaError("invalid_archived_receipt", name) from exc
    if not isinstance(document, dict):
        raise E603DeltaError("invalid_archived_receipt", name)
    return document, digest


def _source(root: Path, name: str, expected: str) -> Path:
    path = Path(name)
    if (path.is_absolute() or ".." in path.parts or not path.parts
            or any(part in {"", "."} for part in path.parts)):
        raise E603DeltaError("unsafe_source_path", name)
    entry = root / path
    if any(parent.is_symlink() for parent in (entry, *entry.parents)
           if parent != root and parent.is_relative_to(root)):
        raise E603DeltaError("symlink_source", name)
    try:
        resolved = entry.resolve(strict=True)
    except OSError as exc:
        raise E603DeltaError("missing_source", name) from exc
    if not resolved.is_relative_to(root) or not resolved.is_file():
        raise E603DeltaError("invalid_source", name)
    if _sha(resolved) != expected:
        raise E603DeltaError("source_hash_mismatch", name)
    return resolved


def _receipt_coherence(spec: Mapping[str, Any], first: Mapping[str, Any],
                       corrected: Mapping[str, Any], library: Mapping[str, Any],
                       graph: Mapping[str, Any], first_sha: str, graph_sha: str) -> None:
    files = spec.get("candidate_files")
    pins = spec.get("candidate_sha256")
    header = spec.get("consumed_header_sha256")
    if (not isinstance(files, list) or len(files) != 8 or len(set(files)) != 8
            or not isinstance(pins, dict) or set(pins) != set(files)
            or not isinstance(header, dict) or set(header) != {HEADER}
            or spec.get("top") != TOP
            or spec.get("stages", {}).get("asic", {}).get("defines") != []
            or spec.get("include_dirs") != ["design/core", "design/tech", "design/soc"]
            or CORE_RAM not in files or TARGET_LIBRARY not in files):
        raise E603DeltaError("invalid_pinned_source_spec")
    common = [name for name in files if name not in {CORE_RAM, TARGET_LIBRARY}]
    if (first.get("kind") != "e603-final-asic-compile-input-review"
            or corrected.get("kind") != "e603-corrected-asic-synthesis"
            or library.get("kind") != "e603-technology-library-provenance-rerun"
            or graph.get("kind") != "e603-model-assisted-fixed-top-delta"
            or any(doc.get("source_revision") != spec.get("source_revision")
                   or doc.get("prepared_patch_sha256") != spec.get("prepared_patch_sha256")
                   or doc.get("top") != TOP
                   for doc in (first, corrected, library, graph))
            or any(doc.get(field) != files for doc, field in (
                (first, "source_files"), (corrected, "source_files"),
                (library, "selected_files"), (graph["asic_frontend"], "selected_files")))
            or any(doc.get("source_sha256") != pins for doc in (
                first, corrected, library, graph["asic_frontend"]))
            or first.get("consumed_header_sha256") != header
            or library.get("consumed_header_sha256") != header
            or graph["asic_frontend"].get("consumed_header_sha256") != header
            or first.get("model_assisted_delta", {}).get("asic_only_sources")
               != [CORE_RAM, TARGET_LIBRARY]
            or set(first.get("model_assisted_delta", {}).get("common_sources", []))
               != set(common)
            or library.get("dependency_trimmed_files") != [
                name for name in files if name != TARGET_LIBRARY]
            or library.get("required_library_provenance") != {
                TARGET_LIBRARY: {"sha256": pins[TARGET_LIBRARY],
                                 "basis": "caller_required_pinned_candidate"}}
            or library.get("final_job_receipt_sha256") != first_sha
            or library.get("original_model_assisted_graph_receipt_sha256") != graph_sha
            or corrected.get("outcome") != "synthesis_passed"
            or corrected.get("outer_exit_code") != 0
            or corrected.get("yosys_check_problems") != 0
            or corrected.get("unchanged_filelist_sha256")
               != first.get("orfs_job", {}).get("source_filelist_sha256")
            or library.get("final_job_filelist_sha256")
               != corrected.get("unchanged_filelist_sha256")
            or first.get("orfs_job", {}).get("defines") != ["SYNTHESIS"]
            or library.get("defines") != ["SYNTHESIS"]
            or corrected.get("clock_sdc_port") != "core_clk_aon"):
        raise E603DeltaError("archived_receipts_disagree")


def _opened(log: str, scratch: Path, files: list[str]) -> dict[str, list[str]]:
    design, includes = [], []
    for line in log.splitlines():
        match = _PARSED.fullmatch(line)
        if not match:
            continue
        path = Path(match.group(2)).resolve(strict=True)
        if not path.is_relative_to(scratch) or not path.is_file():
            raise E603DeltaError("frontend_opened_outside_snapshot", str(path))
        rel = path.relative_to(scratch).as_posix()
        (design if match.group(1) == "design" else includes).append(rel)
    design = list(dict.fromkeys(design))
    includes = list(dict.fromkeys(includes))
    if set(design) != set(files) or len(design) != len(files) or includes != [HEADER]:
        raise E603DeltaError("frontend_input_mismatch", str((design, includes)))
    return {"design_files_seen": design, "consumed_headers": includes}


def _warnings(log: str) -> list[dict[str, Any]]:
    warnings = [line for line in log.splitlines() if "Warning:" in line]
    locations = set()
    for line in warnings:
        match = _WARNING.fullmatch(line)
        if not match:
            raise E603DeltaError("new_frontend_warning", line)
        locations.add(int(match.group(1)))
    if len(warnings) != 10 or locations != _WARNING_LINES:
        raise E603DeltaError("warning_set_changed")
    if "Build succeeded: 0 errors, 10 warnings" not in log:
        raise E603DeltaError("frontend_warning_summary_changed")
    return [{"path": "design/core/e603_core_wrapper.v", "line": line,
             "code": "-Wshift-count-overflow", "status": "unresolved_rtl_warning"}
            for line in sorted(locations)]


def _active_binding(document: Mapping[str, Any]) -> dict[str, Any]:
    modules = document.get("modules")
    if not isinstance(modules, dict) or TOP not in modules:
        raise E603DeltaError("top_missing_from_elaboration")
    seen, pending = set(), [TOP]
    while pending:
        name = pending.pop()
        if name in seen:
            continue
        if name not in modules:
            raise E603DeltaError("unresolved_module", name)
        seen.add(name)
        pending.extend(cell["type"] for cell in modules[name].get("cells", {}).values()
                       if cell["type"] in modules)
    active = {name for name in seen if name.startswith("e603_gnrl_tech_ram$")}
    if len(active) != 18 or any(
            module.get("attributes", {}).get("src") != CORE_RAM + ":1.8"
            for name, module in modules.items() if name in active):
        raise E603DeltaError("ram_origin_or_count_changed")
    if any(int(modules[name].get("attributes", {}).get("blackbox", "0"), 2)
           for name in seen):
        raise E603DeltaError("reachable_blackbox")
    if any("LVT_" in name for name in seen) or any(
            "LVT_" in cell["type"]
            for name in seen for cell in modules[name].get("cells", {}).values()):
        raise E603DeltaError("library_active_under_selected_defines")
    checked = []
    for parent in sorted(seen):
        for cell_name, cell in modules[parent].get("cells", {}).items():
            target = cell["type"]
            if target not in active:
                continue
            ports = modules[target]["ports"]
            connections = cell.get("connections", {})
            if (set(connections) != set(ports)
                    or any(len(connections[port]) != len(entry["bits"])
                           for port, entry in ports.items())
                    or cell.get("port_directions") != {
                        port: entry["direction"] for port, entry in ports.items()}):
                raise E603DeltaError("ram_port_width_mismatch", parent + "." + cell_name)
            checked.append({"parent": parent, "instance": cell_name,
                            "module": target,
                            "interface": {
                                port: {"direction": entry["direction"],
                                       "width": len(entry["bits"])}
                                for port, entry in ports.items()},
                            "source": cell.get("attributes", {}).get("src")})
    if len(checked) != 18:
        raise E603DeltaError("ram_binding_count_changed", str(len(checked)))
    top_ports = modules[TOP].get("ports", {})
    if top_ports.get("core_clk_aon", {}).get("direction") != "input" or len(
            top_ports.get("core_clk_aon", {}).get("bits", [])) != 1:
        raise E603DeltaError("clock_port_unbound")
    memories = sum(len(modules[name].get("memories", {})) for name in seen)
    if memories != 18:
        raise E603DeltaError("ram_memory_structure_changed", str(memories))
    return {"reachable_module_count": len(seen), "ram_module_count": len(active),
            "ram_instance_count": len(checked), "ram_connections": checked,
            "memory_declaration_count": memories,
            "reachable_blackbox_count": 0,
            "clock_port": "core_clk_aon"}


def prove_e603_exact_delta(source_root: Path, *, yosys: Path,
                           artifacts_dir: Path = ARTIFACTS,
                           timeout_seconds: int = 120) -> dict[str, Any]:
    """Recheck original bytes and active RAM binding; keep library separate."""
    if timeout_seconds < 1:
        raise E603DeltaError("invalid_timeout")
    root = source_root.resolve(strict=True)
    artifacts = artifacts_dir.resolve(strict=True)
    spec, spec_sha = _load(artifacts, "e603_pinned_discovery_inputs.json")
    first, first_sha = _load(artifacts, "e603_final_asic_compile_input_review.json")
    corrected, corrected_sha = _load(artifacts, "e603_corrected_asic_synth.json")
    library, library_sha = _load(artifacts, "e603_technology_library_provenance_rerun.json")
    graph, graph_sha = _load(artifacts, "e603_model_assisted_delta_result.json")
    _receipt_coherence(spec, first, corrected, library, graph, first_sha, graph_sha)
    files = spec["candidate_files"]
    pins = spec["candidate_sha256"]
    header = spec["consumed_header_sha256"]
    for name, sha in {**pins, **header}.items():
        _source(root, name, sha)
    tool = yosys.resolve(strict=True)
    if _sha(tool) != graph["asic_graph"]["tool_sha256"]:
        raise E603DeltaError("yosys_tool_changed")
    version = subprocess.run([str(tool), "-V"], capture_output=True, timeout=15)
    if version.returncode:
        raise E603DeltaError("yosys_version_failed")
    with tempfile.TemporaryDirectory(prefix="perf-e603-exact-",
                                     dir=_scratch_parent()) as temporary:
        snapshot = Path(temporary).resolve()
        for name, sha in {**pins, **header}.items():
            destination = snapshot / name
            destination.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(_source(root, name, sha), destination)
            _source(snapshot, name, sha)
        declarations = [name for name in files if re.search(
            r"(?m)^\s*module\s+e603_gnrl_tech_ram\b",
            (snapshot / name).read_text(encoding="utf-8"))]
        if declarations != [CORE_RAM]:
            raise E603DeltaError("ambiguous_ram_declaration", str(declarations))
        netlist = snapshot / "exact_active.json"
        read = " ".join([
            "read_slang", "--keep-hierarchy", "--show-parsed-files", "--top", TOP,
            "-DSYNTHESIS", *(f"-I{name}" for name in spec["include_dirs"]), *files,
        ])
        argv = [str(tool), "-m", "slang", "-Q", "-T", "-p",
                f"{read}; hierarchy -check -top {TOP}; write_json {netlist}"]
        try:
            run = subprocess.run(argv, cwd=snapshot, capture_output=True,
                                 timeout=timeout_seconds)
        except subprocess.TimeoutExpired as exc:
            raise E603DeltaError("frontend_timeout") from exc
        if run.returncode:
            raise E603DeltaError("frontend_failed", run.stderr[-300:].decode("utf-8", "replace"))
        if len(run.stdout) > 8 * 1024 * 1024 or len(run.stderr) > 1024 * 1024:
            raise E603DeltaError("frontend_log_too_large")
        if not netlist.is_file() or netlist.stat().st_size > 256 * 1024 * 1024:
            raise E603DeltaError("missing_or_oversized_netlist")
        stdout = run.stdout.decode("utf-8", "replace")
        stderr = run.stderr.decode("utf-8", "replace")
        opened = _opened(stdout, snapshot, files)
        warning_records = _warnings(stdout + "\n" + stderr)
        try:
            document = json.loads(netlist.read_bytes())
        except (ValueError, UnicodeDecodeError) as exc:
            raise E603DeltaError("invalid_elaborated_netlist") from exc
        binding = _active_binding(document)
        result = {
            "kind": "perf-e603-exact-asic-delta-proof", "schema_version": "1.0.0",
            "status": "active_core_ram_proven_target_library_membership_pinned",
            "source_revision": spec["source_revision"],
            "source_revision_basis": "archived_source_hash_and_patch_receipts_not_git_head",
            "prepared_patch_sha256": spec["prepared_patch_sha256"],
            "top": TOP, "source_root": str(root),
            "ordered_asic_sources": list(files), "source_sha256": dict(pins),
            "consumed_header_sha256": dict(header),
            "stage_defines": ["SYNTHESIS"], "include_dirs": list(spec["include_dirs"]),
            "delta": {"relative_to": "selected_fpga_metrics_graph",
                      "asic_only_core_source": [CORE_RAM],
                      "target_library": [TARGET_LIBRARY],
                      "library_binding": "not_active_under_selected_defines"},
            "neutral_stage_patch": "not_derived_without_lint_backed_discover_base",
            "final_job_filelist_sha256": corrected["unchanged_filelist_sha256"],
            "archived_receipt_sha256": {
                "pinned_source_spec": spec_sha, "first_final_asic_job": first_sha,
                "corrected_asic_synthesis": corrected_sha,
                "technology_library_provenance": library_sha,
                "model_assisted_graph": graph_sha,
            },
            "frontend": {"argv": argv, "version": version.stdout.decode("utf-8", "replace").strip(),
                         "tool_sha256": _sha(tool), "exit_code": run.returncode,
                         "stdout_sha256": hashlib.sha256(run.stdout).hexdigest(),
                         "stderr_sha256": hashlib.sha256(run.stderr).hexdigest(),
                         "stdout_gzip_base64": base64.b64encode(
                             gzip.compress(run.stdout, mtime=0)).decode(),
                         "stderr_gzip_base64": base64.b64encode(
                             gzip.compress(run.stderr, mtime=0)).decode(),
                         "elaborated_json_sha256": _sha(netlist),
                         "elaborated_json_bytes": netlist.stat().st_size,
                         "selected_ram_declaration_count": len(declarations), **opened},
            "active_ram_binding": binding,
            "unresolved_frontend_warnings": warning_records,
            "qualification": "source_membership_and_active_ram_interface_only",
            "target_job_qualification": "separate_review_required",
            "functional_equivalence": "unproved",
            "neutral_config_publication": "blocked",
        }
    for name, sha in {**pins, **header}.items():
        _source(root, name, sha)
    return result
