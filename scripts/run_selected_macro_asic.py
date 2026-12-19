#!/usr/bin/env python3
"""Run one reviewed riscv_fpga macro synthesis from Phase 1 private scratch.

All copied inputs and source files are checked before Docker is touched.
`--preflight-only` renders and verifies the exact private filelist/Make inputs.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import re
import shutil
import subprocess
import sys
from pathlib import Path


class SelectedMacroError(ValueError):
    pass


def _pinned(path: Path, expected: str, name: str) -> bytes:
    if (path.is_symlink() or not path.is_file()
            or re.fullmatch(r"[0-9a-f]{64}", expected) is None):
        raise SelectedMacroError(f"missing pinned {name}")
    raw = path.read_bytes()
    if hashlib.sha256(raw).hexdigest() != expected:
        raise SelectedMacroError(f"changed pinned {name}")
    return raw


def _source(root: Path, relative: str, expected: str) -> Path:
    if (not isinstance(relative, str) or not relative
            or Path(relative).is_absolute() or ".." in Path(relative).parts):
        raise SelectedMacroError("invalid source path")
    path = root / relative
    _pinned(path, expected, relative)
    if not path.resolve().is_relative_to(root.resolve()):
        raise SelectedMacroError("source escaped root")
    return path


def prepare(scratch: Path) -> dict[str, object]:
    """Verify staged assets and render deterministic private job inputs."""
    if not scratch.is_absolute() or scratch.is_symlink() or not scratch.is_dir():
        raise SelectedMacroError("invalid private scratch")
    manifest_path = scratch / "selected-inputs.json"
    if manifest_path.is_symlink() or not manifest_path.is_file():
        raise SelectedMacroError("missing selection manifest")
    manifest = json.loads(manifest_path.read_bytes())
    if (manifest.get("kind") != "perf-selected-riscv-fpga-macro-inputs"
            or manifest.get("schema_version") != "1.0.0"
            or manifest.get("top") != "riscv"
            or manifest.get("profile") != "area_estimation_only"
            or manifest.get("expected_instances") != 8):
        raise SelectedMacroError("unsupported macro selection")
    source_root = Path(manifest["source_root"])
    if not source_root.is_absolute() or source_root.is_symlink() or not source_root.is_dir():
        raise SelectedMacroError("missing prepared source")
    head = subprocess.check_output(["git", "-C", str(source_root), "rev-parse", "HEAD"],
                                   text=True, stderr=subprocess.DEVNULL, timeout=5).strip()
    if head != manifest["source_revision"]:
        raise SelectedMacroError("source revision changed")
    staged = manifest["staged"]
    required = {"wrapper", "mandelbrot", "candidate_patch", "lef", "liberty", "rom", "sdc", "make_template"}
    if set(staged) != required:
        raise SelectedMacroError("incomplete staged inputs")
    for role, item in staged.items():
        relative = item["scratch_path"]
        if Path(relative).is_absolute() or ".." in Path(relative).parts:
            raise SelectedMacroError("invalid staged path")
        _pinned(scratch / relative, item["sha256"], role)
    original = manifest["ordered_sources"]
    expected = ["src/spi.v", "src/peripherals.v", "src/rom.v", "src/ram.v",
                "src/memory_bus.v", "src/ciscv.v", "src/eeprom.v",
                "src/mandelbrot.v", "src/uart.v"]
    if [item["path"] for item in original] != expected:
        raise SelectedMacroError("source order changed")
    before = _source(source_root, "src/mandelbrot.v", original[7]["sha256"]).read_bytes()
    after = (scratch / staged["mandelbrot"]["scratch_path"]).read_bytes()
    patch = (scratch / staged["candidate_patch"]["scratch_path"]).read_bytes()
    old_token = b"          state = STATE_LAST;"
    new_token = b"          state <= STATE_LAST;"
    if (before.count(old_token) != 1 or after != before.replace(old_token, new_token)
            or b"-" + old_token + b"\n+" + new_token not in patch):
        raise SelectedMacroError("candidate differs from reviewed one-token patch")
    final = []
    for item in original:
        source = _source(source_root, item["path"], item["sha256"])
        replacement = ("wrapper" if item["path"] == "src/ram.v"
                       else "mandelbrot" if item["path"] == "src/mandelbrot.v" else None)
        final.append(str(scratch / staged[replacement]["scratch_path"])
                     if replacement else str(source))
    filelist = ("\n".join(final) + "\n").encode()
    template = (scratch / staged["make_template"]["scratch_path"]).read_text()
    old = manifest["template_paths"]
    replacement_paths = {
        old["source_root"]: str(source_root),
        old["filelist"]: str(scratch / "rtl.f"),
        old["lef"]: str(scratch / staged["lef"]["scratch_path"]),
        old["liberty"]: str(scratch / staged["liberty"]["scratch_path"]),
        old["sdc"]: str(scratch / staged["sdc"]["scratch_path"]),
    }
    for previous, current in replacement_paths.items():
        if template.count(previous) != 1:
            raise SelectedMacroError("Make template path mismatch")
        template = template.replace(previous, current)
    if any(previous in template for previous in replacement_paths):
        raise SelectedMacroError("stale Make template path")
    for name, raw in (("rtl.f", filelist), ("openroad.mk", template.encode())):
        destination = scratch / name
        if destination.is_symlink() or (destination.exists() and not destination.is_file()):
            raise SelectedMacroError(f"invalid generated {name}")
        if destination.exists() and destination.read_bytes() != raw:
            raise SelectedMacroError(f"changed generated {name}")
        if not destination.exists():
            destination.write_bytes(raw)
    return {"status": "prepared", "top": "riscv", "source_count": 9,
            "filelist_sha256": hashlib.sha256(filelist).hexdigest(),
            "make_sha256": hashlib.sha256(template.encode()).hexdigest(),
            "image_id": manifest["image_id"], "source_root": str(source_root),
            "scratch": str(scratch)}


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--preflight-only", action="store_true")
    args = parser.parse_args(argv)
    scratch = Path(__file__).resolve().parent
    try:
        ready = prepare(scratch)
        if args.preflight_only:
            print(json.dumps(ready, sort_keys=True))
            return 0
        manifest = json.loads((scratch / "selected-inputs.json").read_text())
        image = manifest["image_id"]
        current_image = subprocess.check_output(
            ["docker", "image", "inspect", image, "--format", "{{.Id}}"],
            text=True, timeout=15).strip()
        if current_image != image:
            raise SelectedMacroError("Docker image changed")
        mem_kib = int(next(line.split()[1] for line in Path("/proc/meminfo").read_text().splitlines()
                           if line.startswith("MemAvailable:")))
        if mem_kib < 12 * 1024 * 1024 or shutil.disk_usage(scratch).free < 4 * 1024**3:
            raise SelectedMacroError("resource gate not met")
        source_root = ready["source_root"]
        command = ["docker", "run", "--rm", "--cpus=2", "--memory=16g",
                   "-v", f"{source_root}:{source_root}:ro",
                   "-v", f"{scratch}:{scratch}:rw", "-w", str(scratch),
                   "-e", f"ADDITIONAL_LEFS={scratch / 'views/fakeram7_1024x8.lef'}",
                   "-e", f"ADDITIONAL_LIBS={scratch / 'views/fakeram7_1024x8.lib'}",
                   "-e", "CLK_PORT=raw_clk", "-e", "RVB_MEM_MACROS=1",
                   image, "/usr/bin/time", "-v", "-o", str(scratch / "synth.time"),
                   "timeout", "--signal=TERM", "--kill-after=10s", "540s",
                   "make", "-j1", "--file=/rv-bench/toolchain/openroad-flow-scripts/flow/Makefile",
                   "DESIGN_CONFIG=openroad.mk", "check-yosys", "check-openroad", "synth"]
        with (scratch / "synth.log").open("wb") as log:
            return subprocess.run(command, cwd=scratch, stdout=log,
                                  stderr=subprocess.STDOUT, check=False).returncode
    except (OSError, ValueError, subprocess.SubprocessError, KeyError, TypeError) as exc:
        print(f"selected macro job rejected: {exc}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
