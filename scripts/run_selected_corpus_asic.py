#!/usr/bin/env python3
"""Run a byte-pinned, synthesis-only ASIC job from private selected-job scratch."""

from __future__ import annotations

import hashlib
import json
import re
import shutil
import subprocess
import sys
from pathlib import Path


IMAGE = "sha256:7aebc8b99f99d4d516b79edb7d0d39d2b1cb1fb6db412712bb550a7e1d697e2c"


def _sha(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def prepare(scratch: Path) -> dict:
    manifest = json.loads((scratch / "selected-inputs.json").read_text())
    if (manifest.get("kind") != "perf-selected-corpus-asic"
            or manifest.get("core") not in {"RISCuinho", "e603_hbird"}
            or manifest.get("image_id") != IMAGE
            or manifest.get("memory_limit") not in {4096, 18432, 1048576}):
        raise ValueError("unreviewed selected job")
    source = Path(manifest["source_root"])
    if not source.is_absolute() or source.is_symlink() or not source.is_dir():
        raise ValueError("missing source root")
    revision = subprocess.check_output(
        ["git", "-C", str(source), "rev-parse", "HEAD"], text=True,
        timeout=5).strip()
    if revision != manifest["source_revision"]:
        raise ValueError("source revision changed")
    for item in manifest["sources"]:
        name = item["path"]
        if (not isinstance(name, str) or Path(name).is_absolute()
                or ".." in Path(name).parts):
            raise ValueError("invalid source path")
        path = source / name
        if (path.is_symlink() or not path.is_file() or not path.resolve().is_relative_to(source.resolve())
                or _sha(path) != item["sha256"]):
            raise ValueError(f"changed source {name}")
    for item in manifest["headers"]:
        path = source / item["path"]
        if path.is_symlink() or not path.is_file() or _sha(path) != item["sha256"]:
            raise ValueError("changed header")
    if manifest["core"] == "RISCuinho":
        if (manifest["top"] != "RISCuin" or manifest["memory_limit"] != 18432
                or manifest["include_dirs"] != ["src"] or len(manifest["sources"]) != 8):
            raise ValueError("changed RISCuinho selection")
    elif (manifest["top"] != "e603_core_rams"
          or manifest["memory_limit"] not in {4096, 1048576}
          or manifest["include_dirs"] != ["design/core", "design/soc", "design/tech"]
          or len(manifest["sources"]) != 7):
        raise ValueError("changed e603 selection")
    image = manifest.get("program_image")
    if image is not None:
        path = scratch / "memory/prog_32.hex"
        if (manifest["core"] != "RISCuinho" or path.is_symlink()
                or not path.is_file() or _sha(path) != image["sha256"]):
            raise ValueError("changed program image")
    files = "".join(f"/source/{item['path']}\n" for item in manifest["sources"])
    make = (
        f"export DESIGN_NICKNAME = {manifest['top']}\n"
        f"export DESIGN_NAME     = {manifest['top']}\n"
        "export PLATFORM        = asap7\n"
        "export SYNTH_HIERARCHICAL ?= True\n"
        "export SYNTH_MINIMUM_KEEP_SIZE ?= 10\n"
        f"export VERILOG_INCLUDE_DIRS = {' '.join('/source/' + p for p in manifest['include_dirs'])}\n"
        "export VERILOG_FILES_FILE = /work/rtl.f\n"
        "export VERILOG_FILES =\n"
        "export SDC_FILE = /perf/constraints/openroad.sdc\n"
        f"export SYNTH_SLANG_ARGS = {'-D SYNTHESIS ' if manifest['core'] == 'e603_hbird' else ''} -F $(VERILOG_FILES_FILE)\n"
        "export ABC_AREA = 1\nexport CORE_MARGIN = 2\n"
        "export MACRO_PLACE_HALO = 3 3\nexport CORE_UTILIZATION = 5\n"
        "export PLACE_DENSITY = 0.1\nexport SYNTH_HDL_FRONTEND = slang\n"
        f"export SYNTH_MEMORY_MAX_BITS ?= {manifest['memory_limit']}\n"
        "export TNS_END_PERCENT = 100\n"
    )
    for name, content in (("rtl.f", files), ("openroad.mk", make)):
        path = scratch / name
        if path.is_symlink() or path.exists() and path.read_text() != content:
            raise ValueError(f"changed generated {name}")
        path.write_text(content)
    return manifest


def main() -> int:
    scratch = Path(__file__).resolve().parent
    try:
        manifest = prepare(scratch)
        if len(sys.argv) == 2 and sys.argv[1] == "--preflight-only":
            return 0
        if len(sys.argv) != 1:
            raise ValueError("unsupported arguments")
        current = subprocess.check_output(
            ["docker", "image", "inspect", IMAGE, "--format", "{{.Id}}"],
            text=True, timeout=15).strip()
        if current != IMAGE:
            raise ValueError("image changed")
        available = int(next(x.split()[1] for x in Path("/proc/meminfo").read_text().splitlines()
                             if x.startswith("MemAvailable:")))
        if available < 12 * 1024 * 1024 or shutil.disk_usage(scratch).free < 4 * 1024**3:
            raise ValueError("resource gate")
        cmd = ["docker", "run", "--rm", "--cpus=2", "--memory=16g",
               "--mount", f"type=bind,source={scratch},target=/work",
               "--mount", f"type=bind,source={manifest['source_root']},target=/source,readonly",
               "--mount", f"type=bind,source={manifest['perf_root']},target=/perf,readonly"]
        if manifest.get("program_image") is not None:
            cmd += ["--mount", f"type=bind,source={scratch / 'memory'},target=/memory,readonly"]
        cmd += ["--workdir", "/work", "--env", f"CLK_PORT={manifest['clock_port']}",
                "--env", "MAKEFLAGS=-j1", IMAGE, "/usr/bin/time", "-v", "-o", "/work/synth.time",
                "timeout", "--signal=TERM", "--kill-after=10s", str(manifest["timeout_seconds"]),
                "make", "-j1", "--file=/rv-bench/toolchain/openroad-flow-scripts/flow/Makefile",
                "DESIGN_CONFIG=/work/openroad.mk", "check-yosys", "check-openroad", "synth"]
        with (scratch / "synth.log").open("wb") as log:
            return subprocess.run(cmd, stdout=log, stderr=subprocess.STDOUT,
                                  check=False).returncode
    except (OSError, ValueError, KeyError, TypeError, subprocess.SubprocessError) as exc:
        print(f"selected ASIC job rejected: {exc}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
