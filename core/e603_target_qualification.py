"""Verify the pinned e603 ORFS/asap7 synthesis result without rerunning it.

This is an exact saved-job qualification, not a timing or functional result.
"""

from __future__ import annotations

import hashlib
import json
import re
import subprocess
import tarfile
from pathlib import Path
from typing import Any, Mapping


class E603TargetError(ValueError):
    def __init__(self, code: str, detail: str = ""):
        self.code = code
        super().__init__(f"{code}: {detail}")


def _sha(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for block in iter(lambda: stream.read(4 * 1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def _json(path: Path) -> dict[str, Any]:
    try:
        value = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, UnicodeDecodeError, ValueError) as exc:
        raise E603TargetError("invalid_evidence_json", path.name) from exc
    if not isinstance(value, dict):
        raise E603TargetError("invalid_evidence_json", path.name)
    return value


def _source(root: Path, name: str) -> Path:
    if not isinstance(name, str) or not re.fullmatch(r"[A-Za-z0-9_./+-]+", name):
        raise E603TargetError("invalid_source_path", str(name))
    path = (root / name).resolve(strict=True)
    if not path.is_relative_to(root) or not path.is_file():
        raise E603TargetError("source_outside_root", name)
    return path


def _archive(artifacts: Path, stem: str) -> tuple[dict[str, bytes], str]:
    archive = artifacts / (stem + ".tar.gz")
    manifest = _json(artifacts / (stem + "_manifest.json"))
    if manifest.get("archive_sha256") != _sha(archive):
        raise E603TargetError("archive_hash_mismatch", stem)
    expected = manifest.get("files")
    if not isinstance(expected, dict):
        raise E603TargetError("invalid_archive_manifest", stem)
    result: dict[str, bytes] = {}
    with tarfile.open(archive, "r:gz") as saved:
        members = saved.getmembers()
        if len(members) != len(expected) or {item.name for item in members} != set(expected):
            raise E603TargetError("archive_members_changed", stem)
        for item in members:
            if not item.isfile() or item.size > 16 * 1024 * 1024:
                raise E603TargetError("archive_member_unsupported", item.name)
            entry = expected[item.name]
            if not isinstance(entry, dict) or item.size != entry.get("bytes"):
                raise E603TargetError("archive_member_size", item.name)
            stream = saved.extractfile(item)
            if stream is None:
                raise E603TargetError("archive_member_missing", item.name)
            content = stream.read()
            if hashlib.sha256(content).hexdigest() != entry.get("sha256"):
                raise E603TargetError("archive_member_hash", item.name)
            result[item.name] = content
    return result, manifest["archive_sha256"]


def _cache_file(receipt: Mapping[str, Any], key: str) -> dict[str, Any]:
    record = receipt.get("files", {}).get(key)
    if not isinstance(record, dict) or not isinstance(record.get("path"), str):
        raise E603TargetError("missing_cache_record", key)
    path = Path(record["path"])
    if not path.is_file() or path.stat().st_size != record.get("bytes"):
        raise E603TargetError("cache_size_mismatch", key)
    if _sha(path) != record.get("sha256"):
        raise E603TargetError("cache_hash_mismatch", key)
    return {"bytes": record["bytes"], "sha256": record["sha256"]}


def _warning_cells_in_mapped(path: Path, names: list[str]) -> list[str]:
    pattern = re.compile(b"|".join(re.escape(name.encode("ascii")) for name in names))
    found: set[str] = set()
    tail = b""
    with path.open("rb") as stream:
        for block in iter(lambda: stream.read(4 * 1024 * 1024), b""):
            for match in pattern.finditer(tail + block):
                found.add(match.group().decode("ascii"))
            tail = block[-128:]
    return sorted(found)


def qualify_e603_asic_target(
    proof: Mapping[str, Any], *, source_root: Path, artifacts: Path,
    verify_large_outputs: bool = True,
) -> dict[str, Any]:
    """Check exact saved source, target and mapped-synthesis evidence.

    Large mapped outputs are required for a positive qualification. Set
    ``verify_large_outputs=False`` only for a read-only archive preflight;
    that outcome is explicitly unqualified.
    """
    root = source_root.resolve(strict=True)
    artifacts = artifacts.resolve(strict=True)
    final_path = artifacts / "e603_final_asic_compile_input_review.json"
    corrected_path = artifacts / "e603_corrected_asic_synth.json"
    floorplan_path = artifacts / "e603_corrected_asic_floorplan.json"
    final, corrected, floorplan = _json(final_path), _json(corrected_path), _json(floorplan_path)
    saved, archive_sha = _archive(artifacts, "e603_corrected_asic_synth")
    floor_saved, floor_archive_sha = _archive(artifacts, "e603_corrected_asic_floorplan")
    ordered = corrected.get("source_files")
    pins = corrected.get("source_sha256")
    if (not isinstance(ordered, list) or len(ordered) != 8
            or len(set(ordered)) != len(ordered)
            or not isinstance(pins, dict) or set(pins) != set(ordered)
            or final.get("source_files") != ordered
            or final.get("source_sha256") != pins
            or corrected.get("source_revision") != final.get("source_revision")
            or corrected.get("source_revision") != proof.get("source_revision")
            or corrected.get("top") != final.get("top")
            or corrected.get("top") != proof.get("top")
            or proof.get("kind") != "perf-e603-exact-asic-delta-proof"
            or proof.get("schema_version") != "1.0.0"
            or proof.get("status") != "active_core_ram_proven_target_library_membership_pinned"
            or proof.get("source_root") != str(root)
            or proof.get("ordered_asic_sources") != ordered
            or proof.get("source_sha256") != pins
            or proof.get("consumed_header_sha256") != final.get("consumed_header_sha256")
            or proof.get("stage_defines") != ["SYNTHESIS"]
            or proof.get("final_job_filelist_sha256") != corrected.get("unchanged_filelist_sha256")
            or not isinstance(proof.get("delta"), Mapping)
            or proof["delta"].get("relative_to") != "selected_fpga_metrics_graph"
            or proof["delta"].get("asic_only_core_source") != ["design/tech/e603_gnrl_tech_ram.v"]
            or proof["delta"].get("target_library") != ["syn/techlib/library/std_lvt/verilog/std_lvt.v"]
            or proof["delta"].get("library_binding") != "not_active_under_selected_defines"
            or proof.get("neutral_stage_patch") != "not_derived_without_lint_backed_discover_base"
            or proof.get("archived_receipt_sha256", {}).get("first_final_asic_job") != _sha(final_path)
            or proof.get("archived_receipt_sha256", {}).get("corrected_asic_synthesis") != _sha(corrected_path)
            or proof.get("active_ram_binding", {}).get("ram_instance_count") != 18
            or proof.get("active_ram_binding", {}).get("memory_declaration_count") != 18
            or proof.get("active_ram_binding", {}).get("reachable_blackbox_count") != 0
            or proof.get("active_ram_binding", {}).get("clock_port") != "core_clk_aon"
            or proof.get("frontend", {}).get("exit_code") != 0
            or len(proof.get("unresolved_frontend_warnings", [])) != 10):
        raise E603TargetError("proof_or_job_mismatch")
    if (corrected.get("kind") != "e603-corrected-asic-synthesis"
            or corrected.get("outcome") != "synthesis_passed"
            or corrected.get("outer_exit_code") != 0
            or corrected.get("yosys_check_problems") != 0
            or corrected.get("image_id") != final.get("orfs_job", {}).get("image_id")
            or corrected.get("unchanged_filelist_sha256") != final.get("orfs_job", {}).get("source_filelist_sha256")
            or final.get("orfs_job", {}).get("platform") != "asap7"
            or final.get("orfs_job", {}).get("extra_top_parameters") != []
            or final.get("orfs_job", {}).get("additional_core_libraries") != []
            or corrected.get("original_technology_sha256") != pins["syn/techlib/library/std_lvt/verilog/std_lvt.v"]):
        raise E603TargetError("invalid_synthesis_receipt")
    for name in ordered:
        if _sha(_source(root, name)) != pins[name]:
            raise E603TargetError("selected_source_changed", name)
    header = final["consumed_header_sha256"]
    if set(header) != {"design/core/global.v"} or _sha(_source(root, "design/core/global.v")) != header["design/core/global.v"]:
        raise E603TargetError("consumed_header_changed")
    expected_lines = ["/work/prepared/" + name for name in ordered]
    if saved["rtl.f"].decode("utf-8").splitlines() != expected_lines:
        raise E603TargetError("final_filelist_mismatch")
    if hashlib.sha256(saved["rtl.f"]).hexdigest() != corrected["unchanged_filelist_sha256"]:
        raise E603TargetError("final_filelist_hash_mismatch")
    make = saved["openroad.mk"].decode("utf-8")
    if ("export DESIGN_NAME     = e603_core_rams" not in make
            or "export PLATFORM        = asap7" not in make
            or "export SYNTH_HDL_FRONTEND = slang" not in make
            or "export SYNTH_MEMORY_MAX_BITS ?= 1048576" not in make
            or "export SYNTH_SLANG_ARGS =   -F $(VERILOG_FILES_FILE)" not in make
            or "export SDC_FILE      = /perf/constraints/openroad.sdc" not in make
            or any(f"/work/prepared/{directory}" not in make for directory in
                   ("design/core", "design/tech", "design/soc"))
            or final.get("orfs_job", {}).get("defines") != ["SYNTHESIS"]
            or final.get("orfs_job", {}).get("include_dirs") != [
                "/work/prepared/design/core", "/work/prepared/design/tech",
                "/work/prepared/design/soc"]
            or final.get("orfs_job", {}).get("dependency_replay_headers") != [
                "../design/core/global.v"]
            or final.get("orfs_job", {}).get("read_slang_args_reconstructed") != [
                "-D", "SYNTHESIS", "--keep-hierarchy", "--compat=vcs",
                "--ignore-assertions", "--top", "e603_core_rams",
                "-I/work/prepared/design/core", "-I/work/prepared/design/tech",
                "-I/work/prepared/design/soc",
                "/rv-bench/toolchain/openroad-flow-scripts/flow/platforms/asap7/yoSys/cells_clkgate_R.v",
                "-F", "/work/prepared/src/rtl.f"]):
        raise E603TargetError("target_make_config_mismatch")
    command = corrected.get("command")
    if (not isinstance(command, list) or command[:2] != ["timeout", "900"]
            or "--memory=20g" not in command or "--memory-swap=40g" not in command
            or "NUM_CORES=1" not in command or "CLK_PORT=core_clk_aon" not in command
            or command[-4:] != ["DESIGN_CONFIG=openroad.mk", "check-yosys", "check-openroad", "synth"]):
        raise E603TargetError("target_command_mismatch")
    try:
        inspected = subprocess.run(
            ["docker", "image", "inspect", "rv-bench:cf84007", "--format", "{{.Id}}"],
            capture_output=True, text=True, timeout=10, check=True)
        if inspected.stdout.strip() != corrected["image_id"]:
            raise E603TargetError("target_image_changed")
        asset = final["orfs_job"]["target_clockgate_source"]
        hashed = subprocess.run(
            ["docker", "run", "--rm", "--network=none", "--read-only",
             "--entrypoint", "sha256sum", "rv-bench:cf84007", asset],
            capture_output=True, text=True, timeout=15, check=True)
    except (OSError, subprocess.CalledProcessError, subprocess.TimeoutExpired) as exc:
        raise E603TargetError("target_asset_unavailable") from exc
    if hashed.stdout.split(maxsplit=1)[0] != final["orfs_job"]["target_clockgate_sha256"]:
        raise E603TargetError("target_clockgate_changed")
    sdc = saved["1_synth.sdc"].decode("utf-8")
    clock = re.search(r"create_clock -name main_clk -period 10\.0000 \[get_ports \{core_clk_aon\}\]", sdc)
    if not clock or corrected.get("clock_sdc_port") != "core_clk_aon":
        raise E603TargetError("synthesis_clock_unbound")
    canonical = saved["1_1_yosys_canonicalize.log"].decode("utf-8", "replace")
    if ("Executing SLANG frontend." not in canonical
            or "-Wshift-count-overflow" not in canonical
            or "Warnings: 1 unique messages, 10 total" not in canonical):
        raise E603TargetError("canonicalize_evidence_mismatch")
    check = saved["synth_check.txt"].decode("utf-8", "replace")
    stats = saved["synth_stat.txt"].decode("utf-8", "replace")
    area = re.search(r"Chip area for top module '\\e603_core_rams':\s*([0-9.]+)", stats)
    dff = re.search(r"(?m)^\s*(563268)\s+[0-9.E+]+\s+DFFHQx4_ASAP7_75t_R$", stats)
    async_dff = re.search(r"(?m)^\s*(34528)\s+[0-9.E+]+\s+DFFASRHQNx1_ASAP7_75t_R$", stats)
    if (not check.rstrip().endswith("Found and reported 0 problems.")
            or not area or float(area.group(1)) <= 0 or not dff or not async_dff
            or not re.search(r"(?m)^\s*-\s+-\s+memory bits$", stats)
            or re.search(r"(?i)\b(sram|fake_ram)\b", stats)):
        raise E603TargetError("mapped_structure_unproved")
    synth_log = saved["1_2_yosys.log"].decode("utf-8", "replace")
    warnings = [line for line in synth_log.splitlines() if line.startswith("Warning: ")]
    blackbox_warnings = [line for line in warnings if re.fullmatch(
        r"Warning: Ignoring blackbox module ICG[A-Za-z0-9]+_ASAP7_75t_R\.", line)]
    mapping_warnings = [line for line in warnings if re.fullmatch(
        r"Warning: Skipping module [A-Za-z0-9]+_ASAP7_75t_R with more than 6 inputs bits\.", line)]
    if (len(warnings) != 31 or len(blackbox_warnings) != 10
            or len(mapping_warnings) != 21
            or "Warnings: 31 unique messages, 31 total" not in synth_log):
        raise E603TargetError("mapping_warning_boundary_changed")
    if (floorplan.get("outcome") != "timed_out_during_setup_repair"
            or floorplan.get("outer_exit_code") != 124
            or floorplan.get("floorplan_odb_present") is not False
            or floorplan.get("unclocked_register_latch_pins_warning") != 213
            or floorplan.get("unconstrained_endpoints_warning") != 840
            or floorplan.get("unchanged_source_filelist_sha256") != corrected["unchanged_filelist_sha256"]
            or floorplan.get("unchanged_openroad_config_sha256") != corrected["files"]["openroad_config"]["sha256"]
            or floorplan.get("files", {}).get("synth_sdc", {}).get("sha256") != hashlib.sha256(saved["1_synth.sdc"]).hexdigest()
            or "setup" not in floor_saved["2_1_floorplan.tmp.log"].decode("utf-8", "replace")):
        raise E603TargetError("physical_boundary_mismatch")
    cache = {"mapped_verilog": "not_rechecked", "mapped_odb": "not_rechecked"}
    warning_names = [re.search(r"module ([A-Za-z0-9_]+)", line).group(1)
                     for line in warnings]
    if verify_large_outputs:
        cache = {name: _cache_file(corrected, name) for name in cache}
        retained = _warning_cells_in_mapped(
            Path(corrected["files"]["mapped_verilog"]["path"]), warning_names)
        if retained:
            raise E603TargetError("platform_warning_cell_retained", ",".join(retained))
    return {
        "kind": "perf-e603-asic-target-qualification", "schema_version": "1.0.0",
        "outcome": "synthesis_only_qualified" if verify_large_outputs else "archive_preflight_only",
        "source_proof_canonical_sha256": hashlib.sha256(json.dumps(
            proof, sort_keys=True, separators=(",", ":"),
            ensure_ascii=False).encode("utf-8")).hexdigest(),
        "source_revision": corrected["source_revision"], "top": corrected["top"],
        "ordered_filelist_rtl": ordered, "source_sha256": pins,
        "frontend_opened_order": "not_recorded_by_corrected_orfs_job",
        "consumed_header_sha256": header,
        "comparison_basis": proof["delta"]["relative_to"],
        "asic_only_core_source": proof["delta"]["asic_only_core_source"],
        "neutral_stage_patch": proof["neutral_stage_patch"],
        "target_library_membership": proof["delta"]["target_library"],
        "target_library_active_binding": "not_active_under_selected_defines",
        "image_id": corrected["image_id"], "platform": "asap7",
        "target_clockgate_sha256": final["orfs_job"]["target_clockgate_sha256"],
        "frontend": "slang", "defines": ["SYNTHESIS"],
        "clock": {"port": "core_clk_aon", "period_ns": 10.0, "timing_qualified": False},
        "memory_max_bits": 1048576, "yosys_check_problems": 0,
        "mapped_structure": {"top_area": float(area.group(1)),
                             "dffhq_cells": 563268, "async_dff_cells": 34528,
                             "remaining_memory_bits": 0},
        "memory_model_fidelity": "flop_expanded_no_sram_macro_ppa_unqualified",
        "source_warning": {"code": "shift_count_overflow", "unique_messages": 1,
                           "total_messages": 10, "disposition": "unresolved_rtl_warning"},
        "mapping_warnings": {"ignored_platform_clockgate_blackboxes": 10,
                             "skipped_large_platform_cells": 21,
                             "named_cells_retained_in_mapped_verilog": [] if verify_large_outputs else "not_rechecked",
                             "raw_lines_sha256": hashlib.sha256(
                                 "\n".join(warnings).encode("utf-8")).hexdigest(),
                             "disposition": "platform_mapping_warnings_not_functional_proof"},
        "mapped_outputs": cache,
        "synthesis_receipt_sha256": _sha(corrected_path),
        "compile_input_receipt_sha256": _sha(final_path),
        "synthesis_archive_sha256": archive_sha,
        "floorplan_receipt_sha256": _sha(floorplan_path),
        "floorplan_archive_sha256": floor_archive_sha,
        "physical_status": "floorplan_timeout_unclocked_and_unconstrained_endpoints",
        "timing_status": "not_qualified", "power_status": "not_qualified",
        "technology_behavior": "not_qualified", "config_publication": "blocked",
    }
