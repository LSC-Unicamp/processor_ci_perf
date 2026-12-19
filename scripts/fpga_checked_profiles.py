"""Byte-pinned FPGA corpus choices shared by the Yosys and Vivado replays."""

from __future__ import annotations

import hashlib
import json
import re
import shutil
from pathlib import Path


PROFILES = (Path(__file__).resolve().parents[1] / "profiles/fpga_metrics/"
            "checked_corpus_profiles.json")


def digest(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def load_profile(key: str, source: Path) -> dict:
    profile = json.loads(PROFILES.read_text()).get(key, {})
    for name, expected in profile.get("source_pins", {}).items():
        if digest(source / name) != expected:
            raise ValueError("checked_profile_source_changed:" + name)
    return profile


def profile_digest(profile: dict) -> str:
    return hashlib.sha256(json.dumps(profile, sort_keys=True,
                                     separators=(",", ":")).encode()).hexdigest()


def project_sources(profile: dict, source: Path, ordered: list[dict]) -> tuple[list[dict], dict[str, str]]:
    selected = list(ordered)
    additions = {}
    for name, expected in profile.get("exclude_sources", {}).items():
        item = next((item for item in selected if item["path"] == name), None)
        if item is None or item["sha256"] != expected or digest(source / name) != expected:
            raise ValueError("checked_profile_exclusion_changed:" + name)
        if any(Path(name).stem.lower() in
               (source / other["path"]).read_text(errors="replace").lower()
               for other in selected if other is not item):
            raise ValueError("checked_profile_exclusion_referenced:" + name)
        selected.remove(item)
    if profile.get("additional_sources"):
        before = profile["insert_before"]
        insertion = next((i for i, item in enumerate(selected) if item["path"] == before), None)
        if insertion is None:
            raise ValueError("checked_profile_insertion_point_changed")
        for name, expected in profile["additional_sources"].items():
            if any(item["path"] == name for item in selected) or digest(source / name) != expected:
                raise ValueError("checked_profile_addition_changed:" + name)
            additions[name] = profile["additional_library"]
        selected[insertion:insertion] = [
            {"path": name, "sha256": expected}
            for name, expected in profile["additional_sources"].items()
        ]
    return selected, additions


def stage_images(profile: dict, source: Path, output: Path) -> dict[str, str]:
    staged = {}
    for name, spec in profile.get("images", {}).items():
        if Path(name).name != name or digest(source / spec["source"]) != spec["sha256"]:
            raise ValueError("checked_profile_image_changed:" + name)
        shutil.copy2(source / spec["source"], output / name)
        staged[name] = spec["sha256"]
    return staged


def parameter_tokens(profile: dict, backend: str) -> list[str]:
    if backend not in {"yosys", "vivado"}:
        raise ValueError("unsupported_profile_backend")
    tokens = []
    for name, spec in profile.get("top_parameters", {}).items():
        if re.fullmatch(r"[A-Za-z_][A-Za-z0-9_]*", name) is None:
            raise ValueError("invalid_profile_parameter_name")
        if spec["type"] == "string" and isinstance(spec["value"], str):
            value = json.dumps(spec["value"]) if backend == "yosys" else spec["value"]
        elif spec["type"] == "integer" and type(spec["value"]) is int:
            value = str(spec["value"])
        else:
            raise ValueError("invalid_profile_parameter_type:" + name)
        tokens.append(f"{name}={value}")
    return tokens
