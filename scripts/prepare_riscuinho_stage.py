"""Prepare the pinned RISCuinho ASIC and FPGA metrics source selections.

This qualification helper keeps the upstream generic program image out of the
checkout.  It stages one named example in an isolated output directory and
applies the reviewed RV-Bench patch there.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import shutil
import subprocess
from pathlib import Path


SOURCE_REVISION = "02ec99a8aae9d645face41c4d4e27f8529bf6f80"
CONFIG_SHA256 = "ba07b6317c5f4a4754468b7e5590960bdafeb36f8d199f4d2e2c7d48940672c3"
PATCH_SHA256 = "9367176813345ebb526e619dbdf2d828898bd995133bf41242cce1e957b820b7"
IMAGE_SHA256 = "c7ff45e21f28070996a627bb82b56897291866d1cdc32a1b419a46544cf99875"
FPGA_EXCLUDE = "src/ProgramMemory.v"


def digest(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def checked(path: Path, expected: str) -> None:
    if digest(path) != expected:
        raise ValueError(f"input hash changed: {path}")


def prepare(bench: Path, destination: Path) -> dict:
    bench = bench.resolve(strict=True)
    destination = destination.resolve()
    source = bench / "cores/RISCuinho"
    if destination == source or destination.is_relative_to(source):
        raise ValueError("destination must be outside the source checkout")
    config = bench / "config/cores/RISCuinho.json"
    patch = bench / "overlay/_repos/RISCuinho/patches/RISCuinho.patch"
    image = source / "memory/prog_32.addi.hex"
    checked(config, CONFIG_SHA256)
    checked(patch, PATCH_SHA256)
    checked(image, IMAGE_SHA256)
    revision = subprocess.check_output(
        ["git", "-C", str(source), "rev-parse", "HEAD"], text=True
    ).strip()
    if revision != SOURCE_REVISION:
        raise ValueError(f"source revision changed: {revision}")
    dirty = subprocess.check_output(
        ["git", "-C", str(source), "status", "--porcelain", "--", "src",
         "memory/prog_32.addi.hex"], text=True
    )
    if dirty:
        raise ValueError("selected source checkout has local changes")
    raw = json.loads(config.read_text(encoding="utf-8"))
    files = raw["files"]
    if (len(files) != 10 or len(set(files)) != 10
            or raw["top_module"] != "RISCuin"
            or raw["synth_fpga_metrics_exclude_files"] != [FPGA_EXCLUDE]
            or raw["synth_fpga_metrics_defines"] != ["SIMULATION"]):
        raise ValueError("RISCuinho stage selection changed")
    if destination.exists():
        raise FileExistsError(destination)
    destination.mkdir(parents=True)
    try:
        shutil.copytree(source / "src", destination / "src")
        subprocess.run(
            ["patch", "--batch", "--forward", "-p1", "-i", str(patch)],
            cwd=destination, check=True, capture_output=True, text=True,
        )
        # config.vh selects a different relative spelling under the two
        # synthesis frontends. Both resolve to this same checked example.
        image_paths = (destination / "memory/prog_32.hex",
                       destination / "src/memory/prog_32.hex")
        for target in image_paths:
            target.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(image, target)
            checked(target, IMAGE_SHA256)
        for entry in files:
            selected = (destination / entry).resolve(strict=True)
            if not selected.is_relative_to(destination.resolve()) or not selected.is_file():
                raise ValueError(f"invalid source: {entry}")
        metrics = [entry for entry in files if entry != FPGA_EXCLUDE]
        for name, selection in (("asic", files), ("fpga_metrics", metrics)):
            (destination / f"{name}.f").write_text(
                "\n".join(str(destination / entry) for entry in selection) + "\n",
                encoding="utf-8",
            )
        # The selected ASIC container mounts this directory at /work/prepared.
        (destination / "src/rtl.f").write_text(
            "\n".join("/work/prepared/" + entry for entry in files) + "\n",
            encoding="utf-8",
        )
        manifest = {
            "source_revision": revision,
            "config_sha256": CONFIG_SHA256,
            "patch_sha256": PATCH_SHA256,
            "program_image": {"source": "memory/prog_32.addi.hex",
                              "sha256": IMAGE_SHA256,
                              "staged": [str(path.relative_to(destination)) for path in image_paths]},
            "top": "RISCuin",
            "asic_container_filelist": "src/rtl.f",
            "asic_container_mount": "/work/prepared",
            "asic_container_filelist_sha256": digest(destination / "src/rtl.f"),
            "stages": {
                "asic": {"files": files, "defines": []},
                "fpga_metrics": {"files": metrics, "defines": ["SIMULATION"]},
            },
            "file_sha256": {entry: digest(destination / entry) for entry in files},
        }
        (destination / "manifest.json").write_text(
            json.dumps(manifest, indent=2) + "\n", encoding="utf-8"
        )
        return manifest
    except Exception:
        shutil.rmtree(destination)
        raise


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("bench", type=Path)
    parser.add_argument("destination", type=Path)
    args = parser.parse_args()
    print(json.dumps(prepare(args.bench, args.destination), indent=2))
