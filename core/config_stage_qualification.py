"""Replay one proven stage source candidate through generic synthesis.

The result is a checked frontend candidate. Target mapping, physical design,
functional equivalence and independent review are separate obligations.
"""

from __future__ import annotations

import base64
import gzip
import hashlib
import json
import re
import subprocess
import tempfile
from pathlib import Path
from typing import Any, Mapping

from processor_ci_configuration_contracts import load_core

from core.config_stage_baseline import (
    BaselineError, _check_revision, _check_tracked_sources, _file_sha, _prepared_pin, _run, _source,
)
from core.config_stage_candidate_proof import CandidateProofError, _module_interface


_SYMBOL = re.compile(r"[A-Za-z_][A-Za-z0-9_]*\Z")
_DEFINE = re.compile(r"[A-Za-z_][A-Za-z0-9_]*(?:=[A-Za-z0-9_]+)?\Z")
_SAFE_PATH = re.compile(r"[A-Za-z0-9_./+-]+\Z")
_FILE_PUSH = re.compile(r'^`file_push "([^"]+)"$')
_SLANG_PARSED = re.compile(r"^Parsing (design|include) file '([^']+)'\.$")
_INCLUDE = re.compile(r"(?m)^\s*`\s*include\b")
_SHA = re.compile(r"[0-9a-f]{64}\Z")


class QualificationError(ValueError):
    def __init__(self, code: str, detail: str):
        self.code = code
        super().__init__(f"{code}: {detail}")


def _canonical_hash(document: Mapping[str, Any]) -> str:
    return hashlib.sha256(json.dumps(document, sort_keys=True, separators=(",", ":"),
                                     ensure_ascii=False).encode("utf-8")).hexdigest()


def _raw_log(probe: Mapping[str, Any], name: str) -> str:
    try:
        packed = base64.b64decode(probe[f"{name}_gzip_base64"], validate=True)
        if len(packed) > 4 * 1024 * 1024:
            raise QualificationError("probe_log_too_large", name)
        raw = gzip.decompress(packed)
        if len(raw) > 16 * 1024 * 1024:
            raise QualificationError("probe_log_too_large", name)
    except (KeyError, ValueError, OSError) as exc:
        raise QualificationError("invalid_probe_log", name) from exc
    if hashlib.sha256(raw).hexdigest() != probe.get(f"{name}_sha256"):
        raise QualificationError("probe_log_hash_mismatch", name)
    return raw.decode("utf-8", "replace")


def _relative(root: Path, name: str) -> str:
    path = Path(name)
    try:
        path = (path if path.is_absolute() else root / path).resolve(strict=True)
    except (OSError, RuntimeError) as exc:
        raise QualificationError("missing_frontend_input", name) from exc
    if not path.is_relative_to(root) or not path.is_file():
        raise QualificationError("outside_frontend_input", name)
    return path.relative_to(root).as_posix()


def _opened_inputs(probe: Mapping[str, Any], *, frontend: str, root: Path,
                   ordered: list[str]) -> dict[str, Any]:
    stdout = _raw_log(probe, "stdout")
    design, includes = [], []
    for line in stdout.splitlines():
        if frontend == "yosys":
            match = _FILE_PUSH.fullmatch(line)
            if match:
                name = _relative(root, match.group(1))
                (design if name in ordered else includes).append(name)
        else:
            match = _SLANG_PARSED.fullmatch(line)
            if match:
                name = _relative(root, match.group(2))
                (design if match.group(1) == "design" else includes).append(name)
    # The language frontend may revisit an included file. Preserve first use.
    design = list(dict.fromkeys(design))
    includes = list(dict.fromkeys(includes))
    if design != ordered:
        raise QualificationError("final_input_order_mismatch", str(design))
    if includes:
        raise QualificationError("consumed_headers_unsupported", str(includes))
    pins: dict[str, str] = {}
    return {"ordered_design_files": design, "consumed_headers": includes,
            "consumed_header_sha256": pins, "capture": "checked_frontend_log"}


def _top_ports(document: Mapping[str, Any], top: str) -> dict[str, Any]:
    module = document.get("modules", {}).get(top)
    if not isinstance(module, Mapping):
        raise QualificationError("top_not_retained", top)
    return {name: {"direction": entry["direction"], "width": len(entry["bits"])}
            for name, entry in module.get("ports", {}).items()}


def _reachable_modules(document: Mapping[str, Any], top: str) -> list[str]:
    modules = document["modules"]
    seen, pending = set(), [top]
    while pending:
        name = pending.pop()
        if name in seen:
            continue
        if name not in modules:
            raise QualificationError("unresolved_module", name)
        seen.add(name)
        pending.extend(cell["type"] for cell in modules[name].get("cells", {}).values()
                       if cell["type"] in modules)
    return sorted(seen)


def _has_source_origin(attributes: Mapping[str, Any], candidate: str) -> bool:
    src = attributes.get("src", "")
    if not isinstance(src, str):
        return False
    return any(path == candidate or path.endswith("/" + candidate)
               for path in (part.split(":", 1)[0] for part in src.split("|")))


def _structural_counts(document: Mapping[str, Any], top: str, candidate: str) -> dict[str, Any]:
    names = _reachable_modules(document, top)
    modules = document["modules"]
    cells = [cell for name in names for cell in modules[name].get("cells", {}).values()]
    state = [cell for cell in cells if any(token in cell["type"].lower()
                                         for token in ("dff", "latch", "$ff"))]
    state_bits = sum(len(cell.get("connections", {}).get("Q", [])) or 1 for cell in state)
    memory_cells = sum("$mem" in cell["type"].lower() for cell in cells)
    memory_declarations = sum(len(modules[name].get("memories", {})) for name in names)
    blackboxes = [name for name in names
                  if int(modules[name].get("attributes", {}).get("blackbox", "0"), 2)]
    candidate_cells = sum(_has_source_origin(cell.get("attributes", {}), candidate)
                          for cell in cells)
    candidate_nets = sum(_has_source_origin(net.get("attributes", {}), candidate)
                         for name in names for net in modules[name].get("netnames", {}).values())
    return {"reachable_modules": names, "cell_count": len(cells),
            "state_cell_count": len(state), "state_bits": state_bits,
            "memory_cells": memory_cells, "memory_declarations": memory_declarations,
            "blackbox_modules": blackboxes, "top_ports": _top_ports(document, top),
            "candidate_origin_cells": candidate_cells,
            "candidate_origin_nets": candidate_nets}


def _load_netlist(path: Path) -> tuple[dict[str, Any], str]:
    if not path.is_file():
        raise QualificationError("missing_netlist", str(path))
    raw = path.read_bytes()
    if len(raw) > 32 * 1024 * 1024:
        raise QualificationError("netlist_too_large", str(path))
    try:
        data = json.loads(raw)
    except (ValueError, UnicodeDecodeError) as exc:
        raise QualificationError("invalid_netlist", str(path)) from exc
    if not isinstance(data, dict) or not isinstance(data.get("modules"), dict):
        raise QualificationError("invalid_netlist", str(path))
    return data, hashlib.sha256(raw).hexdigest()


def _verify_pins(root: Path, revision: str, pins: Mapping[str, str], *,
                 tracked: bool = True,
                 prepared: Mapping[str, Any] | None = None) -> None:
    try:
        _check_revision(root, revision, prepared)
        if tracked:
            _check_tracked_sources(root, list(pins))
        for name, expected in pins.items():
            if _file_sha(_source(root, name)) != expected:
                raise QualificationError("proposed_source_changed", name)
    except BaselineError as exc:
        raise QualificationError(exc.code, str(exc)) from exc


def _check_tool_log(probe: Mapping[str, Any], stage: str) -> None:
    logs = _raw_log(probe, "stdout") + "\n" + _raw_log(probe, "stderr")
    warning = re.search(r"(?im)^\s*warning\b[^\n]*|\bwarning:[^\n]*", logs)
    if warning:
        raise QualificationError("frontend_warning_requires_review", warning.group(0).strip())


def _check_proof_witness(witness: Mapping[str, Any], interface: Mapping[str, Any],
                         *, candidate: str, target: str, top: str, tool: Path,
                         frontend: str, selected: list[str], defines: list[str]) -> None:
    if (witness.get("top") != top or witness.get("candidate_source_sha256") is None
            or witness.get("frontend_launcher_sha256") != _file_sha(tool)
            or not isinstance(witness.get("frontend_version"), str)
            or not witness["frontend_version"]
            or any(not isinstance(witness.get(key), str)
                   or not _SHA.fullmatch(witness[key])
                   for key in ("stdout_sha256", "stderr_sha256", "elaborated_json_sha256"))
            or not isinstance(witness.get("source"), str)
            or not witness["source"].startswith(candidate + ":")
            or not isinstance(witness.get("bound_cells"), list)
            or len(witness["bound_cells"]) != witness.get("top_instance_count")
            or not isinstance(interface, Mapping)
            or interface.get("module") != target
            or interface.get("parameters") != "none_supported"
            or interface.get("all_port_connections_width_checked") is not True):
        raise QualificationError("proof_witness_incomplete", target)
    argv = witness.get("argv")
    prefix = ([str(tool), "-m", "slang", "-Q", "-T", "-p"] if frontend == "slang"
              else [str(tool), "-Q", "-T", "-p"])
    read = (["read_slang", "--keep-hierarchy", "--top", top] if frontend == "slang"
            else ["read_verilog", "-sv"])
    expected = " ".join([*read, *(f"-D{name}" for name in defines), *selected])
    if (not isinstance(argv, list) or argv[:-1] != prefix
            or not isinstance(argv[-1], str)
            or not argv[-1].startswith(expected + f"; hierarchy -check -top {top}; write_json ")):
        raise QualificationError("proof_witness_argv_mismatch", target)
    version = subprocess.run([str(tool), "-V"], capture_output=True, timeout=15)
    if version.returncode or version.stdout.decode("utf-8", "replace").strip() != witness["frontend_version"]:
        raise QualificationError("frontend_version_changed", target)


def qualify_stage_candidate(proof: Mapping[str, Any], input_receipt: Mapping[str, Any],
                            baseline: Mapping[str, Any], config: Mapping[str, Any],
                            profile: Mapping[str, Any], *, source_root: Path,
                            yosys: Path, timeout_seconds: int = 120) -> dict[str, Any]:
    """Check one exact proposed stage list without publishing it."""
    core = load_core(config)
    root = source_root.resolve(strict=True)
    stage = proof.get("stage")
    if (timeout_seconds < 1
            or proof.get("kind") != "perf-config-stage-candidate-proof"
            or proof.get("schema_version") != "1.0.0"
            or proof.get("proof_status") != "active_interface_proven"
            or proof.get("qualification") != "none"
            or stage not in {"asic", "fpga_metrics"}):
        raise QualificationError("unproved_candidate", str(stage))
    if (baseline.get("kind") != "perf-config-stage-baselines"
            or baseline.get("core_digest") != core.core_digest
            or baseline.get("profile_canonical_sha256") != _canonical_hash(profile)
            or input_receipt.get("kind") != "perf-discover-simulation-input"
            or input_receipt.get("core_digest") != core.core_digest):
        raise QualificationError("input_identity_mismatch", str(stage))
    base = core.sources("simulation", source_root=root)
    top = core.raw["elaboration"]["top"]
    revision = core.raw["source_revision"]
    mode = profile["stages"][stage]
    if not isinstance(mode, Mapping) or mode.get("frontend") not in {"yosys", "slang"}:
        raise QualificationError("unsupported_frontend", str(stage))
    defines = list(dict.fromkeys([*core.raw.get("tool_options", {}).get(stage, {}).get("defines", []),
                                  *mode.get("defines", [])]))
    if (not _SYMBOL.fullmatch(top) or any(not _DEFINE.fullmatch(value) for value in defines)
            or core.raw.get("design", {}).get("selected_values")
            or core.raw.get("tool_options", {}).get(stage, {}).get("flags")
            or base["vhdl_libraries"]):
        raise QualificationError("unsupported_stage_profile", str(stage))
    if (proof.get("core_digest") != core.core_digest
            or proof.get("source_revision") != revision
            or proof.get("source_root") != str(root)
            or proof.get("top") != top
            or proof.get("frontend") != mode["frontend"]
            or proof.get("defines") != defines
            or proof.get("include_dirs") != base["include_dirs"]
            or baseline.get("source_root") != str(root)
            or baseline.get("source_revision") != revision
            or baseline.get("ordered_rtl") != base["rtl_files"]
            or input_receipt.get("ordered_rtl") != base["rtl_files"]
            or input_receipt.get("top") != top
            or input_receipt.get("source_revision") != revision
            or input_receipt.get("source_root") != str(root)):
        raise QualificationError("proof_input_mismatch", str(stage))
    if input_receipt.get("prepared_source") != _prepared_pin(core.raw):
        raise QualificationError("prepared_source_mismatch", str(stage))
    baseline_stage = baseline.get("stages", {}).get(stage, {})
    witness = proof.get("active_witness", {})
    if (not isinstance(baseline_stage, Mapping)
            or baseline_stage.get("disposition") != "blocked_ambiguous"
            or baseline_stage.get("top") != top
            or baseline_stage.get("frontend") != mode["frontend"]
            or baseline_stage.get("ordered_rtl") != base["rtl_files"]
            or baseline_stage.get("defines") != defines
            or not isinstance(witness, Mapping)
            or witness.get("exit_code") != 0
            or type(witness.get("top_instance_count")) is not int
            or witness["top_instance_count"] < 1
            or witness.get("candidate_source_sha256") != proof.get("candidate_sha256")):
        raise QualificationError("proof_witness_mismatch", str(stage))
    selected = proof.get("proposed_ordered_rtl")
    candidate = proof.get("candidate_path")
    pins = proof.get("proposed_source_sha256")
    if (not isinstance(selected, list) or not selected or len(selected) != len(set(selected))
            or not isinstance(candidate, str) or candidate not in selected
            or candidate in base["rtl_files"]
            or not isinstance(pins, Mapping) or set(pins) != set(selected)
            or pins.get(candidate) != proof.get("candidate_sha256")
            or [name for name in selected if name in base["rtl_files"]] != base["rtl_files"]
            or selected != [*base["rtl_files"], candidate]):
        raise QualificationError("invalid_proposed_order", str(stage))
    if (proof.get("patch_base") != "neutral_source_sets_files"
            or proof.get("proposed_patch") != {"include": [candidate], "exclude": []}
            or proof.get("change_kind") != "stage_core_addition"
            or proof.get("owner") != "perf"
            or not isinstance(proof.get("diagnostic_object"), str)
            or not _SYMBOL.fullmatch(proof["diagnostic_object"])):
        raise QualificationError("proof_patch_mismatch", str(stage))
    if base["include_dirs"] or any(_INCLUDE.search(_source(root, name).read_text(encoding="utf-8"))
                                   for name in selected):
        raise QualificationError("consumed_headers_unsupported", str(stage))
    if any(Path(name).suffix.lower() not in {".v", ".sv"} or not _SAFE_PATH.fullmatch(name)
           or Path(name).name.startswith("-") for name in [*selected, *base["include_dirs"]]):
        raise QualificationError("unsupported_path_or_hdl", str(stage))
    for name in base["rtl_files"]:
        if pins[name] != input_receipt.get("source_sha256", {}).get(name):
            raise QualificationError("selected_source_pin_mismatch", name)
    _verify_pins(root, revision, pins, prepared=input_receipt.get("prepared_source"))
    tool = yosys.resolve(strict=True)
    if _file_sha(tool) != baseline.get("tool_sha256"):
        raise QualificationError("frontend_tool_changed", str(tool))
    _check_proof_witness(witness, proof.get("interface"), candidate=candidate,
                         target=proof["diagnostic_object"], top=top, tool=tool,
                         frontend=mode["frontend"], selected=selected, defines=defines)
    result: dict[str, Any] = {"kind": "perf-config-stage-qualification", "schema_version": "1.0.0",
                              "core_digest": core.core_digest, "source_revision": revision,
                              "source_root": str(root), "stage": stage, "top": top,
                              "frontend": mode["frontend"], "target": mode["target"],
                              "defines": defines, "include_dirs": base["include_dirs"],
                              "proposed_ordered_rtl": selected, "proposed_source_sha256": dict(pins),
                              "candidate_path": candidate, "candidate_sha256": pins[candidate],
                              "proof_status": proof["proof_status"],
                              "active_binding_witness": proof["active_witness"],
                              "profile_canonical_sha256": baseline["profile_canonical_sha256"],
                              "frontend_tool_sha256": baseline["tool_sha256"],
                              "independent_review": "pending", "target_qualification": "not_run",
                              "functional_equivalence": "unproved"}
    with tempfile.TemporaryDirectory(prefix="perf-stage-qualification-") as temp:
        scratch = Path(temp)
        bound, pre, post = scratch / "bound.json", scratch / "pre.json", scratch / "post.json"
        if mode["frontend"] == "slang":
            read = ["read_slang", "--keep-hierarchy", "--show-parsed-files", "--top", top]
            argv_head = [str(tool), "-m", "slang", "-Q", "-T", "-p"]
        else:
            read = ["read_verilog", "-sv", "-ppdump"]
            argv_head = [str(tool), "-Q", "-T", "-p"]
        read.extend(f"-I{name}" for name in base["include_dirs"])
        read.extend(f"-D{name}" for name in defines)
        read.extend(selected)
        read_command = " ".join(read)
        structural = (f"{read_command}; hierarchy -check -top {top}; write_json {bound}; "
                      f"proc; check -assert; write_json {pre}; stat")
        synthesis = f"{read_command}; hierarchy -check -top {top}; synth -noabc -top {top}; check -assert; write_json {post}; stat"
        result["structural"] = _run([*argv_head, structural], root, timeout_seconds)
        if result["structural"]["exit_code"] != 0:
            _verify_pins(root, revision, pins, prepared=input_receipt.get("prepared_source"))
            result["outcome"] = "blocked_stage_frontend"
            result["generic_frontend_qualification"] = "not_qualified"
            return result
        _check_tool_log(result["structural"], stage)
        first_inputs = _opened_inputs(result["structural"], frontend=mode["frontend"], root=root,
                                      ordered=selected)
        bound_json, bound_sha = _load_netlist(bound)
        try:
            fresh_interface, fresh_binding = _module_interface(
                bound_json["modules"], candidate, proof["diagnostic_object"], top)
        except (CandidateProofError, KeyError, TypeError, ValueError) as exc:
            raise QualificationError("active_binding_replay_failed", str(exc)) from exc
        if (fresh_interface != proof["interface"]
                or fresh_binding["source"] != witness["source"]
                or fresh_binding["active_module"] != witness.get("active_module")
                or fresh_binding["bound_cells"] != witness["bound_cells"]
                or bound_sha != witness["elaborated_json_sha256"]):
            raise QualificationError("active_binding_replay_mismatch", stage)
        result["active_binding_replay"] = {**fresh_binding, "interface": fresh_interface,
                                            "elaborated_json_sha256": bound_sha}
        pre_json, pre_sha = _load_netlist(pre)
        pre_counts = _structural_counts(pre_json, top, candidate)
        result["synthesis"] = _run([*argv_head, synthesis], root, timeout_seconds)
        if result["synthesis"]["exit_code"] != 0:
            _verify_pins(root, revision, pins, prepared=input_receipt.get("prepared_source"))
            result["outcome"] = "blocked_stage_synthesis"
            result["generic_frontend_qualification"] = "not_qualified"
            result["final_frontend_inputs"] = first_inputs
            result["pre_synthesis_structure"] = pre_counts
            result["pre_synthesis_json_sha256"] = pre_sha
            return result
        _check_tool_log(result["synthesis"], stage)
        second_inputs = _opened_inputs(result["synthesis"], frontend=mode["frontend"], root=root,
                                       ordered=selected)
        post_json, post_sha = _load_netlist(post)
        post_counts = _structural_counts(post_json, top, candidate)
        if first_inputs != second_inputs:
            raise QualificationError("frontend_inputs_changed", stage)
        result["final_frontend_inputs"] = second_inputs
        result["pre_synthesis_structure"] = pre_counts
        result["post_synthesis_structure"] = post_counts
        result["pre_synthesis_json_sha256"] = pre_sha
        result["post_synthesis_json_sha256"] = post_sha
        if (pre_counts["top_ports"] != post_counts["top_ports"]
                or pre_counts["blackbox_modules"] or post_counts["blackbox_modules"]
                or (pre_counts["state_bits"] and not post_counts["state_bits"])
                or not pre_counts["candidate_origin_cells"] + pre_counts["candidate_origin_nets"]
                or not post_counts["candidate_origin_cells"] + post_counts["candidate_origin_nets"]):
            result["outcome"] = "blocked_structural_preservation"
            result["generic_frontend_qualification"] = "not_qualified"
        elif pre_counts["memory_declarations"] + pre_counts["memory_cells"]:
            result["outcome"] = "blocked_memory_mapping_review"
            result["generic_frontend_qualification"] = "not_qualified"
        else:
            result["outcome"] = "generic_frontend_candidate_passed"
            result["generic_frontend_qualification"] = "candidate_pending_independent_review"
        result["memory_mapping_review_required"] = bool(
            pre_counts["memory_declarations"] + pre_counts["memory_cells"]
            and not post_counts["memory_declarations"] + post_counts["memory_cells"])
    _verify_pins(root, revision, pins, prepared=input_receipt.get("prepared_source"))
    return result
