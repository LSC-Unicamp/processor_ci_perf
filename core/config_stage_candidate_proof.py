"""Prove one pinned stage-only module addition before stage qualification.

The frontend witness checks an active binding and its port connections. This
module never publishes a neutral source delta or qualifies a target job.
"""

from __future__ import annotations

import hashlib
import json
import re
import subprocess
import tempfile
from pathlib import Path
from typing import Any, Mapping

from processor_ci_configuration_contracts import load_core

from core.config_stage_candidates import verify_candidate_index
from core.config_stage_diagnostics import classify_stage_diagnostics
from core.source_proposal import ChangeEvidence, propose_stage_delta


_SYMBOL = re.compile(r"[A-Za-z_][A-Za-z0-9_]*\Z")
_DEFINE = re.compile(r"[A-Za-z_][A-Za-z0-9_]*(?:=[A-Za-z0-9_]+)?\Z")
_SAFE_PATH = re.compile(r"[A-Za-z0-9_./+-]+\Z")
_PARAMETER = re.compile(r"\bparameter\b", re.IGNORECASE)


class CandidateProofError(ValueError):
    def __init__(self, code: str, detail: str):
        self.code = code
        super().__init__(f"{code}: {detail}")


def _sha(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def _file_sha(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def _safe_path(name: str) -> bool:
    return (isinstance(name, str) and _SAFE_PATH.fullmatch(name) is not None
            and not Path(name).is_absolute() and ".." not in Path(name).parts
            and not Path(name).name.startswith("-"))


def _module_interface(modules: Mapping[str, Any], candidate_path: str,
                      target: str, top: str) -> tuple[dict[str, Any], dict[str, Any]]:
    if top not in modules:
        raise CandidateProofError("top_missing_after_elaboration", top)
    definitions = []
    for name, module in modules.items():
        source = module.get("attributes", {}).get("src")
        if (isinstance(source, str) and source.startswith(candidate_path + ":")
                and (name == target or name.startswith(target + "$"))):
            definitions.append((name, module))
    if len(definitions) != 1:
        raise CandidateProofError("active_provider_ambiguous", target)
    elaborated_name, definition = definitions[0]
    ports = definition.get("ports")
    if not isinstance(ports, Mapping):
        raise CandidateProofError("interface_unavailable", target)
    ordered_ports = []
    for name, data in ports.items():
        if (not _SYMBOL.fullmatch(name) or not isinstance(data, Mapping)
                or data.get("direction") not in {"input", "output", "inout"}
                or not isinstance(data.get("bits"), list) or not data["bits"]):
            raise CandidateProofError("unsupported_interface", target)
        ordered_ports.append({"name": name, "direction": data["direction"],
                              "width": len(data["bits"])})
    # Walk instantiated modules from the selected top; a parsed but unused
    # candidate is not a source binding witness.
    visited = set()
    stack = [top]
    bound_cells = []
    while stack:
        module_name = stack.pop()
        if module_name in visited:
            continue
        visited.add(module_name)
        for cell_name, cell in modules[module_name].get("cells", {}).items():
            cell_type = cell.get("type")
            if cell_type == elaborated_name:
                connections = cell.get("connections")
                if not isinstance(connections, Mapping) or set(connections) != set(ports):
                    raise CandidateProofError("incomplete_port_binding", cell_name)
                if any(not isinstance(connections[name], list)
                       or len(connections[name]) != len(data["bits"])
                       for name, data in ports.items()):
                    raise CandidateProofError("connection_width_mismatch", cell_name)
                bound_cells.append({"parent_module": module_name, "cell": cell_name,
                                    "type": cell_type,
                                    "connection_widths": {name: len(connections[name])
                                                          for name in ports}})
            elif cell_type in modules:
                stack.append(cell_type)
    if not bound_cells:
        raise CandidateProofError("provider_not_active", target)
    return ({"module": target, "elaborated_module": elaborated_name,
             "ports": ordered_ports, "parameters": "none_supported",
             "all_port_connections_width_checked": True},
            {"active_module": elaborated_name, "source": definition["attributes"]["src"],
             "top": top, "bound_cells": bound_cells})


def prove_candidate(input_receipt: Mapping[str, Any], baseline: Mapping[str, Any],
                    triage: Mapping[str, Any], config: Mapping[str, Any], *,
                    stage: str, candidate_path: str, source_root: Path,
                    yosys: Path, timeout_seconds: int = 120) -> dict[str, Any]:
    """Prove an exact single-module addition without selecting it in config."""
    core = load_core(config)
    root = source_root.resolve(strict=True)
    if stage not in {"asic", "fpga_metrics"} or timeout_seconds < 1:
        raise CandidateProofError("unsupported_stage", stage)
    if (not isinstance(input_receipt, Mapping) or not isinstance(baseline, Mapping)
            or not isinstance(triage, Mapping)
            or baseline.get("kind") != "perf-config-stage-baselines"
            or triage.get("kind") != "perf-config-stage-triage"
            or input_receipt.get("kind") != "perf-discover-simulation-input"
            or any(item.get("core_digest") != core.core_digest
                   for item in (input_receipt, baseline))
            or any(item.get("source_revision") != core.raw.get("source_revision")
                   for item in (input_receipt, baseline))
            or any(item.get("source_root") != str(root)
                   for item in (input_receipt, baseline))):
        raise CandidateProofError("receipt_identity_mismatch", stage)
    index = triage.get("candidate_index")
    diagnostics = triage.get("diagnostics")
    if (not isinstance(index, Mapping) or not isinstance(diagnostics, Mapping)
            or diagnostics.get("kind") != "perf-stage-diagnostics"
            or any(diagnostics.get(key) != baseline.get(key)
                   for key in ("core_digest", "source_revision", "top"))):
        raise CandidateProofError("triage_identity_mismatch", stage)
    verify_candidate_index(index, input_receipt, config, source_root=root)
    if diagnostics != classify_stage_diagnostics(baseline, candidate_index=index):
        raise CandidateProofError("triage_changed", stage)
    selected = core.sources("simulation", source_root=root)["rtl_files"]
    if (baseline.get("top") != input_receipt.get("top")
            or baseline.get("ordered_rtl") != selected
            or core.sources("normal", source_root=root)["rtl_files"] != selected
            or core.sources(stage, source_root=root)["rtl_files"] != selected):
        raise CandidateProofError("existing_stage_delta", stage)
    result = baseline.get("stages", {}).get(stage)
    classified = diagnostics.get("stages", {}).get(stage)
    if (not isinstance(result, Mapping) or not isinstance(classified, Mapping)
            or classified.get("disposition") != "source_delta_candidate"
            or result.get("ordered_rtl") != selected or result.get("top") != input_receipt["top"]
            or result.get("disposition") != "blocked_ambiguous"):
        raise CandidateProofError("not_source_candidate", stage)
    matches = classified.get("candidate_matches")
    if not isinstance(matches, Mapping) or len(matches) != 1:
        raise CandidateProofError("multiple_missing_objects", stage)
    key, match = next(iter(matches.items()))
    if (not isinstance(key, str) or not key.startswith("module:")
            or not isinstance(match, Mapping) or not match.get("unselected_unique_hint")
            or len(match.get("matches", [])) != 1):
        raise CandidateProofError("unsupported_candidate_kind", key)
    target = key.partition(":")[2]
    if not _SYMBOL.fullmatch(target):
        raise CandidateProofError("unsupported_module_name", target)
    hint = match["matches"][0]
    if hint.get("path") != candidate_path or candidate_path in selected:
        raise CandidateProofError("candidate_path_mismatch", candidate_path)
    indexed = [record for record in index["candidates"] if record.get("path") == candidate_path]
    if (len(indexed) != 1 or indexed[0].get("sha256") != hint.get("sha256")
            or indexed[0].get("declarations") != [{"kind": "module", "name": target}]
            or indexed[0].get("include_literals")
            or Path(candidate_path).suffix.lower() not in {".v", ".sv"}):
        raise CandidateProofError("unsupported_candidate_file", candidate_path)
    if any(record.get("include_literals") for record in index["candidates"]
           if record.get("path") in selected):
        raise CandidateProofError("selected_include_closure_unverified", stage)
    source = root / candidate_path
    if _PARAMETER.search(source.read_text(encoding="utf-8")):
        raise CandidateProofError("parameterized_candidate_unsupported", candidate_path)
    if not _safe_path(candidate_path) or any(not _safe_path(path)
                                            for path in [*selected, *input_receipt["include_dirs"]]):
        raise CandidateProofError("unsupported_source_path", candidate_path)
    defines = result.get("defines")
    frontend = result.get("frontend")
    if (frontend not in {"yosys", "slang"} or not isinstance(defines, list)
            or any(not isinstance(d, str) or not _DEFINE.fullmatch(d) for d in defines)):
        raise CandidateProofError("unsupported_frontend_profile", stage)
    other = "asic" if stage == "fpga_metrics" else "fpga_metrics"
    other_result = diagnostics.get("stages", {}).get(other, {})
    if any(record.get("code") == "missing_module" and record.get("object") == target
           for record in other_result.get("diagnostics", [])
           if record.get("severity") in {"error", "fatal"}):
        raise CandidateProofError("requires_discover_common_source_review", target)
    proposed = [*selected, candidate_path]
    pins = {name: input_receipt["source_sha256"][name] for name in selected}
    pins[candidate_path] = hint["sha256"]
    first = classified.get("first_visible_failure")
    if not isinstance(first, Mapping) or first.get("object") != target:
        raise CandidateProofError("unattributed_missing_provider", target)
    proposal = propose_stage_delta(
        source_root=root, stage=stage, base_files=selected,
        observed_core_files=proposed,
        changes={candidate_path: ChangeEvidence(
            role="stage_core", reason="one active missing stage module",
            dependency=target, evidence_ref=first["raw_log_sha256"],
            sha256=hint["sha256"])})
    tool = yosys.resolve(strict=True)
    version = subprocess.run([str(tool), "-V"], cwd=root, capture_output=True,
                             timeout=timeout_seconds)
    if version.returncode:
        raise CandidateProofError("frontend_unavailable", str(tool))
    with tempfile.TemporaryDirectory(prefix="perf-candidate-proof-") as temporary:
        output = Path(temporary) / "elaborated.json"
        if frontend == "slang":
            read = ["read_slang", "--keep-hierarchy", "--top", input_receipt["top"]]
            tool_args = [str(tool), "-m", "slang", "-Q", "-T", "-p"]
        else:
            read = ["read_verilog", "-sv"]
            tool_args = [str(tool), "-Q", "-T", "-p"]
        script = " ".join([*read, *(f"-I{x}" for x in input_receipt["include_dirs"]),
                           *(f"-D{x}" for x in defines), *proposed])
        script += f"; hierarchy -check -top {input_receipt['top']}; write_json {output}"
        argv = [*tool_args, script]
        try:
            run = subprocess.run(argv, cwd=root, capture_output=True,
                                 timeout=timeout_seconds)
        except subprocess.TimeoutExpired as exc:
            raise CandidateProofError("frontend_timeout", stage) from exc
        if run.returncode or not output.is_file():
            raise CandidateProofError("frontend_rejected_candidate",
                                      run.stderr[-500:].decode("utf-8", "replace"))
        if b"WARNING:" in (run.stdout + run.stderr).upper():
            raise CandidateProofError("frontend_warning_requires_review", stage)
        artifact = output.read_bytes()
        try:
            modules = json.loads(artifact)["modules"]
            interface, active = _module_interface(modules, candidate_path,
                                                  target, input_receipt["top"])
        except (KeyError, TypeError, ValueError) as exc:
            if isinstance(exc, CandidateProofError):
                raise
            raise CandidateProofError("invalid_frontend_witness", stage) from exc
        witness = {**active, "argv": argv, "exit_code": run.returncode,
                   "top_instance_count": len(active["bound_cells"]),
                   "candidate_source_sha256": hint["sha256"],
                   "stdout_sha256": _sha(run.stdout), "stderr_sha256": _sha(run.stderr),
                   "elaborated_json_sha256": _sha(artifact),
                   "frontend_version": version.stdout.decode("utf-8", "replace").strip(),
                   "frontend_launcher_sha256": _file_sha(tool)}
    verify_candidate_index(index, input_receipt, config, source_root=root)
    if any(_file_sha(root / name) != expected for name, expected in pins.items()):
        raise CandidateProofError("source_changed_during_proof", stage)
    return {"kind": "perf-config-stage-candidate-proof", "schema_version": "1.0.0",
            "core_digest": core.core_digest, "source_revision": input_receipt["source_revision"],
            "source_root": str(root), "stage": stage, "top": input_receipt["top"],
            "candidate_path": candidate_path, "candidate_sha256": hint["sha256"],
            "diagnostic_object": target, "change_kind": "stage_core_addition", "owner": "perf",
            "proposed_ordered_rtl": proposed, "proposed_source_sha256": pins,
            "proposed_patch": proposal.patch, "patch_base": "neutral_source_sets_files",
            "include_dirs": list(input_receipt["include_dirs"]),
            "defines": list(defines), "frontend": frontend,
            "interface": interface, "active_witness": witness,
            "proof_status": "active_interface_proven",
            "reason": "one_unselected_provider_active_with_exact_port_widths",
            "qualification": "none"}
