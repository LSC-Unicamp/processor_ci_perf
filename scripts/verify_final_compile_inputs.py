"""Verify pinned RISCuinho final ASIC/FPGA compile inputs against run artifacts.

The ORFS command is reconstructed from the retained make exports and the
byte-pinned ORFS Tcl, then executed as a bounded frontend replay. The original
ORFS run did not print its Tcl argument list; this distinction is retained.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import re
import subprocess
import tempfile
from pathlib import Path

if __package__ in (None, ""):
    import sys

    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))


from core.discovery.frontend_inputs import verify_frontend_input_receipt
from core.jobs.source_receipt import capture_source_snapshot
from core.discovery.verilog import SourceDiscoveryError
from scripts.discover_verilog_stage_deltas import discover_checked_jobs


ARTIFACTS = Path(__file__).resolve().parents[1] / "docs/phase0/artifacts"
PREAMBLE_SHA = "91c1fe0d1be79ffe9ede698c74c933c8ce4c488a2b4c8dbcca2b7bbae19f83ee"
CANONICALIZE_SHA = "d2e1bcfa0bf358117a21db9d5ce75997ef69f4059b25a842ecbb725417a6d18a"
_QUOTED = re.compile(r'"([^"\n]+)"')


def _sha(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def _run(argv: list[str], *, timeout: int = 120) -> subprocess.CompletedProcess[str]:
    result = subprocess.run(argv, capture_output=True, text=True, timeout=timeout)
    if result.returncode:
        raise SourceDiscoveryError(f"final input command failed ({result.returncode}): {result.stderr[-350:]}")
    return result


def _relative_source(path: str, *, root: Path) -> str:
    resolved = Path(path).resolve(strict=True)
    if not resolved.is_relative_to(root) or not resolved.is_file():
        raise SourceDiscoveryError(f"final source outside checked tree: {path}")
    return resolved.relative_to(root).as_posix()


def _tcl_list(script: str, name: str) -> list[str]:
    match = re.search(rf"^set {re.escape(name)} \[list ([^\n]*)\]$", script, re.MULTILINE)
    if match is None:
        raise SourceDiscoveryError(f"missing final Tcl list: {name}")
    content = match.group(1)
    values = _QUOTED.findall(content)
    if content.strip() != " ".join(f'"{value}"' for value in values):
        raise SourceDiscoveryError(f"unsupported final Tcl list: {name}")
    return values


def discover_retained_jobs(source_root: Path) -> dict:
    """Rebuild checked selection from the two saved jobs and retained bytes."""
    jobs = {stage: json.loads((ARTIFACTS / f"riscuinho_{stage}_effective_job.json").read_text())
            for stage in ("asic", "fpga_metrics")}
    pinned = json.loads((ARTIFACTS / "riscuinho_discovery_inputs.json").read_text())
    bundle = {
        "kind": "perf-checked-stage-jobs",
        "base_files": pinned["candidate_files"],
        "prepared_patch_sha256": pinned["prepared_patch_sha256"],
        "stages": {stage: {"effective_job": job,
                           "source_snapshot": capture_source_snapshot(job, source_root=source_root)}
                   for stage, job in jobs.items()},
    }
    return discover_checked_jobs(bundle, source_root=source_root,
                                 yosys=Path("/opt/oss-cad-suite/bin/yosys"))


def verify_final_inputs(*, discovered: dict, asic_scratch: Path,
                        fpga_run: Path, image: str, docker: str = "docker") -> dict:
    """Compare executed final inputs with checked discovery for one pinned run."""
    asic_scratch = asic_scratch.resolve(strict=True)
    fpga_run = fpga_run.resolve(strict=True)
    source_root = (asic_scratch / "prepared").resolve(strict=True)
    asic_work = source_root / "src"
    receipts = discovered["checked_frontend_inputs"]
    for receipt in receipts.values():
        verify_frontend_input_receipt(receipt, source_root=source_root)
    top = discovered["asic_fpga_compile_input_comparison"]["top"]
    saved = json.loads((ARTIFACTS / "riscuinho_discovered_asic_synth_receipt.json").read_text())
    if _run([docker, "image", "inspect", image, "--format", "{{.Id}}"],
            timeout=30).stdout.strip() != saved["image_id"]:
        raise SourceDiscoveryError("ORFS image differs from saved run")
    filelist = asic_work / "rtl.f"
    config = asic_work / "openroad.mk"
    if _sha(filelist) != saved["rtl_filelist_sha256"]:
        raise SourceDiscoveryError("retained ORFS filelist changed")
    asic_files = []
    for line in filelist.read_text().splitlines():
        if not line.startswith("/work/prepared/"):
            raise SourceDiscoveryError("ORFS filelist escaped prepared mount")
        host_path = source_root / line.removeprefix("/work/prepared/")
        asic_files.append(_relative_source(str(host_path), root=source_root))
    if (asic_files != saved["ordered_files"]
            or asic_files != receipts["asic"]["selected_files"]):
        raise SourceDiscoveryError("final ORFS sources disagree with checked discovery")
    original_v = asic_work / "results/asap7/RISCuin/base/1_2_yosys.v"
    original_odb = asic_work / "results/asap7/RISCuin/base/1_synth.odb"
    if (_sha(original_v) != saved["reports"]["mapped_verilog_sha256"]
            or _sha(original_odb) != saved["reports"]["mapped_odb_sha256"]):
        raise SourceDiscoveryError("retained ORFS results differ from saved run")

    mount = ["-v", f"{asic_scratch}:/work:ro", "-w", "/work/prepared/src"]
    eval_rule = ('print-pins:\n\t@env | grep -E '
                 '"^(DESIGN_NAME|SYNTH_HDL_FRONTEND|SYNTH_SLANG_ARGS|VERILOG_FILES|'
                 'VERILOG_FILES_FILE|VERILOG_INCLUDE_DIRS|VERILOG_DEFINES|'
                 'VERILOG_TOP_PARAMS|CLKGATE_MAP_FILE|ADDITIONAL_LIBS|'
                 'SYNTH_BLACKBOXES|SCRIPTS_DIR)="')
    make = _run([docker, "run", "--rm", *mount, image, "make", "-s",
                 "--file=/rv-bench/toolchain/openroad-flow-scripts/flow/Makefile",
                 "DESIGN_CONFIG=openroad.mk", f"--eval={eval_rule}", "print-pins"])
    variables = dict(line.split("=", 1) for line in make.stdout.splitlines()
                     if "=" in line)
    expected = {
        "DESIGN_NAME": top, "SYNTH_HDL_FRONTEND": "slang",
        "SYNTH_SLANG_ARGS": "-F /work/prepared/src/rtl.f",
        "VERILOG_FILES_FILE": "/work/prepared/src/rtl.f",
        "VERILOG_FILES": "", "VERILOG_INCLUDE_DIRS": "/work/prepared/src",
        "CLKGATE_MAP_FILE": "/rv-bench/toolchain/openroad-flow-scripts/flow/platforms/asap7/yoSys/cells_clkgate_R.v",
        "SCRIPTS_DIR": "/rv-bench/toolchain/openroad-flow-scripts/flow/scripts",
    }
    if any(variables.get(key) != value for key, value in expected.items()):
        raise SourceDiscoveryError("ORFS make exports differ from pinned profile")
    if any(variables.get(key) for key in ("VERILOG_DEFINES", "VERILOG_TOP_PARAMS",
                                           "ADDITIONAL_LIBS", "SYNTH_BLACKBOXES")):
        raise SourceDiscoveryError("unexpected ORFS compile input")
    preamble = "/rv-bench/toolchain/openroad-flow-scripts/flow/scripts/synth_preamble.tcl"
    canonicalize = "/rv-bench/toolchain/openroad-flow-scripts/flow/scripts/synth_canonicalize.tcl"
    scripts = _run([docker, "run", "--rm", image, "sha256sum", preamble, canonicalize])
    script_hashes = [line.split()[0] for line in scripts.stdout.splitlines()]
    if script_hashes != [PREAMBLE_SHA, CANONICALIZE_SHA]:
        raise SourceDiscoveryError("ORFS command builder changed")
    clockgate_sha = _run([docker, "run", "--rm", image, "sha256sum",
                          expected["CLKGATE_MAP_FILE"]]).stdout.split()[0]
    if clockgate_sha != "e65a51575b36be6d1ddc330a0df9805ec5737dd987d4e2227fa058018cca00ad":
        raise SourceDiscoveryError("ORFS clock-gate input changed")
    slang_args = ["-D", "SYNTHESIS", "--keep-hierarchy", "--compat=vcs",
                  "--ignore-assertions", "--top", top,
                  "-I/work/prepared/src", expected["CLKGATE_MAP_FILE"],
                  "-F", expected["VERILOG_FILES_FILE"]]
    # Exact read_slang list from this byte-pinned ORFS preamble and make exports.
    replay = _run([docker, "run", "--rm", *mount, image, "yosys", "-Q", "-T",
                   "-m", "slang", "-p", "read_slang " + " ".join(slang_args)
                   + f"; hierarchy -check -top {top}; stat"])
    if "Executing SLANG frontend" not in replay.stdout:
        raise SourceDiscoveryError("ORFS Slang replay lacked frontend execution")
    # Slang's standalone dependency emitter shares the source, macro, include,
    # and compatibility inputs. Plugin-only options do not affect this record.
    with tempfile.TemporaryDirectory(prefix="perf-orfs-deps-") as temp:
        _run([docker, "run", "--rm", *mount, "-v", f"{temp}:/out", image,
              "slang", "-D", "SYNTHESIS", "--compat=vcs", "--top", top,
              "-I/work/prepared/src", expected["CLKGATE_MAP_FILE"],
              "-F", expected["VERILOG_FILES_FILE"], "--Minclude", "/out/deps.d"])
        deps = (Path(temp) / "deps.d").read_text().splitlines()
    headers = sorted(set("src/" + name for name in deps))
    if (headers != sorted(receipts["asic"]["consumed_headers"])
            or any(_sha(source_root / name) != receipts["asic"]["consumed_header_sha256"][name]
                   for name in headers)):
        raise SourceDiscoveryError("ORFS header closure differs from checked frontend")

    fpga_script = fpga_run / "yosys_verilog.tcl"
    script_text = fpga_script.read_text()
    fpga_source_root = Path(_tcl_list(script_text, "rvbench_files")[0]).parents[1].resolve()
    fpga_files = [_relative_source(name, root=fpga_source_root)
                  for name in _tcl_list(script_text, "rvbench_files")]
    includes = _tcl_list(script_text, "rvbench_includes")
    defines = _tcl_list(script_text, "rvbench_defines")
    if (fpga_files != receipts["fpga_metrics"]["selected_files"]
            or includes != [f"-I{fpga_source_root}/src"]
            or defines != ["-D" + x for x in receipts["fpga_metrics"]["defines"]]
            or f"yosys synth_ecp5 -json build/colorlight_i9.synth.json -top {top}" not in script_text
            or "yosys read_verilog -sv {*}$rvbench_includes {*}$rvbench_defines {*}$rvbench_files" not in script_text
            or (fpga_run / "build/rvbench_effective_parser").read_text().strip() != "read_verilog_sv"):
        raise SourceDiscoveryError("final FPGA script differs from checked discovery")
    for name in fpga_files:
        if _sha(fpga_source_root / name) != receipts["fpga_metrics"]["source_sha256"][name]:
            raise SourceDiscoveryError(f"final FPGA source bytes changed: {name}")
    for name, digest in receipts["fpga_metrics"]["consumed_header_sha256"].items():
        if _sha(fpga_source_root / name) != digest:
            raise SourceDiscoveryError(f"final FPGA header bytes changed: {name}")
    fpga_log = fpga_run / "reports/colorlight_i9_synthesis.log"
    opened = re.findall(r"^\d+\. Executing Verilog-2005 frontend: (.+)$",
                        fpga_log.read_text(), re.MULTILINE)
    if ([_relative_source(name, root=fpga_source_root) for name in opened[:len(fpga_files)]]
            != fpga_files or "Found and reported 0 problems." not in fpga_log.read_text()):
        raise SourceDiscoveryError("executed FPGA frontend differs from final script")
    saved_fpga = json.loads((ARTIFACTS / "riscuinho_discovered_metrics_argv.json").read_text())
    if fpga_files != saved_fpga["selected_files"]:
        raise SourceDiscoveryError("saved FPGA argv differs from final script")
    return {
        "kind": "perf-final-compile-input-comparison", "top": top,
        "asic": {"source_files": asic_files, "consumed_headers": headers,
                 "source_sha256": receipts["asic"]["source_sha256"],
                 "header_sha256": receipts["asic"]["consumed_header_sha256"],
                 "orfs_filelist_sha256": _sha(filelist), "orfs_config_sha256": _sha(config),
                 "orfs_make_exports": variables, "orfs_synth_preamble_sha256": PREAMBLE_SHA,
                 "orfs_synth_canonicalize_sha256": CANONICALIZE_SHA,
                 "orfs_clockgate_sha256": clockgate_sha,
                 "orfs_clockgate_source": expected["CLKGATE_MAP_FILE"],
                 "saved_make_argv": saved["make_argv"],
                 "orfs_read_slang_args_reconstructed": slang_args,
                 "read_slang_replay_stdout_sha256": hashlib.sha256(replay.stdout.encode()).hexdigest(),
                 "original_canonicalize_log_sha256": _sha(asic_work / "logs/asap7/RISCuin/base/1_1_yosys_canonicalize.log"),
                 "mapped_verilog_sha256": _sha(original_v), "mapped_odb_sha256": _sha(original_odb)},
        "fpga_metrics": {"source_files": fpga_files,
                         "source_sha256": receipts["fpga_metrics"]["source_sha256"],
                         "consumed_headers": receipts["fpga_metrics"]["consumed_headers"],
                         "header_sha256": receipts["fpga_metrics"]["consumed_header_sha256"],
                         "final_script_sha256": _sha(fpga_script),
                         "final_log_sha256": _sha(fpga_log),
                         "effective_parser": "read_verilog_sv"},
        "comparison": discovered["asic_fpga_compile_input_comparison"],
        "orfs_command_status": "source-reconstructed-and-replayed; original Tcl argv not logged",
    }


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("asic_scratch", type=Path)
    parser.add_argument("fpga_run", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument("--image", default="rv-bench:cf84007")
    args = parser.parse_args()
    discovered = discover_retained_jobs(args.asic_scratch / "prepared")
    result = verify_final_inputs(
        discovered=discovered,
        asic_scratch=args.asic_scratch, fpga_run=args.fpga_run, image=args.image,
    )
    args.output.write_text(json.dumps(result, indent=2) + "\n")
