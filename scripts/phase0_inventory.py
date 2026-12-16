#!/usr/bin/env python3
"""Inventory one pinned RV-Bench release selection without running tools.

This is a read-only Phase 0 input audit. Field presence does not establish
synthesis readiness, source closure, or an executed Perf final job.
"""

from __future__ import annotations

import argparse
from collections import Counter
import hashlib
import json
from pathlib import Path
import re
import subprocess
import sys


DEFAULT_REVISION = "bc479527debe00bee704f16a86b2ae739114adad"
DEFAULT_SELECTION = "config/release-selection-v1.3.json"
FIELDS = (
    "files",
    "sim_files",
    "include_dirs",
    "source_files",
    "pre_script",
    "parameters",
    "defines",
    "synth_fpga_metrics_exclude_files",
    "synth_fpga_metrics_defines",
    "synth_memory_images",
    "synth_fpga_latches",
    "synth_hardware_frontend",
    "synth_fpga_slang_args",
    "synth_fpga_slang_multi_unit",
    "synth_fpga_slang_top_interface_ports",
    "synth_slang_args",
    "work_library",
    "two_memory",
)
KEY_RE = re.compile(r"^[A-Za-z0-9_.+-]+$")


def git_blob(repo: Path, revision: str, path: str) -> bytes:
    if path.startswith("/") or ".." in Path(path).parts:
        raise ValueError(f"invalid repository path: {path!r}")
    return subprocess.check_output(
        ["git", "-C", str(repo), "show", f"{revision}:{path}"],
        stderr=subprocess.PIPE,
    )


def sha256(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def inventory(repo: Path, revision: str, selection_path: str) -> dict:
    selection_bytes = git_blob(repo, revision, selection_path)
    selection = json.loads(selection_bytes)
    keys = selection["config_keys"]
    if not isinstance(keys, list) or len(keys) != len(set(keys)):
        raise ValueError("release selection must contain unique keys")
    if not all(isinstance(key, str) and KEY_RE.fullmatch(key) for key in keys):
        raise ValueError("release selection contains an invalid config key")

    rows = []
    presence: Counter[str] = Counter()
    nonempty: Counter[str] = Counter()
    sim_relationship: Counter[str] = Counter()
    two_memory: Counter[str] = Counter()
    file_entry_types: Counter[str] = Counter()
    unresolved: dict[str, list[str]] = {
        "different_sim_files": [],
        "metrics_exclusion": [],
        "metrics_defines": [],
        "memory_images": [],
        "generated_or_authored_sources": [],
        "vhdl_libraries": [],
        "synthesis_frontend_options": [],
    }
    for key in keys:
        config_path = f"config/cores/{key}.json"
        config_bytes = git_blob(repo, revision, config_path)
        config = json.loads(config_bytes)
        if not isinstance(config.get("files"), list) or not config["files"]:
            raise ValueError(f"{key}: files is missing or empty")
        for entry in config["files"]:
            if isinstance(entry, str):
                file_entry_types["path"] += 1
            elif (
                isinstance(entry, dict)
                and isinstance(entry.get("file"), str)
                and isinstance(entry.get("library"), str)
            ):
                file_entry_types["vhdl_library_entry"] += 1
            else:
                raise ValueError(f"{key}: unsupported files entry {entry!r}")

        present = [field for field in FIELDS if field in config]
        presence.update(present)
        nonempty.update(field for field in present if bool(config[field]))
        if "sim_files" not in config:
            sim_relationship["absent"] += 1
        elif config["sim_files"] == config["files"]:
            sim_relationship["equal"] += 1
        else:
            sim_relationship["different"] += 1
            unresolved["different_sim_files"].append(key)
        if config.get("synth_fpga_metrics_exclude_files"):
            unresolved["metrics_exclusion"].append(key)
        if config.get("synth_fpga_metrics_defines"):
            unresolved["metrics_defines"].append(key)
        if config.get("synth_memory_images"):
            unresolved["memory_images"].append(key)
        if config.get("pre_script") or config.get("source_files"):
            unresolved["generated_or_authored_sources"].append(key)
        if config.get("work_library") or any(
            isinstance(entry, dict) and entry.get("library") for entry in config["files"]
        ):
            unresolved["vhdl_libraries"].append(key)
        if any(config.get(field) for field in (
            "synth_slang_args", "synth_fpga_slang_args", "synth_fpga_latches",
            "synth_fpga_slang_multi_unit", "synth_fpga_slang_top_interface_ports",
            "synth_hardware_frontend",
        )):
            unresolved["synthesis_frontend_options"].append(key)
        if "two_memory" not in config:
            two_memory["absent"] += 1
        elif config["two_memory"] is True:
            two_memory["true"] += 1
        elif config["two_memory"] is False:
            two_memory["false"] += 1
        else:
            two_memory["invalid"] += 1

        rows.append(
            {
                "key": key,
                "config_path": config_path,
                "config_sha256": sha256(config_bytes),
                "top_module": config.get("top_module"),
                "files_count": len(config["files"]),
                "sim_files_count": (
                    len(config["sim_files"]) if "sim_files" in config else None
                ),
                "present_fields": present,
                "two_memory": config.get("two_memory"),
            }
        )

    return {
        "kind": "perf-phase0-release-inventory/v1",
        "revision": revision,
        "selection_path": selection_path,
        "selection_sha256": sha256(selection_bytes),
        "selected_count": len(keys),
        "field_presence": dict(sorted(presence.items())),
        "field_nonempty": dict(sorted(nonempty.items())),
        "sim_files_relationship": dict(sorted(sim_relationship.items())),
        "two_memory_values": dict(sorted(two_memory.items())),
        "file_entry_types": dict(sorted(file_entry_types.items())),
        "unresolved_entries": unresolved,
        "configs": rows,
    }


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--repo", type=Path, required=True)
    parser.add_argument("--revision", default=DEFAULT_REVISION)
    parser.add_argument("--selection", default=DEFAULT_SELECTION)
    args = parser.parse_args()
    result = inventory(args.repo, args.revision, args.selection)
    json.dump(result, sys.stdout, sort_keys=True, indent=2)
    sys.stdout.write("\n")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
