"""Source-only NEORV32 candidate catalog and exact nested execution plan.

This candidate is deliberately separate from the selected FPGA MCP catalog
until its source stage and converter outcome have been independently reviewed.
"""

from __future__ import annotations

import hashlib
import json
from pathlib import Path
from typing import Any

from core.jobs.service import Phase1Service
from scripts.vhdl_metrics_job import make_plan


_TARGET = "neorv32-ecp5-45f-ooc-clock25-candidate-v1"
_CONFIG_SHA = "9c94af894d38db97b54ca880addd4b4b2d638c81ab7f72b6926887b123a11d6c"
_MANIFEST_SHA = "91e0f5302e0666d41bf86800342d46b8a92274c5a6d03245a26ae152915ab007"
_YOSYS_SHA = "7c3e3396b38c129dd7485be5a0a0f0da8e495a94c8fd486059e3bea043a588d6"
_NEXTPNR_SHA = "ca7e27ea434997fd00996f80354e2e16f166070692c292678fe305761915d836"
_PLUGIN_SHA = "27f9f681707a69c2383ff6f85368060fc00ed4ef0b59a2ed7c1876c55ef0123c"
_CONSTRAINT_SHA = "a2fb7587696727c0dd202a49afa0a5d039a521e4991bcd4b506f741cef6b3c29"
_SOURCE_RECEIPT_SHA = "8ee334d5afc9e4bc39664ab3a664262cbc6a2c82873b8c3bac4e9da05ba4769b"


def _sha(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def _accepted_source_receipt(receipt: dict[str, Any], manifest: dict[str, Any]) -> bool:
    """Require the exact reviewed source selection, independent of target."""
    return (
        receipt.get("kind") == "discover-perf-neorv32-fpga-source-stage-receipt"
        and receipt.get("status") == "accepted_source_stage_only"
        and receipt.get("stage") == "fpga_metrics"
        and receipt.get("published_config_sha256") == _CONFIG_SHA
        and receipt.get("candidate_manifest_sha256") == _MANIFEST_SHA
        and receipt.get("source_revision") == manifest.get("source_revision")
        and receipt.get("top") == manifest.get("top")
        and receipt.get("ordered_sources") == manifest.get("ordered_sources")
        and receipt.get("source_list_digest")
        == "2e353585640bad803a8513bcc0373fc22506294249143f7e86d19ba3817ff9f3"
    )


def build_neorv32_candidate_catalog(
    *, perf_root: Path, source_root: Path, state_root: Path,
    python_path: Path, yosys_bin: Path, nextpnr_bin: Path,
    temp_root: Path | None = None,
    target_profile_path: Path | None = None,
) -> dict[str, Any]:
    """Return one Phase1Service candidate; this neither plans nor executes it."""
    perf = perf_root.resolve()
    source = source_root.resolve()
    python = python_path.resolve()
    yosys = yosys_bin.resolve()
    nextpnr = nextpnr_bin.resolve()
    config = perf / "docs/phase3/artifacts/neorv32_fpga_metrics_unreviewed_candidate.json"
    manifest = perf / "docs/phase3/artifacts/neorv32_fpga_metrics_source_candidate_manifest.json"
    baseline_profile = perf / "profiles/fpga_metrics/neorv32_ecp5_45f_candidate.json"
    profile = (target_profile_path.resolve(strict=True) if target_profile_path is not None
               else baseline_profile)
    if not profile.is_relative_to(perf / "profiles/fpga_metrics"):
        raise ValueError("unsupported_neorv32_metrics_target")
    baseline_value = json.loads(baseline_profile.read_text(encoding="utf-8"))
    profile_value = json.loads(profile.read_text(encoding="utf-8"))
    if ({k: v for k, v in profile_value.items() if k != "execution_defaults"}
            != {k: v for k, v in baseline_value.items() if k != "execution_defaults"}
            or profile_value.get("execution_defaults") not in ({}, {"omit_pnr_json": True})):
        raise ValueError("unsupported_neorv32_metrics_target")
    omit_pnr_json = profile_value["execution_defaults"].get("omit_pnr_json", False)
    constraint = perf / "profiles/fpga_metrics/neorv32_core_clock25.lpf"
    runner = perf / "scripts/vhdl_metrics_job.py"
    main_sha = _sha(perf / "main.py")
    plugin = yosys.parent.parent / "share/yosys/plugins/ghdl.so"
    for path, expected in (
        (config, _CONFIG_SHA), (manifest, _MANIFEST_SHA),
        (constraint, _CONSTRAINT_SHA),
        (yosys, _YOSYS_SHA), (nextpnr, _NEXTPNR_SHA), (plugin, _PLUGIN_SHA),
    ):
        if _sha(path) != expected:
            raise ValueError(f"candidate_input_changed: {path}")
    staged = [
        {"source_path": str(runner), "source_sha256": _sha(runner),
         "scratch_path": "vhdl_metrics_job.py"},
        {"source_path": str(manifest), "source_sha256": _MANIFEST_SHA,
         "scratch_path": "neorv32_manifest.json"},
    ]
    argv = [
        str(python), "{scratch}/vhdl_metrics_job.py", "--execute",
        "--manifest", "{scratch}/neorv32_manifest.json",
        "--source-root", str(source), "--yosys", str(yosys),
        "--yosys-sha256", _YOSYS_SHA, "--plugin-sha256", _PLUGIN_SHA,
        "--nextpnr", str(nextpnr), "--nextpnr-sha256", _NEXTPNR_SHA,
        "--python", str(python), "--perf-main", str(perf / "main.py"),
        "--perf-main-sha256", main_sha, "--constraint", str(constraint),
        "--constraint-sha256", _CONSTRAINT_SHA,
    ]
    if omit_pnr_json:
        argv.append("--omit-pnr-json")
    environment = {
        "PATH": f"{yosys.parent}:/usr/bin:/bin",
        "PYTHONPATH": str(perf), "YOSYS_EXE": str(yosys),
        "NEXTPNR_ECP5_EXE": str(nextpnr),
        "YOSYS_INSTALL_PATH": str(yosys.parent),
        "OMP_NUM_THREADS": "1", "MAKEFLAGS": "-j1",
    }
    if temp_root is not None:
        temp = temp_root.resolve(strict=True)
        if not temp.is_dir():
            raise ValueError("invalid_temp_root")
        environment["TMPDIR"] = str(temp)
    return {
        "kind": "perf-phase1-catalog", "schema_version": "1.0.0",
        "state_root": str(state_root.resolve()),
        "selections": {
            "fpga_metrics:" + _TARGET: {
                "config": str(config), "target_profile": str(profile),
                "source_root": str(source), "target_root": str(perf),
                "tool_path": str(python), "argv": argv,
                "environment": environment,
                "expected_outputs": [
                    "vhdl_execution_plan.json", "vhdl_conversion.log",
                    "vhdl_conversion.stdout.log", "vhdl_conversion.stderr.log",
                    "vhdl_converted.v", "processor_ci_defines.vh",
                    "reports/colorlight_i9_flow.json",
                    "reports/colorlight_i9_place_route.json",
                    "reports/colorlight_i9_report.csv",
                    "build/colorlight_i9.synth.json",
                    "build/colorlight_i9.pnr.json",
                ],
                "expected_metrics": [], "staged_inputs": staged,
            }
        },
    }


def inspect_neorv32_candidate(**paths: Path) -> dict[str, Any]:
    """Return the Phase 1 plan plus exact converter and Perf argv, source only."""
    catalog = build_neorv32_candidate_catalog(**paths)
    selected = catalog["selections"]["fpga_metrics:" + _TARGET]
    plan = Phase1Service(catalog).inspect_job("fpga_metrics", _TARGET)
    nested = make_plan(
        manifest_path=Path(selected["staged_inputs"][1]["source_path"]),
        source_root=Path(selected["source_root"]),
        yosys=Path(selected["environment"]["YOSYS_EXE"]),
        yosys_sha256=_YOSYS_SHA, plugin_sha256=_PLUGIN_SHA,
        nextpnr=Path(selected["environment"]["NEXTPNR_ECP5_EXE"]),
        nextpnr_sha256=_NEXTPNR_SHA,
        python=Path(selected["tool_path"]),
        perf_main=Path(paths["perf_root"]) / "main.py",
        perf_main_sha256=selected["argv"][selected["argv"].index("--perf-main-sha256") + 1],
        constraint=Path(paths["perf_root"]) / "profiles/fpga_metrics/neorv32_core_clock25.lpf",
        constraint_sha256=_CONSTRAINT_SHA, scratch=Path(plan["cwd"]),
        omit_pnr_json="--omit-pnr-json" in selected["argv"],
    )
    return {"phase1_plan": plan, "nested_plan": nested,
            "qualification_status": "candidate_unreviewed_vhdl_conversion"}


def build_neorv32_published_catalog(
    *, discover_root: Path, **paths: Path,
) -> dict[str, Any]:
    """Select Discover's accepted source stage and stage its exact receipt."""
    catalog = build_neorv32_candidate_catalog(**paths)
    selected = catalog["selections"]["fpga_metrics:" + _TARGET]
    discover = discover_root.resolve(strict=True)
    config = discover / "published/core-config/perf/v1/neorv32.json"
    receipt_path = discover / "docs/evidence/perf-neorv32-fpga-source-stage-receipt.json"
    if _sha(config) != _CONFIG_SHA or _sha(receipt_path) != _SOURCE_RECEIPT_SHA:
        raise ValueError("published_source_stage_changed")
    receipt = json.loads(receipt_path.read_text(encoding="utf-8"))
    manifest = json.loads(Path(selected["staged_inputs"][1]["source_path"]).read_text(encoding="utf-8"))
    if not _accepted_source_receipt(receipt, manifest):
        raise ValueError("published_source_stage_mismatch")
    selected["config"] = str(config)
    selected["metrics_inspection_profile"] = "neorv32-published-vhdl-v1"
    selected["source_stage_receipt"] = str(receipt_path)
    selected["source_stage_receipt_sha256"] = _SOURCE_RECEIPT_SHA
    selected["staged_inputs"].append({
        "source_path": str(receipt_path),
        "source_sha256": _SOURCE_RECEIPT_SHA,
        "scratch_path": "neorv32_source_receipt.json",
    })
    position = selected["argv"].index("--source-root")
    selected["argv"][position:position] = [
        "--source-receipt", "{scratch}/neorv32_source_receipt.json",
        "--source-receipt-sha256", _SOURCE_RECEIPT_SHA,
    ]
    return catalog


def inspect_neorv32_published(**paths: Path) -> dict[str, Any]:
    """Return the accepted source stage's plan and nested exact argv only."""
    catalog = build_neorv32_published_catalog(**paths)
    selected = catalog["selections"]["fpga_metrics:" + _TARGET]
    plan = Phase1Service(catalog).inspect_job("fpga_metrics", _TARGET)
    source = plan["input_receipt"]["source_snapshot"]["ordered_rtl"]
    receipt = json.loads(Path(selected["source_stage_receipt"]).read_text(encoding="utf-8"))
    if ([(item["path"], item["sha256"], item["size"])
         for item in source]
            != [(item["path"], item["sha256"], item["size"])
                for item in receipt["ordered_sources"]]
            or plan["input_receipt"]["effective_job"]["source_list_digest"] != receipt["source_list_digest"]
            or plan["input_receipt"]["effective_job"]["vhdl_libraries"]
            != {item["path"]: item["library"] for item in receipt["ordered_sources"]}):
        raise ValueError("published_effective_job_mismatch")
    nested = make_plan(
        manifest_path=Path(selected["staged_inputs"][1]["source_path"]),
        source_receipt_path=Path(selected["source_stage_receipt"]),
        source_receipt_sha256=_SOURCE_RECEIPT_SHA,
        source_root=Path(selected["source_root"]),
        yosys=Path(selected["environment"]["YOSYS_EXE"]),
        yosys_sha256=_YOSYS_SHA, plugin_sha256=_PLUGIN_SHA,
        nextpnr=Path(selected["environment"]["NEXTPNR_ECP5_EXE"]),
        nextpnr_sha256=_NEXTPNR_SHA,
        python=Path(selected["tool_path"]),
        perf_main=Path(paths["perf_root"]) / "main.py",
        perf_main_sha256=selected["argv"][selected["argv"].index("--perf-main-sha256") + 1],
        constraint=Path(paths["perf_root"]) / "profiles/fpga_metrics/neorv32_core_clock25.lpf",
        constraint_sha256=_CONSTRAINT_SHA, scratch=Path(plan["cwd"]),
        omit_pnr_json="--omit-pnr-json" in selected["argv"],
    )
    return {"phase1_plan": plan, "nested_plan": nested,
            "qualification_status": "accepted_source_stage_target_candidate"}
