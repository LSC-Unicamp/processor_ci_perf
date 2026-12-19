"""Selected, source-pinned VHDL conversion for the ASIC corpus.

This only prepares a Verilog synthesis input. A caller must independently
qualify an ASIC target, memory policy, clock, and mapped design preservation.
"""

from __future__ import annotations

import gzip
import hashlib
import json
import subprocess
from pathlib import Path

from fpga_checked_profiles import PROFILES, load_profile, profile_digest, project_sources
from run_real_core_fpga_corpus import (BENCH, BENCH_REVISION, convert_neorv32_vhdl,
                                       convert_noel_vhdl,
                                       convert_reon_vhdl, sha)


ROOT = Path(__file__).resolve().parents[1]
SOURCE_ARCHIVE = ROOT / "docs/corpus/real-core-30-fpga-receipts.json.gz"
SOURCE_ARCHIVE_SHA = "b0a290ba6f663d1b086c1b4dac1eaa0f7b4e085568bf70085334d018c4672490"
CHECKED_PROFILE_SHA = "542604f3e4e36c55bce2a884c8bc5deb5af8ad269a92778688216e9a95719041"
REON_NORMALIZED_CONVERTED_SHA = "5ce61aca03f6d476a60c9d6f11299c49f5435fd4a2ee7e0f5c5c690cbf74733f"
EXPECTED = {
    "neorv32": (21, "neorv32_cpu", "352535060d629fe2d268020e85b7959b83774581",
                "ad10a5c0ee6c4495931137c37816c0008f761fe711fd376cab870f9f68bafc87"),
    "NOEL-V": (22, "noelvcpu", "46010c63148aa63d45051a8ed76abc0ff2af3e90",
               "69221156a25d9e99ed9a0dde77d561cee344f16330918a991348203854f503b8"),
    "ReonV": (23, "leon3x", "c529828eae1b134a5f8d462a8c73644e5e63eaef",
              "360cedb5391f93b418086d41ade62db78dbb0016c1d00044a32178a10ab13652"),
}


def _pinned_original(row: dict, source: Path, names: list[str]) -> list[dict]:
    key = row["config_key"]
    if key not in EXPECTED:
        raise ValueError("unselected_asic_vhdl_core")
    rank, top, revision, config_sha = EXPECTED[key]
    if (int(row["rank"]), row["top_module"], row["source_revision"],
            row["config_sha256"]) != (rank, top, revision, config_sha):
        raise ValueError("asic_vhdl_audit_selection_changed")
    if sha(SOURCE_ARCHIVE) != SOURCE_ARCHIVE_SHA:
        raise ValueError("asic_vhdl_source_archive_changed")
    archive = json.loads(gzip.decompress(SOURCE_ARCHIVE.read_bytes()))
    records = [item for item in archive["records"] if item["config_key"] == key]
    if len(records) != 1:
        raise ValueError("asic_vhdl_archive_selection_ambiguous")
    archived = records[0]
    ordered = archived["ordered_sources"]
    if (archived["config_sha256"] != config_sha
            or archived["source_revision"] != revision
            or archived["top"] != top
            or names != [entry["path"] for entry in ordered]
            or len(set(names)) != len(names)
            or any(sha(source / entry["path"]) != entry["sha256"] for entry in ordered)):
        raise ValueError("asic_vhdl_source_selection_changed")
    return ordered


def convert_asic_vhdl(row: dict, config: dict, source: Path,
                      output: Path, names: list[str]) -> dict:
    """Convert one exact audited VHDL source set; reject any changed byte.

    `converted_path` names the one file to place in an ASIC Slang filelist.
    The original VHDL source set remains separately attributable in this
    receipt; a converted netlist is not a general VHDL frontend claim.
    """
    source, output = Path(source), Path(output)
    ordered = _pinned_original(row, source, names)
    key = row["config_key"]
    config_path = f"config/cores/{key}.json"
    if row.get("config_path") != config_path:
        raise ValueError("asic_vhdl_config_path_changed")
    archived_config = subprocess.check_output(
        ["git", "-C", str(BENCH), "show", f"{BENCH_REVISION}:{config_path}"])
    if (hashlib.sha256(archived_config).hexdigest() != row["config_sha256"]
            or config != json.loads(archived_config)):
        raise ValueError("asic_vhdl_config_changed")
    source_head = subprocess.check_output(
        ["git", "-C", str(source), "rev-parse", "HEAD"], text=True).strip()
    if source_head != row["source_revision"]:
        raise ValueError("asic_vhdl_source_revision_changed")
    if not output.is_dir() or (output / "vhdl_converted.v").exists():
        raise ValueError("asic_vhdl_output_not_fresh")

    profile = {}
    projected = ordered
    if key == "NOEL-V":
        if sha(PROFILES) != CHECKED_PROFILE_SHA:
            raise ValueError("asic_vhdl_projection_profile_changed")
        profile = load_profile(key, source)
        projected, additions = project_sources(profile, source, ordered)
        if (set(additions) != {"lib/techmap/maps/memrwcol.vhd",
                               "lib/techmap/inferred/mul_inferred.vhd"}
                or len(projected) != 108):
            raise ValueError("asic_vhdl_noel_projection_changed")
        conversion = convert_noel_vhdl(config, source, output,
                                       [item["path"] for item in projected], profile)
    elif key == "ReonV":
        if sha(PROFILES) != CHECKED_PROFILE_SHA:
            raise ValueError("asic_vhdl_projection_profile_changed")
        profile = load_profile(key, source)
        conversion = convert_reon_vhdl(config, Path("ReonV.json"), source,
                                        output, names)
        raw = (output / "vhdl_converted.v").read_bytes()
        source_marker = str(source).encode()
        if source_marker not in raw:
            raise ValueError("asic_vhdl_reon_source_locations_missing")
        normalized = raw.replace(source_marker, b"<SOURCE_ROOT>")
        normalized_sha = hashlib.sha256(normalized).hexdigest()
        if (conversion["generics"] != profile["conversion_generic"]
                or normalized_sha != REON_NORMALIZED_CONVERTED_SHA):
            raise ValueError("asic_vhdl_reon_conversion_changed")
        conversion["normalized_converted_sha256"] = normalized_sha
    else:
        conversion = convert_neorv32_vhdl(config, source, output, names)

    converted = output / "vhdl_converted.v"
    if not converted.is_file() or converted.stat().st_size == 0:
        raise ValueError("asic_vhdl_conversion_missing")
    return {"converted_path": str(converted),
            "converted_sha256": sha(converted),
            "source_archive_sha256": SOURCE_ARCHIVE_SHA,
            "ordered_original_sources": ordered,
            "ordered_projected_sources": projected,
            "checked_profile_sha256": sha(PROFILES) if profile else None,
            "checked_profile_digest": profile_digest(profile) if profile else None,
            "conversion": conversion,
            "qualification": "selected_source_conversion_only"}
