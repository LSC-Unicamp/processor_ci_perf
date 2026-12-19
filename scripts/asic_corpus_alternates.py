"""Finite, source-pinned alternate ASIC inputs for two corpus cases.

The returned scripts and file lists are candidates for isolated ORFS runs.
Neither profile changes core RTL or selects a physical ASIC implementation.
"""

from __future__ import annotations

import hashlib
import json
from pathlib import Path


_RV12 = (
    "0d49ab5fb64ad6fb4c3c86d3e75f7aad06498ccde24ce0cd7589304f3d65494f",
    "526bd14da6f6eb0bf04460d5d50519f61bcbc84a",
    "3f4ec43434d54437f1f8bf0d1dd1f4abce398d778d81ad6085d64faab4294a36",
)
_ANFIELD = (
    "cde8146452de29b9df6703963cd657021eb8c0b383f0551b8eea9635df5005d5",
    "81fd184e0c68f2f40647567e6f1b2a8ff2c72a7d",
    "64d2e5a43868ee2d6234431257ccded088ab30da41f02fb4a355304fdeab4c91",
)
_ANFIELD_HEADER = {
    "path": "vsrc/defines.v",
    "sha256": "1c387cbce34c3797fff3a903e3ef875677b5421f3a8b079fda2892209e553005",
}
_CONFIG_CANONICAL = {
    "RV12": "2196da6e8571cb060f93062b59299fb536b314b302371d9c109afa82f943e8d3",
    "Anfield": "0fc818d28141cbb55629de1ac36afc61b1de42987156420d5b41573828619f52",
}

_CANONICALIZE = """source $::env(SCRIPTS_DIR)/synth_preamble.tcl
source $::env(SCRIPTS_DIR)/synth_stdcells.tcl
read_rtlil /work/rv12.rtlil
hierarchy -check -top $::env(DESIGN_NAME)
source_env_var_if_exists SYNTH_CANONICALIZE_TCL
opt_clean -purge
if { $::env(SYNTH_REPEATABLE_BUILD) } {
  setattr -unset src *
  setattr -mod -unset src *
}
write_rtlil $::env(RESULTS_DIR)/1_1_yosys_canonicalize.rtlil
"""


def _sha(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def _checked_inputs(
    row: dict, config: dict, source: Path, ordered: list[dict],
    *, key: str, top: str, pin: tuple[str, str, str],
) -> None:
    config_sha, revision, source_digest = pin
    if (row.get("config_key") != key or row.get("config_sha256") != config_sha
        or row.get("source_revision") != revision or row.get("top_module") != top
        or config.get("name") != key or config.get("top_module") != top
        or _sha(json.dumps(config, sort_keys=True,
                           separators=(",", ":")).encode()) != _CONFIG_CANONICAL[key]
        or not isinstance(ordered, list) or not ordered
        or any(not isinstance(item, dict)
               or set(item) != {"path", "sha256"} for item in ordered)
        or config.get("files") != [item["path"] for item in ordered]
        or _sha(json.dumps(ordered, sort_keys=True,
                           separators=(",", ":")).encode()) != source_digest):
        raise ValueError("alternate ASIC profile pins changed")
    root = source.resolve(strict=True)
    for item in ordered:
        relative = Path(item["path"])
        if (relative.is_absolute() or ".." in relative.parts
            or not isinstance(item["sha256"], str)):
            raise ValueError("invalid selected source path")
        path = source / relative
        if (path.is_symlink() or not path.is_file()
            or not path.resolve().is_relative_to(root)
            or _sha(path.read_bytes()) != item["sha256"]):
            raise ValueError("selected source bytes changed")


def select_rv12_bridge(
    row: dict, config: dict, source: Path, ordered: list[dict],
) -> dict:
    """Return a pinned Synlig-to-RTLIL ORFS canonicalization bridge."""
    _checked_inputs(row, config, source, ordered,
                    key="RV12", top="riscv_core", pin=_RV12)
    includes = ["rtl/verilog/pkg", "rtl/verilog/core", "rtl/verilog/core/ex",
                "submodules/memory/rtl/verilog"]
    if (config.get("include_dirs") != includes or config.get("defines") not in (None, [])
        or config.get("extra_flags") != [] or config.get("language_version") != "1800-2017"
        or config.get("synth_slang_args") not in (None, [])):
        raise ValueError("RV12 authored frontend settings changed")
    script = ("read_systemverilog -defer "
              + " ".join("-I/source/" + directory for directory in includes)
              + " " + " ".join("/source/" + item["path"] for item in ordered)
              + "\nread_systemverilog -link -top riscv_core\n"
                "hierarchy -check -top riscv_core\n"
                "write_rtlil /work/rv12.rtlil\n")
    if (_sha(script.encode()) != "e18816754741a7717df05eda6614a693a8979820da6527e38e3f095d346750df"
        or _sha(_CANONICALIZE.encode()) != "5022e74085a540fc15cb774c280fe3af3cc092cefb0cb3311ebac92867118d05"):
        raise ValueError("RV12 bridge script bytes changed")
    return {
        "profile_status": "selected_input_only", "frontend": "synlig_rtlil",
        "synlig_script": script, "canonicalize_script": _CANONICALIZE,
        "synlig_script_sha256": _sha(script.encode()),
        "canonicalize_script_sha256": _sha(_CANONICALIZE.encode()),
        "tool_image": "sha256:7aebc8b99f99d4d516b79edb7d0d39d2b1cb1fb6db412712bb550a7e1d697e2c",
        "synlig_sha256": "88f7805ccdadeee0f0bc770af0cf3eee29ec7671ca0f38e2cae4cad5dee32b3c",
        "rtlil_sha256": "4a0c6c2e856383e20953753da0519f8e789b725a8c016bcbf74a65c3b946485b",
        "original_orfs_canonicalize_sha256": "d2e1bcfa0bf358117a21db9d5ce75997ef69f4059b25a842ecbb725417a6d18a",
    }


def select_anfield_header(
    row: dict, config: dict, source: Path, ordered: list[dict],
) -> dict:
    """Return the exact missing header and authored simulation-mode defines."""
    _checked_inputs(row, config, source, ordered,
                    key="Anfield", top="Balotelli", pin=_ANFIELD)
    if (config.get("defines") != ["SIMULATION", "PIPELINED_WISHBONE"]
        or config.get("extra_flags") != ["-DPIPELINED_WISHBONE"]
        or config.get("language_version") != "1800-2017"
        or "vsrc/defines.v" in config["files"]):
        raise ValueError("Anfield authored frontend settings changed")
    header = source / _ANFIELD_HEADER["path"]
    if (header.is_symlink() or not header.is_file()
        or not header.resolve().is_relative_to(source.resolve(strict=True))
        or _sha(header.read_bytes()) != _ANFIELD_HEADER["sha256"]):
        raise ValueError("Anfield header bytes changed")
    return {
        "profile_status": "selected_input_only", "frontend": "slang",
        "ordered_sources": [dict(_ANFIELD_HEADER), *ordered],
        "slang_args": ["--single-unit"],
        "defines": list(config["defines"]),
        "header_sha256": _ANFIELD_HEADER["sha256"],
    }
