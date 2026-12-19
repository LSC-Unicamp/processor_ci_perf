"""Run the audited real-core corpus through Perf's exploratory FPGA metrics route.

Receipts and generated projects stay outside the repository. This is a corpus
diagnostic, not admission to a certified target profile.
"""

from __future__ import annotations

import argparse
import csv
import hashlib
import json
import os
import re
import shutil
import signal
import subprocess
import sys
import time
from pathlib import Path

from fpga_checked_profiles import (PROFILES, load_profile, parameter_tokens,
                                   profile_digest, project_sources, stage_images)


PERF = Path(__file__).resolve().parents[1]
BENCH = PERF.parent / "RV-Bench"
AUDIT = PERF / "docs/corpus/real_core_30_selection.csv"
BENCH_REVISION = "bc479527debe00bee704f16a86b2ae739114adad"
TOOLCHAIN = Path("/opt/oss-cad-suite")
REON_BOARD = "designs/leon3-terasic-de2-115/leon3mp.vhd"
REON_BOARD_SHA = "d9be5ed324a70e2f78bc4412a39621b5f8ee324c943c47992bb858b9a41eff9b"
REON_CONFIG = "designs/leon3-terasic-de2-115/config.vhd"
REON_CONFIG_SHA = "f633c5f6ce628903d48d12182147371ba98b57d19bbff78337ea94d7860e37fc"
REON_TOP = "lib/gaisler/leon3v3/leon3x.vhd"
REON_TOP_SHA = "92a2733214d6d9a7891809ffc443ce748dcd0021d5017f240c0c17fbc277f987"
NEORV_MANIFEST = PERF / "docs/phase3/artifacts/neorv32_fpga_metrics_source_candidate_manifest.json"
NEORV_MANIFEST_SHA = "91e0f5302e0666d41bf86800342d46b8a92274c5a6d03245a26ae152915ab007"
NEORV_CLOCK = PERF / "profiles/fpga_metrics/neorv32_core_clock25.lpf"
NEORV_CLOCK_SHA = "a2fb7587696727c0dd202a49afa0a5d039a521e4991bcd4b506f741cef6b3c29"
NEORV_CONVERTED_SHA = "099d71fc4c790b21b5f1b8e8444bc9939ae465be7bce5803b3d1969ab42d5898"
PIPY_TOP_SHA = "efcd120548eea98714c9c42dbc7df8f349156acc59e429dde289f805282222bc"
PIPY_XDC_SHA = "ab68b68cda8f85dc6708e746a4714960bc1b933f23d3ab36ee67cf25a14925bd"
PIPY_CPU_SHA = "bc27d7b6d26ac37559e8d72f964ec8822e4ed690156e3dbae416b26d818d9977"
VEER_INTERFACE_PINS = {
    "design/el2_veer_wrapper.sv": "61ff0e5656757d7dc0e84e245c5f385f6ecc0273139b11d2114820f0e4f4a2c4",
    "design/lib/el2_mem_if.sv": "7badcf1dedd812a056d87160727350bd4fafc6e03952db84ee7e65fb4d3867c9",
    "config/common_defines.vh": "cedcd7fd23f21803bc27a3f6d3c19cc2f447990a5b715f35626cc7e919af40a9",
}


def sha(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()


def command(argv: list[str], *, cwd: Path, timeout: int, log: Path,
            env: dict[str, str] | None = None) -> dict:
    started = time.monotonic()
    with log.open("wb") as output:
        process = subprocess.Popen(argv, cwd=cwd, env=env, stdout=output,
                                   stderr=subprocess.STDOUT, start_new_session=True)
        try:
            code = process.wait(timeout=timeout)
            timed_out = False
        except subprocess.TimeoutExpired:
            os.killpg(process.pid, signal.SIGKILL)
            process.wait()
            code, timed_out = 124, True
    return {"argv": argv, "exit_code": code, "timed_out": timed_out,
            "wall_seconds": round(time.monotonic() - started, 3),
            "log_sha256": sha(log)}


def prepare(row: dict, config: dict, root: Path, output: Path) -> dict:
    source = BENCH / "cores" / row["source_folder"]
    revision = subprocess.check_output(["git", "-C", str(source), "rev-parse", "HEAD"],
                                       text=True).strip()
    if revision != row["source_revision"]:
        raise ValueError("locked_source_revision_mismatch")
    patch_name = row["patch_file"]
    needs_private = bool(patch_name or config.get("pre_script"))
    if needs_private:
        selected = (root / row["config_key"] if key_in_prepared_pair(row["config_key"])
                    else root / "prepared" / row["config_key"])
        if key_in_prepared_pair(row["config_key"]) and not selected.is_dir():
            raise ValueError("missing_prepared_dependency_tree")
        if not selected.exists():
            selected.parent.mkdir(parents=True, exist_ok=True)
            subprocess.run(["git", "-C", str(source), "worktree", "add", "--detach",
                            str(selected), revision], check=True, stdout=subprocess.DEVNULL)
    else:
        selected = source
    preparation: list[dict] = []
    if patch_name:
        patch = root / "release-patches" / row["config_key"] / "patch.diff"
        if not patch.exists():
            patch.parent.mkdir(parents=True, exist_ok=True)
            with patch.open("wb") as stream:
                subprocess.run(["git", "-C", str(BENCH), "show",
                                f"{BENCH_REVISION}:{patch_name}"], stdout=stream,
                               check=True)
        if sha(patch) != row["patch_sha256"]:
            raise ValueError("locked_patch_changed")
        reverse = subprocess.run(["git", "-C", str(selected), "apply", "--reverse",
                                  "--check", str(patch)], capture_output=True)
        if reverse.returncode:
            subprocess.run(["git", "-C", str(selected), "apply", "--check", str(patch)],
                           check=True, capture_output=True)
            subprocess.run(["git", "-C", str(selected), "apply", str(patch)], check=True)
        preparation.append({"operation": "locked_patch", "path": patch_name,
                            "sha256": sha(patch)})
    if config.get("pre_script"):
        if row["config_key"] in {"Cores-VeeR-EL2", "cva6"}:
            # Prepared by the audited exact commands before this corpus run.
            if row["config_key"] == "cva6":
                preparation.append({"operation": "bender checkout and recursive submodules",
                                    "bender_lock_sha256": sha(selected / "Bender.lock"),
                                    "submodule_status": subprocess.check_output(
                                        ["git", "-C", str(selected), "submodule", "status",
                                         "--recursive"], text=True).splitlines()})
            else:
                generated = ("common_defines.vh", "defines.h", "pd_defines.vh",
                             "el2_pdef.vh", "whisper.json", "perl_configs.pl",
                             "link.ld")
                preparation.append({"operation": config["pre_script"],
                                    "generated_sha256": {
                                        f"config/{name}": sha(selected / "config" / name)
                                        for name in generated if (selected / "config" / name).is_file()}})
        elif row["config_key"] == "VexRiscv":
            generated = selected / "VexRiscv.v"
            if not generated.is_file():
                java17 = Path("/usr/lib/jvm/java-17-openjdk")
                env = dict(os.environ, JAVA_HOME=str(java17),
                           PATH=str(java17 / "bin") + os.pathsep + os.environ["PATH"])
                result = command(["bash", "-c", config["pre_script"]], cwd=selected,
                                 timeout=600, log=output / "prepare.log", env=env)
                preparation.append({"operation": config["pre_script"], **result})
                if result["exit_code"]:
                    raise ValueError("generator_failed")
            else:
                preparation.append({"operation": "existing_generated_output",
                                    "sha256": sha(generated)})
        else:
            raise ValueError("unreviewed_generator")
    return {"source_root": str(selected), "source_revision": revision,
            "preparation": preparation}


def key_in_prepared_pair(key: str) -> bool:
    return key in {"Cores-VeeR-EL2", "cva6"}


def checked_veer_interface(row: dict, source: Path, names: list[str]) -> dict:
    """Admit the pinned VeeR top-level interface profile to the Slang frontend."""
    if (row["config_key"], row["top_module"], row["source_revision"],
            row["config_sha256"]) != (
            "Cores-VeeR-EL2", "el2_veer_wrapper",
            "aefefae20b77fa61ba306bff36a72f42ae4cc028",
            "b3ae6dd5c1ff57efa31d02a8407e03823dff38c478ce1095ecd0e340fafe2018"):
        raise ValueError("unreviewed_veer_interface_profile")
    if not set(VEER_INTERFACE_PINS).issubset(set(names)):
        raise ValueError("veer_interface_source_missing")
    for name, digest in VEER_INTERFACE_PINS.items():
        if sha(source / name) != digest:
            raise ValueError("veer_interface_source_changed:" + name)
    wrapper = (source / "design/el2_veer_wrapper.sv").read_text()
    interface = (source / "design/lib/el2_mem_if.sv").read_text()
    for declaration in ("el2_mem_if.veer_icache_src              el2_icache_export",
                        "el2_mem_if.veer_sram_src                el2_mem_export"):
        if declaration not in wrapper:
            raise ValueError("veer_interface_port_changed")
    for declaration in ("interface el2_mem_if", "modport veer_icache_src(",
                        "modport veer_sram_src("):
        if declaration not in interface:
            raise ValueError("veer_interface_declaration_changed")
    return {"source_sha256": VEER_INTERFACE_PINS,
            "frontend_option": "--fpga-slang-top-interface-ports"}


def convert_reon_vhdl(config: dict, config_path: Path, source: Path,
                      output: Path, names: list[str]) -> dict:
    """Convert the pinned multi-library ReonV top with its reviewed generics."""
    sys.path.insert(0, str(BENCH / "src"))
    from rv_bench.core.models import CoreConfig
    from rv_bench.parameters import resolve

    core = CoreConfig(config["name"], config["folder"], config["top_module"],
                      names, config, BENCH / "config/cores" / config_path.name)
    resolved = resolve(core)
    generics = resolved.vhdl_generics() if resolved else {}
    if generics != {"clk2x": "0"}:
        raise ValueError("unreviewed_reon_generic_selection")
    entries = {entry["file"]: entry for entry in config["files"]}
    if len(entries) != len(config["files"]) or names != list(entries):
        raise ValueError("unreviewed_reon_source_selection")
    libraries = sorted({entry["library"] for entry in entries.values()})
    root = output / "ghdl"
    for library in libraries:
        (root / library).mkdir(parents=True, exist_ok=True)
    search = [f"-P{root / library}" for library in libraries]
    common = [f"--std={config['language_version']}",
              *(config.get("extra_flags") or [])]
    ghdl = shutil.which("ghdl")
    if not ghdl:
        raise ValueError("ghdl_unavailable")
    log = output / "vhdl_analysis.log"
    with log.open("wb") as stream:
        for name in names:
            library = entries[name]["library"]
            argv = [ghdl, "-a", *common, f"--work={library}",
                    f"--workdir={root / library}", *search, str(source / name)]
            result = subprocess.run(argv, cwd=output, stdout=stream,
                                    stderr=subprocess.STDOUT, timeout=60)
            if result.returncode:
                raise ValueError(f"vhdl_analysis_failed:{name}:{result.returncode}")
    converted = output / "vhdl_converted.v"
    argv = [ghdl, "--synth", "--out=verilog", *common,
            f"--work={config['work_library']}",
            f"--workdir={root / config['work_library']}", *search,
            *(f"-g{name}={value}" for name, value in generics.items()),
            config["top_module"]]
    with converted.open("wb") as stream, (output / "vhdl_synth.log").open("wb") as errors:
        result = subprocess.run(argv, cwd=output, stdout=stream, stderr=errors,
                                timeout=120)
    if result.returncode:
        raise ValueError(f"vhdl_conversion_failed:{result.returncode}")
    return {"generics": generics, "parameter_catalog_sha256": resolved.catalog_digest,
            "ghdl": ghdl, "ghdl_sha256": sha(Path(ghdl)),
            "ghdl_version": subprocess.check_output([ghdl, "--version"], text=True).splitlines()[0],
            "ghdl_synth_argv": argv,
            "analysis_log_sha256": sha(log), "conversion_log_sha256": sha(output / "vhdl_synth.log"),
            "converted_sha256": sha(converted), "converted_path": str(converted)}


def convert_noel_vhdl(config: dict, source: Path, output: Path,
                      names: list[str], profile: dict) -> dict:
    """Convert the checked 32-bit GRLIB projection, including its techmap cells."""
    if (config.get("top_module") != "noelvcpu" or config.get("language_version") != "93c"
            or config.get("work_library") != "gaisler"
            or profile.get("ghdl_flags") != ["-fsynopsys"]
            or profile.get("ghdl_synth_flags") != ["--no-formal"]
            or parameter_tokens(profile, "yosys") != ["busw=32"]):
        raise ValueError("unreviewed_noel_conversion_profile")
    entries = {item["file"]: item for item in config["files"]}
    libraries = {name: (entries[name]["library"] if name in entries
                        else profile["additional_library"]) for name in names}
    root = output / "ghdl"
    for library in sorted(set(libraries.values())):
        (root / library).mkdir(parents=True, exist_ok=True)
    search = [f"-P{root / library}" for library in sorted(set(libraries.values()))]
    common = ["--std=93c", *(config.get("extra_flags") or []), *profile["ghdl_flags"]]
    ghdl = shutil.which("ghdl")
    if not ghdl:
        raise ValueError("ghdl_unavailable")
    log = output / "vhdl_analysis.log"
    with log.open("wb") as stream:
        for name in names:
            argv = [ghdl, "-a", *common, f"--work={libraries[name]}",
                    f"--workdir={root / libraries[name]}", *search, str(source / name)]
            result = subprocess.run(argv, cwd=output, stdout=stream,
                                    stderr=subprocess.STDOUT, timeout=60)
            if result.returncode:
                raise ValueError(f"noel_vhdl_analysis_failed:{name}:{result.returncode}")
    converted = output / "vhdl_converted.v"
    argv = [ghdl, "--synth", "--out=verilog", *common, *profile["ghdl_synth_flags"],
            "--work=gaisler",
            f"--workdir={root / 'gaisler'}", *search, "-gbusw=32", "noelvcpu"]
    with converted.open("wb") as stream, (output / "vhdl_synth.log").open("wb") as errors:
        result = subprocess.run(argv, cwd=output, stdout=stream, stderr=errors,
                                timeout=300)
    normalized = converted.read_bytes().replace(str(source).encode(), b"<SOURCE_ROOT>")
    normalized_sha256 = hashlib.sha256(normalized).hexdigest()
    if (result.returncode or
            normalized_sha256 != profile["yosys_normalized_converted_sha256"]):
        raise ValueError(f"noel_vhdl_conversion_changed:{result.returncode}")
    return {"generics": {"busw": "32"}, "ghdl": ghdl,
            "ghdl_sha256": sha(Path(ghdl)), "ghdl_synth_argv": argv,
            "analysis_log_sha256": sha(log), "conversion_log_sha256": sha(output / "vhdl_synth.log"),
            "converted_sha256": sha(converted),
            "normalized_converted_sha256": normalized_sha256,
            "converted_path": str(converted)}


def convert_neorv32_vhdl(config: dict, source: Path, output: Path,
                         names: list[str]) -> dict:
    """Replay the reviewed ordered NEORV32 GHDL/Yosys conversion."""
    if sha(NEORV_MANIFEST) != NEORV_MANIFEST_SHA:
        raise ValueError("neorv32_conversion_manifest_changed")
    manifest = json.loads(NEORV_MANIFEST.read_text())
    entries = manifest["ordered_sources"]
    if (manifest["source_revision"] != "352535060d629fe2d268020e85b7959b83774581"
            or manifest["top"] != "neorv32_cpu" or manifest["standard"] != "08"
            or len(entries) != 20 or config.get("top_module") != "neorv32_cpu"
            or config.get("language_version") != "08"
            or names != [entry["path"] for entry in entries]
            or config.get("work_library") != "neorv32"
            or any(entry["library"] != "neorv32" or
                   sha(source / entry["path"]) != entry["sha256"] or
                   (source / entry["path"]).stat().st_size != entry["size"]
                   for entry in entries)):
        raise ValueError("unreviewed_neorv32_source_selection")
    yosys = TOOLCHAIN / "bin/yosys"
    plugin = TOOLCHAIN / "share/yosys/plugins/ghdl.so"
    if (sha(yosys) != "7c3e3396b38c129dd7485be5a0a0f0da8e495a94c8fd486059e3bea043a588d6"
            or sha(plugin) != "20c34863e2fbf9cad2c428405f8f01e3266385d9db95d47578ed5c895638d8ed"):
        raise ValueError("neorv32_conversion_tool_changed")
    converted = output / "vhdl_converted.v"
    script = ("ghdl --std=08 --work=neorv32 "
              + " ".join(str(source / name) for name in names)
              + " -e neorv32_cpu; flatten; write_verilog " + str(converted))
    argv = [str(yosys), "-m", "ghdl", "-l", str(output / "vhdl_conversion.log"),
            "-p", script]
    result = command(argv, cwd=output, timeout=90,
                     log=output / "vhdl_conversion_output.log")
    if result["exit_code"] or not converted.is_file() or not re.search(
            r"^module\s+neorv32_cpu\s*\(", converted.read_text(errors="replace"), re.M):
        raise ValueError("neorv32_vhdl_conversion_failed")
    if sha(converted) != NEORV_CONVERTED_SHA:
        raise ValueError("neorv32_converted_netlist_changed")
    return {"manifest_sha256": sha(NEORV_MANIFEST),
            "converted_sha256": sha(converted), "converted_path": str(converted),
            "conversion": result}


def reon_clock_evidence(source: Path) -> dict:
    """Bind a representative 50 MHz target to checked ReonV clock sources."""
    pins = ((REON_BOARD, REON_BOARD_SHA), (REON_CONFIG, REON_CONFIG_SHA),
            (REON_TOP, REON_TOP_SHA))
    for name, expected in pins:
        if sha(source / name) != expected:
            raise ValueError("reon_clock_source_changed:" + name)
    board = (source / REON_BOARD).read_text()
    settings = (source / REON_CONFIG).read_text()
    top = (source / REON_TOP).read_text()
    instance = board.partition("leon3 : leon3x")[2].partition("end generate;")[0]
    if not instance or not re.search(r"clk2x\s*=>\s*0\b", instance):
        raise ValueError("reon_clock_generic_unbound")
    if not re.search(r"clk\s*=>\s*clkm,\s*gclk2\s*=>\s*clkm,\s*"
                     r"gfclk2\s*=>\s*clkm,\s*clk2\s*=>\s*clkm", instance):
        raise ValueError("reon_clock_ports_unbound")
    if not re.search(r"clkin\s*=>\s*clock_50.*?clk\s*=>\s*clkm", board, re.S):
        raise ValueError("reon_clock_generator_unbound")
    values = []
    for name, text in (("BOARD_FREQ", board), ("CFG_CLKMUL", settings),
                       ("CFG_CLKDIV", settings)):
        match = re.search(rf"constant\s+{name}\s*:\s*integer\s*:=\s*\(?([0-9]+)\)?\s*;", text)
        if not match:
            raise ValueError("reon_clock_frequency_unbound:" + name)
        values.append(int(match.group(1)))
    if values != [50000, 5, 5]:
        raise ValueError("unreviewed_reon_clock_frequency")
    for name in ("gclk2", "clk2"):
        if not re.search(rf"\b{name}\s*:\s*in\s+std_ulogic", top):
            raise ValueError("reon_clock_top_port_unbound:" + name)
    return {"board_source": REON_BOARD, "board_sha256": REON_BOARD_SHA,
            "board_config": REON_CONFIG, "board_config_sha256": REON_CONFIG_SHA,
            "selected_top_source": REON_TOP, "selected_top_sha256": REON_TOP_SHA,
            "reference_tie": "clk=gclk2=gfclk2=clk2=clkm when clk2x=0",
            "ooc_active_ports": ["gclk2", "clk2"], "target_mhz": 50.0,
            "scope": "bare core ports remain separate; board tie is reference evidence"}


def pipyv_clock_evidence(source: Path) -> dict:
    """Bind the selected CPU input to the pinned Basys3 reference clock."""
    top = source / "src/riscv_top.v"
    xdc = source / "src/Basys-3-Master.xdc"
    cpu = source / "src/cpu.v"
    if (sha(top) != PIPY_TOP_SHA or sha(xdc) != PIPY_XDC_SHA
            or sha(cpu) != PIPY_CPU_SHA):
        raise ValueError("pipyv_clock_source_changed")
    if not re.search(r"\bassign\s+clk\s*=\s*EXCLK\s*;", top.read_text()):
        raise ValueError("pipyv_board_clock_unbound")
    if not re.search(r"\bcpu\s+cpu0\s*\(\s*\.clk_in\(clk\)", top.read_text()):
        raise ValueError("pipyv_cpu_clock_unbound")
    if not re.search(r"create_clock\s+-add\s+-name\s+sys_clk_pin\s+"
                     r"-period\s+10\.00\s+.*?\[get_ports\s+EXCLK\]", xdc.read_text()):
        raise ValueError("pipyv_reference_period_unbound")
    if not re.search(r"\binput\s+wire\s+clk_in\b", cpu.read_text()):
        raise ValueError("pipyv_selected_clock_port_unbound")
    return {"board_source": str(top.relative_to(source)),
            "board_sha256": PIPY_TOP_SHA,
            "board_constraint": str(xdc.relative_to(source)),
            "board_constraint_sha256": PIPY_XDC_SHA,
            "selected_top_source": str(cpu.relative_to(source)),
            "selected_top_sha256": PIPY_CPU_SHA,
            "ooc_active_ports": ["clk_in"], "target_mhz": 100.0,
            "scope": "Basys3 source reference on a bare core ECP5 estimate"}


def run_one(row: dict, root: Path, *, nextpnr_timeout: int = 60,
            wall_timeout: int | None = None, checked_fpga_profiles: bool = False,
            frontend: str = "yosys", checked_veer_interfaces: bool = False,
            checked_veer_classic_abc: bool = False) -> dict:
    key = row["config_key"]
    output = root / "runs" / f'{int(row["rank"]):02d}-{key}'
    output.mkdir(parents=True, exist_ok=True)
    config_path = BENCH / row["config_path"]
    if sha(config_path) != row["config_sha256"]:
        config_path = root / "release-configs" / f"{key}.json"
        if not config_path.exists():
            config_path.parent.mkdir(parents=True, exist_ok=True)
            with config_path.open("wb") as stream:
                subprocess.run(["git", "-C", str(BENCH), "show",
                                f'{BENCH_REVISION}:{row["config_path"]}'],
                               stdout=stream, check=True)
        if sha(config_path) != row["config_sha256"]:
            raise ValueError("audited_config_changed")
    config = json.loads(config_path.read_text())
    receipt = {"rank": int(row["rank"]), "config_key": key,
               "config_sha256": sha(config_path), "top": row["top_module"],
               "status": "unstarted"}
    try:
        receipt.update(prepare(row, config, root, output))
        source = Path(receipt["source_root"])
        published = PERF.parent / "processor_ci_discover/published/core-config/perf/v1" / f"{key.lower()}.json"
        if published.is_file():
            neutral = json.loads(published.read_text())
            if neutral.get("source_revision") != row["source_revision"]:
                raise ValueError("published_source_revision_mismatch")
            sources = neutral["source_sets"]
            stage = sources.get("stages", {}).get("fpga_metrics", {})
            override = stage.get("ordered_override", {}).get("files")
            names = override or [name for name in
                                 [*sources["files"], *stage.get("include", [])]
                                 if name not in set(stage.get("exclude", []))]
            receipt["published_neutral_sha256"] = sha(published)
        else:
            entries = config["files"]
            names = [item if isinstance(item, str) else item["file"] for item in entries]
            excludes = set(config.get("synth_fpga_metrics_exclude_files") or [])
            names = [name for name in names if name not in excludes]
        missing = [name for name in names if not (source / name).is_file()]
        if missing:
            raise ValueError("missing_configured_files:" + ",".join(missing[:4]))
        ordered = [{"path": name, "sha256": sha(source / name)} for name in names]
        profile = load_profile(key, source) if checked_fpga_profiles else {}
        ordered, _ = project_sources(profile, source, ordered)
        names = [item["path"] for item in ordered]
        receipt["ordered_sources"] = ordered
        if checked_veer_interfaces:
            if frontend != "yosys":
                raise ValueError("veer_interface_requires_yosys_slang")
            receipt["checked_veer_interface"] = checked_veer_interface(row, source, names)
        if checked_veer_classic_abc:
            if not checked_veer_interfaces:
                raise ValueError("classic_veer_requires_checked_interfaces")
            receipt["checked_veer_mapping"] = "classic_abc_lut4"
        if profile:
            receipt["checked_profile_sha256"] = sha(PROFILES)
            receipt["checked_profile_digest"] = profile_digest(profile)
            receipt["checked_profile"] = profile
        includes = (sources.get("include_dirs", []) if published.is_file()
                    else config.get("include_dirs") or [])
        receipt["include_dirs"] = includes
        for name in includes:
            if not (source / name).is_dir():
                raise ValueError("missing_include_dir:" + name)
        vhdl = any(Path(name).suffix.lower() in {".vhd", ".vhdl"} for name in names)
        if vhdl and key not in {"ReonV", "neorv32"} and not (key == "NOEL-V" and profile):
            raise ValueError("vhdl_requires_reviewed_conversion")
        if vhdl:
            receipt["vhdl_conversion"] = (
                convert_reon_vhdl(config, config_path, source, output, names)
                if key == "ReonV" else
                convert_neorv32_vhdl(config, source, output, names)
                if key == "neorv32" else
                convert_noel_vhdl(config, source, output, names, profile))
            if key == "ReonV" and profile and receipt["vhdl_conversion"]["generics"] != profile["conversion_generic"]:
                raise ValueError("reon_checked_generic_changed")
        defines = (neutral.get("tool_options", {}).get("fpga_metrics", {}).get("defines", [])
                   if published.is_file() else
                   [*(config.get("defines") or []),
                    *(config.get("synth_fpga_metrics_defines") or [])])
        if any(not isinstance(d, str) or not re.fullmatch(r"[A-Za-z_][A-Za-z0-9_]*(?:=[A-Za-z0-9_.+\-]+)?", d)
               for d in defines):
            raise ValueError("unsupported_define")
        if key == "NF5" and profile and "`ifdef SIMULATION" not in (source / "src/top/Core.v").read_text():
            raise ValueError("nf5_interface_branch_changed")
        if any(name in defines for name in profile.get("defines", [])):
            raise ValueError("checked_profile_define_already_selected")
        defines = [*defines, *profile.get("defines", [])]
        constraint = output / "clock.lpf"
        clock = config.get("clock_port")
        if key == "ReonV":
            receipt["clock_evidence"] = reon_clock_evidence(source)
            constraint.write_text('FREQUENCY PORT "gclk2" 50.0 MHz;\n'
                                  'FREQUENCY PORT "clk2" 50.0 MHz;\n')
        elif key == "neorv32":
            if sha(NEORV_CLOCK) != NEORV_CLOCK_SHA:
                raise ValueError("neorv32_clock_constraint_changed")
            top_source = source / "rtl/core/neorv32_cpu.vhd"
            if not re.search(r"\bclk_i\s*:\s*in\s+std_ulogic", top_source.read_text()):
                raise ValueError("neorv32_clock_top_port_unbound")
            receipt["clock_evidence"] = {
                "selected_top_source": str(top_source.relative_to(source)),
                "selected_top_sha256": sha(top_source),
                "ooc_active_ports": ["clk_i"], "target_mhz": 25.0,
                "scope": "bare core internal clock only; board IO paths unqualified"}
            constraint.write_bytes(NEORV_CLOCK.read_bytes())
        elif key == "PipyV":
            receipt["clock_evidence"] = pipyv_clock_evidence(source)
            constraint.write_text('FREQUENCY PORT "clk_in" 100.0 MHz;\n')
        else:
            constraint.write_text(f'FREQUENCY PORT "{clock}" 25.0 MHz;\n'
                                  if isinstance(clock, str) and re.fullmatch(r"[A-Za-z_][A-Za-z0-9_]*", clock)
                                  else "# no source-backed clock port; resource metrics only\n")
        receipt["constraint_sha256"] = sha(constraint)
        argv = [sys.executable, str(PERF / "main.py"), "--flow", "fpga",
                "--technology", "colorlight_i9", "--top", row["top_module"],
                "--files", *([receipt["vhdl_conversion"]["converted_path"]] if vhdl else
                             [str(source / name) for name in names]),
                "--fpga-frontend", frontend, "--no-bitstream", "--constraint",
                str(constraint), "--reports", "--report-path", "reports",
                "--nextpnr-timeout", str(nextpnr_timeout)]
        if includes:
            argv += ["--include-dirs", *(str(source / name) for name in includes)]
        if defines:
            argv += ["--defines", *defines]
        profile_parameters = parameter_tokens(profile, "yosys")
        if profile_parameters and not vhdl:
            argv += ["--top-params", *profile_parameters]
        if config.get("synth_fpga_latches") == "warn":
            argv += ["--fpga-latches", "warn"]
        if config.get("synth_fpga_slang_multi_unit"):
            argv.append("--fpga-slang-multi-unit")
        if config.get("synth_fpga_slang_top_interface_ports") or checked_veer_interfaces:
            argv.append("--fpga-slang-top-interface-ports")
        if checked_veer_classic_abc:
            argv.append("--fpga-classic-abc")
        if config.get("synth_fpga_slang_args"):
            argv += ["--fpga-slang-args", " ".join(config["synth_fpga_slang_args"])]
        if key in {"ReonV", "neorv32"}:
            argv.append("--normalize-record-ports")
        image_refs = set()
        for name in names:
            text = (source / name).read_text(errors="ignore")
            image_refs.update(re.findall(r'\$readmem[hb]\s*\(\s*"([^"]+)"', text))
        images = {}
        for reference in sorted(image_refs):
            if Path(reference).name != reference:
                continue
            declared = (config.get("synth_memory_images") or {}).get(reference)
            for candidate in ([source / declared] if declared else
                              [source / reference, source / "src" / reference]):
                if candidate.is_file():
                    shutil.copy2(candidate, output / reference)
                    images[reference] = sha(output / reference)
                    break
        images.update(stage_images(profile, source, output))
        receipt["staged_images"] = images
        env = dict(os.environ, YOSYS_EXE=str(TOOLCHAIN / "bin/yosys"),
                   NEXTPNR_ECP5_EXE=str(TOOLCHAIN / "bin/nextpnr-ecp5"),
                   RVBENCH_TOOLCHAIN_DIR=str(TOOLCHAIN))
        if frontend == "synlig":
            synlig = Path(env.get("SYNLIG_EXE", ""))
            if not synlig.is_file():
                raise ValueError("synlig_executable_missing")
            receipt["frontend_executable"] = {"path": str(synlig),
                                              "sha256": sha(synlig)}
        execution = command(argv, cwd=output,
                            timeout=wall_timeout or (180 if key == "cva6" else 120),
                            log=output / "run.log", env=env)
        receipt["execution"] = execution
        reports = output / "reports"
        receipt["artifacts"] = {p.name: sha(p) for p in reports.glob("*") if p.is_file()}
        if key in {"ReonV", "neorv32"}:
            receipt["derived_artifacts"] = {
                name: sha(output / "build" / name)
                for name in ("colorlight_i9.nextpnr.json", "colorlight_i9.pnr_port_map.json",
                             "colorlight_i9.pnr.json")
                if (output / "build" / name).is_file()}
            report = reports / "colorlight_i9_place_route.json"
            exported = output / "build" / "colorlight_i9.pnr.json"
            normalized = output / "build" / "colorlight_i9.nextpnr.json"
            mapping = output / "build" / "colorlight_i9.pnr_port_map.json"
            if execution["exit_code"] == 0 and report.is_file():
                sys.path.insert(0, str(PERF))
                from core.backends.fpga.metrics_results import normalize_fpga_metrics

                if not exported.is_file() or exported.stat().st_size == 0:
                    raise ValueError("missing_post_pnr_json")
                json.loads(exported.read_text())
                port_map = json.loads(mapping.read_text())
                if port_map["normalized_sha256"] != sha(normalized):
                    raise ValueError("normalized_netlist_changed")
                if not port_map["port_names"]:
                    raise ValueError("missing_record_port_mapping")
                mapped = output / "build" / "colorlight_i9.synth.json"
                if port_map["source_sha256"] != sha(mapped):
                    raise ValueError("mapped_netlist_changed")
                reverse = {new: old for old, new in port_map["port_names"].items()}
                if len(reverse) != len(port_map["port_names"]):
                    raise ValueError("record_port_collision")
                reconstructed = json.loads(normalized.read_text())
                ports = reconstructed["modules"][row["top_module"]]["ports"]
                reconstructed["modules"][row["top_module"]]["ports"] = {
                    reverse.get(name, name): value for name, value in ports.items()}
                if reconstructed != json.loads(mapped.read_text()):
                    raise ValueError("record_port_reconstruction_mismatch")
                receipt["record_port_reconstruction"] = "exact_document_match"
                source_digest = hashlib.sha256(json.dumps(
                    receipt["ordered_sources"], sort_keys=True).encode()).hexdigest()
                target_digest = hashlib.sha256(json.dumps(
                    {"technology": "colorlight_i9", "constraint_sha256": sha(constraint)},
                    sort_keys=True).encode()).hexdigest()
                csv_report = reports / "colorlight_i9_report.csv"
                target_mhz = receipt["clock_evidence"]["target_mhz"]
                selected_clocks = receipt["clock_evidence"]["ooc_active_ports"]
                binding = ({"ports": selected_clocks} if len(selected_clocks) > 1
                           else {"port": selected_clocks[0]})
                qualified = normalize_fpga_metrics(
                    report_path=csv_report.resolve(), report_sha256=sha(csv_report),
                    pnr_path=report.resolve(), pnr_sha256=sha(report),
                    source_digest=source_digest, target_digest=target_digest,
                    target_clock_mhz=target_mhz, last_stage="place",
                    clock_binding={**binding,
                                   "source_verified": True,
                                   "constraint_verified": True,
                                   "source_sha256": receipt["clock_evidence"]["selected_top_sha256"],
                                   "constraint_sha256": sha(constraint)})
                receipt["clock_evidence"]["reported_clocks"] = json.loads(
                    report.read_text())["fmax"]
                receipt["qualified_timing"] = qualified["timing"]
                qualified_path = output / "qualified_metrics.json"
                qualified_path.write_text(
                    json.dumps(qualified, indent=2, sort_keys=True) + "\n")
                receipt["qualified_metrics_sha256"] = sha(qualified_path)
        if key == "PipyV" and execution["exit_code"] == 0:
            report = reports / "colorlight_i9_place_route.json"
            csv_report = reports / "colorlight_i9_report.csv"
            if report.is_file():
                sys.path.insert(0, str(PERF))
                from core.backends.fpga.metrics_results import normalize_fpga_metrics

                source_digest = hashlib.sha256(json.dumps(
                    receipt["ordered_sources"], sort_keys=True).encode()).hexdigest()
                target_digest = hashlib.sha256(json.dumps(
                    {"technology": "colorlight_i9", "constraint_sha256": sha(constraint)},
                    sort_keys=True).encode()).hexdigest()
                qualified = normalize_fpga_metrics(
                    report_path=csv_report.resolve(), report_sha256=sha(csv_report),
                    pnr_path=report.resolve(), pnr_sha256=sha(report),
                    source_digest=source_digest, target_digest=target_digest,
                    target_clock_mhz=100.0, last_stage="place",
                    clock_binding={"port": "clk_in", "source_verified": True,
                                   "constraint_verified": True,
                                   "source_sha256": PIPY_CPU_SHA,
                                   "constraint_sha256": sha(constraint)})
                receipt["qualified_timing"] = qualified["timing"]
                qualified_path = output / "qualified_metrics.json"
                qualified_path.write_text(json.dumps(qualified, indent=2, sort_keys=True) + "\n")
                receipt["qualified_metrics_sha256"] = sha(qualified_path)
        if execution["exit_code"] == 0:
            receipt["status"] = ("placed" if
                (reports / "colorlight_i9_place_route.json").is_file() else "synthesis_only")
        elif execution["timed_out"]:
            receipt["status"] = "timeout"
        elif "empty_mapped_top:" in (output / "run.log").read_text(errors="replace"):
            receipt["status"] = "design_not_preserved"
            receipt["reason"] = "empty_mapped_top"
        else:
            receipt["status"] = "metrics_failed"
    except Exception as exc:
        receipt["status"] = ("qualification_failed" if "execution" in receipt
                             else "preflight_blocked")
        receipt["reason"] = str(exc)
    (output / "result.json").write_text(json.dumps(receipt, indent=2) + "\n")
    return receipt


def classify_saved_run(output: Path) -> dict:
    """Classify a saved corpus attempt without changing its immutable receipt."""
    receipt_path = output / "result.json"
    receipt = json.loads(receipt_path.read_text())
    log = output / "run.log"
    conversion = output / "vhdl_conversion.log"
    if not conversion.is_file():
        conversion = output / "vhdl_synth.log"
    evidence = log if log.is_file() else conversion if conversion.is_file() else None
    lines = evidence.read_text(errors="replace").splitlines() if evidence else []
    flow_path = output / "reports/colorlight_i9_flow.json"
    flow = json.loads(flow_path.read_text()) if flow_path.is_file() else {}
    attempts = flow.get("attempts", [])
    read_completed = any(item.get("read_completed") is True for item in attempts)
    report = output / "reports/colorlight_i9_place_route.json"
    mapped = output / "build/colorlight_i9.synth.json"

    def result(code: str, owner: str, stage: str, pattern: str | None = None) -> dict:
        selected = next(((index, line.strip()) for index, line in enumerate(lines, 1)
                         if pattern and re.search(pattern, line, re.I)), None)
        return {"code": code, "owner": owner, "stage": stage,
                "receipt_sha256": sha(receipt_path),
                "evidence": ({"path": str(evidence), "sha256": sha(evidence),
                              "line_number": selected[0], "line": selected[1]}
                             if evidence and selected else None)}

    if mapped.is_file():
        document = json.loads(mapped.read_text())
        module = document.get("modules", {}).get(receipt.get("top"), {})
        if isinstance(module.get("cells"), dict) and not module["cells"]:
            return result("empty_mapped_top", "source_profile", "synthesis")
    if receipt.get("execution", {}).get("timed_out") or receipt.get("status") == "timeout":
        return result("execution_timeout", "execution_profile",
                      "synthesis" if (output / "build/rvbench_read_ok").is_file()
                      else "frontend")
    if receipt.get("execution", {}).get("exit_code", 0) < 0:
        return result("execution_interrupted", "execution_profile", "frontend",
                      r"Replacing memory|ERROR:")
    if receipt.get("status") == "preflight_blocked":
        if conversion.is_file():
            return result("vhdl_conversion_index" if any(re.search(
                r"index.*out of bounds", line, re.I) for line in lines) else
                "vhdl_conversion_failed", "source_or_backend_review",
                "conversion", r"index.*out of bounds|error:")
        return result("input_preflight_failed", "input_profile", "preflight")
    if "converted Verilog references missing" in receipt.get("reason", ""):
        return result("unresolved_converted_module", "conversion_profile",
                      "conversion")
    if report.is_file() and report.stat().st_size:
        return result("none", "none", "placed")
    if any("std::invalid_argument" in line for line in lines):
        return result("backend_export_crash", "backend", "place",
                      r"std::invalid_argument")
    if any("no BELs remaining to implement cell type" in line for line in lines):
        return result("target_capacity_exceeded", "target_profile", "place",
                      r"no BELs remaining to implement cell type")
    if any("nextpnr did not complete" in line for line in lines):
        return result("placement_incomplete", "execution_or_target_review", "place",
                      r"nextpnr did not complete")
    if any(re.search(r"Latch inferred", line, re.I) for line in lines) and read_completed:
        return result("latch_rejected", "source_or_target_review", "synthesis",
                      r"ERROR: Latch inferred")
    if any("unconnected interface port" in line for line in lines):
        return result("unbound_top_interface", "source_profile", "frontend",
                      r"unconnected interface port")
    if any("unroll limit" in line for line in lines):
        return result("frontend_unroll_limit", "source_or_frontend_review",
                      "frontend", r"unroll limit")
    if attempts and not read_completed:
        return result("frontend_incompatible", "frontend_profile", "frontend",
                      r"Internal frontend error|ERROR: syntax error|ERROR: reading net state")
    if receipt.get("status") in {"metrics_pass", "synthesis_only"}:
        return result("implementation_unavailable", "backend", "place")
    return result("synthesis_failed", "source_or_backend_review", "synthesis",
                  r"ERROR:")


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("root", type=Path)
    parser.add_argument("--start", type=int, default=1)
    parser.add_argument("--stop", type=int, default=30)
    parser.add_argument("--nextpnr-timeout", type=int, default=60)
    parser.add_argument("--wall-timeout", type=int)
    parser.add_argument("--checked-fpga-profiles", action="store_true",
                        help="Replay the five byte-pinned source/configuration follow-up profiles")
    parser.add_argument("--fpga-frontend", choices=("yosys", "synlig"),
                        default="yosys", help="Select the synthesis frontend for a pinned replay")
    parser.add_argument("--checked-veer-interfaces", action="store_true",
                        help="Enable the source-pinned VeeR top-level interface Slang profile")
    parser.add_argument("--checked-veer-classic-abc", action="store_true",
                        help="Use the checked VeeR profile with explicit classic ABC mapping")
    parser.add_argument("--classify-existing", action="store_true",
                        help="Classify saved run receipts without executing tools")
    args = parser.parse_args()
    if args.nextpnr_timeout <= 0 or (args.wall_timeout is not None and args.wall_timeout <= 0):
        parser.error("timeouts must be positive")
    root = args.root.resolve()
    root.mkdir(parents=True, exist_ok=True)
    rows = list(csv.DictReader(AUDIT.open(newline="")))
    if args.classify_existing:
        classifications = {}
        for row in rows:
            rank = int(row["rank"])
            if args.start <= rank <= args.stop:
                output = root / "runs" / f'{rank:02d}-{row["config_key"]}'
                if not (output / "result.json").is_file():
                    parser.error("missing saved receipt: " + str(output))
                classifications[row["config_key"]] = classify_saved_run(output)
        print(json.dumps(classifications, indent=2))
        return
    for row in rows:
        rank = int(row["rank"])
        if args.start <= rank <= args.stop:
            result = run_one(row, root, nextpnr_timeout=args.nextpnr_timeout,
                             wall_timeout=args.wall_timeout,
                             checked_fpga_profiles=args.checked_fpga_profiles,
                             frontend=args.fpga_frontend,
                             checked_veer_interfaces=args.checked_veer_interfaces,
                             checked_veer_classic_abc=args.checked_veer_classic_abc)
            print(f'{rank:02d} {row["config_key"]}: {result["status"]} '
                  f'{result.get("reason", "")}', flush=True)


if __name__ == "__main__":
    main()
