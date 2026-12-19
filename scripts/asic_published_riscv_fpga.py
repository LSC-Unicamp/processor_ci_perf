"""Materialize the exact published riscv_fpga ASIC source and ROM in isolation."""

from __future__ import annotations

import hashlib
import json
import shutil
from pathlib import Path

NEUTRAL_SHA = "02e71d4b2c460b7208ae87ef3f0eba963819ef39648b41881a91225ba04df98d"
INPUT_RECEIPT_SHA = "8abbba307a44de376cdf497658ce01a6e02e931517e704171c359a0d9bb4942e"
FLAT_CONFIG_SHA = "594b84f63b5525102d5f650a1ceb336ee51155862794f586cefab124ed4915fe"
REVISION = "def2d90ed133fc0c052478dcbe6663295cdf8c21"
PATCH_SHA = "f682f10d947338c843615f64611ab8bebe4faf4baa904377eec6e72ca6f105ee"
ROM_SHA = "5fbc9a32dfde6899b697ccc69d223cd9f8637562f795f034d0d6028bf6c9fd86"
MEMORY_LIMIT = 65536
CLOCK_PORT = "raw_clk"


def _sha(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def _pinned_json(path: Path, expected: str) -> dict:
    if not path.is_file() or path.is_symlink() or _sha(path) != expected:
        raise ValueError("published_riscv_fpga_evidence_changed")
    return json.loads(path.read_bytes())


def prepare_published_riscv_fpga(
    row: dict, bench: Path, neutral_path: Path, evidence_root: Path, output: Path,
) -> dict:
    """Return a checked native-Yosys candidate; no core RTL is rewritten."""
    if (row.get("config_key"), row.get("top_module"),
            row.get("source_revision"), row.get("config_sha256")) != (
            "riscv_fpga", "riscv", REVISION, FLAT_CONFIG_SHA):
        raise ValueError("unreviewed_published_riscv_fpga_row")
    neutral = _pinned_json(neutral_path, NEUTRAL_SHA)
    receipt = _pinned_json(evidence_root / "riscv_fpga_final_compile_input_comparison.json",
                           INPUT_RECEIPT_SHA)
    records = neutral.get("preparation", {}).get("reviewed_patches", [])
    if (neutral.get("config_key"), neutral.get("source_revision"),
            neutral.get("elaboration"), len(records)) != (
            "riscv_fpga", REVISION, {"top": "riscv"}, 1):
        raise ValueError("published_riscv_fpga_identity_changed")
    patch = records[0]
    if (patch.get("kind"), patch.get("review_status"),
            patch.get("base_revision"), patch.get("diff_sha256"),
            patch.get("after_sha256", {}).get("rom.txt")) != (
            "reviewed_external_patch", "approved", REVISION, PATCH_SHA, ROM_SHA):
        raise ValueError("published_riscv_fpga_patch_changed")
    sets = neutral["source_sets"]
    stage = sets["stages"]["asic"]
    ordered = stage.get("ordered_override", {}).get("files")
    if (ordered != receipt["asic"]["source_files"]
            or patch["selected_source_sha256"] != receipt["asic"]["source_sha256"]
            or receipt["asic"]["rom_sha256"] != ROM_SHA
            or sets["include_dirs"] != ["src"]
            or neutral.get("tool_options", {}).get("asic", {}).get("defines", []) != []
            or len(ordered) != 9):
        raise ValueError("published_riscv_fpga_selection_changed")
    # Discover's already checked materializer enforces the approved patch's
    # before/after bytes, selected source closure, and clean upstream revision.
    from processor_discover.repair.patch_config import materialize_patch_config

    source = bench / "cores/riscv_fpga"
    scratch = output / "published-preparation"
    scratch.mkdir()
    prepared = materialize_patch_config(neutral, source, scratch)
    for name, expected in receipt["asic"]["source_sha256"].items():
        if _sha(prepared / name) != expected:
            raise ValueError("published_riscv_fpga_prepared_source_changed")
    if (_sha(prepared / "rom.txt") != ROM_SHA
            or b'$readmemh("rom.txt", memory)' not in (prepared / "src/rom.v").read_bytes()
            or b"input raw_clk" not in (prepared / "src/ciscv.v").read_bytes()):
        raise ValueError("published_riscv_fpga_image_or_clock_changed")
    staged_rom = output / "rom.txt"
    shutil.copyfile(prepared / "rom.txt", staged_rom)
    if _sha(staged_rom) != ROM_SHA:
        raise ValueError("published_riscv_fpga_staged_rom_changed")
    return {
        "source_root": str(prepared), "source_revision": REVISION,
        "preparation": [{"operation": "published_reviewed_patch", "sha256": PATCH_SHA,
                         "neutral_sha256": NEUTRAL_SHA}],
        "ordered_sources": ordered, "include_dirs": ["src"], "defines": [],
        "frontend": "native", "native_files": ordered,
        "published_neutral_sha256": NEUTRAL_SHA,
        "synth_memory_max_bits": MEMORY_LIMIT, "clock_port": CLOCK_PORT,
        "staged_image": {"prepared_source": "rom.txt", "sha256": ROM_SHA,
                         "host_path": str(staged_rom), "container_path": "/work/rom.txt"},
    }
