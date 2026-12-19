"""Adapt a Discover lint selection and probe fixed-top synthesis baselines.

This boundary records evidence. It never edits a neutral config or selects a
replacement RTL file on the strength of a synthesis diagnostic.
"""

from __future__ import annotations

import base64
import gzip
import hashlib
import json
import os
import re
import subprocess
import tempfile
from pathlib import Path
from typing import Any, Mapping

from processor_ci_configuration_contracts import load_core


_SYMBOL = re.compile(r"[A-Za-z_][A-Za-z0-9_]*\Z")
_DEFINE = re.compile(r"[A-Za-z_][A-Za-z0-9_]*(?:=[A-Za-z0-9_]+)?\Z")
_LINT_WARNING_FLAG = re.compile(r"-Wno-[A-Za-z0-9_-]+\Z")
_STAGES = ("asic", "fpga_metrics")


class BaselineError(ValueError):
    def __init__(self, code: str, detail: str):
        self.code = code
        super().__init__(f"{code}: {detail}")


def _sha(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def _file_sha(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as source:
        for chunk in iter(lambda: source.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def _source(root: Path, name: str, *, directory: bool = False) -> Path:
    if not isinstance(name, str) or not name or Path(name).is_absolute() or ".." in Path(name).parts:
        raise BaselineError("invalid_source_path", str(name))
    path = root / name
    if path.is_symlink():
        raise BaselineError("symlink_source", name)
    try:
        resolved = path.resolve(strict=True)
    except (OSError, RuntimeError) as exc:
        raise BaselineError("missing_source", name) from exc
    if not resolved.is_relative_to(root) or (not resolved.is_dir() if directory else not resolved.is_file()):
        raise BaselineError("invalid_source", name)
    return resolved


def _pin_sources(root: Path, files: list[str], includes: list[str], authored: list[str]) -> dict[str, Any]:
    if not files or len(files) != len(set(files)) or len(includes) != len(set(includes)):
        raise BaselineError("invalid_source_list", "files or includes")
    records = {name: _file_sha(_source(root, name)) for name in dict.fromkeys([*files, *authored])}
    for name in includes:
        _source(root, name, directory=True)
    return {"source_sha256": records, "include_dirs": list(includes),
            "include_closure": "unverified"}


def _check_revision(root: Path, revision: str,
                    prepared: Mapping[str, Any] | None = None) -> None:
    git = subprocess.run(["git", "-C", str(root), "rev-parse", "HEAD"],
                         capture_output=True, text=True, check=False)
    if git.returncode or git.stdout.strip() != revision:
        raise BaselineError("revision_mismatch", str(root))
    dirty = subprocess.run(["git", "-C", str(root), "status", "--porcelain", "--untracked-files=no"],
                           capture_output=True, text=True, check=False)
    if dirty.returncode:
        raise BaselineError("tracked_source_status_failed", str(root))
    if not dirty.stdout.strip() and prepared is None:
        return
    if prepared is None:
        raise BaselineError("tracked_source_dirty", str(root))
    patch_sha = prepared.get("diff_sha256")
    diff_text = prepared.get("diff")
    pins = prepared.get("selected_source_sha256")
    after = prepared.get("after_sha256")
    touched = prepared.get("touched_paths")
    if (prepared.get("kind") != "reviewed_external_patch"
            or prepared.get("review_status") != "approved"
            or prepared.get("base_revision") != revision
            or not isinstance(diff_text, str)
            or not isinstance(patch_sha, str) or re.fullmatch(r"[0-9a-f]{64}", patch_sha) is None
            or _sha(diff_text.encode("utf-8")) != patch_sha
            or not isinstance(pins, Mapping) or not pins
            or not isinstance(after, Mapping)
            or not isinstance(touched, list) or not touched
            or any(not isinstance(name, str) for name in touched)
            or len(touched) != len(set(touched))
            or set(touched) != set(after)
            or any(name in pins and pins[name] != digest for name, digest in after.items())
            or any(not isinstance(name, str) or not isinstance(value, str)
                   or re.fullmatch(r"[0-9a-f]{64}", value) is None
                   for mapping in (pins, after) for name, value in mapping.items())):
        raise BaselineError("invalid_prepared_source_pin", str(root))
    def names(args: list[str]) -> set[str]:
        listing = subprocess.run(["git", "-C", str(root), *args],
                                 capture_output=True, check=False)
        if listing.returncode:
            raise BaselineError("prepared_source_listing_failed", str(root))
        return set(listing.stdout.decode("utf-8", "surrogateescape").rstrip("\0").split("\0")) - {""}

    tracked_head = names(["ls-tree", "-r", "--name-only", "-z", "HEAD"])
    new_paths = set(touched) - tracked_head
    consumed = prepared.get("consumed_headers", [])
    if (not isinstance(consumed, list)
            or any(not isinstance(name, str) for name in consumed)):
        raise BaselineError("invalid_prepared_source_pin", str(root))
    if (set(pins) | set(consumed)) - (tracked_head | set(touched)):
        raise BaselineError("prepared_source_incomplete", str(root))
    relevant = set(pins) | set(touched) | set(consumed)
    extra_untracked = ((names(["ls-files", "--others", "--exclude-standard", "-z"])
                        | names(["ls-files", "--others", "--ignored",
                                 "--exclude-standard", "-z"])) & relevant) - new_paths
    if extra_untracked:
        raise BaselineError("prepared_source_incomplete", str(root))
    for name in new_paths:
        if _file_sha(_source(root, name)) != after[name]:
            raise BaselineError("prepared_source_changed", name)
    if not dirty.stdout.strip() and not new_paths:
        raise BaselineError("prepared_patch_missing", str(root))
    # Keep the checkout index untouched. Intent-to-add in a private index makes
    # reviewed ignored new files visible to git diff, preserving Git's exact
    # patch formatting and the published patch digest.
    with tempfile.TemporaryDirectory(prefix="perf-reviewed-index-") as temporary:
        env = dict(os.environ, GIT_INDEX_FILE=str(Path(temporary) / "index"))
        init = subprocess.run(["git", "-C", str(root), "read-tree", "HEAD"],
                              capture_output=True, check=False, env=env)
        if init.returncode:
            raise BaselineError("prepared_source_listing_failed", str(root))
        if new_paths:
            add = subprocess.run(["git", "-C", str(root), "add", "-N", "-f", "--",
                                  *sorted(new_paths)], capture_output=True,
                                 check=False, env=env)
            if add.returncode:
                raise BaselineError("prepared_patch_changed", str(root))
        diff = subprocess.run(["git", "-C", str(root), "diff", "--binary", "HEAD"],
                              capture_output=True, check=False, env=env)
        changed = subprocess.run(["git", "-C", str(root), "diff", "--name-only", "-z", "HEAD"],
                                 capture_output=True, check=False, env=env)
    if (diff.returncode or changed.returncode or diff.stdout != diff_text.encode("utf-8")
            or _sha(diff.stdout) != patch_sha):
        raise BaselineError("prepared_patch_changed", str(root))
    changed_paths = set(changed.stdout.decode("utf-8", "surrogateescape").rstrip("\0").split("\0"))
    if not changed_paths or changed_paths != set(touched):
        raise BaselineError("prepared_source_incomplete", str(root))
    for name, expected in {**pins, **after}.items():
        if _file_sha(_source(root, name)) != expected:
            raise BaselineError("prepared_source_changed", name)


def _prepared_pin(raw: Mapping[str, Any]) -> Mapping[str, Any] | None:
    records = raw.get("preparation", {}).get("reviewed_patches", [])
    if not records:
        return None
    if not isinstance(records, list) or len(records) != 1 or not isinstance(records[0], Mapping):
        raise BaselineError("invalid_prepared_source_pin", "reviewed_patches")
    record = records[0]
    if record.get("kind") == "reviewed_external_patch":
        return record
    if ("review_status" in record or "source_sha256" in record
            or "selected_source_sha256" in record):
        raise BaselineError("invalid_prepared_source_pin", "reviewed_patches")
    return None


def _check_tracked_sources(root: Path, files: list[str]) -> None:
    listing = subprocess.run(["git", "-C", str(root), "ls-files", "-z", "--cached"],
                             capture_output=True, check=False)
    if listing.returncode:
        raise BaselineError("tracked_source_listing_failed", str(root))
    tracked = set(listing.stdout.decode("utf-8", "surrogateescape").rstrip("\0").split("\0"))
    for name in files:
        if name not in tracked:
            raise BaselineError("untracked_selected_source", name)


def adapt_discover_input(config: Mapping[str, Any], report: Mapping[str, Any] | None, *,
                         source_root: Path, verilator: Path | None = None,
                         timeout_seconds: int = 120) -> dict[str, Any]:
    """Pin one Discover simulation selection with matching lint evidence."""
    if report is not None and not isinstance(report, Mapping):
        raise BaselineError("invalid_report", "Discover report")
    core = load_core(config)
    root = source_root.resolve(strict=True)
    if not root.is_dir():
        raise BaselineError("invalid_source_root", str(root))
    raw = core.raw
    revision = raw.get("source_revision")
    if not isinstance(revision, str) or not revision:
        raise BaselineError("missing_revision", "config")
    prepared = _prepared_pin(raw)
    _check_revision(root, revision, prepared)
    sources = core.sources("simulation", source_root=root)
    files = sources["rtl_files"]
    includes = sources["include_dirs"]
    authored = sources["source_files"] or []
    _check_tracked_sources(root, [*files, *authored])
    if prepared is not None:
        headers = prepared.get("consumed_headers")
        if not isinstance(headers, list) or any(not isinstance(name, str) for name in headers):
            raise BaselineError("invalid_prepared_source_pin", "consumed headers")
        selected_paths = set([*files, *authored, *headers])
        for stage in ("asic", "fpga_metrics", "fpga_hardware"):
            selected_paths.update(core.sources(stage, source_root=root)["rtl_files"])
        if set(prepared["selected_source_sha256"]) != selected_paths:
            raise BaselineError("prepared_source_incomplete", "selected source and header closure")
    pins = _pin_sources(root, files, includes, authored)
    if report is None:
        if verilator is None or sources["vhdl_libraries"]:
            raise BaselineError("unsupported_lint_replay", "Verilator and Verilog sources required")
        sim_options = raw.get("tool_options", {}).get("simulation", {})
        warning_flags = sim_options.get("flags", {}).get("verilator", [])
        if (not isinstance(warning_flags, list)
                or any(not isinstance(flag, str) or _LINT_WARNING_FLAG.fullmatch(flag) is None
                       for flag in warning_flags)
                or raw.get("design", {}).get("selected_values")):
            raise BaselineError("unsupported_lint_replay", "non-warning flags or selected parameters")
        defines = sim_options.get("defines", [])
        if any(not isinstance(d, str) or not _DEFINE.fullmatch(d) for d in defines):
            raise BaselineError("unsupported_define", "simulation")
        tool = verilator.resolve(strict=True)
        version = _run([str(tool), "--version"], root, timeout_seconds)
        if version["exit_code"] != 0:
            raise BaselineError("tool_version_failed", str(tool))
        argv = [str(tool), "--lint-only", *warning_flags,
                "--top-module", raw["elaboration"]["top"],
                *(f"-I{name}" for name in includes), *(f"-D{name}" for name in defines), *files]
        lint = _run(argv, root, timeout_seconds)
        if lint["exit_code"] != 0:
            raise BaselineError("simulation_lint_failed", lint["stderr_tail"][-500:])
        _check_revision(root, revision, prepared)
        if _pin_sources(root, files, includes, authored) != pins:
            raise BaselineError("source_changed", "during lint replay")
        return {"kind": "perf-discover-simulation-input", "schema_version": "1.0.0",
                "core_digest": core.core_digest, "source_revision": revision,
                "source_root": str(root), "top": raw["elaboration"]["top"],
                "ordered_rtl": files, "authored_sources": authored,
                "vhdl_libraries": sources["vhdl_libraries"], **pins,
                "lint_origin": "perf_exact_config_replay", "lint_argv": argv,
                "lint_exit_code": 0, "lint_stdout_sha256": lint["stdout_sha256"],
                "lint_stderr_sha256": lint["stderr_sha256"],
                "lint_tool_version": version["stdout_tail"].strip(),
                "lint_tool_sha256": _file_sha(tool),
                "preparation": raw.get("preparation"),
                "prepared_source": prepared,
                "status": "lint_backed_synthesis_unqualified"}
    if prepared is not None:
        raise BaselineError("prepared_report_replay_required", "run exact local lint on prepared sources")
    candidate = report.get("successful_candidate")
    if (report.get("report_kind") != "discovery" or report.get("final_status") != "success"
            or report.get("source_revision") != revision or report.get("source_dirty") is not False
            or not isinstance(report.get("report_id"), str) or not report["report_id"]
            or not isinstance(candidate, Mapping)
            or candidate.get("status") != "compilation_success"
            or candidate.get("validation_level") != "lint"
            or candidate.get("top_module") != raw["elaboration"]["top"]
            or candidate.get("files") != files or candidate.get("include_dirs") != includes):
        raise BaselineError("lint_selection_mismatch", "Discover report and simulation config")
    selected = raw.get("design", {}).get("selected_values", {})
    if candidate.get("parameters", {}) != selected:
        raise BaselineError("parameter_evidence_mismatch", "selected design values")
    invocations = candidate.get("invocations")
    if not isinstance(invocations, list) or not invocations:
        raise BaselineError("missing_lint_invocation", "Discover report")
    matched = [item for item in invocations if isinstance(item, Mapping)
               and item.get("exit_code") == 0 and item.get("outcome") == "success"
               and item.get("source_files") == files and item.get("include_dirs") == includes
               and isinstance(item.get("argv"), list) and "--lint-only" in item["argv"]
               and "--top-module" in item["argv"]
               and item["argv"].index("--top-module") + 1 < len(item["argv"])
               and item["argv"][item["argv"].index("--top-module") + 1] == raw["elaboration"]["top"]
               and len(item["argv"]) >= len(files)
               and all(arg == name or arg.endswith("/" + name)
                       for arg, name in zip(item["argv"][-len(files):], files))]
    if not matched:
        raise BaselineError("missing_lint_invocation", "exact files, includes and top")
    invocation = matched[-1]
    argv = invocation["argv"]
    if not isinstance(report.get("tool_versions"), Mapping) or not report["tool_versions"].get(invocation.get("command")):
        raise BaselineError("missing_lint_tool_version", str(invocation.get("command")))
    sim_options = raw.get("tool_options", {}).get("simulation", {})
    if [arg[2:] for arg in argv if isinstance(arg, str) and arg.startswith("-D")] != sim_options.get("defines", []):
        raise BaselineError("lint_option_mismatch", "simulation defines")
    if any(f"-I{name}" not in argv for name in includes):
        raise BaselineError("lint_option_mismatch", "include directories")
    for flag in sim_options.get("flags", {}).get(invocation.get("command"), []):
        if flag not in argv:
            raise BaselineError("lint_option_mismatch", flag)
    return {"kind": "perf-discover-simulation-input", "schema_version": "1.0.0",
            "core_digest": core.core_digest, "source_revision": revision,
            "source_root": str(root), "top": raw["elaboration"]["top"],
            "ordered_rtl": files, "authored_sources": authored,
            "vhdl_libraries": sources["vhdl_libraries"], **pins,
            "lint_origin": "discover_report",
            "report_id": report.get("report_id"),
            "report_canonical_sha256": _sha(json.dumps(report, sort_keys=True, separators=(",", ":"),
                                                      ensure_ascii=False).encode("utf-8")),
            "lint_invocation_id": invocation.get("invocation_id"),
            "lint_argv": argv, "lint_exit_code": 0,
            "lint_raw_log_sha256": _sha(invocation.get("raw_log", "").encode("utf-8")),
            "preparation": raw.get("preparation"),
            "prepared_source": prepared,
            "preparation_invocations": report.get("preparation_invocations", []),
            "status": "lint_backed_synthesis_unqualified"}


def _verify_input(input_receipt: Mapping[str, Any], root: Path) -> None:
    if input_receipt.get("source_root") != str(root):
        raise BaselineError("source_root_changed", str(root))
    _check_revision(root, input_receipt["source_revision"], input_receipt.get("prepared_source"))
    _check_tracked_sources(root, [*input_receipt["ordered_rtl"], *input_receipt["authored_sources"]])
    for name, expected in input_receipt["source_sha256"].items():
        if _file_sha(_source(root, name)) != expected:
            raise BaselineError("source_changed", name)
    for name in input_receipt["include_dirs"]:
        _source(root, name, directory=True)


def _run(argv: list[str], root: Path, timeout_seconds: int) -> dict[str, Any]:
    try:
        result = subprocess.run(argv, cwd=root, capture_output=True, timeout=timeout_seconds)
        stdout, stderr, exit_code, timed_out = result.stdout, result.stderr, result.returncode, False
    except subprocess.TimeoutExpired as exc:
        stdout, stderr, exit_code, timed_out = exc.stdout or b"", exc.stderr or b"", None, True
    return {"argv": argv, "exit_code": exit_code, "timed_out": timed_out,
            "stdout_sha256": _sha(stdout), "stderr_sha256": _sha(stderr),
            "stdout_size_bytes": len(stdout), "stderr_size_bytes": len(stderr),
            "stdout_gzip_base64": base64.b64encode(gzip.compress(stdout, mtime=0)).decode("ascii"),
            "stderr_gzip_base64": base64.b64encode(gzip.compress(stderr, mtime=0)).decode("ascii"),
            "stdout_tail": stdout[-2000:].decode("utf-8", "replace"),
            "stderr_tail": stderr[-2000:].decode("utf-8", "replace")}


def probe_stage_baselines(input_receipt: Mapping[str, Any], config: Mapping[str, Any],
                          profile: Mapping[str, Any], *, source_root: Path,
                          yosys: Path, timeout_seconds: int = 120) -> dict[str, Any]:
    """Run fixed-source Yosys structural and generic synthesis probes per stage."""
    core = load_core(config)
    root = source_root.resolve(strict=True)
    if (input_receipt.get("kind") != "perf-discover-simulation-input"
            or core.core_digest != input_receipt.get("core_digest")):
        raise BaselineError("config_changed", "core digest")
    sources = core.sources("simulation", source_root=root)
    expected_pins = set([*sources["rtl_files"], *(sources["source_files"] or [])])
    if (input_receipt.get("ordered_rtl") != sources["rtl_files"]
            or input_receipt.get("authored_sources") != (sources["source_files"] or [])
            or input_receipt.get("include_dirs") != sources["include_dirs"]
            or input_receipt.get("vhdl_libraries") != sources["vhdl_libraries"]
            or input_receipt.get("top") != core.raw["elaboration"]["top"]
            or input_receipt.get("source_revision") != core.raw["source_revision"]
            or input_receipt.get("prepared_source") != _prepared_pin(core.raw)
            or not isinstance(input_receipt.get("source_sha256"), dict)
            or set(input_receipt["source_sha256"]) != expected_pins):
        raise BaselineError("selection_changed", "Discover simulation inputs")
    if profile.get("schema_version") != "1.0.0" or not isinstance(profile.get("stages"), Mapping):
        raise BaselineError("invalid_profile", "stage profile version")
    if set(profile["stages"]) != set(_STAGES):
        raise BaselineError("invalid_profile", "expected ASIC and FPGA metrics")
    _verify_input(input_receipt, root)
    if core.raw.get("design", {}).get("selected_values"):
        raise BaselineError("unsupported_selected_parameters", "baseline parameter projection")
    for stage in _STAGES:
        if core.raw.get("tool_options", {}).get(stage, {}).get("flags"):
            raise BaselineError("unsupported_stage_flags", stage)
    tool = yosys.resolve(strict=True)
    version = _run([str(tool), "-V"], root, timeout_seconds)
    if version["exit_code"] != 0:
        raise BaselineError("tool_version_failed", str(tool))
    result = {"kind": "perf-config-stage-baselines", "schema_version": "1.0.0",
              "core_digest": core.core_digest, "source_revision": input_receipt["source_revision"],
              "profile_canonical_sha256": _sha(json.dumps(profile, sort_keys=True, separators=(",", ":"),
                                                          ensure_ascii=False).encode("utf-8")),
              "top": input_receipt["top"], "ordered_rtl": input_receipt["ordered_rtl"],
              "source_sha256": input_receipt["source_sha256"],
              "source_root": str(root), "tool_sha256": _file_sha(tool),
              "tool_version": version["stdout_tail"].strip(), "stages": {},
              "deferred_stages": {"fpga_hardware": "qualified_wrapper_controller_assets_required"}}
    if not _SYMBOL.fullmatch(input_receipt["top"]):
        raise BaselineError("unsupported_top", input_receipt["top"])
    for stage in _STAGES:
        mode = profile["stages"][stage]
        if not isinstance(mode, Mapping) or set(mode) != {"frontend", "defines", "target"}:
            raise BaselineError("invalid_profile", stage)
        if (mode["frontend"] not in {"yosys", "slang"} or not isinstance(mode["target"], str)
                or not mode["target"] or not isinstance(mode["defines"], list)
                or any(not isinstance(d, str) or not _DEFINE.fullmatch(d) for d in mode["defines"])):
            raise BaselineError("unsupported_profile", stage)
        neutral_defines = core.raw.get("tool_options", {}).get(stage, {}).get("defines", [])
        defines = list(dict.fromkeys([*neutral_defines, *mode["defines"]]))
        if any(not _DEFINE.fullmatch(d) for d in defines):
            raise BaselineError("unsupported_define", stage)
        names = [d.split("=", 1)[0] for d in defines]
        if len(names) != len(set(names)):
            raise BaselineError("conflicting_define", stage)
        if input_receipt["vhdl_libraries"] or any(Path(p).suffix.lower() not in {".v", ".sv"}
                                                  for p in input_receipt["ordered_rtl"]):
            result["stages"][stage] = {"disposition": "unsupported", "reason": "vhdl_or_mixed_hdl"}
            continue
        # Yosys -p uses one command string. Reject path punctuation rather than
        # permitting an RTL filename to inject another command.
        paths = [*input_receipt["ordered_rtl"], *input_receipt["include_dirs"]]
        if any(re.fullmatch(r"[A-Za-z0-9_./+-]+", path) is None
               or Path(path).name.startswith("-") for path in paths):
            raise BaselineError("unsupported_path", stage)
        if mode["frontend"] == "slang":
            read_args = ["read_slang", "--top", input_receipt["top"]]
            tool_args = [str(tool), "-m", "slang", "-Q", "-T", "-p"]
        else:
            read_args = ["read_verilog", "-sv", "-ppdump"]
            tool_args = [str(tool), "-Q", "-T", "-p"]
        read = " ".join([*read_args,
                         *(f"-I{p}" for p in input_receipt["include_dirs"]),
                         *(f"-D{d}" for d in defines), *input_receipt["ordered_rtl"]])
        structural = f"{read}; hierarchy -check -top {input_receipt['top']}; proc; check -assert; stat"
        synthesis = f"{read}; hierarchy -check -top {input_receipt['top']}; synth -top {input_receipt['top']}; check -assert; stat"
        base = {"target": mode["target"], "frontend": mode["frontend"], "defines": defines,
                "include_dirs": input_receipt["include_dirs"],
                "top": input_receipt["top"], "ordered_rtl": input_receipt["ordered_rtl"],
                "existing_stage_files": core.sources(stage)["rtl_files"],
                "structural": _run([*tool_args, structural], root, timeout_seconds)}
        if base["structural"]["exit_code"] == 0:
            base["synthesis"] = _run([*tool_args, synthesis], root, timeout_seconds)
        else:
            base["synthesis"] = None
        if base["structural"]["timed_out"] or (base["synthesis"] and base["synthesis"]["timed_out"]):
            base["disposition"] = "unsupported"
            base["reason"] = "probe_timeout"
        elif base["structural"]["exit_code"] == 0 and base["synthesis"]["exit_code"] == 0:
            base["disposition"] = "no_delta_candidate"
            base["reason"] = "generic_synthesis_passed_structural_review_pending"
        else:
            base["disposition"] = "blocked_ambiguous"
            base["reason"] = "diagnostic_classification_pending"
        result["stages"][stage] = base
        _verify_input(input_receipt, root)
    result["qualification"] = "none_baseline_probes_only"
    return result
