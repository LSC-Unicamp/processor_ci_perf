"""Build exact catalogs for the selected macro area job and LEF repair probe.

The catalog is operator-owned and generated source-only. Its command runs the
reviewed Python runner copied to private scratch; clients cannot supply argv.
"""

from __future__ import annotations

import hashlib
import json
from pathlib import Path
from typing import Any, Mapping

from core.jobs.inputs import resolve_inputs
from core.jobs.runner import plan_job


SELECTED_CONFIG = Path(
    "/home/gabcro/Code/Processor_CI/processor_ci_discover/published/core-config/perf/v1/riscv_fpga.json")
CONFIG_SHA = "02e71d4b2c460b7208ae87ef3f0eba963819ef39648b41881a91225ba04df98d"
TARGET_ID = "riscv-fpga-asap7-area"
MANIFEST_SHA = "4d6799998f48c511b1d8cd5ab93674831124f13da874d4f9890de0edc4823c95"
MISSING_LEF_MANIFEST_SHA = "42c7160cdb37b2fe9974139ad05b6314319ed792fe5d04fd3e1bcd0d3b6e4189"
MISSING_LEF_SHA = "2f5cff5805ee93a0aa7566725243b6039ba93b57c493fa216f90bbe884073583"
RUNNER_SHA = "679bcde435712e593c9ed75a1416f8ff35841e5f3ab05076e5cf72d1156df058"
PROFILE_SHA = "b1263abea7a3beba6e3f9e1fd8645259092ad55fcb9e2b87ab2fe1defd979b77"
INVENTORY = Path(
    "/home/gabcro/.cache/processorci-perf/macro-riscv-neutral/handoff-clocked-candidate/inventory.json")
INVENTORY_SHA = "dd9ee71d2335be4527f3121c9ee8dc8749986427625fbda2beb2aecc978c5ded"


class MacroPlanError(ValueError):
    pass


def _pin(path: Path, expected: str, label: str) -> None:
    if (not path.is_absolute() or path.is_symlink() or not path.is_file()
            or hashlib.sha256(path.read_bytes()).hexdigest() != expected):
        raise MacroPlanError(f"changed {label}")


def build_selected_catalog(repo_root: Path, state_root: Path) -> dict[str, Any]:
    """Return a Phase 1 selection, without creating state or launching HDL."""
    repo = repo_root.resolve(strict=True)
    if not repo.is_dir() or not state_root.is_absolute():
        raise MacroPlanError("invalid catalog roots")
    profile = repo / "profiles/asic/riscv_fpga_asap7_macro_area.json"
    manifest_file = repo / "profiles/asic/riscv_fpga_macro_area_inputs.json"
    runner = repo / "scripts/run_selected_macro_asic.py"
    for path, digest, label in ((SELECTED_CONFIG, CONFIG_SHA, "neutral config"),
                                (profile, PROFILE_SHA, "target profile"),
                                (manifest_file, MANIFEST_SHA, "macro manifest"),
                                (runner, RUNNER_SHA, "macro runner")):
        _pin(path, digest, label)
    manifest = json.loads(manifest_file.read_text())
    source = Path(manifest["source_root"])
    staged = [{"source_path": str(runner), "source_sha256": RUNNER_SHA,
               "scratch_path": "runner.py"},
              {"source_path": str(manifest_file), "source_sha256": MANIFEST_SHA,
               "scratch_path": "selected-inputs.json"}]
    for item in manifest["staged"].values():
        entry = {"source_path": item["source_path"],
                 "source_sha256": item["sha256"], "scratch_path": item["scratch_path"]}
        _pin(Path(entry["source_path"]), entry["source_sha256"], entry["scratch_path"])
        staged.append(entry)
    _pin(INVENTORY, INVENTORY_SHA, "macro inventory")
    staged.append({"source_path": str(INVENTORY), "source_sha256": INVENTORY_SHA,
                   "scratch_path": "review/inventory.json"})
    if (manifest.get("profile") != "area_estimation_only"
            or manifest.get("top") != "riscv" or len(manifest.get("ordered_sources", [])) != 9
            or len(staged) != 11
            or source != Path("/home/gabcro/.cache/processorci-perf/macro-riscv-neutral/source")):
        raise MacroPlanError("unreviewed macro selection")
    return {"kind": "perf-phase1-catalog", "schema_version": "1.0.0",
            "state_root": str(state_root),
            "selections": {f"asic:{TARGET_ID}": {
                "config": str(SELECTED_CONFIG), "target_profile": str(profile),
                "source_root": str(source), "target_root": str(repo),
                "tool_path": "/usr/bin/python3.14",
                "argv": ["/usr/bin/python3.14", "{scratch}/runner.py"],
                "environment": {"PATH": "/usr/bin:/bin", "MAKEFLAGS": "-j1",
                                "OMP_NUM_THREADS": "1"},
                "memory_profile_digest": MANIFEST_SHA,
                "asic_inspection_kind": "selected_macro_area",
                "staged_inputs": staged,
                "expected_outputs": [
                    "rtl.f", "openroad.mk", "synth.log", "synth.time",
                    "reports/asap7/riscv/base/synth_stat.txt",
                    "reports/asap7/riscv/base/synth_check.txt",
                    "logs/asap7/riscv/base/1_synth.log",
                    "results/asap7/riscv/base/1_synth.odb",
                    "results/asap7/riscv/base/1_2_yosys.v",
                    "results/asap7/riscv/base/mem.json",
                ], "expected_metrics": []}}}


def build_missing_lef_catalog(repo_root: Path, state_root: Path) -> dict[str, Any]:
    """Select the same source and target with one deliberately absent LEF master."""
    catalog = build_selected_catalog(repo_root, state_root)
    repo = repo_root.resolve(strict=True)
    original = json.loads((repo / "profiles/asic/riscv_fpga_macro_area_inputs.json").read_text())
    missing_path = repo / "profiles/asic/riscv_fpga_macro_missing_lef_inputs.json"
    lef_path = repo / "profiles/asic/fixtures/fakeram7_no_master.lef"
    _pin(missing_path, MISSING_LEF_MANIFEST_SHA, "missing-master manifest")
    _pin(lef_path, MISSING_LEF_SHA, "missing-master LEF")
    missing = json.loads(missing_path.read_text())
    lef = {"scratch_path": "views/fakeram7_1024x8.lef",
           "source_path": str(lef_path), "sha256": MISSING_LEF_SHA}
    if missing != {**original, "staged": {**original["staged"], "lef": lef}}:
        raise MacroPlanError("missing-master manifest changed outside LEF")
    record = catalog["selections"][f"asic:{TARGET_ID}"]
    record["memory_profile_digest"] = MISSING_LEF_MANIFEST_SHA
    for item in record["staged_inputs"]:
        if item["scratch_path"] == "selected-inputs.json":
            item.update(source_path=str(missing_path), source_sha256=MISSING_LEF_MANIFEST_SHA)
        elif item["scratch_path"] == lef["scratch_path"]:
            item.update(source_path=str(lef_path), source_sha256=MISSING_LEF_SHA)
    return catalog


def inspect_selected_macro_plan(record: Mapping[str, Any], plan: Mapping[str, Any],
                                state_root: Path) -> dict[str, Any]:
    """Admit only the exact selected plan for a shared ASIC service route."""
    if (not isinstance(record, Mapping) or not isinstance(plan, Mapping)
            or record.get("asic_inspection_kind") != "selected_macro_area"):
        raise MacroPlanError("not a selected macro plan")
    repo = Path(record.get("target_root", ""))
    digest = record.get("memory_profile_digest")
    if digest == MANIFEST_SHA:
        catalog = build_selected_catalog(repo, state_root)
    elif digest == MISSING_LEF_MANIFEST_SHA:
        catalog = build_missing_lef_catalog(repo, state_root)
    else:
        raise MacroPlanError("unreviewed macro memory selection")
    selected = catalog["selections"][f"asic:{TARGET_ID}"]
    replay_metadata = {"replay_of", "reviewed_change"}
    if set(record) - set(selected) - replay_metadata or {
            key: value for key, value in record.items() if key not in replay_metadata} != selected:
        raise MacroPlanError("macro catalog record changed")
    inputs = resolve_inputs(selected["config"], selected["target_profile"], "asic",
                            source_root=selected["source_root"],
                            target_root=selected["target_root"])
    expected = plan_job(inputs, tool_path=Path(selected["tool_path"]),
                        argv=selected["argv"], environment=selected["environment"],
                        expected_outputs=selected["expected_outputs"],
                        expected_metrics=selected["expected_metrics"],
                        memory_profile_digest=selected["memory_profile_digest"],
                        staged_inputs=selected["staged_inputs"], state_root=state_root)
    if dict(plan) != expected:
        raise MacroPlanError("macro job plan changed")
    return {"status": "supported", "asic_inspection_kind": "selected_macro_area",
            "target_id": TARGET_ID, "plan_digest": expected["plan_digest"],
            "manifest_digest": digest, "profile": "area_estimation_only",
            "clock": expected["clock"], "limits": expected["limits"]}
