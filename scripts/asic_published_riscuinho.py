"""Prepare the exact published RISCuinho ASIC input in a fresh corpus root.

This is an explicit alternative to the archived RV-Bench corpus preparation.
The publication changed patch bytes, so the archived first-pass receipt must
remain separate. The example program image is a synthesis input, not a test.
"""

from __future__ import annotations

import hashlib
import json
import shutil
from pathlib import Path

try:
    from scripts.prepare_riscuinho_stage import prepare
except ModuleNotFoundError:  # direct scripts/run_real_core_asic_corpus.py execution
    from prepare_riscuinho_stage import prepare

NEUTRAL_SHA = "e54d50d8c05b03d3722078cb779239a45b21d416d43827840725c832160eaa04"
DISCOVERY_SHA = "ab189df000c841274fe6b3974dd5d2e3088fc98d85aa2e2701a037373cb5b915"
SYNTH_RECEIPT_SHA = "44018fb83d1617caddf38e9d87e6071cff101c5ddb59dcefd6584ab40377a977"
FLAT_CONFIG_SHA = "ba07b6317c5f4a4754468b7e5590960bdafeb36f8d199f4d2e2c7d48940672c3"
PATCH_SHA = "9367176813345ebb526e619dbdf2d828898bd995133bf41242cce1e957b820b7"
IMAGE_SHA = "c7ff45e21f28070996a627bb82b56897291866d1cdc32a1b419a46544cf99875"
REVISION = "02ec99a8aae9d645face41c4d4e27f8529bf6f80"
MEMORY_LIMIT = 18432
CLOCK_PORT = "clk"
HEADER_SHA = {
    "src/BranchControlUnit_OpCodes.vh": "831bc3e82d8f707655eab3becd81a9b6e75292039f73be6932e64d284c21207c",
    "src/IntegerBasicALU_OpCodes.vh": "338a410f4974eac7f350fd860e6ad73fc8157c4eef8c27d3be8eadb865b049f1",
    "src/MemoryMap.vh": "79f9bfaa27c787ca09ffa5554d33651b6195c2605ee8f326f6abb708f4e62e99",
    "src/config.vh": "2c1c02fb48b813212ca2165297cd0c5439611cc9776b4b069547539d91c22951",
}


def _sha(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def _pinned_json(path: Path, expected: str) -> dict:
    if not path.is_file() or path.is_symlink() or _sha(path) != expected:
        raise ValueError("published_riscuinho_evidence_changed")
    return json.loads(path.read_bytes())


def prepare_published_riscuinho(
    row: dict, bench: Path, neutral_path: Path, evidence_root: Path, output: Path,
) -> dict:
    """Return checked source, image mount and target settings for one replay."""
    if (row.get("config_key"), row.get("top_module"),
            row.get("source_revision"), row.get("config_sha256")) != (
            "RISCuinho", "RISCuin", REVISION, FLAT_CONFIG_SHA):
        raise ValueError("unreviewed_published_riscuinho_row")
    neutral = _pinned_json(neutral_path, NEUTRAL_SHA)
    discovery = _pinned_json(evidence_root / "riscuinho_discovery_inputs.json", DISCOVERY_SHA)
    synth = _pinned_json(evidence_root / "riscuinho_discovered_asic_synth_receipt.json", SYNTH_RECEIPT_SHA)
    if (neutral.get("config_key"), neutral.get("source_revision"),
            neutral.get("elaboration"), neutral.get("preparation")) != (
            "RISCuinho", REVISION, {"top": "RISCuin"},
            {"reviewed_patches": [{"path": "overlay/_repos/RISCuinho/patches/RISCuinho.patch",
                                   "sha256": PATCH_SHA}]}) or (
            discovery.get("source_revision"), discovery.get("prepared_patch_sha256"),
            discovery.get("top")) != (REVISION, PATCH_SHA, "RISCuin"):
        raise ValueError("published_riscuinho_identity_changed")
    sets = neutral["source_sets"]
    stage = sets["stages"]["asic"]
    ordered = [name for name in [*sets["files"], *stage["include"]]
               if name not in stage["exclude"]]
    if (sets["files"] != discovery["candidate_files"]
            or sets["include_dirs"] != ["src"]
            or stage != {"include": [], "exclude": ["src/InstructionDecoderCSO.v",
                                                     "src/IVerilogInstructionTable.v"]}
            or ordered != synth["ordered_files"] or len(ordered) != 8
            or synth["environment"]["SYNTH_MEMORY_MAX_BITS"] != str(MEMORY_LIMIT)
            or synth["environment"]["CLK_PORT"] != CLOCK_PORT
            or synth["program_image_sha256"] != IMAGE_SHA):
        raise ValueError("published_riscuinho_selection_changed")
    prepared = output / "published-prepared"
    manifest = prepare(bench, prepared)
    if (manifest["file_sha256"] != discovery["candidate_sha256"]
            or manifest["patch_sha256"] != PATCH_SHA
            or manifest["program_image"]["sha256"] != IMAGE_SHA):
        raise ValueError("published_riscuinho_prepared_source_changed")
    for name, expected in HEADER_SHA.items():
        if _sha(prepared / name) != expected:
            raise ValueError("published_riscuinho_consumed_header_changed")
    # In no-define ASIC mode config.vh spells ../memory/prog_32.hex. The
    # corpus Make process runs from /work, so this resolves to /memory.
    if b'`define MEMORY_PROG_32  "../memory/prog_32.hex"' not in (prepared / "src/config.vh").read_bytes():
        raise ValueError("published_riscuinho_image_path_changed")
    image_dir = output / "memory"
    image_dir.mkdir()
    image = image_dir / "prog_32.hex"
    shutil.copyfile(prepared / "memory/prog_32.hex", image)
    if _sha(image) != IMAGE_SHA:
        raise ValueError("published_riscuinho_staged_image_changed")
    return {
        "source_root": str(prepared), "source_revision": REVISION,
        "preparation": [{"operation": "published_reviewed_patch", "sha256": PATCH_SHA,
                         "neutral_sha256": NEUTRAL_SHA}],
        "ordered_sources": ordered, "include_dirs": ["src"], "defines": [],
        "published_neutral_sha256": NEUTRAL_SHA,
        "synth_memory_max_bits": MEMORY_LIMIT, "clock_port": CLOCK_PORT,
        "staged_image": {"upstream_source": "cores/RISCuinho/memory/prog_32.addi.hex",
                         "prepared_source": "memory/prog_32.hex", "sha256": IMAGE_SHA,
                         "host_path": str(image), "container_path": "/memory/prog_32.hex"},
        "image_mount_source": str(image_dir), "image_mount_target": "/memory",
    }
