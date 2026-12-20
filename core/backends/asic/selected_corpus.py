"""Finite selected ASIC synthesis jobs for RISCuinho and e603 repair replay."""

from __future__ import annotations

import hashlib
import json
from pathlib import Path
from typing import Any, Mapping

from core.jobs.inputs import resolve_inputs
from core.jobs.runner import plan_job


CONFIG_ROOT = Path("/home/gabcro/Code/Processor_CI/processor_ci_discover/published/core-config/perf/v1")
SOURCE_ROOTS = {
    "riscuinho": Path("/home/gabcro/.cache/processorci-perf/mcp-riscuinho-source"),
    "e603_hbird": Path("/home/gabcro/.cache/processorci-perf/mcp-e603-source"),
}
CONFIG_SHA = {
    "riscuinho": "1125e5f30e044c4d9244c4d99967e5ca17260282a85d500e9f65076169575234",
    "e603_hbird": "4f33a1c645bee4c7ccfc5c0108891b77a7cc7a0703fb2f5f03ad86947eafc737",
}
RUNNER_SHA = "62b498abb01df8a03f1b5ec5e4e61123d852f323fc138cfa7fbc83d4ac59c041"
IMAGE_SHA = "c7ff45e21f28070996a627bb82b56897291866d1cdc32a1b419a46544cf99875"
VARIANTS = {
    "riscuinho_missing_image": (
        "riscuinho", "riscuinho_selected_asic.json",
        "07bb2168dc2de9cd67d2051a4b5105248b88217669f0c12f6fbd341958966efc",
        "6bccb1bda65e3bcaa2e0ed53af2f458c3e3189f2b1a4b39dff19c3633c560113"),
    "riscuinho_with_image": (
        "riscuinho", "riscuinho_selected_asic_image.json",
        "9b7f0db0510f2740886b47705f71ce37c7868b99705fe6e1835d93fcfc626223",
        "c8e77835f91926009bd820daf79b9d19fd8b093ed2eaa855e6e5d30c1eaca9a2"),
    "e603_hbird_low_limit": (
        "e603_hbird", "e603_hbird_selected_asic.json",
        "d4ba7b0ede96b6668bbd9ab8fb6f9a8e61a7ac0e57c591b2d136bdc913362e86",
        "7413c67d04edc03f6bb972db35526da37944f267cb927f4df3f82590e2f53ead"),
    "e603_hbird_reviewed_limit": (
        "e603_hbird", "e603_hbird_selected_asic.json",
        "d4ba7b0ede96b6668bbd9ab8fb6f9a8e61a7ac0e57c591b2d136bdc913362e86",
        "839803e894d7959a192d427d4120b08606f5b4d090f102bf3f7cd50165b546bc"),
}


def _pin(path: Path, digest: str) -> None:
    if path.is_symlink() or not path.is_file() or hashlib.sha256(path.read_bytes()).hexdigest() != digest:
        raise ValueError(f"changed selected input: {path}")


def build_catalog(repo: Path, state_root: Path, variant: str) -> dict[str, Any]:
    """Construct one operator-selected job without starting a tool."""
    if variant not in VARIANTS or not state_root.is_absolute():
        raise ValueError("unsupported selected variant")
    core, profile_name, profile_sha, manifest_sha = VARIANTS[variant]
    repo = repo.resolve(strict=True)
    profile = repo / "profiles/asic" / profile_name
    manifest_path = repo / "profiles/asic" / f"{variant}_selected_inputs.json"
    runner = repo / "scripts/run_selected_corpus_asic.py"
    config = (repo / "profiles/asic/riscuinho_selected_config.json" if core == "riscuinho"
              else CONFIG_ROOT / f"{core}.json")
    for path, digest in ((profile, profile_sha), (manifest_path, manifest_sha),
                         (runner, RUNNER_SHA), (config, CONFIG_SHA[core])):
        _pin(path, digest)
    manifest = json.loads(manifest_path.read_text())
    if (manifest["source_root"] != str(SOURCE_ROOTS[core])
            or manifest["perf_root"] != str(repo)):
        raise ValueError("selected roots changed")
    staged = [
        {"source_path": str(runner), "source_sha256": RUNNER_SHA,
         "scratch_path": "runner.py"},
        {"source_path": str(manifest_path), "source_sha256": manifest_sha,
         "scratch_path": "selected-inputs.json"},
    ]
    if variant == "riscuinho_with_image":
        image = repo / "profiles/asic/fixtures/riscuinho_prog_32.hex"
        _pin(image, IMAGE_SHA)
        staged.append({"source_path": str(image), "source_sha256": IMAGE_SHA,
                       "scratch_path": "memory/prog_32.hex"})
    top = manifest["top"]
    target_id = json.loads(profile.read_text())["target_id"]
    record = {
        "config": str(config), "target_profile": str(profile),
        "source_root": str(SOURCE_ROOTS[core]), "target_root": str(repo),
        "tool_path": "/usr/bin/python3.14",
        "argv": ["/usr/bin/python3.14", "{scratch}/runner.py"],
        "environment": {"PATH": "/usr/bin:/bin", "MAKEFLAGS": "-j1",
                        "OMP_NUM_THREADS": "1"},
        "asic_inspection_kind": "selected_corpus_synth",
        "selected_variant": variant,
        "memory_profile_digest": ("0" * 64 if core == "riscuinho" else manifest_sha),
        "staged_inputs": staged,
        "expected_outputs": [
            "rtl.f", "openroad.mk", "synth.log", "synth.time",
            f"reports/asap7/{top}/base/synth_check.txt",
            f"reports/asap7/{top}/base/synth_stat.txt",
            f"results/asap7/{top}/base/1_2_yosys.v",
        ], "expected_metrics": [],
    }
    return {"kind": "perf-phase1-catalog", "schema_version": "1.0.0",
            "state_root": str(state_root),
            "selections": {f"asic:{target_id}": record}}


def inspect_selected_plan(record: Mapping[str, Any], plan: Mapping[str, Any],
                          state_root: Path) -> dict[str, Any]:
    variant = record.get("selected_variant")
    if variant not in VARIANTS:
        raise ValueError("unreviewed corpus variant")
    repo = Path(record["target_root"])
    selected = next(iter(build_catalog(repo, state_root, variant)["selections"].values()))
    metadata = {"replay_of", "reviewed_change"}
    if {k: v for k, v in record.items() if k not in metadata} != selected:
        raise ValueError("selected catalog changed")
    inputs = resolve_inputs(selected["config"], selected["target_profile"], "asic",
                            source_root=selected["source_root"],
                            target_root=selected["target_root"])
    expected = plan_job(inputs, tool_path=Path(selected["tool_path"]),
                        argv=selected["argv"], environment=selected["environment"],
                        expected_outputs=selected["expected_outputs"],
                        expected_metrics=[],
                        memory_profile_digest=selected["memory_profile_digest"],
                        staged_inputs=selected["staged_inputs"], state_root=state_root)
    if dict(plan) != expected:
        raise ValueError("selected plan changed")
    return {"status": "supported", "asic_inspection_kind": "selected_corpus_synth",
            "plan_digest": expected["plan_digest"], "variant": variant,
            "scope": "synthesis_only", "top": inputs["effective_job"]["top"]}
