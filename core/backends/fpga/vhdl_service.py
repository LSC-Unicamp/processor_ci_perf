"""Service admission for the one published NEORV32 VHDL metrics job."""

from __future__ import annotations

import json
import re
from pathlib import Path
from typing import Any, Mapping

from core.board_defines import YOSYS_BOARDS
from core.jobs.service import Phase1ServiceError
from core.backends.fpga.vhdl_catalog import (
    _CONSTRAINT_SHA, _MANIFEST_SHA, _NEXTPNR_SHA, _PLUGIN_SHA,
    _SOURCE_RECEIPT_SHA, _YOSYS_SHA, _sha, inspect_neorv32_published,
)


def inspect_neorv32_service(
    record: Mapping[str, Any], inputs: Mapping[str, Any],
    plan: Mapping[str, Any], *, state_root: Path,
) -> dict[str, Any]:
    """Rebuild the exact selected plan and bind the nested VHDL commands."""
    if record.get("metrics_inspection_profile") != "neorv32-published-vhdl-v1":
        raise Phase1ServiceError("unsupported_metrics_profile", "neorv32")
    config = Path(record["config"])
    discover_root = config.parents[4]
    perf_root = Path(record["target_root"])
    source_root = Path(record["source_root"])
    temp = record.get("environment", {}).get("TMPDIR")
    try:
        selected = inspect_neorv32_published(
            perf_root=perf_root, discover_root=discover_root,
            source_root=source_root, state_root=state_root,
            python_path=Path(record["tool_path"]),
            yosys_bin=Path(record["environment"]["YOSYS_EXE"]),
            nextpnr_bin=Path(record["environment"]["NEXTPNR_ECP5_EXE"]),
            temp_root=Path(temp) if temp is not None else None,
            target_profile_path=Path(record["target_profile"]),
        )
    except (OSError, ValueError, KeyError, IndexError, TypeError) as exc:
        raise Phase1ServiceError("unreviewed_vhdl_selection", str(exc)) from exc
    if (selected["phase1_plan"] != plan
            or plan.get("input_receipt") != inputs
            or selected["qualification_status"] != "accepted_source_stage_target_candidate"):
        raise Phase1ServiceError("vhdl_selection_changed", "neorv32")
    receipt_path = Path(record["source_stage_receipt"])
    canonical_receipt = discover_root / "docs/evidence/perf-neorv32-fpga-source-stage-receipt.json"
    if receipt_path != canonical_receipt or _sha(receipt_path) != _SOURCE_RECEIPT_SHA:
        raise Phase1ServiceError("vhdl_source_receipt_changed", "neorv32")
    source_receipt = json.loads(receipt_path.read_text())
    source = inputs["source_snapshot"]["ordered_rtl"]
    profile = inputs["target_profile"]
    if (record.get("source_stage_receipt_sha256") != _SOURCE_RECEIPT_SHA
            or [(item["path"], item["sha256"], item["size"])
                for item in source_receipt["ordered_sources"]]
            != [(item["path"], item["sha256"], item["size"]) for item in source]
            or profile.get("target_id") != "neorv32-ecp5-45f-ooc-clock25-candidate-v1"
            or profile.get("clock") != {"port": "clk_i", "period_ns": 40}
            or profile.get("backend") != "yosys"
            or len(source) != 20
            or inputs["effective_job"].get("vhdl_libraries")
            != {item["path"]: "neorv32" for item in source}):
        raise Phase1ServiceError("vhdl_source_stage_mismatch", "neorv32")
    top_text = (source_root / "rtl/core/neorv32_cpu.vhd").read_text(encoding="utf-8")
    entity = top_text.split("entity neorv32_cpu is", 1)
    if (len(entity) != 2
            or re.search(r"\bclk_i\s*:\s*in\s+std_ulogic\b", entity[1].split("end neorv32_cpu", 1)[0]) is None):
        raise Phase1ServiceError("unbound_source_clock", "clk_i")
    target = YOSYS_BOARDS[profile["platform"]]
    constraint = inputs["source_snapshot"]["target_assets"]
    nested = selected["nested_plan"]
    return {
        "kind": "perf-fpga-inspection", "schema_version": "1.0.0",
        "status": "supported", "reason": None,
        "plan_digest": plan["plan_digest"],
        "effective_job_digest": inputs["effective_job_digest"],
        "target_profile_digest": inputs["target_profile_digest"],
        "source_stage_receipt_sha256": _SOURCE_RECEIPT_SHA,
        "vhdl_manifest_sha256": _MANIFEST_SHA,
        "vhdl_execution_plan": nested,
        "top": "neorv32_cpu", "ordered_rtl": source,
        "vhdl_libraries": inputs["effective_job"]["vhdl_libraries"],
        "clock_binding": {
            "port": "clk_i", "period_ns": 40,
            "source_sha256": source[-1]["sha256"],
            "constraint_sha256": _CONSTRAINT_SHA,
            "source_verified": True, "constraint_verified": True,
            "provenance": "out_of_context_source_port",
            "board_pin_binding": False,
        },
        "target": {"part": target["part"], "package": target["package"],
                   "speed": target["speed"], "backend": "yosys-nextpnr-ecp5"},
        "target_assets": constraint,
        "tool_files": [
            {"role": "yosys", "path": str(Path(record["environment"]["YOSYS_EXE"])),
             "sha256": _YOSYS_SHA, "version": profile["frontend"]["version"]},
            {"role": "nextpnr-ecp5", "path": str(Path(record["environment"]["NEXTPNR_ECP5_EXE"])),
             "sha256": _NEXTPNR_SHA, "version": "nextpnr-0.11.1-59-g837d0eed"},
            {"role": "ghdl-plugin", "path": str(Path(record["environment"]["YOSYS_EXE"]).parent.parent / "share/yosys/plugins/ghdl.so"),
             "sha256": _PLUGIN_SHA, "version": "installed-plugin"},
        ],
        "argv": list(plan["argv"]), "environment": dict(plan["env"]),
        "limits": dict(profile["execution_limits"]),
        "support": "published_source_stage_only;target_candidate",
    }
