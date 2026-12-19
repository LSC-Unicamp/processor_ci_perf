"""Replay the audited 30-core source selections on the Nexys4 DDR Vivado target.

These are out-of-context implementation probes, not board programming or
board I/O timing claims. Raw runs and their receipts stay outside the repo.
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

from run_real_core_fpga_corpus import AUDIT, BENCH, PERF, sha


REFERENCE = Path.home() / ".cache/processorci-perf/corpus30-prepared/runs"
VIVADO = Path("/run/media/gabcro/cum_starved_beast/opt/Xilinx/Vivado/2024.2/bin/vivado")
VIVADO_SHA = "3b15c02533ef5b5bab4a09617086bd431b14aa296e6ea5a29811fe269cf8deb5"
TARGET = "digilent_nexys4_ddr"


def available_bytes() -> int:
    line = next(line for line in Path("/proc/meminfo").read_text().splitlines()
                if line.startswith("MemAvailable:"))
    return int(line.split()[1]) * 1024


def run_command(argv: list[str], output: Path, timeout: int,
                memory_floor_gib: int) -> dict:
    started = time.monotonic()
    log = output / "run.log"
    with log.open("wb") as stream:
        process = subprocess.Popen(argv, cwd=output, stdout=stream,
                                   stderr=subprocess.STDOUT, start_new_session=True,
                                   env={**os.environ, "VIVADO_INSTALL_PATH": str(VIVADO.parent)})
        stop = None
        while process.poll() is None:
            if time.monotonic() - started >= timeout:
                stop = "wall_timeout"
            elif available_bytes() < memory_floor_gib * 1024**3:
                stop = "memory_guard"
            if stop:
                os.killpg(process.pid, signal.SIGTERM)
                try:
                    process.wait(timeout=5)
                except subprocess.TimeoutExpired:
                    os.killpg(process.pid, signal.SIGKILL)
                    process.wait()
                break
            time.sleep(1)
    return {"argv": argv, "exit_code": process.returncode, "stop": stop,
            "memory_floor_gib": memory_floor_gib,
            "wall_seconds": round(time.monotonic() - started, 3),
            "log_sha256": sha(log)}


def run_one(row: dict, root: Path, timeout: int, *, cva6_bender_fpga: bool = False,
            memory_floor_gib: int = 6, repair_checked_failures: bool = False) -> dict:
    rank = int(row["rank"])
    key = row["config_key"]
    output = root / "runs" / f"{rank:02d}-{key}"
    output.mkdir(parents=True, exist_ok=True)
    prior_path = REFERENCE / output.name / "result.json"
    prior = json.loads(prior_path.read_text())
    receipt = {"rank": rank, "config_key": key, "target": TARGET,
               "part": "xc7a100tcsg324-1", "scope": "bare_core_out_of_context",
               "reference_receipt_sha256": sha(prior_path), "status": "unstarted"}
    try:
        if prior["config_sha256"] != row["config_sha256"] or prior["top"] != row["top_module"]:
            raise ValueError("audit_reference_mismatch")
        config = BENCH / row["config_path"]
        if sha(config) != row["config_sha256"]:
            config = REFERENCE.parent / "release-configs" / f"{key}.json"
        if sha(config) != row["config_sha256"]:
            raise ValueError("config_bytes_changed")
        configuration = json.loads(config.read_text())
        source = Path(prior["source_root"]).resolve(strict=True)
        revision = subprocess.check_output(["git", "-C", str(source), "rev-parse", "HEAD"],
                                           text=True).strip()
        if revision != row["source_revision"]:
            raise ValueError("source_revision_changed")
        ordered = prior["ordered_sources"]
        target_includes = prior.get("include_dirs", [])
        target_defines = None
        if cva6_bender_fpga:
            if key != "cva6":
                raise ValueError("Bender FPGA selection is only reviewed for cva6")
            bender = shutil.which("bender")
            if bender is None:
                raise ValueError("bender_unavailable")
            config_target = "cv64a6_imafdc_sv39"
            config_package = f"core/include/{config_target}_config_pkg.sv"
            if not any(item["path"] == config_package for item in ordered):
                raise ValueError("original_cva6_configuration_package_changed")
            bender_argv = [bender, "script", "-t", "fpga", "-t", "xilinx",
                           "-t", "synthesis", "-t", config_target, "flist-plus"]
            script = subprocess.check_output(
                bender_argv, cwd=source, text=True)
            selected = [line for line in script.splitlines() if line.strip()]
            target_includes = [str(Path(line.removeprefix("+incdir+")).relative_to(source))
                               for line in selected if line.startswith("+incdir+")]
            target_defines = [line.removeprefix("+define+") for line in selected
                              if line.startswith("+define+")]
            names = [str(Path(line).relative_to(source)) for line in selected
                     if line.startswith(str(source) + os.sep)]
            if (len(names) != len(set(names))
                    or "common/local/util/tc_sram_fpga_wrapper.sv" not in names
                    or config_package not in names):
                raise ValueError("invalid_bender_fpga_selection")
            wrapper = "core/cva6_processorci.sv"
            adapter_package = "corev_apu/tb/ariane_axi_pkg.sv"
            prior_wrapper = next((item for item in ordered if item["path"] == wrapper), None)
            prior_package = next((item for item in ordered if item["path"] == adapter_package), None)
            if (prior_wrapper is None or sha(source / wrapper) != prior_wrapper["sha256"]
                    or prior_package is None or sha(source / adapter_package) != prior_package["sha256"]):
                raise ValueError("processorci_top_changed")
            names.extend([adapter_package, wrapper])
            ordered = [{"path": name, "sha256": sha(source / name)} for name in names]
            flist_path = output / "bender_flist_plus.txt"
            flist_path.write_text(script)
            receipt["bender_fpga_selection"] = {
                "argv": bender_argv,
                "tool_sha256": sha(Path(bender)), "output_sha256": sha(flist_path),
                "top_append_sha256": prior_wrapper["sha256"],
                "adapter_package_append_sha256": prior_package["sha256"]}
        if not ordered:
            raise ValueError("no_selected_sources")
        if repair_checked_failures and key == "NOEL-V":
            transactors = {
                "NOEL-V": {"lib/grlib/amba/dma2ahb_tp.vhd": "ecad808415b802fd0ec64c5c3a9a3d173108cf2ff9f77a63eef007748d027e7e",
                           "lib/grlib/amba/amba_tp.vhd": "9d01c728f0795efaf90d6af9856a771ec7c6ae8843e30b63ff80f9f4bc8a1d84"},
            }[key]
            for name, expected in transactors.items():
                item = next((item for item in ordered if item["path"] == name), None)
                if item is None or item["sha256"] != expected:
                    raise ValueError("transactor_pin_changed:" + name)
                if any(Path(name).stem.lower() in
                       (source / other["path"]).read_text(errors="replace").lower()
                       for other in ordered if other is not item):
                    raise ValueError("transactor_has_selected_reference:" + name)
                ordered.remove(item)
            receipt["stage_candidate"] = {"excluded_unreferenced_transactors": transactors}
        supplemental_libraries = {}
        if repair_checked_failures and key == "NOEL-V":
            supplement = {
                "lib/techmap/maps/memrwcol.vhd": "681738a75486a782fc84e1653ed1f301afcf6cb435adcc1e16e7183793aae3cb",
                "lib/techmap/inferred/mul_inferred.vhd": "def4eb0773715490923a0e9fbb09cc2ac10840613b0b4ba659f55755a7e9c576",
            }
            for name, digest in supplement.items():
                if any(item["path"] == name for item in ordered) or sha(source / name) != digest:
                    raise ValueError("noel_supplement_changed:" + name)
                supplemental_libraries[name] = "techmap"
            insertion = next(i for i, item in enumerate(ordered)
                             if item["path"] == "lib/techmap/maps/techmult.vhd")
            ordered[insertion:insertion] = [{"path": name, "sha256": digest}
                                           for name, digest in supplement.items()]
            receipt.setdefault("stage_candidates", []).append({
                "resolved_blackbox_sources": supplement})
        paths = []
        effective_ordered = []
        for item in ordered:
            path = source / item["path"]
            if not path.is_file() or sha(path) != item["sha256"]:
                raise ValueError("source_bytes_changed:" + item["path"])
            paths.append(str(path))
            effective_ordered.append({"path": item["path"], "sha256": sha(path)})
        if repair_checked_failures and key == "ReonV":
            conversion_receipt = (Path.home() / ".cache/processorci-perf/"
                                  "corpus30-reon-json-clock-qualified-verified-20261219/"
                                  "runs/23-ReonV/result.json")
            converted_run = json.loads(conversion_receipt.read_text())
            conversion = converted_run["vhdl_conversion"]
            converted = Path(conversion["converted_path"])
            if (sha(conversion_receipt) != "0c8860c1a34ecfc176b087444ec52f199e922171e64366ccac19f7cbe1ecc50b"
                    or converted_run["top"] != row["top_module"]
                    or converted_run["source_revision"] != revision
                    or converted_run["config_sha256"] != row["config_sha256"]
                    or {(item["path"], item["sha256"]) for item in converted_run["ordered_sources"]}
                       != {(item["path"], item["sha256"]) for item in ordered}
                    or conversion["converted_sha256"] != "c08d9133740892b3177a6bdbebc3864b46d773fbcf6077f83b2fe0fc9e51dd21"
                    or sha(converted) != conversion["converted_sha256"]
                    or conversion["ghdl_sha256"] != "6e1c1ea01a4bb1238e146d81d1f45432e04e4bd265a495f95abab17143fe179d"
                    or conversion["generics"] != {"clk2x": "0"}):
                raise ValueError("reon_converted_source_provenance_changed")
            receipt["stage_candidate"] = {
                "converted_verilog": str(converted),
                "conversion_receipt_sha256": sha(conversion_receipt),
                "converted_sha256": sha(converted),
                "conversion_generic": "clk2x=0"}
            paths = [str(converted)]
            effective_ordered = [{"path": "derived:vhdl_converted.v", "sha256": sha(converted)}]
            ordered = []
            target_includes = []
        includes = []
        for name in target_includes:
            path = source / name
            if not path.is_dir():
                raise ValueError("include_dir_missing:" + name)
            includes.append(str(path))
        for name, digest in prior.get("staged_images", {}).items():
            image = prior_path.parent / name
            if not image.is_file() or sha(image) != digest:
                raise ValueError("staged_image_changed:" + name)
            shutil.copy2(image, output / name)
        source_digest = hashlib.sha256(json.dumps(effective_ordered, sort_keys=True).encode()).hexdigest()
        receipt.update({"source_root": str(source), "source_revision": revision,
                        "config_sha256": row["config_sha256"], "top": row["top_module"],
                        "selected_source_digest": source_digest,
                        "source_count": len(paths), "include_dirs": target_includes,
                        "staged_images": prior.get("staged_images", {})})
        argv = [sys.executable, str(PERF / "main.py"), "--flow", "fpga",
                "--technology", TARGET, "--top", row["top_module"],
                "--files", *paths, "--no-bitstream", "--reports",
                "--report-path", "reports"]
        if includes:
            argv += ["--include-dirs", *includes]
        neutral = PERF.parent / "processor_ci_discover/published/core-config/perf/v1" / f"{key.lower()}.json"
        if target_defines is not None:
            defines = target_defines
        elif neutral.is_file() and prior.get("published_neutral_sha256") == sha(neutral):
            defines = json.loads(neutral.read_text()).get("tool_options", {}).get(
                "fpga_metrics", {}).get("defines", [])
        else:
            defines = [*(configuration.get("defines") or []),
                       *(configuration.get("synth_fpga_metrics_defines") or [])]
        if repair_checked_failures and key == "NF5":
            top = source / "src/top/Core.v"
            if sha(top) != "80b13ea83904b5355e0818dd98cee84ec917f0bcae4c714132e8babde97480de":
                raise ValueError("nf5_top_pin_changed")
            if "`ifdef SIMULATION" not in top.read_text() or "SIMULATION" in defines:
                raise ValueError("nf5_interface_branch_changed")
            defines = [*defines, "SIMULATION"]
            receipt["stage_candidate"] = {"define": "SIMULATION", "top_sha256": sha(top)}
        if defines:
            argv += ["--defines", *defines]
        if any(Path(path).suffix.lower() == ".sv" for path in paths):
            argv.append("--vivado-systemverilog")
        if repair_checked_failures and key == "Anfield":
            argv.append("--vivado-systemverilog")
            receipt["stage_candidate"] = {"compile_dialect": "SystemVerilog",
                                          "source_count": len(paths),
                                          "source_digest": source_digest}
        if key == "Cores-VeeR-EL2":
            if ordered[0]["path"] != "config/common_defines.vh":
                raise ValueError("veer_macro_header_order_changed")
            argv.append("--vivado-shared-verilog-unit")
        vhdl_sources = [item["path"] for item in ordered
                        if Path(item["path"]).suffix.lower() in {".vhd", ".vhdl"}]
        if vhdl_sources:
            declared = {item if isinstance(item, str) else item["file"]: item
                        for item in configuration["files"]}
            default_library = configuration.get("work_library", "work")
            libraries = {}
            for name in vhdl_sources:
                item = declared.get(name)
                if item is None and name not in supplemental_libraries:
                    raise ValueError("undeclared_vhdl_library:" + name)
                library = (supplemental_libraries[name] if name in supplemental_libraries else
                           item.get("library", default_library) if isinstance(item, dict)
                           else default_library)
                libraries[str(source / name)] = library
            map_path = output / "vhdl_libraries.json"
            map_path.write_text(json.dumps(libraries, indent=2) + "\n")
            receipt["vhdl_libraries_sha256"] = sha(map_path)
            argv += ["--vivado-vhdl-library-map", str(map_path)]
            standard = configuration.get("language_version", "08")
            if standard in {"93", "93c"}:
                argv += ["--vivado-vhdl-standard", "93"]
            elif standard != "08":
                raise ValueError("unsupported_vhdl_standard:" + str(standard))
            generic_map = configuration.get("generic_map") or {}
            if key == "neorv32" and not generic_map:
                supplement = BENCH / row["config_path"]
                updated = json.loads(supplement.read_text())
                if updated.get("top_module") != row["top_module"] or updated.get("work_library") != default_library:
                    raise ValueError("generic_supplement_identity_mismatch")
                generic_map = updated.get("generic_map") or {}
                receipt["generic_supplement_sha256"] = sha(supplement)
            if generic_map:
                if not isinstance(generic_map, dict):
                    raise ValueError("invalid_generic_map")
                if key == "neorv32":
                    vector_zero = {"VENDOR_ID", "BOOT_ADDR", "DEBUG_PARK_ADDR", "DEBUG_EXC_ADDR"}
                    if any(generic_map.get(name) != "(others => '0')" for name in vector_zero):
                        raise ValueError("neorv32_zero_generic_changed")
                    generic_map = {name: ("32'b" + "0" * 32 if name in vector_zero else value)
                                   for name, value in generic_map.items()}
                    receipt["generic_translation"] = "four pinned 32-bit zero aggregates to Verilog 32'b0 bit strings"
                argv += ["--top-params", *(
                    f"{name}={str(value).lower() if isinstance(value, bool) else value}"
                    for name, value in generic_map.items())]
        if repair_checked_failures and key == "Pequeno-Risco-5":
            image = source / "software/memory/fpga_test.hex"
            if sha(image) != "83939b8be4d13142409849b5afb2d542e12d962bedfab090c29b289bd7e0ea45":
                raise ValueError("pequeno_fpga_image_changed")
            shutil.copy2(image, output / image.name)
            argv += ["--top-params", "MEMORY_FILE=fpga_test.hex"]
            receipt["stage_candidate"] = {"image": str(image.relative_to(source)),
                                          "image_sha256": sha(image),
                                          "top_parameter": "MEMORY_FILE=fpga_test.hex"}
        if repair_checked_failures and key == "NOEL-V":
            grlib_config = source / "lib/grlib/stdlib/config.vhd"
            noel_top = source / "lib/gaisler/noelv/subsys/noelvcpu.vhd"
            if (sha(grlib_config) != "153ab2053bc8ec82438c5fc26becf8831c169fda7640b5ee1792706f1204f751"
                    or sha(noel_top) != "31ba084b7e0e87d8b67f3ac24d8fe3fc4055b9d767845cded0152486035639f4"
                    or "constant CFG_AHBDW     : integer := 32;" not in grlib_config.read_text()
                    or "busw     : integer := 64;" not in noel_top.read_text()):
                raise ValueError("noel_bus_width_source_changed")
            argv += ["--top-params", "busw=32"]
            receipt.setdefault("stage_candidates", []).append({
                "top_parameter": "busw=32", "grlib_config_sha256": sha(grlib_config),
                "noel_top_sha256": sha(noel_top)})
        launch_deadline = time.monotonic() + 30
        while available_bytes() < 12 * 1024**3 and time.monotonic() < launch_deadline:
            time.sleep(1)
        if available_bytes() < 12 * 1024**3:
            raise ValueError("insufficient_launch_memory")
        receipt["execution"] = run_command(argv, output, timeout, memory_floor_gib)
        reports = output / "reports"
        receipt["artifacts"] = {str(p.relative_to(output)): sha(p)
                                for p in sorted(reports.glob("*")) if p.is_file()}
        script = output / "vivado_project.tcl"
        if script.is_file():
            receipt["artifacts"][script.name] = sha(script)
        merged = output / "vivado_merged.sv"
        if merged.is_file():
            receipt["artifacts"][merged.name] = sha(merged)
        marker = reports / "digilent_nexys4_ddr_metrics_stage.txt"
        stage = marker.read_text().splitlines()[0] if marker.is_file() else None
        receipt["stage"] = stage
        execution = receipt["execution"]
        receipt["status"] = (execution["stop"] if execution["stop"] else
                             "routed" if execution["exit_code"] == 0 and stage == "placed_routed"
                             else "synthesis_only" if execution["exit_code"] == 0 and stage == "synthesis_only"
                             else "failed")
        if receipt["status"] != "routed":
            lines = (output / "run.log").read_text(errors="replace").splitlines()
            first = next(((number, line[:500]) for number, line in enumerate(lines, 1)
                          if re.search(r"^\s*(ERROR:|CRITICAL WARNING:)", line, re.I)), None)
            if first is None:
                first = next(((number, line[:500]) for number, line in enumerate(lines, 1)
                              if not line.lstrip().startswith("#")
                              and re.search(r"\bfailed\b|empty_mapped_top:", line, re.I)), None)
            receipt["first_diagnostic"] = ({"line_number": first[0], "text": first[1]}
                                           if first else None)
    except Exception as exc:
        receipt["status"] = "input_blocked" if "execution" not in receipt else "review_failed"
        receipt["reason"] = str(exc)
    (output / "result.json").write_text(json.dumps(receipt, indent=2) + "\n")
    return receipt


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("root", type=Path)
    parser.add_argument("--start", type=int, default=1)
    parser.add_argument("--stop", type=int, default=30)
    parser.add_argument("--timeout", type=int, default=180)
    parser.add_argument("--memory-floor-gib", type=int, default=6)
    parser.add_argument("--cva6-bender-fpga", action="store_true",
                        help="Use the pinned CVA6 Bender FPGA/Xilinx/synthesis list plus the same ProcessorCI top")
    parser.add_argument("--repair-checked-failures", action="store_true",
                        help="Apply byte-pinned source and configuration candidates for the five failed rows")
    args = parser.parse_args()
    if (args.timeout <= 0 or not 1 <= args.memory_floor_gib <= 16
            or args.start < 1 or args.stop > 30 or args.start > args.stop):
        parser.error("invalid bounds")
    if not VIVADO.is_file() or sha(VIVADO) != VIVADO_SHA:
        parser.error("pinned Vivado launcher unavailable")
    root = args.root.resolve()
    rows = list(csv.DictReader(AUDIT.open(newline="")))
    for row in rows:
        rank = int(row["rank"])
        if args.start <= rank <= args.stop:
            output = root / "runs" / f'{rank:02d}-{row["config_key"]}' / "result.json"
            result = (json.loads(output.read_text()) if output.is_file() else
                      run_one(row, root, args.timeout, cva6_bender_fpga=args.cva6_bender_fpga,
                              memory_floor_gib=args.memory_floor_gib,
                              repair_checked_failures=args.repair_checked_failures))
            print(f'{rank:02d} {row["config_key"]}: {result["status"]}', flush=True)


if __name__ == "__main__":
    main()
