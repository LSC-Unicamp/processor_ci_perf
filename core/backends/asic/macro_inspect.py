"""Source-only inspection of the selected riscv_fpga ASIC macro handoff.

This is a bounded receipt for one reviewed nine-source transformation. It
does not run Yosys, OpenROAD, Docker, or claim functional equivalence.
"""

from __future__ import annotations

import hashlib
import json
import re
import subprocess
from pathlib import Path
from typing import Any

from processor_ci_configuration_contracts import load_core, resolve_job


PINS = {
    "config": "02e71d4b2c460b7208ae87ef3f0eba963819ef39648b41881a91225ba04df98d",
    "handoff": "c1a6f8707a9aecea54fafb674006e7ac70e470fd6e85ea85d5f26bebb82f0955",
    "preflight": "2e608fbbfcf33778e17e1f0947809213b3afcdd8ffea44e7b768608c4e37f342",
    "run_script": "b0655348c4329a3414b6c2b49fe955b1b559d31315443a69dff4cff4bfcf4ac5",
    "original_filelist": "b492473887db39262173459bbe80aab72076593907834661525ba23c1aa4211c",
    "openroad_mk": "5509d73a53883dfff620faee4eab2b25c34a9e096193f58b8bc711f40e70a98a",
    "sdc": "c25840482bfc930ffd4dba7be3b3b0a531e892679471a705b296f843fb84f634",
    "rom": "5fbc9a32dfde6899b697ccc69d223cd9f8637562f795f034d0d6028bf6c9fd86",
    "patch": "f682f10d947338c843615f64611ab8bebe4faf4baa904377eec6e72ca6f105ee",
    "generator_source": "5d497bd2666be4e17cc3e0fe6031c099cc76d924af1ec649a94eea9a87a21e22",
    "generator_shape": "03ddea8539a14ec50403573814d1fb5815c8e6a6aa876745baefb474d02bde27",
}
BASE_REVISION = "def2d90ed133fc0c052478dcbe6663295cdf8c21"
GENERATOR_REVISION = "307a24571ef04198b15a8bb36761f56468e00a96"
IMAGE_ID = "sha256:7aebc8b99f99d4d516b79edb7d0d39d2b1cb1fb6db412712bb550a7e1d697e2c"
ORFS_MAKEFILE = "/rv-bench/toolchain/openroad-flow-scripts/flow/Makefile"


class MacroInspectError(ValueError):
    def __init__(self, code: str, detail: str):
        self.code = code
        self.detail = detail
        super().__init__(f"{code}: {detail}")


def _pinned(path: Path, digest: str, label: str) -> bytes:
    if not path.is_absolute() or path.is_symlink() or not path.is_file():
        raise MacroInspectError("missing_regular_input", label)
    raw = path.read_bytes()
    if hashlib.sha256(raw).hexdigest() != digest:
        raise MacroInspectError("changed_input", label)
    return raw


def _document(path: Path, digest: str, label: str) -> dict[str, Any]:
    try:
        value = json.loads(_pinned(path, digest, label))
    except (UnicodeError, ValueError) as exc:
        if isinstance(exc, MacroInspectError):
            raise
        raise MacroInspectError("invalid_document", label) from exc
    if not isinstance(value, dict):
        raise MacroInspectError("invalid_document", label)
    return value


def _git_head(path: Path, label: str) -> str:
    try:
        return subprocess.check_output(
            ["git", "-C", str(path), "rev-parse", "HEAD"],
            stdin=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
            text=True, timeout=5,
        ).strip()
    except (OSError, subprocess.SubprocessError) as exc:
        raise MacroInspectError("missing_revision", label) from exc


def macro_clock_binding(script: str, sdc: str, top_source: bytes) -> dict[str, Any]:
    """Bind the selected source port to the exact SDC environment lookup."""
    source_port = "raw_clk"
    source_bound = bool(re.search(
        rb"\bmodule\s+riscv\s*\([^;]*\binput\s+raw_clk\b", top_source, re.S))
    sdc_bound = (len(re.findall(r"(?m)^set clk_port \$::env\(CLK_PORT\)$", sdc)) == 1
                 and len(re.findall(r"(?m)^set clk_period 10$", sdc)) == 1
                 and len(re.findall(r"(?m)^create_clock \[get_ports \$clk_port\].*-period \$clk_period$", sdc)) == 1)
    argv_bound = len(re.findall(r"(?m)^\s*-e CLK_PORT=raw_clk \\$", script)) == 1
    if not source_bound:
        reason = "missing_top_clock_port"
    elif not sdc_bound:
        reason = "unbound_sdc"
    elif not argv_bound:
        reason = "CLK_PORT_not_set_in_selected_job"
    else:
        reason = None
    return {"source_port": source_port, "sdc_port": source_port if sdc_bound else None,
            "sdc_period": 10 if sdc_bound else None,
            "sdc_period_unit": "platform_time_unit_unverified",
            "sdc_sha256": PINS["sdc"], "verified": reason is None,
            "reason": reason,
            "timing_status": "clock_port_bound_units_pending" if reason is None else "unbound_area_only"}


def inspect_selected_macro_handoff(
    *, neutral_config: Path, handoff_path: Path, preflight_path: Path,
    run_script_path: Path, patch_path: Path, generator_source: Path,
    generator_shape: Path,
) -> dict[str, Any]:
    """Verify the exact published source-to-macro plan, with no tool execution."""
    config = _document(neutral_config, PINS["config"], "neutral_config")
    handoff = _document(handoff_path, PINS["handoff"], "handoff")
    preflight = _document(preflight_path, PINS["preflight"], "preflight")
    script = _pinned(run_script_path, PINS["run_script"], "run_script").decode("utf-8")
    _pinned(patch_path, PINS["patch"], "reviewed_patch")
    _pinned(generator_source, PINS["generator_source"], "generator_source")
    _pinned(generator_shape, PINS["generator_shape"], "generator_shape")
    if _git_head(generator_source.parents[2], "generator") != GENERATOR_REVISION:
        raise MacroInspectError("generator_revision_changed", str(generator_source))
    source_root = Path(handoff.get("source_root", ""))
    scratch = handoff_path.parent
    if (not source_root.is_absolute() or not source_root.is_dir()
            or source_root.is_symlink() or scratch != Path(handoff["filelist"]).parent
            or _git_head(source_root, "source") != BASE_REVISION
            or config.get("source_revision") != BASE_REVISION
            or config.get("elaboration", {}).get("top") != "riscv"):
        raise MacroInspectError("source_identity_mismatch", str(source_root))
    patches = config.get("preparation", {}).get("reviewed_patches", [])
    if (len(patches) != 1 or patches[0].get("base_revision") != BASE_REVISION
            or patches[0].get("diff_sha256") != PINS["patch"]):
        raise MacroInspectError("patch_identity_mismatch", str(neutral_config))
    for name, digest in patches[0].get("after_sha256", {}).items():
        _pinned(source_root / name, digest, f"patched:{name}")
    neutral = resolve_job(
        load_core(config), stage="asic", source_revision=BASE_REVISION,
        source_root=source_root, catalog=None, defaults={},
        request={"frontend": "slang", "frontend_version": "1"},
        consumer="perf",
    ).raw
    ordered = neutral["rtl_files"]
    if (ordered != handoff.get("ordered_sources")
            or len(ordered) != 9 or len(ordered) != len(set(ordered))
            or handoff.get("replacement_source") != "src/ram.v"
            or set(handoff.get("source_sha256", {})) != set(ordered)
            or preflight.get("neutral_config_sha256") != PINS["config"]
            or preflight.get("rom_sha256") != PINS["rom"]
            or preflight.get("run_script_sha256") != PINS["run_script"]
            or preflight.get("sdc_sha256") != PINS["sdc"]
            or preflight.get("clock_port") != "raw_clk"
            or any(preflight.get(key) != handoff.get(key) for key in handoff)):
        raise MacroInspectError("handoff_identity_mismatch", str(handoff_path))
    transform = []
    original_lines = []
    final_lines = []
    for name in ordered:
        original = source_root / name
        original_sha = handoff["source_sha256"][name]
        _pinned(original, original_sha, f"source:{name}")
        replacement = name == "src/ram.v"
        final = Path(handoff["wrapper"]) if replacement else original
        final_sha = handoff["wrapper_sha256"] if replacement else original_sha
        _pinned(final, final_sha, f"final:{name}")
        original_lines.append(str(original))
        final_lines.append(str(final))
        transform.append({"logical_path": name, "original_sha256": original_sha,
                          "final_path": str(final), "final_sha256": final_sha,
                          "replaced": replacement})
    if (Path(handoff["wrapper"]) != scratch / "memory_wrapper.v"
            or Path(handoff["filelist"]) != scratch / "rtl.f"
            or handoff["filelist_sha256"] != hashlib.sha256(
                ("\n".join(final_lines) + "\n").encode()).hexdigest()
            or _pinned(scratch / "rtl.f", handoff["filelist_sha256"], "final_filelist")
            != ("\n".join(final_lines) + "\n").encode()
            or _pinned(scratch / "rtl-original.f", PINS["original_filelist"], "original_filelist")
            != ("\n".join(original_lines) + "\n").encode()):
        raise MacroInspectError("filelist_transform_mismatch", str(scratch))
    for key, suffix in (("lef", ".lef"), ("liberty", ".lib")):
        local = Path(handoff[key])
        origin = Path(handoff["view_origins"][key])
        if local != scratch / (handoff["macro_name"] + suffix):
            raise MacroInspectError("view_path_mismatch", key)
        raw = _pinned(local, handoff[key + "_sha256"], key)
        if _pinned(origin, handoff[key + "_sha256"], key + "_origin") != raw:
            raise MacroInspectError("view_origin_mismatch", key)
    if (handoff.get("generator_id") !=
            "OpenROAD-flow-scripts:307a24571ef04198b15a8bb36761f56468e00a96/FakeRAM2.0 + RV-Bench-mcp-server:943c1ccd8dc2d10095c17182d67f962d445e97f3/asap7"
            or handoff.get("macro_name") != "fakeram7_1024x8"
            or handoff.get("expected_instances") != 8
            or not handoff.get("deviations")):
        raise MacroInspectError("macro_provenance_mismatch", "generator/model")
    rom = scratch / "rom.txt"
    _pinned(rom, PINS["rom"], "rom")
    _pinned(source_root / "rom.txt", PINS["rom"], "source_rom")
    rom_source = _pinned(source_root / "src/rom.v", handoff["source_sha256"]["src/rom.v"], "rom_source")
    if b'$readmemh("rom.txt", memory)' not in rom_source:
        raise MacroInspectError("rom_binding_mismatch", "src/rom.v")
    makefile = _pinned(scratch / "openroad.mk", PINS["openroad_mk"], "openroad_mk").decode()
    sdc_match = re.search(r"(?m)^export SDC_FILE\s*=\s*(\S+)\s*$", makefile)
    if not sdc_match:
        raise MacroInspectError("missing_sdc", "openroad.mk")
    sdc = Path(sdc_match.group(1))
    _pinned(sdc, PINS["sdc"], "sdc")
    if (f"export VERILOG_FILES_FILE = {scratch / 'rtl.f'}" not in makefile
            or "export DESIGN_NAME     = riscv" not in makefile
            or "export PLATFORM        = asap7" not in makefile
            or f"export VERILOG_INCLUDE_DIRS = {source_root / 'src'}" not in makefile
            or "export SYNTH_HDL_FRONTEND = slang" not in makefile):
        raise MacroInspectError("final_makefile_mismatch", "openroad.mk")
    top_source = _pinned(source_root / "src/ciscv.v",
                         handoff["source_sha256"]["src/ciscv.v"], "top_source")
    clock = macro_clock_binding(script, sdc.read_text(), top_source)
    if not clock["verified"]:
        raise MacroInspectError("unbound_clock", clock["reason"])
    required_script = (
        f'scratch={scratch}', f'source_root={source_root}',
        f'perf={run_script_path.parents[2] / "worktrees/phase2-macro"}',
        'image=rv-bench:cf84007',
        '-v "$source_root:$source_root:ro" -v "$scratch:$scratch:rw"',
        '-v "$perf:$perf:ro" -w "$scratch"',
        '-e ADDITIONAL_LEFS="$scratch/fakeram7_1024x8.lef"',
        '-e ADDITIONAL_LIBS="$scratch/fakeram7_1024x8.lib"',
        '-e RVB_MEM_MACROS=1 "$image"',
        '-e CLK_PORT=raw_clk',
        'make -j1 --file=/rv-bench/toolchain/openroad-flow-scripts/flow/Makefile',
        'DESIGN_CONFIG=openroad.mk check-yosys check-openroad synth',
        IMAGE_ID,
    )
    if any(fragment not in script for fragment in required_script):
        raise MacroInspectError("final_command_mismatch", str(run_script_path))
    return {
        "kind": "perf-asic-macro-inspection", "schema_version": "1.0.0",
        "status": "source_bound_unexecuted", "neutral_config_sha256": PINS["config"],
        "handoff_sha256": PINS["handoff"], "preflight_sha256": PINS["preflight"],
        "run_script_sha256": PINS["run_script"], "top": "riscv",
        "ordered_transform": transform,
        "final_filelist_sha256": handoff["filelist_sha256"],
        "rom_sha256": PINS["rom"], "wrapper_sha256": handoff["wrapper_sha256"],
        "views": {key: {"sha256": handoff[key + "_sha256"],
                         "path": handoff[key]}
                  for key in ("lef", "liberty")},
        "generator": {"source_sha256": PINS["generator_source"],
                      "shape_sha256": PINS["generator_shape"],
                      "revision": GENERATOR_REVISION, "id": handoff["generator_id"]},
        "planned_synthesis": {"image_id": IMAGE_ID, "source_mount": str(source_root),
                              "scratch_mount": str(scratch),
                              "perf_mount": str(run_script_path.parents[2] / "worktrees/phase2-macro"),
                              "makefile": ORFS_MAKEFILE,
                              "targets": ["check-yosys", "check-openroad", "synth"]},
        "clock_binding": clock,
        "limits": ["planned job not executed", "macro netlist and memory count unverified",
                   "functional equivalence unproved", "target time unit unverified"],
    }
