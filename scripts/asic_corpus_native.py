"""Finite native-Yosys frontend candidates for two audited ASIC cores."""

from __future__ import annotations

import hashlib
import json
from pathlib import Path


# Config SHA, upstream revision, ordered prepared-source digest, source count,
# include directories, exact assignment source and its prepared SHA-256.
_PINS = {
    "Stardusten_riscv": (
        "528fd7f053cf3865b492624e3d0a53163075597d4f0f81698ad93bc29ddeb36d",
        "b2c2582497f6c46e7d2c4b6fb0e3832385c0569d",
        "6ed671751e73cd802cf84c42f7aa3d067097c509a9f7b28f7e747a71d4a37556",
        12, [], "regfile.v",
        "122bfe88e445baefdecd40c0fdb54c095700c8a27283fa7ea4d60cbcd3a5bb12",
    ),
    "Evensgn_RISC-V-CPU": (
        "bbef6cd497ea6807a89f48e1056cb00f43c5959c4181b1597677a7310ba9711f",
        "bdd2d7c9e6a8954d6eae98a0b73f4c52ce2d2bbb",
        "8a3cb864197b470d467f09acc6f5741a97eb6b9f37ede66d31f0b4aa0c413fc1",
        13, ["src/cpu"], "src/cpu/cache.v",
        "2a65f9f4880fbc81db961b7cd890a4a738ed7d1277525e55d1466d5636bab3a1",
    ),
}

REVIEWED_NATIVE_KEYS = frozenset(_PINS)


def select_native_frontend_profile(
    row: dict, config: dict, source: Path, ordered_sources: list[dict],
) -> dict:
    """Return source-pinned native-reader inputs, never synthesis approval.

    A direct read/hierarchy probe passed with the named source lists. The
    caller must still exercise and classify the final ORFS synthesis result.
    """
    key = row.get("config_key")
    result = {
        "config_key": key,
        "profile_status": "unsupported",
        "reason": "unreviewed_native_frontend_input",
        "frontend": "native",
        "ordered_sources": ordered_sources,
        "native_files": [],
        "include_dirs": config.get("include_dirs") or [],
        "defines": config.get("defines") or [],
        "slang_args": [],
        "image_staging": [],
        "pins": {},
    }
    pins = _PINS.get(key)
    if pins is None:
        return result
    config_sha, revision, receipt_sha, count, includes, witness, witness_sha = pins
    result["pins"] = {
        "config_sha256": config_sha,
        "source_revision": revision,
        "ordered_source_receipt_sha256": receipt_sha,
        "assignment_source_sha256": witness_sha,
    }
    if (row.get("config_sha256") != config_sha
        or row.get("source_revision") != revision
        or row.get("top_module") != config.get("top_module")
        or config.get("name") != key
        or config.get("language_version") != "1800-2017"
        or config.get("include_dirs") != includes
        or config.get("extra_flags") != []
        or config.get("defines") not in (None, [])
        or config.get("synth_defines") not in (None, [])
        or config.get("synth_slang_args") not in (None, [])):
        result["reason"] = "pinned_native_input_mismatch"
        return result
    if (not isinstance(ordered_sources, list)
        or len(ordered_sources) != count
        or any(not isinstance(item, dict)
               or set(item) != {"path", "sha256"}
               or not isinstance(item["path"], str)
               or not isinstance(item["sha256"], str)
               for item in ordered_sources)):
        result["reason"] = "invalid_ordered_source_receipt"
        return result
    digest = hashlib.sha256(json.dumps(
        ordered_sources, sort_keys=True, separators=(",", ":")
    ).encode()).hexdigest()
    if digest != receipt_sha:
        result["reason"] = "pinned_native_input_mismatch"
        return result
    root = source.resolve()
    for item in ordered_sources:
        relative = Path(item["path"])
        path = source / relative
        if (relative.is_absolute() or ".." in relative.parts
            or path.is_symlink() or not path.is_file()
            or not path.resolve().is_relative_to(root)
            or hashlib.sha256(path.read_bytes()).hexdigest() != item["sha256"]):
            result["reason"] = "pinned_native_source_drift"
            return result
    assignment_source = source / witness
    if hashlib.sha256(assignment_source.read_bytes()).hexdigest() != witness_sha:
        result["reason"] = "pinned_native_assignment_source_mismatch"
        return result
    result["profile_status"] = "selected"
    result["reason"] = "source_pinned_native_read_hierarchy_only"
    result["native_files"] = [item["path"] for item in ordered_sources]
    return result
