"""Attempt ORFS/ASAP7 synthesis for the audited 30-core corpus.

This is an exploratory synthesis boundary, not a qualified ASIC target job.
Every result retains its exact input and command; missing stage evidence fails
closed. Physical stages and timing are deliberately outside this runner.
"""

from __future__ import annotations

import argparse
import csv
import hashlib
import json
import re
import shlex
import shutil
import subprocess
import time
from pathlib import Path

from jinja2 import Environment, FileSystemLoader

from asic_corpus_alternates import select_anfield_header, select_rv12_bridge
from asic_corpus_frontend import REVIEWED_KEYS as FRONTEND_KEYS, select_frontend_profile
from asic_corpus_memory import PROFILES as MEMORY_PROFILES, select_memory_profile
from asic_corpus_nf5 import select_nf5_external_memory_profile
from asic_corpus_native import REVIEWED_NATIVE_KEYS, select_native_frontend_profile
from asic_corpus_vhdl import EXPECTED as VHDL_PROFILES, convert_asic_vhdl
from asic_synthesis_stages import capture_synthesis_stages
from asic_published_riscuinho import prepare_published_riscuinho
from asic_published_riscv_fpga import prepare_published_riscv_fpga
from run_real_core_fpga_corpus import (AUDIT, BENCH, BENCH_REVISION, PERF,
                                       key_in_prepared_pair, prepare, sha)

IMAGE = "sha256:7aebc8b99f99d4d516b79edb7d0d39d2b1cb1fb6db412712bb550a7e1d697e2c"
MAKEFILE = "/rv-bench/toolchain/openroad-flow-scripts/flow/Makefile"
IDENTIFIER = re.compile(r"[A-Za-z_][A-Za-z0-9_]*(?:=[A-Za-z0-9_.+\-]+)?\Z")


def _config(row: dict, root: Path) -> tuple[Path, dict]:
    path = BENCH / row["config_path"]
    if not path.is_file() or sha(path) != row["config_sha256"]:
        path = root / "release-configs" / f'{row["config_key"]}.json'
        path.parent.mkdir(parents=True, exist_ok=True)
        if not path.is_file():
            with path.open("wb") as stream:
                subprocess.run(["git", "-C", str(BENCH), "show",
                                f'{BENCH_REVISION}:{row["config_path"]}'],
                               stdout=stream, check=True)
    raw = path.read_bytes()
    if hashlib.sha256(raw).hexdigest() != row["config_sha256"]:
        raise ValueError("audited_config_changed")
    return path, json.loads(raw)


def _sources(row: dict, config: dict, source: Path) -> tuple[list[str], list[str], list[str], str | None]:
    key = row["config_key"]
    published = PERF.parent / "processor_ci_discover/published/core-config/perf/v1" / f"{key.lower()}.json"
    if published.is_file():
        neutral = json.loads(published.read_text())
        if neutral.get("source_revision") != row["source_revision"]:
            raise ValueError("published_source_revision_mismatch")
        sets = neutral["source_sets"]
        stage = sets.get("stages", {}).get("asic", {})
        names = stage.get("ordered_override", {}).get("files")
        if names is None:
            excludes = set(stage.get("exclude", []))
            names = [name for name in [*sets["files"], *stage.get("include", [])]
                     if name not in excludes]
        includes = sets.get("include_dirs", [])
        defines = neutral.get("tool_options", {}).get("asic", {}).get("defines", [])
        published_sha = sha(published)
    else:
        names = [item if isinstance(item, str) else item["file"] for item in config["files"]]
        includes = config.get("include_dirs") or []
        defines = config.get("defines") or []
        published_sha = None
    if (not names or len(set(names)) != len(names)
            or any(not isinstance(name, str) or not (source / name).is_file() for name in names)):
        raise ValueError("missing_or_duplicate_selected_source")
    if any(not (source / name).is_dir() for name in includes):
        raise ValueError("missing_include_dir")
    if any(not isinstance(item, str) or not IDENTIFIER.fullmatch(item) for item in defines):
        raise ValueError("unsupported_define")
    return names, includes, defines, published_sha


def _filelist_path(path: str) -> str:
    if any(char in path for char in ('\n', '\r', '"', "'", '\\')):
        raise ValueError("unsupported_filelist_path")
    return f'"{path}"' if any(char.isspace() for char in path) else path


def _mapped_cell_count(synth: Path, top: str) -> int | None:
    """Read the mapped hierarchy total, or the exact single-module top.

    A clean Yosys check can coexist with an empty optimized processor, so a
    missing or zero cell total cannot qualify exploratory synthesis.
    """
    if not synth.is_file():
        return None
    sections = dict(re.findall(
        r"(?ms)^=== (.+?) ===\s*\n(.*?)(?=^=== |\Z)",
        synth.read_text(errors="replace"),
    ))
    section = sections.get("design hierarchy", sections.get(top))
    if section is None:
        return None
    counts = re.findall(r"(?m)^\s*(\d+)\s+(?:\S+\s+)?cells\s*$", section)
    return int(counts[-1]) if counts else 0


def _synth_status(exit_code: int, synth: Path, check: Path, top: str) -> tuple[str, int | None]:
    cells = _mapped_cell_count(synth, top)
    clean_check = (check.is_file() and
                   "Found and reported 0 problems." in check.read_text(errors="replace"))
    if exit_code == 124:
        return "timeout", cells
    if exit_code == 0 and clean_check and cells == 0:
        return "empty_mapped_top", cells
    if exit_code == 0 and clean_check and cells is not None and cells > 0:
        return "synthesis_completed", cells
    return "synthesis_failed", cells


def run_one(row: dict, root: Path, timeout: int, prepared_root: Path | None = None,
            published_riscuinho_config: Path | None = None,
            published_riscv_fpga_config: Path | None = None,
            nf5_external_memory_interface: bool = False) -> dict:
    output = root / "runs" / f'{int(row["rank"]):02d}-{row["config_key"]}'
    if output.exists() and any(output.iterdir()):
        raise ValueError(f"result_directory_not_empty:{output}")
    output.mkdir(parents=True, exist_ok=True)
    result = {"rank": int(row["rank"]), "config_key": row["config_key"],
              "top": row["top_module"], "stage": "orfs_asap7_synth_only",
              "qualification": "exploratory", "status": "unstarted"}
    try:
        _, config = _config(row, root)
        result["config_sha256"] = row["config_sha256"]
        if published_riscuinho_config is not None:
            published_profile = prepare_published_riscuinho(
                row, BENCH, published_riscuinho_config,
                PERF / "docs/phase0/artifacts", output)
            prepared = {key: published_profile[key]
                        for key in ("source_root", "source_revision", "preparation")}
        elif published_riscv_fpga_config is not None:
            published_profile = prepare_published_riscv_fpga(
                row, BENCH, published_riscv_fpga_config,
                PERF / "docs/phase0/artifacts", output)
            prepared = {key: published_profile[key]
                        for key in ("source_root", "source_revision", "preparation")}
        else:
            published_profile = None
            prep_base = prepared_root if prepared_root and key_in_prepared_pair(row["config_key"]) else root
            prepared = prepare(row, config, prep_base, output)
        result.update(prepared)
        source = Path(prepared["source_root"])
        if published_profile:
            names = published_profile["ordered_sources"]
            includes = published_profile["include_dirs"]
            defines = published_profile["defines"]
            published_sha = published_profile["published_neutral_sha256"]
            profile_key = ("published_riscv_fpga_profile" if published_riscv_fpga_config
                           else "published_riscuinho_profile")
            result[profile_key] = {
                "synth_memory_max_bits": published_profile["synth_memory_max_bits"],
                "clock_port": published_profile["clock_port"],
                "staged_image": published_profile["staged_image"],
            }
            if published_riscv_fpga_config:
                result[profile_key]["frontend"] = "native"
            result["staged_images"] = [published_profile["staged_image"]]
        else:
            names, includes, defines, published_sha = _sources(row, config, source)
        result["published_neutral_sha256"] = published_sha
        conversion = (convert_asic_vhdl(row, config, source, output, names)
                      if row["config_key"] in VHDL_PROFILES else None)
        if conversion:
            result["vhdl_conversion"] = conversion
        if row["config_key"] in MEMORY_PROFILES:
            if conversion:
                memory_profile = select_memory_profile(
                    row, config, source, names,
                    converted_source=Path(conversion["converted_path"]))
                if (memory_profile["conversion_profile_digest"]
                        != conversion["checked_profile_digest"]
                        or memory_profile["normalized_converted_sha256"]
                        != (conversion.get("normalized_converted_sha256")
                            or conversion["conversion"].get("normalized_converted_sha256"))):
                    raise ValueError("vhdl_memory_conversion_profile_mismatch")
            else:
                memory_profile = select_memory_profile(row, config, source, names)
        else:
            memory_profile = None
        if memory_profile:
            result["memory_profile"] = memory_profile
            names = memory_profile["final_ordered_sources"]
        audited_sources = [{"path": name, "sha256": sha(source / name)} for name in names]
        anfield_profile = (select_anfield_header(row, config, source, audited_sources)
                           if row["config_key"] == "Anfield" else None)
        rv12_bridge = (select_rv12_bridge(row, config, source, audited_sources)
                       if row["config_key"] == "RV12" else None)
        if anfield_profile:
            names = [item["path"] for item in anfield_profile["ordered_sources"]]
            result["anfield_header_profile"] = {
                "header_sha256": anfield_profile["header_sha256"],
                "authored_source_count": len(audited_sources),
            }
        if rv12_bridge:
            result["rv12_bridge"] = {
                key: value for key, value in rv12_bridge.items()
                if key not in {"synlig_script", "canonicalize_script"}
            }
        result["ordered_sources"] = [{"path": name, "sha256": sha(source / name)} for name in names]
        result["include_dirs"] = includes
        result["defines"] = defines
        if nf5_external_memory_interface:
            frontend_profile = select_nf5_external_memory_profile(
                row, config, source, result["ordered_sources"])
            result["nf5_external_memory_interface"] = frontend_profile.get(
                "external_memory_interface")
        elif published_profile and published_profile.get("frontend") == "native":
            frontend_profile = {
                "profile_status": "selected", "frontend": "native",
                "native_files": list(published_profile["native_files"]),
                "include_dirs": includes, "defines": defines,
                "slang_args": [], "image_staging": [],
            }
        elif anfield_profile:
            frontend_profile = {**anfield_profile, "include_dirs": includes,
                                "image_staging": []}
        elif rv12_bridge:
            frontend_profile = None
        elif row["config_key"] in REVIEWED_NATIVE_KEYS and not published_profile:
            frontend_profile = select_native_frontend_profile(
                row, config, source, result["ordered_sources"])
        elif row["config_key"] in FRONTEND_KEYS and not published_profile:
            frontend_profile = select_frontend_profile(
                row, config, source, result["ordered_sources"], output)
        else:
            frontend_profile = None
        if frontend_profile:
            result["frontend_profile"] = frontend_profile
            if frontend_profile["profile_status"] not in {"selected", "selected_input_only"}:
                raise ValueError(f"unsupported_asic_frontend_profile:{frontend_profile['reason']}")
            selected_includes = frontend_profile["include_dirs"]
            if (not isinstance(selected_includes, list)
                    or any(not isinstance(name, str) or name not in includes
                           for name in selected_includes)
                    or len(selected_includes) != len(set(selected_includes))):
                raise ValueError("invalid_asic_include_override")
            includes = list(selected_includes)
            result["include_dirs"] = includes
            if nf5_external_memory_interface:
                if frontend_profile["defines"] != ["SIMULATION"] or defines:
                    raise ValueError("invalid_nf5_external_memory_define")
                defines = ["SIMULATION"]
                result["defines"] = defines
            staged_images = list(result.get("staged_images", []))
            for image in frontend_profile["image_staging"]:
                if (not isinstance(image, dict)
                        or set(image) != {"source", "destination", "sha256"}
                        or not isinstance(image["source"], str)
                        or Path(image["source"]).is_absolute()
                        or ".." in Path(image["source"]).parts
                        or not isinstance(image["destination"], str)
                        or Path(image["destination"]).name != image["destination"]
                        or not isinstance(image["sha256"], str)
                        or not re.fullmatch(r"[0-9a-f]{64}", image["sha256"])):
                    raise ValueError("invalid_asic_image_staging")
                image_source = source / image["source"]
                image_output = output / image["destination"]
                if (not image_source.is_file() or image_source.is_symlink()
                        or image_output.exists() or image_output.is_symlink()):
                    raise ValueError("missing_or_existing_asic_image")
                raw = image_source.read_bytes()
                if hashlib.sha256(raw).hexdigest() != image["sha256"]:
                    raise ValueError("asic_image_source_drift")
                image_output.write_bytes(raw)
                if sha(image_output) != image["sha256"]:
                    raise ValueError("asic_image_stage_drift")
                staged_images.append(image)
            result["staged_images"] = staged_images
        if conversion:
            filelist_names = ["/work/vhdl_converted.v"]
        else:
            if any(Path(name).suffix.lower() in {".vhd", ".vhdl"} for name in names):
                raise ValueError("vhdl_asic_conversion_not_selected")
            if any(Path(name).suffix.lower() not in {".v", ".sv", ".vh", ".svh"} for name in names):
                raise ValueError("non_verilog_selected_source")
            filelist_names = [f"/source/{name}" for name in names]

        # The production ASIC template and ORFS synthesis target are used, but
        # a clock is source-backed only for configs that explicitly declare it.
        clock = config.get("clock_port")
        if memory_profile and memory_profile["clock_port"]:
            clock = memory_profile["clock_port"]
        if published_profile:
            clock = published_profile["clock_port"]
        if nf5_external_memory_interface:
            clock = frontend_profile["external_memory_interface"]["clock_port"]
        result["clock_port"] = clock if isinstance(clock, str) and IDENTIFIER.fullmatch(clock) else None
        (output / "rtl.f").write_text("".join(_filelist_path(name) + "\n"
                                               for name in filelist_names))
        env = Environment(loader=FileSystemLoader(str(PERF / "templates")),
                          trim_blocks=True, lstrip_blocks=True)
        native_mode = bool(frontend_profile and frontend_profile.get("frontend") == "native")
        native_files = (frontend_profile.get("native_files", []) if native_mode else [])
        if native_mode and (native_files != names or any(
            not re.fullmatch(r"[A-Za-z0-9_./-]+", name) or ".." in Path(name).parts
            for name in native_files
        )):
            raise ValueError("invalid_native_file_selection")
        context = {"design_name": row["top_module"], "design_nickname": row["top_module"],
                   "platform": "asap7", "synth_hierarchical": True,
                   "synth_min_keep_size": 10, "include_dirs": [f"/source/{name}" for name in includes],
                   "verilog_files_file": "" if native_mode else "/work/rtl.f",
                   "verilog_files": [f"/source/{name}" for name in native_files],
                   "sdc_file": "/perf/constraints/openroad.sdc",
                   "synth_slang_args": " ".join([*(f"-D {value}" for value in defines),
                                                 *(frontend_profile["slang_args"]
                                                   if frontend_profile else [])]),
                   "slang_diag_json": "", "verilog_top_params": [],
                   "additional_lefs": False, "additional_libs": False,
                   "core_margin": 2, "core_utilization": 5, "place_density": 0.10,
                   "synth_hdl_frontend": "" if native_mode else "slang",
                   "synth_mock_large_memories": "",
                   "synth_memory_max_bits": (frontend_profile["external_memory_interface"]["synth_memory_max_bits"]
                                             if nf5_external_memory_interface else
                                             published_profile["synth_memory_max_bits"]
                                             if published_profile else
                                             memory_profile["synth_memory_max_bits"]
                                             if memory_profile else "")}
        (output / "openroad.mk").write_text(env.get_template("openroad.j2").render(context))
        result["template_sha256"] = sha(PERF / "templates/openroad.j2")
        result["filelist_sha256"] = sha(output / "rtl.f")
        result["makefile_sha256"] = sha(output / "openroad.mk")
        (output / "home").mkdir(exist_ok=True)
        (output / "cache").mkdir(exist_ok=True)
        mem_kib = int(next(line.split()[1] for line in Path("/proc/meminfo").read_text().splitlines()
                           if line.startswith("MemAvailable:")))
        if mem_kib < 12 * 1024 * 1024 or shutil.disk_usage(output).free < 4 * 1024**3:
            raise ValueError("insufficient_resources_for_asic_synthesis")
        if rv12_bridge:
            scripts_dir = output / "scripts"
            scripts_dir.mkdir()
        if rv12_bridge:
            (output / "synlig.ys").write_text(rv12_bridge["synlig_script"])
            (scripts_dir / "synth_canonicalize.tcl").write_text(
                rv12_bridge["canonicalize_script"])
            if (sha(output / "synlig.ys") != rv12_bridge["synlig_script_sha256"]
                or sha(scripts_dir / "synth_canonicalize.tcl")
                    != rv12_bridge["canonicalize_script_sha256"]):
                raise ValueError("rv12_bridge_script_drift")
            synlig_argv = [
                "docker", "run", "--rm", "--init", "--memory=4g", "--cpus=2",
                "--user=1000:1000", "--mount", f"type=bind,source={output},target=/work",
                "--mount", f"type=bind,source={source},target=/source,readonly",
                "--workdir", "/work", "--entrypoint", "bash", IMAGE, "-lc",
                "timeout 60 /rv-bench/toolchain/synlig/synlig -s /work/synlig.ys",
            ]
            result["synlig_argv"] = synlig_argv
            with (output / "synlig.log").open("wb") as log:
                synlig_run = subprocess.run(synlig_argv, stdout=log,
                                            stderr=subprocess.STDOUT, timeout=75)
            result["synlig_exit_code"] = synlig_run.returncode
            result["synlig_log_sha256"] = sha(output / "synlig.log")
            rtlil = output / "rv12.rtlil"
            result["rtlil_sha256"] = sha(rtlil) if rtlil.is_file() else None
            if (synlig_run.returncode or rtlil.is_symlink()
                or result["rtlil_sha256"] != rv12_bridge["rtlil_sha256"]):
                raise ValueError("rv12_synlig_checkpoint_mismatch")
        argv = ["docker", "run", "--rm", "--init", "--memory=12g", "--memory-swap=24g",
                "--cpus=2", "--user=1000:1000", "--env", "HOME=/work/home",
                "--env", "XDG_CACHE_HOME=/work/cache", "--env", "NUM_CORES=1",
                "--env", f"CLK_PORT={result['clock_port'] or 'clk'}",
                "--env", "MAKEFLAGS=-j1", "--mount", f"type=bind,source={output},target=/work",
                "--mount", f"type=bind,source={source},target=/source,readonly",
                "--mount", f"type=bind,source={PERF},target=/perf,readonly"]
        if published_profile and published_profile.get("image_mount_source"):
            argv.extend(["--mount", "type=bind,source="
                         f"{published_profile['image_mount_source']},"
                         f"target={published_profile['image_mount_target']},readonly"])
        top = row["top_module"]
        if not isinstance(top, str) or not re.fullmatch(r"[A-Za-z_][A-Za-z0-9_]*", top):
            raise ValueError("unsupported_asic_top_name")
        canonical_rel = f"results/asap7/{top}/base/1_1_yosys_canonicalize.rtlil"
        canonical = f"/work/{canonical_rel}"
        make_base = (f"make -j1 --file={MAKEFILE} DESIGN_CONFIG=/work/openroad.mk"
                     + (" SCRIPTS_DIR=/work/scripts" if rv12_bridge else ""))
        yosys_script = f"read_rtlil {canonical}; synth -top {top} -noabc; check; stat"
        pipeline = (
            f"{make_base} check-yosys check-openroad {canonical_rel} && "
            "/rv-bench/toolchain/oss-cad-suite/bin/yosys "
            f"-p {shlex.quote(yosys_script)} > /work/live_design.log 2>&1 && "
            "/usr/bin/python3 /perf/scripts/asic_live_design.py "
            f"--log /work/live_design.log --rtlil {canonical} "
            f"--top {top} --output /work/live_design.json && "
            f"{make_base} synth"
        )
        prefix = (
            "for file in /rv-bench/toolchain/openroad-flow-scripts/flow/scripts/*; do "
            "name=${file##*/}; "
            "if [ \"$name\" != synth_canonicalize.tcl ] && "
            "[ ! -e \"/work/scripts/$name\" ]; then "
            "ln -s \"$file\" \"/work/scripts/$name\"; fi; done; "
            if rv12_bridge else ""
        )
        command = f"{prefix}timeout {timeout} bash -c {shlex.quote(pipeline)}"
        argv.extend(["--workdir", "/work", IMAGE, "bash", "-c", command])
        result["argv"] = argv
        started = time.monotonic()
        with (output / "run.log").open("wb") as log:
            try:
                completed = subprocess.run(argv, stdout=log, stderr=subprocess.STDOUT,
                                           timeout=timeout + 30)
                result["exit_code"] = completed.returncode
            except subprocess.TimeoutExpired:
                result["exit_code"] = 124
        result["wall_seconds"] = round(time.monotonic() - started, 3)
        result["log_sha256"] = sha(output / "run.log")
        synth = output / "reports" / "asap7" / row["top_module"] / "base" / "synth_stat.txt"
        check = synth.with_name("synth_check.txt")
        result["synth_stat_sha256"] = sha(synth) if synth.is_file() else None
        result["synth_check_sha256"] = sha(check) if check.is_file() else None
        result["status"], result["mapped_cells"] = _synth_status(
            result["exit_code"], synth, check, row["top_module"])
        if result["status"] == "empty_mapped_top":
            result["diagnostic"] = "zero mapped cells in selected top"
        if result["status"] == "synthesis_failed":
            lines = (output / "run.log").read_text(errors="replace").splitlines()
            result["diagnostic"] = next((line.strip()[:600] for line in reversed(lines)
                                         if re.search(r"Error:|ERROR:|fatal|No rule to make target", line)),
                                        lines[-1][:600] if lines else "empty_log")
    except Exception as exc:
        result["status"] = "preflight_blocked"
        result["diagnostic"] = str(exc)
    try:
        stage_receipt = capture_synthesis_stages(
            output, "asap7", row["top_module"], result.get("exit_code"))
        result["synthesis_stages"] = stage_receipt
        live_path = output / "live_design.json"
        if live_path.is_file() and not live_path.is_symlink():
            result["live_design"] = json.loads(live_path.read_text())
        live_stage = stage_receipt["stages"]["live_design"]
        if live_stage["status"] == "rejected":
            result["status"] = "non_live_design"
            result["diagnostic"] = live_stage["reason"]
        elif result["status"] == "synthesis_completed" and any(
            stage["status"] != "completed"
            for stage in stage_receipt["stages"].values()
        ):
            result["status"] = "synthesis_failed"
            result["diagnostic"] = "incomplete_synthesis_stage_evidence"
    except (OSError, ValueError, KeyError, TypeError) as exc:
        result["synthesis_stages"] = {"status": "invalid", "reason": str(exc)}
        if result["status"] == "synthesis_completed":
            result["status"] = "synthesis_failed"
            result["diagnostic"] = "invalid_synthesis_stage_evidence"
    (output / "result.json").write_text(json.dumps(result, indent=2, sort_keys=True) + "\n")
    return result


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("root", type=Path)
    parser.add_argument("--start", type=int, default=1)
    parser.add_argument("--stop", type=int, default=30)
    parser.add_argument("--timeout", type=int, default=120)
    parser.add_argument("--prepared-root", type=Path,
                        help="existing pinned VeeR-EL2 and CVA6 dependency preparation")
    parser.add_argument("--published-riscuinho-config", type=Path,
                        help="explicit current published RISCuinho patch/profile replay; rank 2 only")
    parser.add_argument("--published-riscv-fpga-config", type=Path,
                        help="explicit current published riscv_fpga native replay; rank 3 only")
    parser.add_argument("--nf5-external-memory-interface", action="store_true",
                        help="select pinned NF5 Core external-memory ASIC interface; rank 18 only")
    args = parser.parse_args()
    if args.timeout < 1 or args.start < 1 or args.stop > 30 or args.start > args.stop:
        parser.error("invalid rank range or timeout")
    if args.published_riscuinho_config and (args.start, args.stop) != (2, 2):
        parser.error("published RISCuinho replay requires --start 2 --stop 2")
    if args.published_riscv_fpga_config and (args.start, args.stop) != (3, 3):
        parser.error("published riscv_fpga replay requires --start 3 --stop 3")
    if args.published_riscuinho_config and args.published_riscv_fpga_config:
        parser.error("choose one published preparation")
    if args.nf5_external_memory_interface and (
        (args.start, args.stop) != (18, 18)
        or args.published_riscuinho_config or args.published_riscv_fpga_config
    ):
        parser.error("NF5 external-memory interface requires --start 18 --stop 18")
    args.root.mkdir(parents=True, exist_ok=True)
    with AUDIT.open(newline="") as stream:
        rows = [row for row in csv.DictReader(stream)
                if args.start <= int(row["rank"]) <= args.stop]
    for row in rows:
        result = run_one(row, args.root, args.timeout, args.prepared_root,
                         args.published_riscuinho_config,
                         args.published_riscv_fpga_config,
                         args.nf5_external_memory_interface)
        print(f"{result['rank']:02d} {result['config_key']}: {result['status']} "
              f"{result.get('diagnostic', '')}", flush=True)


if __name__ == "__main__":
    main()
