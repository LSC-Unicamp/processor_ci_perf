"""Inspect one reviewed out-of-context FPGA metrics job before synthesis.

The Phase 0 run establishes the selected PicoRV32 source and tool family. Its
board LPF is deliberately replaced by a clock-only target asset here; that
change is visible in the inspection receipt and is not historical equality.
"""

from __future__ import annotations

import ast
import hashlib
import json
import os
import re
import subprocess
from pathlib import Path
from typing import Any, Mapping

from processor_ci_configuration_contracts import canonical_digest

from core.board_defines import YOSYS_BOARDS
from core.jobs.inputs import Phase1InputError, verify_inputs


class FpgaInspectError(ValueError):
    def __init__(self, code: str, detail: str):
        self.code = code
        self.detail = detail
        super().__init__(f"{code}: {detail}")


def _sha(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def _json(path: str | Path, kind: str) -> tuple[dict[str, Any], str]:
    path = Path(path)
    try:
        raw = path.read_bytes()
        value = json.loads(raw)
    except (OSError, ValueError) as exc:
        raise FpgaInspectError("missing_or_invalid_evidence", str(path)) from exc
    if not isinstance(value, dict) or value.get("kind") != kind:
        raise FpgaInspectError("invalid_evidence", str(path))
    return value, hashlib.sha256(raw).hexdigest()


def _option(argv: list[str], name: str) -> str | None:
    positions = [i for i, item in enumerate(argv) if item == name]
    if len(positions) != 1 or positions[0] + 1 >= len(argv):
        return None
    return argv[positions[0] + 1]


def _unsupported(plan: Mapping[str, Any], reason: str, manifest_sha: str) -> dict[str, Any]:
    return {"kind": "perf-fpga-inspection", "schema_version": "1.0.0",
            "status": "unsupported", "reason": reason,
            "plan_digest": plan["plan_digest"], "manifest_sha256": manifest_sha}


def inspect_fpga_metrics(inputs: Mapping[str, Any], plan: Mapping[str, Any], *,
                         manifest_path: str | Path,
                         phase0_receipt_path: str | Path,
                         reviewed_source_probe: bool = False) -> dict[str, Any]:
    """Return pinned source, target, asset and support evidence; no synthesis."""
    if (inputs.get("kind") != "perf-phase1-inputs" or inputs.get("stage") != "fpga_metrics"
            or plan.get("kind") != "perf-job-plan" or plan.get("stage") != "fpga_metrics"
            or plan.get("input_receipt") != inputs
            or plan.get("neutral_digest") != inputs.get("effective_job_digest")
            or plan.get("target_digest") != inputs.get("target_profile_digest")):
        raise FpgaInspectError("input_plan_mismatch", "plan")
    if canonical_digest({k: v for k, v in plan.items() if k != "plan_digest"}) != plan.get("plan_digest"):
        raise FpgaInspectError("plan_digest_mismatch", "plan")
    try:
        verify_inputs(inputs, inputs["config_path"], inputs["profile_path"], "fpga_metrics",
                      source_root=inputs["source_root"], target_root=inputs["target_root"],
                      generated_files=inputs.get("generated_files"),
                      catalog_path=inputs.get("catalog_path"))
    except (Phase1InputError, KeyError, TypeError) as exc:
        raise FpgaInspectError("input_changed", str(exc)) from exc
    manifest, manifest_sha = _json(manifest_path, "perf-fpga-metrics-manifest")
    archive, archive_sha = _json(phase0_receipt_path, "phase0-current-pico-metrics-final-job-receipt")
    profile = inputs["target_profile"]
    job = inputs["effective_job"]
    source = inputs["source_snapshot"]["ordered_rtl"]
    expected = manifest.get("ordered_sources")
    if (manifest.get("schema_version") != "1.0.0"
            or manifest.get("stage") != "fpga_metrics"
            or manifest.get("target_profile_digest") != inputs["target_profile_digest"]
            or manifest.get("phase0_receipt_sha256") != archive_sha
            or manifest.get("neutral_config_sha256") != inputs["config_sha256"]
            or manifest.get("source_revision") != job.get("source_revision")
            or manifest.get("top") != job.get("top")
            or not isinstance(expected, list)
            or [(s.get("path"), s.get("sha256")) for s in expected]
            != [(s.get("path"), s.get("sha256")) for s in source]):
        raise FpgaInspectError("manifest_source_mismatch", str(manifest_path))
    old = archive.get("effective_job", {})
    candidate = manifest.get("reviewed_source_probe")
    if reviewed_source_probe:
        if (not isinstance(candidate, Mapping)
                or set(candidate) != {"baseline_revision", "baseline_sha256",
                                      "candidate_revision", "candidate_sha256",
                                      "missing_image"}
                or candidate["baseline_revision"] != archive.get("source_revision")
                or candidate["baseline_sha256"] != archive.get("hashes", {}).get("source")
                or candidate["candidate_revision"] != job.get("source_revision")
                or candidate["candidate_sha256"] != source[0]["sha256"]
                or candidate["missing_image"] != "processorci_missing_image.hex"):
            raise FpgaInspectError("unreviewed_source_probe", str(manifest_path))
    elif candidate is not None:
        raise FpgaInspectError("unreviewed_source_probe", str(manifest_path))
    if ((not reviewed_source_probe
         and archive.get("source_revision") != manifest["source_revision"])
            or old.get("top") != job["top"]
            or old.get("rtl_files") != [r["path"] for r in source]
            or (not reviewed_source_probe
                and old.get("source_list_digest") != job.get("source_list_digest"))
            or old.get("include_dirs") != job.get("include_dirs")
            or old.get("tool_options") != {"defines": job.get("tool_options", {}).get("defines", []),
                                                "flags": job.get("tool_options", {}).get("flags", [])}
            or (not reviewed_source_probe
                and archive.get("hashes", {}).get("source") != source[0]["sha256"])
            or job.get("design", {}).get("verilog_params") != {}
            or job.get("vhdl_libraries") != {}
            or inputs["source_snapshot"].get("generated_files")
            or len(source) != 1):
        raise FpgaInspectError("phase0_source_mismatch", str(phase0_receipt_path))
    board = YOSYS_BOARDS.get(profile.get("platform"))
    if (profile.get("backend") != "yosys" or not board
            or manifest.get("backend") != "yosys-nextpnr-ecp5"
            or manifest.get("platform") != profile["platform"]
            or (manifest.get("part"), manifest.get("package"), manifest.get("speed"))
            != (board["part"], board["package"], board["speed"])
            or manifest.get("limits") != profile.get("execution_limits")):
        return _unsupported(plan, "unsupported_target", manifest_sha)
    asset = inputs["source_snapshot"]["target_assets"]
    if (len(asset) != 1 or asset[0]["role"] != "constraint"
            or asset[0]["sha256"] != manifest.get("assets", {}).get("constraint", {}).get("sha256")
            or len(profile["assets"]) != 1):
        raise FpgaInspectError("target_asset_mismatch", "constraint")
    constraint = Path(inputs["target_assets"]["constraint"])
    expected_line = f'FREQUENCY PORT "{profile["clock"]["port"]}" {1000 / profile["clock"]["period_ns"]:.1f} MHz;'
    if (constraint.read_text(encoding="ascii").strip() != expected_line
            or manifest.get("clock") != {"port": profile["clock"]["port"],
                                         "period_ns": profile["clock"]["period_ns"],
                                         "provenance": "out_of_context_name_inferred",
                                         "board_pin_binding": False}):
        raise FpgaInspectError("unbound_clock_constraint", str(constraint))
    source_text = (Path(inputs["source_root"]) / source[0]["path"]).read_text(encoding="utf-8")
    if reviewed_source_probe:
        if (len(re.findall(r"\$readmem[hb]\b", source_text)) != 1
                or '$readmemh("processorci_missing_image.hex", processorci_missing_image_probe)' not in source_text
                or "`include" in source_text):
            return _unsupported(plan, "unreviewed_source_probe", manifest_sha)
    elif re.search(r"\$readmem[hb]\b|`include\b", source_text):
        return _unsupported(plan, "unreviewed_source_asset", manifest_sha)
    header = source_text.partition("module picorv32")[2].partition(");")[0]
    if not re.search(r"\binput\s+clk\b", header):
        raise FpgaInspectError("unbound_source_clock", source[0]["path"])
    assets = manifest.get("assets")
    if not isinstance(assets, Mapping):
        raise FpgaInspectError("invalid_asset_manifest", str(manifest_path))
    if (assets.get("memory_images") != [] or assets.get("primitive_models") != []
            or assets.get("vhdl_conversion") is not None
            or assets.get("vhdl_libraries") != {}
            or assets.get("latches") != "reject"):
        return _unsupported(plan, "unsupported_ancillary_assets", manifest_sha)
    argv = plan.get("argv", [])
    source_path = str(Path(inputs["source_root"]) / source[0]["path"])
    injection = manifest.get("intentional_failure_injection")
    expected_argv = [
        plan.get("frontend", {}).get("path"),
        str(Path(__file__).resolve().parents[3] / "main.py"),
        "--flow", "fpga", "--technology", profile["platform"],
        "--top", job["top"], "--files", source_path,
        "--fpga-frontend", "yosys", "--no-bitstream",
        "--constraint", str(constraint), "--reports", "--report-path", "reports",
        "--nextpnr-timeout", "60",
    ]
    if isinstance(injection, Mapping) and isinstance(injection.get("argv_flag"), str):
        expected_argv.append("--nextpnr-args=" + injection["argv_flag"])
    if (not isinstance(argv, list)
            or argv != expected_argv
            or len(argv) < 2
            or argv[0] != plan.get("frontend", {}).get("path")
            or Path(argv[1]).resolve() != Path(__file__).resolve().parents[3] / "main.py"
            or plan.get("frontend", {}).get("name") != "yosys"
            or plan.get("frontend", {}).get("version") != profile["frontend"]["version"]
            or _option(argv, "--flow") != "fpga"
            or _option(argv, "--technology") != profile["platform"]
            or _option(argv, "--top") != job["top"]
            or _option(argv, "--files") != source_path
            or _option(argv, "--constraint") != str(constraint)
            or _option(argv, "--fpga-frontend") != "yosys"
            or "--no-bitstream" not in argv
            or any(flag in argv for flag in ("--filelist", "--image", "--top-parameters"))):
        return _unsupported(plan, "unbound_final_input", manifest_sha)
    nextpnr_flags = [arg for arg in argv if arg.startswith("--nextpnr-args")]
    if injection is None:
        if nextpnr_flags:
            return _unsupported(plan, "unreviewed_nextpnr_option", manifest_sha)
    elif (not isinstance(injection, Mapping)
          or injection.get("tool") != "nextpnr-ecp5"
          or injection.get("expected") != "nonzero_after_successful_yosys_synthesis"
          or injection.get("allowed_claim") != "synthesis_utilization_only"
          or nextpnr_flags != ["--nextpnr-args=" + injection.get("argv_flag", "")]):
        return _unsupported(plan, "unreviewed_nextpnr_option", manifest_sha)
    driver = Path(argv[1])
    if (manifest.get("driver_sha256") != _sha(driver)):
        raise FpgaInspectError("driver_changed", str(driver))
    engine = Path(__file__).resolve().parents[2] / "fpga.py"
    if manifest.get("flow_engine_sha256") != _sha(engine):
        raise FpgaInspectError("flow_engine_changed", str(engine))
    staged = plan.get("staged_inputs", [])
    if staged != [
        {"source_path": str(driver), "source_sha256": manifest["driver_sha256"],
         "scratch_path": "source_pins/main.py"},
        {"source_path": str(engine), "source_sha256": manifest["flow_engine_sha256"],
         "scratch_path": "source_pins/core_fpga.py"},
    ]:
        raise FpgaInspectError("unbound_driver_snapshot", "staged_inputs")
    try:
        tree = ast.parse(driver.read_text(encoding="utf-8"))
    except (OSError, SyntaxError) as exc:
        raise FpgaInspectError("invalid_driver", str(driver)) from exc
    fpga_calls = [node for node in ast.walk(tree) if isinstance(node, ast.Call)
                  and isinstance(node.func, ast.Name) and node.func.id == "run_fpga_flow"]
    if (len(fpga_calls) != 1
            or not any(keyword.arg == "constraint_file"
                       and isinstance(keyword.value, ast.Attribute)
                       and isinstance(keyword.value.value, ast.Name)
                       and keyword.value.value.id == "args"
                       and keyword.value.attr == "constraint"
                       for keyword in fpga_calls[0].keywords)):
        raise FpgaInspectError("unforwarded_constraint", str(driver))
    observed_tools = []
    tools = manifest.get("tool_files")
    if (not isinstance(tools, list) or len(tools) != 2
            or any(not isinstance(t, Mapping) for t in tools)
            or {t.get("role") for t in tools} != {"yosys", "nextpnr-ecp5"}):
        raise FpgaInspectError("invalid_tool_manifest", str(manifest_path))
    env = plan.get("env", {})
    for tool in tools:
        path = Path(tool["path"])
        if not path.is_file() or not os.access(path, os.X_OK):
            return _unsupported(plan, "missing_tool", manifest_sha)
        if _sha(path) != tool["sha256"]:
            raise FpgaInspectError("tool_changed", str(path))
        key = "YOSYS_EXE" if tool["role"] == "yosys" else "NEXTPNR_ECP5_EXE"
        if env.get(key) != str(path):
            return _unsupported(plan, "unbound_tool", manifest_sha)
        option = "-V" if tool["role"] == "yosys" else "--version"
        try:
            output = subprocess.run([str(path), option], capture_output=True, text=True,
                                    timeout=5, check=False)
        except (OSError, subprocess.TimeoutExpired):
            return _unsupported(plan, "tool_probe_failed", manifest_sha)
        if output.returncode or tool["version"] not in output.stdout + output.stderr:
            return _unsupported(plan, "tool_version_mismatch", manifest_sha)
        observed_tools.append({"role": tool["role"], "path": str(path),
                               "sha256": tool["sha256"], "version": tool["version"]})
    return {"kind": "perf-fpga-inspection", "schema_version": "1.0.0",
            "status": "supported", "reason": None, "plan_digest": plan["plan_digest"],
            "effective_job_digest": inputs["effective_job_digest"],
            "target_profile_digest": inputs["target_profile_digest"],
            "manifest_sha256": manifest_sha, "phase0_receipt_sha256": archive_sha,
            "driver_sha256": manifest["driver_sha256"],
            "flow_engine_sha256": manifest["flow_engine_sha256"],
            "top": job["top"], "ordered_rtl": source,
            "include_dirs": job["include_dirs"], "defines": job["tool_options"]["defines"],
            "parameters": job["design"]["verilog_params"], "vhdl_libraries": {},
            "frontend_flags": job["tool_options"].get("flags", []),
            "clock_binding": {"port": profile["clock"]["port"],
                              "period_ns": profile["clock"]["period_ns"],
                              "source_sha256": source[0]["sha256"],
                              "constraint_sha256": asset[0]["sha256"],
                              "source_verified": True,
                              "constraint_verified": True,
                              "provenance": "out_of_context_name_inferred",
                              "board_pin_binding": False},
            "target": {"part": board["part"], "package": board["package"],
                       "speed": board["speed"], "backend": manifest["backend"]},
            "target_assets": asset, "ancillary_assets": assets,
            "tool_files": observed_tools, "support": manifest["support"],
            "limits": manifest["limits"],
            "phase0_target_comparison": "intentional_clock_only_constraint_drift",
            "argv": argv, "environment": env,
            **({"intentional_failure_injection": dict(injection)}
               if injection is not None else {})}
