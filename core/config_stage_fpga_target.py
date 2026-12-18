"""Replay a proven one-file FPGA candidate on a pinned ECP5 target."""

from __future__ import annotations

import base64
import gzip
import hashlib
import json
import math
import os
import re
import resource
import shutil
import subprocess
from pathlib import Path
from typing import Any, Mapping

from core.config_stage_baseline import _check_tracked_sources, _file_sha, _source
from core.config_stage_candidate_proof import _module_interface
from core.config_stage_qualification import (
    _load_netlist, _opened_inputs, _raw_log, _top_ports, _verify_pins,
)


class TargetReplayError(ValueError):
    def __init__(self, code: str, detail: str = ""):
        self.code = code
        super().__init__(f"{code}: {detail}")


def _sha(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def _executable(path: Path) -> Path:
    binary = path.parent.parent / "libexec" / path.name
    return binary if binary.is_file() else path


def _version(path: Path) -> str:
    process = subprocess.run([str(path), "-V"], capture_output=True, timeout=15)
    if process.returncode:
        raise TargetReplayError("tool_version_failed", str(path))
    return (process.stdout + process.stderr).decode("utf-8", "replace").strip()


def _run(argv: list[str], cwd: Path, *, seconds: int, memory_mib: int) -> dict[str, Any]:
    def limit() -> None:
        resource.setrlimit(resource.RLIMIT_AS, (memory_mib * 1024 * 1024,) * 2)

    environment = dict(os.environ)
    environment["OMP_NUM_THREADS"] = "1"
    try:
        process = subprocess.run(argv, cwd=cwd, env=environment, capture_output=True,
                                 timeout=seconds, preexec_fn=limit)
        stdout, stderr, code, timed_out = (
            process.stdout, process.stderr, process.returncode, False)
    except subprocess.TimeoutExpired as exc:
        stdout, stderr, code, timed_out = exc.stdout or b"", exc.stderr or b"", None, True
    if len(stdout) > 16 * 1024 * 1024 or len(stderr) > 16 * 1024 * 1024:
        raise TargetReplayError("tool_log_too_large")
    return {
        "argv": argv, "cwd": str(cwd), "exit_code": code, "timed_out": timed_out,
        "stdout_sha256": _sha(stdout), "stderr_sha256": _sha(stderr),
        "stdout_gzip_base64": base64.b64encode(gzip.compress(stdout, mtime=0)).decode(),
        "stderr_gzip_base64": base64.b64encode(gzip.compress(stderr, mtime=0)).decode(),
        "limits": {"wall_seconds": seconds, "address_space_mib": memory_mib, "workers": 1},
    }


def _classified_warnings(probe: Mapping[str, Any], *, yosys: Path,
                         abc9_map_sha256: str) -> list[dict[str, str]]:
    log = _raw_log(probe, "stdout") + "\n" + _raw_log(probe, "stderr")
    lines = log.splitlines()
    warning_lines = [(number, line.strip()) for number, line in enumerate(lines)
                     if re.search(r"\bwarning\b", line, re.I)
                     and not re.fullmatch(r"Build succeeded: 0 errors, 0 warnings", line.strip())]
    if not warning_lines:
        return []
    asset = (yosys.parent.parent / "share/yosys/abc9_map.v").resolve(strict=True)
    if _file_sha(asset) != abc9_map_sha256:
        raise TargetReplayError("internal_map_changed")
    allowed: list[dict[str, str]] = []
    for number, line in warning_lines:
        prefix = "Lexer warning: The SystemVerilog keyword " + chr(96) + "bit' (at "
        suffix = ":35) is not recognized unless read_verilog is called with -sv!"
        if line.startswith(prefix) and line.endswith(suffix):
            raw_path = line[len(prefix):-len(suffix)]
            if Path(raw_path).resolve(strict=True) != asset:
                raise TargetReplayError("unexpected_tool_warning", line)
            allowed.append({"class": "pinned_internal_abc9_lexer", "text": line,
                            "asset_sha256": abc9_map_sha256})
        elif line == "ABC: Warning: The network is combinational.":
            if not any(re.match(r"ABC: Networks are equivalent\.\s+Time =", later)
                       for later in lines[number + 1:]):
                raise TargetReplayError("abc_equivalence_missing")
            allowed.append({"class": "abc_combinational_network", "text": line,
                            "subsequent_equivalence": "ABC: Networks are equivalent."})
        else:
            raise TargetReplayError("unexpected_tool_warning", line)
    classes = [entry["class"] for entry in allowed]
    if len(classes) != len(set(classes)):
        raise TargetReplayError("repeated_tool_warning")
    return allowed


def _checked_constraint(raw: str, ports: Mapping[str, Any]) -> None:
    expected = {name if entry["width"] == 1 else f"{name}[{i}]"
                for name, entry in ports.items() for i in range(entry["width"])}
    locations = re.findall(r'^LOCATE COMP "([^"]+)" SITE "([A-Z0-9]+)";$', raw, re.M)
    io = re.findall(r'^IOBUF PORT "([^"]+)" IO_TYPE=LVCMOS33;$', raw, re.M)
    if (not raw.endswith("\n") or len(raw) > 65536
            or len(raw.splitlines()) != len(locations) + len(io)
            or len(locations) != len(io) or len(locations) != len(expected)
            or {name for name, _ in locations} != expected
            or set(io) != expected or len(io) != len(set(io))
            or len({site for _, site in locations}) != len(locations)):
        raise TargetReplayError("constraint_port_mismatch")


def replay_fpga_target(
    proof: Mapping[str, Any], generic: Mapping[str, Any],
    target: Mapping[str, Any], *, source_root: Path, output_dir: Path,
    yosys: Path, nextpnr: Path,
) -> dict[str, Any]:
    """Map and route one exact candidate; keep target artifacts in a new directory."""
    root = source_root.resolve(strict=True)
    selected, candidate, pins = (
        proof.get("proposed_ordered_rtl"), proof.get("candidate_path"),
        proof.get("proposed_source_sha256"))
    top, defines = proof.get("top"), proof.get("defines")
    if (proof.get("kind") != "perf-config-stage-candidate-proof"
            or proof.get("proof_status") != "active_interface_proven"
            or proof.get("stage") != "fpga_metrics" or proof.get("frontend") != "slang"
            or not isinstance(selected, list) or len(selected) < 2
            or len(selected) != len(set(selected))
            or any(not isinstance(name, str)
                   or not re.fullmatch(r"[A-Za-z0-9_./+-]+", name)
                   or Path(name).name.startswith("-") for name in selected)
            or not isinstance(candidate, str) or selected[-1] != candidate
            or proof.get("proposed_patch") != {"include": [candidate], "exclude": []}
            or not isinstance(pins, Mapping) or set(pins) != set(selected)
            or not isinstance(top, str) or not re.fullmatch(r"[A-Za-z_][A-Za-z0-9_]*", top)
            or not isinstance(defines, list) or not all(
                isinstance(value, str) and
                re.fullmatch(r"[A-Za-z_][A-Za-z0-9_]*(?:=[A-Za-z0-9_]+)?", value)
                for value in defines)
            or proof.get("include_dirs") or proof.get("source_root") != str(root)):
        raise TargetReplayError("invalid_candidate_proof")
    if (generic.get("kind") != "perf-config-stage-qualification"
            or generic.get("outcome") != "generic_frontend_candidate_passed"
            or generic.get("generic_frontend_qualification") != "candidate_pending_independent_review"
            or generic.get("target_qualification") != "not_run"
            or generic.get("proposed_ordered_rtl") != selected
            or generic.get("proposed_source_sha256") != pins
            or generic.get("candidate_path") != candidate
            or generic.get("source_revision") != proof.get("source_revision")
            or generic.get("top") != top or generic.get("defines") != defines
            or generic.get("final_frontend_inputs", {}).get("ordered_design_files") != selected
            or generic.get("pre_synthesis_structure", {}).get("blackbox_modules")
            or generic.get("post_synthesis_structure", {}).get("blackbox_modules")
            or generic.get("memory_mapping_review_required")):
        raise TargetReplayError("generic_candidate_not_ready")
    if (target.get("kind") != "perf-fpga-metrics-target-profile"
            or target.get("schema_version") != "1.0.0"
            or target.get("stage") != "fpga_metrics"
            or target.get("technology") != "ecp5"
            or target.get("device") != "45k"
            or target.get("package") != "CABGA381"
            or target.get("speed") != "6"
            or target.get("frontend") != "slang"
            or not isinstance(target.get("clock_port"), str)
            or not re.fullmatch(r"[A-Za-z_][A-Za-z0-9_]*", target["clock_port"])
            or type(target.get("frequency_mhz")) is not int
            or not 1 <= target["frequency_mhz"] <= 100
            or type(target.get("seed")) is not int
            or not 0 <= target["seed"] <= 2**31 - 1
            or type(target.get("max_wall_seconds")) is not int
            or not 1 <= target["max_wall_seconds"] <= 120
            or type(target.get("max_memory_mib")) is not int
            or not 256 <= target["max_memory_mib"] <= 4096
            or target.get("workers") != 1):
        raise TargetReplayError("unsupported_target_profile")
    y, n = yosys.resolve(strict=True), nextpnr.resolve(strict=True)
    tool_pins = {"yosys_launcher": _file_sha(y),
                 "yosys_executable": _file_sha(_executable(y)),
                 "nextpnr_launcher": _file_sha(n),
                 "nextpnr_executable": _file_sha(_executable(n))}
    if (any(target.get(key + "_sha256") != value for key, value in tool_pins.items())
            or generic.get("frontend_tool_sha256") != tool_pins["yosys_launcher"]):
        raise TargetReplayError("target_tool_changed")
    revision = proof["source_revision"]
    _verify_pins(root, revision, pins)
    constraint = target.get("constraint_path")
    if not isinstance(constraint, str) or not re.fullmatch(r"[A-Za-z0-9_./+-]+\.lpf", constraint):
        raise TargetReplayError("invalid_constraint_path")
    lpf = _source(root, constraint)
    _check_tracked_sources(root, [constraint])
    if _file_sha(lpf) != target.get("constraint_sha256"):
        raise TargetReplayError("constraint_changed")
    _checked_constraint(lpf.read_text(encoding="utf-8"),
                        generic["post_synthesis_structure"]["top_ports"])
    clock_port = target["clock_port"]
    if generic["post_synthesis_structure"]["top_ports"].get(clock_port) != {
            "direction": "input", "width": 1}:
        raise TargetReplayError("clock_port_unbound", clock_port)
    abc9_asset = (y.parent.parent / "share/yosys/abc9_map.v").resolve(strict=True)
    if _file_sha(abc9_asset) != target.get("yosys_abc9_map_sha256"):
        raise TargetReplayError("internal_map_changed")
    out = output_dir.resolve()
    if (out.is_relative_to(root) or out.exists() or not out.parent.is_dir()
            or not re.fullmatch(r"[A-Za-z0-9_./+-]+", str(out))):
        raise TargetReplayError("invalid_output_dir", str(out))
    out.mkdir()
    inputs = out / "inputs"
    inputs.mkdir()
    for name in [*selected, constraint]:
        destination = inputs / name
        destination.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(_source(root, name), destination)
        expected = pins[name] if name in pins else target["constraint_sha256"]
        if _file_sha(destination) != expected:
            raise TargetReplayError("snapshot_source_changed", name)
    bound, mapped = out / "bound.json", out / "mapped.json"
    routed, report = out / "routed.config", out / "route.json"
    read = " ".join(["read_slang", "--keep-hierarchy", "--show-parsed-files",
                     "--top", top, *(f"-D{x}" for x in defines), *selected])
    command = (f"{read}; hierarchy -check -top {top}; write_json {bound}; "
               f"synth_ecp5 -top {top} -json {mapped}; check -assert")
    seconds, memory = target["max_wall_seconds"], target["max_memory_mib"]
    receipt: dict[str, Any] = {
        "kind": "perf-fpga-metrics-target-replay", "schema_version": "1.0.0",
        "target_profile_sha256": _sha(json.dumps(target, sort_keys=True,
                                                 separators=(",", ":")).encode()),
        "source_revision": revision, "source_root": str(root), "stage": "fpga_metrics",
        "top": top, "candidate_path": candidate, "ordered_rtl": selected,
        "source_sha256": dict(pins), "constraint_path": constraint,
        "constraint_sha256": target["constraint_sha256"], "tool_sha256": tool_pins,
        "tool_versions": {"yosys": _version(y), "nextpnr": _version(n)},
        "target": {"device": "45k", "package": "CABGA381", "speed": "6",
                   "clock_port": clock_port, "frequency_mhz": target["frequency_mhz"]},
        "independent_review": "pending", "config_publication": "blocked",
        "functional_equivalence": "unproved",
    }
    receipt["synthesis"] = _run(
        [str(y), "-m", "slang", "-Q", "-T", "-p", command],
        inputs, seconds=seconds, memory_mib=memory)
    if receipt["synthesis"]["exit_code"] != 0:
        receipt["outcome"] = "blocked_target_synthesis"
    else:
        receipt["classified_synthesis_warnings"] = _classified_warnings(
            receipt["synthesis"], yosys=y, abc9_map_sha256=target["yosys_abc9_map_sha256"])
        receipt["classified_synthesis_warning_count"] = len(
            receipt["classified_synthesis_warnings"])
        receipt["final_opened_inputs"] = _opened_inputs(
            receipt["synthesis"], frontend="slang", root=inputs, ordered=selected)
        bound_doc, bound_sha = _load_netlist(bound)
        interface, active = _module_interface(
            bound_doc["modules"], candidate, proof["diagnostic_object"], top)
        if interface != proof["interface"] or active["source"] != proof["active_witness"]["source"]:
            raise TargetReplayError("target_binding_mismatch")
        receipt["active_binding_json_sha256"] = bound_sha
        mapped_doc, mapped_sha = _load_netlist(mapped)
        module = mapped_doc["modules"].get(top)
        if not isinstance(module, Mapping) or not module.get("cells"):
            raise TargetReplayError("empty_mapped_top")
        cells = list(module["cells"].values())
        ff = sum(cell["type"] == "TRELLIS_FF" for cell in cells)
        origins = sum(candidate in str(cell.get("attributes", {}).get("src", "")) for cell in cells)
        if (ff < 1 or origins < 1
                or _top_ports(mapped_doc, top) != generic["post_synthesis_structure"]["top_ports"]):
            raise TargetReplayError("mapped_structure_mismatch")
        receipt["mapped_structure"] = {
            "top_ports": _top_ports(mapped_doc, top), "cells": len(cells),
            "trellis_ff": ff, "candidate_origin_cells": origins,
            "mapped_json_sha256": mapped_sha,
        }
        receipt["place_route"] = _run(
            [str(n), "--45k", "--package", "CABGA381", "--speed", "6",
             "--json", str(mapped), "--textcfg", str(routed),
             "--lpf", str(inputs / constraint),
             "--freq", str(target["frequency_mhz"]), "--threads", "1",
             "--seed", str(target["seed"]), "--report", str(report)],
            out, seconds=seconds, memory_mib=memory)
        if receipt["place_route"]["exit_code"] != 0:
            receipt["outcome"] = "blocked_target_place_route"
        else:
            place_log = _raw_log(receipt["place_route"], "stdout") + "\n" + _raw_log(
                receipt["place_route"], "stderr")
            if re.search(r"\bwarning\b", place_log, re.I):
                raise TargetReplayError("unexpected_route_warning")
            if not routed.is_file() or not report.is_file() or not routed.stat().st_size:
                raise TargetReplayError("missing_route_artifact")
            route = json.loads(report.read_bytes())
            used = route.get("utilization", {}).get("TRELLIS_FF", {}).get("used")
            clocks = route.get("fmax", {})
            expected_domain = "$glbnet$" + clock_port + "$TRELLIS_IO_IN"
            measured = clocks.get(expected_domain, {}).get("achieved")
            if (type(used) is not int or used < ff or not clocks
                    or set(clocks) != {expected_domain}
                    or clocks[expected_domain].get("constraint") != target["frequency_mhz"]
                    or type(measured) not in {int, float}
                    or not math.isfinite(measured) or measured < target["frequency_mhz"]):
                raise TargetReplayError("invalid_route_report")
            receipt["route_artifacts"] = {
                "config_sha256": _file_sha(routed), "config_bytes": routed.stat().st_size,
                "report_sha256": _file_sha(report), "report_bytes": report.stat().st_size,
                "utilization_trellis_ff": used, "clock_port": clock_port,
                "clock_domain": expected_domain, "achieved_mhz": measured,
            }
            receipt["outcome"] = "mapped_target_candidate_passed"
    _verify_pins(root, revision, pins)
    if _file_sha(lpf) != target["constraint_sha256"]:
        raise TargetReplayError("constraint_changed_during_run")
    if any(_file_sha(path) != target[key + "_sha256"] for key, path in {
        "yosys_launcher": y, "yosys_executable": _executable(y),
        "nextpnr_launcher": n, "nextpnr_executable": _executable(n)}.items()):
        raise TargetReplayError("target_tool_changed_during_run")
    (out / "receipt.json").write_text(json.dumps(receipt, indent=2) + "\n", encoding="utf-8")
    return receipt
