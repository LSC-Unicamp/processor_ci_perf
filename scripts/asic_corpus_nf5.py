"""Pinned NF5 ASIC frontend input profile for the 30-core diagnostic."""

from __future__ import annotations

import hashlib
import json
from pathlib import Path


CONFIG_SHA256 = "303d5bc160a906c9f76b268e355a8f8a6784204d2b125032b9c9bf79caa7f629"
SOURCE_REVISION = "d38d19de8cd7c27edff05fd9298e482ddae2366f"
ORDERED_SOURCE_SHA256 = "b55299d0848999f5f16147b1e22090907523f1b0f474ed00c9ca236148221c85"
DCACHE_SHA256 = "dff41dac222607ca70f66499db4a08b5c9771c0d112d27f3e18bff714d507c51"
CORE_SHA256 = "80b13ea83904b5355e0818dd98cee84ec917f0bcae4c714132e8babde97480de"
EXTERNAL_MEMORY_SYNTH_MAX_BITS = 8192
SLANG_ARGS = ["--single-unit", "--unroll-limit=10000"]
EXTERNAL_MEMORY_PORTS = (
    b"output [31:0] sim_instr_addr",
    b"input [31:0] sim_instr_data",
    b"output [31:0] sim_data_addr",
    b"input [31:0] sim_data_read",
    b"output [31:0] sim_data_write",
    b"output [3:0] sim_data_sel",
    b"output sim_data_we",
)
EXTERNAL_MEMORY_BINDINGS = (
    b"assign sim_instr_addr = Fetch_NextPC;",
    b"assign Icache_Instr = sim_instr_data;",
    b"assign sim_data_addr = Mem_DcacheAddr;",
    b"assign sim_data_we = Mem_DcacheEn && !Mem_DcacheRd;",
    b"assign sim_data_write = EXMem_Rs2Data << (8*Mem_DcacheAddr[1:0]);",
    b"assign Dcache_DataRd = !Mem_DcacheEn || !Mem_DcacheRd ? 32'b0 :",
)


def select_nf5_frontend_profile(
    row: dict, config: dict, source: Path, ordered_sources: list[dict],
) -> dict:
    """Select only the checked 9,216-entry reset-loop frontend profile.

    The unroll limit changes frontend elaboration, not the ASIC memory path.
    ``SIMULATION`` remains undefined, so the internal Dcache is retained.
    This function reads pinned inputs but never modifies them or runs tools.
    """
    result = {
        "config_key": row.get("config_key"),
        "profile_status": "unsupported",
        "reason": "pinned_nf5_input_mismatch",
        "ordered_sources": ordered_sources,
        "slang_args": [],
        "include_dirs": config.get("include_dirs") or [],
        "defines": config.get("defines") or [],
        "image_staging": [],
        "pins": {
            "config_sha256": CONFIG_SHA256,
            "source_revision": SOURCE_REVISION,
            "ordered_source_receipt_sha256": ORDERED_SOURCE_SHA256,
            "dcache_sha256": DCACHE_SHA256,
        },
    }
    if (row.get("config_key") != "NF5"
        or row.get("config_sha256") != CONFIG_SHA256
        or row.get("source_revision") != SOURCE_REVISION
        or row.get("top_module") != "Core"
        or config.get("name") != "NF5"
        or config.get("top_module") != "Core"
        or config.get("language_version") != "1800-2017"
        or config.get("include_dirs") != ["iverilog-project"]
        or config.get("extra_flags") != []
        or config.get("defines") not in (None, [])
        or config.get("synth_defines") not in (None, [])
        or config.get("synth_slang_args") not in (None, [])):
        return result
    if (not isinstance(ordered_sources, list)
        or len(ordered_sources) != 29
        or any(not isinstance(item, dict)
               or set(item) != {"path", "sha256"}
               or not isinstance(item["path"], str)
               or not isinstance(item["sha256"], str)
               for item in ordered_sources)):
        return result
    digest = hashlib.sha256(json.dumps(
        ordered_sources, sort_keys=True, separators=(",", ":")
    ).encode()).hexdigest()
    if digest != ORDERED_SOURCE_SHA256:
        return result
    source_root = source.resolve()
    for item in ordered_sources:
        relative = Path(item["path"])
        path = source / relative
        if (relative.is_absolute() or ".." in relative.parts
            or path.is_symlink() or not path.is_file()
            or not path.resolve().is_relative_to(source_root)
            or hashlib.sha256(path.read_bytes()).hexdigest() != item["sha256"]):
            result["reason"] = "pinned_nf5_source_drift"
            return result
    dcache = source / "src/memAccess/Dcache.v"
    data = dcache.read_bytes()
    if (hashlib.sha256(data).hexdigest() != DCACHE_SHA256
        or b"data [0:9215]" not in data
        or b"for(i = 0 ; i < 9216 ;i = i + 1)" not in data):
        result["reason"] = "pinned_nf5_reset_loop_mismatch"
        return result
    result["profile_status"] = "selected"
    result["reason"] = "source_backed_9216_iteration_reset_loop"
    result["slang_args"] = list(SLANG_ARGS)
    return result


def select_nf5_external_memory_profile(
    row: dict, config: dict, source: Path, ordered_sources: list[dict],
) -> dict:
    """Select the prepared Core's external-memory branch for one ASIC replay.

    The RV-Bench patch adds this seven-port interface under ``SIMULATION``.
    Selecting that define bypasses the internal Dcache and makes the processor
    observable through its instruction/data memory paths. This is a distinct
    integration profile, not equivalence evidence for the default cache mode.
    """
    result = select_nf5_frontend_profile(row, config, source, ordered_sources)
    if result["profile_status"] != "selected":
        return result
    result["profile_status"] = "unsupported"
    result["reason"] = "nf5_external_memory_source_mismatch"
    core = source / "src/top/Core.v"
    if core.is_symlink() or not core.is_file():
        return result
    data = core.read_bytes()
    if (hashlib.sha256(data).hexdigest() != CORE_SHA256
        or data.count(b"`ifdef SIMULATION") != 2
        or any(marker not in data for marker in (*EXTERNAL_MEMORY_PORTS,
                                                *EXTERNAL_MEMORY_BINDINGS))):
        return result
    result["profile_status"] = "selected"
    result["reason"] = "source_backed_external_memory_interface"
    result["defines"] = ["SIMULATION"]
    result["slang_args"] = ["--single-unit"]
    result["external_memory_interface"] = {
        "core_sha256": CORE_SHA256,
        "ports": ["sim_instr_addr", "sim_instr_data", "sim_data_addr",
                  "sim_data_read", "sim_data_write", "sim_data_sel",
                  "sim_data_we"],
        "internal_dcache": "bypassed_by_source_branch",
        "synth_memory_max_bits": EXTERNAL_MEMORY_SYNTH_MAX_BITS,
        "clock_port": "clk",
    }
    return result
