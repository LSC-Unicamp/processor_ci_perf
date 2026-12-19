"""Check riscv_fpga's pinned same-top ASIC and FPGA metrics compile inputs."""

from __future__ import annotations

import argparse
from copy import deepcopy
import gzip
import hashlib
import json
import re
import subprocess
from pathlib import Path

if __package__ in (None, ""):
    import sys

    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))


from core.discovery.frontend_inputs import capture_frontend_inputs, compare_compile_inputs
from core.discovery.verilog import SourceDiscoveryError
from scripts.discover_verilog_stage_deltas import discover
from scripts.verify_final_compile_inputs import PREAMBLE_SHA, CANONICALIZE_SHA


ARTIFACTS = Path(__file__).resolve().parents[1] / "docs/phase0/artifacts"
ROM_SHA256 = "5fbc9a32dfde6899b697ccc69d223cd9f8637562f795f034d0d6028bf6c9fd86"
ORFS_IMAGE = "rv-bench:cf84007"
ORFS_IMAGE_ID = "sha256:7aebc8b99f99d4d516b79edb7d0d39d2b1cb1fb6db412712bb550a7e1d697e2c"
CLOCKGATE_SHA256 = "e65a51575b36be6d1ddc330a0df9805ec5737dd987d4e2227fa058018cca00ad"


def _sha(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def _tcl_list(text: str, name: str) -> list[str]:
    match = re.search(rf'^set {name} \[list ([^\n]*)\]$', text, re.MULTILINE)
    if match is None:
        raise SourceDiscoveryError(f"missing final Tcl input: {name}")
    values = re.findall(r'"([^"\n]+)"', match.group(1))
    if match.group(1).strip() != " ".join(f'"{value}"' for value in values):
        raise SourceDiscoveryError(f"invalid final Tcl input: {name}")
    return values


def _same_sources(actual: list[str], expected: list[str], *, stage: str) -> None:
    if actual != expected:
        raise SourceDiscoveryError(f"final {stage} source order differs from graph")


def _orfs_command(scratch: Path) -> dict:
    """Recover Slang arguments from effective Make exports and pinned Tcl."""
    image = subprocess.run(["docker", "image", "inspect", ORFS_IMAGE,
                            "--format", "{{.Id}}"], capture_output=True,
                           text=True, timeout=30)
    if image.returncode or image.stdout.strip() != ORFS_IMAGE_ID:
        raise SourceDiscoveryError("ORFS image differs from selected run")
    rule = ('print-pins:\n\t@env | grep -E '
            '"^(DESIGN_NAME|SYNTH_HDL_FRONTEND|SYNTH_SLANG_ARGS|VERILOG_FILES|'
            'VERILOG_FILES_FILE|VERILOG_INCLUDE_DIRS|VERILOG_DEFINES|'
            'VERILOG_TOP_PARAMS|CLKGATE_MAP_FILE|ADDITIONAL_LIBS|'
            'SYNTH_BLACKBOXES|SYNTH_MEMORY_MAX_BITS|SCRIPTS_DIR)="')
    command = ["docker", "run", "--rm", "-v", f"{scratch.resolve()}:/work:ro",
               "-w", "/work/prepared/src", ORFS_IMAGE, "make", "-s",
               "--file=/rv-bench/toolchain/openroad-flow-scripts/flow/Makefile",
               "DESIGN_CONFIG=openroad.mk", f"--eval={rule}", "print-pins"]
    run = subprocess.run(command, capture_output=True, text=True, timeout=60)
    if run.returncode:
        raise SourceDiscoveryError("cannot recover ORFS Make exports")
    variables = dict(line.split("=", 1) for line in run.stdout.splitlines() if "=" in line)
    expected = {"DESIGN_NAME": "riscv", "SYNTH_HDL_FRONTEND": "slang",
                "SYNTH_SLANG_ARGS": "-F /work/prepared/src/rtl.f",
                "VERILOG_FILES": "", "VERILOG_FILES_FILE": "/work/prepared/src/rtl.f",
                "VERILOG_INCLUDE_DIRS": "/work/prepared/src",
                "SYNTH_MEMORY_MAX_BITS": "65536",
                "CLKGATE_MAP_FILE": "/rv-bench/toolchain/openroad-flow-scripts/flow/platforms/asap7/yoSys/cells_clkgate_R.v",
                "SCRIPTS_DIR": "/rv-bench/toolchain/openroad-flow-scripts/flow/scripts"}
    if (any(variables.get(key) != value for key, value in expected.items())
            or any(variables.get(key) for key in ("VERILOG_DEFINES", "VERILOG_TOP_PARAMS",
                                                "ADDITIONAL_LIBS", "SYNTH_BLACKBOXES"))):
        raise SourceDiscoveryError("ORFS Make exports changed")
    script_paths = [expected["SCRIPTS_DIR"] + "/synth_preamble.tcl",
                    expected["SCRIPTS_DIR"] + "/synth_canonicalize.tcl"]
    hashes = subprocess.run(["docker", "run", "--rm", ORFS_IMAGE, "sha256sum",
                             *script_paths], capture_output=True, text=True, timeout=30)
    if (hashes.returncode or [line.split()[0] for line in hashes.stdout.splitlines()]
            != [PREAMBLE_SHA, CANONICALIZE_SHA]):
        raise SourceDiscoveryError("ORFS Slang command builder changed")
    clockgate = subprocess.run(["docker", "run", "--rm", ORFS_IMAGE, "sha256sum",
                                expected["CLKGATE_MAP_FILE"]], capture_output=True,
                               text=True, timeout=30)
    if clockgate.returncode or not clockgate.stdout.split() or clockgate.stdout.split()[0] != CLOCKGATE_SHA256:
        raise SourceDiscoveryError("ORFS target clock-gate source changed")
    args = ["-D", "SYNTHESIS", "--keep-hierarchy", "--compat=vcs",
            "--ignore-assertions", "--top", "riscv", "-I/work/prepared/src",
            expected["CLKGATE_MAP_FILE"], "-F", expected["VERILOG_FILES_FILE"]]
    return {"image": ORFS_IMAGE, "image_id": ORFS_IMAGE_ID,
            "clockgate_sha256": CLOCKGATE_SHA256, "make_exports": variables,
            "synth_preamble_sha256": PREAMBLE_SHA,
            "synth_canonicalize_sha256": CANONICALIZE_SHA,
            "read_slang_args_reconstructed": args}


def verify_private_correction(*, original_root: Path, asic_scratch: Path,
                              fpga_run: Path, spec: dict, yosys: Path) -> dict:
    """Keep the corrected-source result separate from the published pins."""
    original = (original_root / "src/mandelbrot.v").read_bytes()
    target = b"state = STATE_LAST;"
    if original.count(target) != 1:
        raise SourceDiscoveryError("one-token correction preimage changed")
    corrected = original.replace(target, b"state <= STATE_LAST;", 1)
    work = asic_scratch.resolve(strict=True) / "prepared"
    fpga = fpga_run.resolve(strict=True)
    corrected_sha = hashlib.sha256(corrected).hexdigest()
    for root in (work, fpga):
        if (root / "src/mandelbrot.v").read_bytes() != corrected:
            raise SourceDiscoveryError("private correction differs between stages")
        if _sha(root / "rom.txt") != ROM_SHA256:
            raise SourceDiscoveryError("private candidate ROM differs")
        for name, digest in spec["candidate_sha256"].items():
            if name == "src/mandelbrot.v":
                continue
            if _sha(root / name) != digest:
                raise SourceDiscoveryError(f"private candidate changed another source: {name}")
    candidate_spec = deepcopy(spec)
    candidate_spec["candidate_sha256"]["src/mandelbrot.v"] = corrected_sha
    candidate_spec["prepared_patch_sha256"] = None  # private, unpublished correction
    graph = discover(candidate_spec, source_root=work, yosys=yosys)
    asic = graph["stages"]["asic"]["selected_files"]
    fpga_files = graph["stages"]["fpga_metrics"]["selected_files"]
    if asic != spec["candidate_files"] or fpga_files != ["src/ciscv.v", "src/eeprom.v", "src/mandelbrot.v"]:
        raise SourceDiscoveryError("private correction changed selected providers")
    if any(b"`include" in (work / name).read_bytes() for name in asic):
        raise SourceDiscoveryError("private candidate introduced a textual include")
    filelist = work / "src/rtl.f"
    if filelist.read_text().splitlines() != ["/work/prepared/" + name for name in asic]:
        raise SourceDiscoveryError("private candidate ORFS filelist changed")
    check = work / "src/reports/asap7/riscv/base/synth_check.txt"
    mapped = work / "src/results/asap7/riscv/base/1_2_yosys.v"
    odb = work / "src/results/asap7/riscv/base/1_synth.odb"
    canonicalize = work / "src/logs/asap7/riscv/base/1_1_yosys_canonicalize.log"
    if ("Found and reported 0 problems." not in check.read_text()
            or "Executing SLANG frontend." not in canonicalize.read_text()
            or not mapped.is_file() or not odb.is_file()):
        raise SourceDiscoveryError("private candidate ORFS synth did not complete")
    fpga_script = fpga / "yosys_verilog.tcl"
    script_text = fpga_script.read_text()
    actual = []
    for name in _tcl_list(script_text, "rvbench_files"):
        path = Path(name).resolve(strict=True)
        if not path.is_relative_to(fpga):
            raise SourceDiscoveryError("private FPGA script escaped run root")
        actual.append(path.relative_to(fpga).as_posix())
    _same_sources(actual, fpga_files, stage="private FPGA script")
    if (_tcl_list(script_text, "rvbench_defines") != ["-DPROCESSOR_CI"]
            or _tcl_list(script_text, "rvbench_includes") != [f"-I{fpga}/src"]
            or f"yosys synth_ecp5 -json build/colorlight_i9.synth.json -top {spec['top']}" not in script_text
            or (fpga / "build/rvbench_effective_parser").read_text().strip() != "read_verilog_sv"):
        raise SourceDiscoveryError("private FPGA final settings differ")
    log = fpga / "reports/colorlight_i9_synthesis.log"
    log_text = log.read_text()
    reads = re.findall(r"^\d+\. Executing Verilog-2005 frontend: (.+)$",
                       log_text, re.MULTILINE)
    _same_sources([Path(name).resolve().relative_to(fpga).as_posix()
                   for name in reads[:len(fpga_files)]], fpga_files,
                  stage="private FPGA log")
    if "Found and reported 0 problems." not in log_text:
        raise SourceDiscoveryError("private FPGA synthesis did not pass")
    argv = json.loads((fpga / "argv.json").read_text())
    _same_sources(argv["selected_files"], fpga_files, stage="private FPGA argv")
    tokens = argv["argv"]
    for flag, value in (("--top", "riscv"), ("--defines", "PROCESSOR_CI"),
                        ("--fpga-frontend", "yosys")):
        if tokens.count(flag) != 1 or tokens[tokens.index(flag) + 1] != value:
            raise SourceDiscoveryError(f"private FPGA argv changed: {flag}")
    if "--nextpnr-args=--seed 1" not in tokens:
        raise SourceDiscoveryError("private FPGA seed changed")
    return {
        "kind": "unpublished-private-source-correction",
        "correction": "src/mandelbrot.v:66 state = STATE_LAST; -> state <= STATE_LAST;",
        "original_source_sha256": spec["candidate_sha256"]["src/mandelbrot.v"],
        "corrected_source_sha256": corrected_sha, "top": spec["top"],
        "asic_sources": asic, "fpga_metrics_sources": fpga_files,
        "rom_sha256": ROM_SHA256, "orfs_filelist_sha256": _sha(filelist),
        "orfs_canonicalize_log_sha256": _sha(canonicalize),
        "orfs_synth_check_sha256": _sha(check),
        "orfs_mapped_verilog_sha256": _sha(mapped), "orfs_mapped_odb_sha256": _sha(odb),
        "fpga_final_script_sha256": _sha(fpga_script),
        "fpga_synthesis_log_sha256": _sha(log),
        "fpga_report_sha256": _sha(fpga / "reports/colorlight_i9_report.csv"),
        "status": "both final synthesis inputs and runs verified; correction not published",
    }


def verify(*, source_root: Path, fpga_run: Path, yosys: Path,
           asic_log: Path | None = None, orfs_scratch: Path | None = None,
           candidate_asic: Path | None = None, candidate_fpga: Path | None = None) -> dict:
    root = source_root.resolve(strict=True)
    fpga_run = fpga_run.resolve(strict=True)
    spec = json.loads((ARTIFACTS / "riscv_fpga_qualified_discovery_inputs.json").read_text())
    graph = discover(spec, source_root=root, yosys=yosys)
    if graph["source_revision"] != "def2d90ed133fc0c052478dcbe6663295cdf8c21":
        raise SourceDiscoveryError("riscv_fpga source revision changed")
    receipts = {}
    for stage in ("asic", "fpga_metrics"):
        selected = graph["stages"][stage]["selected_files"]
        job = {"top": spec["top"], "frontend": "yosys", "rtl_files": selected,
               "include_dirs": spec["include_dirs"],
               "tool_options": {"defines": spec["stages"][stage]["defines"]}}
        receipts[stage] = capture_frontend_inputs(
            source_root=root, job=job, selected_files=selected,
            yosys=yosys, slang=Path("/opt/oss-cad-suite/bin/slang"),
        )
        if receipts[stage]["consumed_headers"]:
            raise SourceDiscoveryError(f"unexpected selected {stage} textual include")
    comparison = compare_compile_inputs(receipts)
    if (_sha(root / "rom.txt") != ROM_SHA256
            or '$readmemh("rom.txt", memory)' not in (root / "src/rom.v").read_text()):
        raise SourceDiscoveryError("ASIC ROM asset differs from pinned program")

    expected_asic = receipts["asic"]["selected_files"]
    expected_command = ("read_verilog -sv -Isrc " + " ".join(expected_asic)
                        + f"; synth -top {spec['top']} -noabc; check -assert; stat")
    saved_log = ARTIFACTS / "riscv_fpga_final_asic_synth_stdout.log.gz"
    raw_log = gzip.open(saved_log, "rb").read()
    if asic_log is not None and asic_log.read_bytes() != raw_log:
        raise SourceDiscoveryError("retained ASIC log differs from saved artifact")
    asic_text = raw_log.decode()
    if f"-- Running command `{expected_command}' --" not in asic_text:
        raise SourceDiscoveryError("final ASIC Yosys command differs from graph")
    asic_reads = re.findall(r"^\d+\. Executing Verilog-2005 frontend: (.+)$",
                            asic_text, re.MULTILINE)
    _same_sources(asic_reads[:len(expected_asic)], expected_asic, stage="ASIC log")
    if "Found and reported 0 problems." not in asic_text:
        raise SourceDiscoveryError("ASIC structural check did not pass")

    fpga_text = (fpga_run / "yosys_verilog.tcl").read_text()
    expected_fpga = receipts["fpga_metrics"]["selected_files"]
    selected = _tcl_list(fpga_text, "rvbench_files")
    normalized = []
    for name in selected:
        path = Path(name).resolve(strict=True)
        if not path.is_relative_to(fpga_run):
            raise SourceDiscoveryError("FPGA selected source escaped final run")
        relative = path.relative_to(fpga_run).as_posix()
        if _sha(path) != receipts["fpga_metrics"]["source_sha256"].get(relative):
            raise SourceDiscoveryError(f"final FPGA source bytes changed: {relative}")
        normalized.append(relative)
    _same_sources(normalized, expected_fpga, stage="FPGA script")
    if (_tcl_list(fpga_text, "rvbench_includes") != [f"-I{fpga_run}/src"]
            or _tcl_list(fpga_text, "rvbench_defines") != ["-DPROCESSOR_CI"]
            or f"yosys synth_ecp5 -json build/colorlight_i9.synth.json -top {spec['top']}" not in fpga_text
            or "yosys read_verilog -sv {*}$rvbench_includes {*}$rvbench_defines {*}$rvbench_files" not in fpga_text
            or (fpga_run / "build/rvbench_effective_parser").read_text().strip() != "read_verilog_sv"):
        raise SourceDiscoveryError("final FPGA compile settings differ from graph")
    fpga_log = fpga_run / "reports/colorlight_i9_synthesis.log"
    fpga_text_log = fpga_log.read_text()
    fpga_reads = re.findall(r"^\d+\. Executing Verilog-2005 frontend: (.+)$",
                            fpga_text_log, re.MULTILINE)
    _same_sources([Path(name).resolve().relative_to(fpga_run).as_posix()
                   for name in fpga_reads[:len(expected_fpga)]], expected_fpga,
                  stage="FPGA log")
    if "Found and reported 0 problems." not in fpga_text_log:
        raise SourceDiscoveryError("FPGA structural check did not pass")
    saved_argv = json.loads((ARTIFACTS / "riscv_fpga_final_reduced_fpga_argv.json").read_text())
    _same_sources(saved_argv["selected_files"], expected_fpga, stage="saved FPGA argv")
    if json.loads((fpga_run / "argv.json").read_text()) != saved_argv:
        raise SourceDiscoveryError("retained FPGA argv differs from saved artifact")
    result = {
        "kind": "perf-riscv-fpga-final-compile-input-comparison",
        "top": spec["top"], "source_revision": spec["source_revision"],
        "asic": {"source_files": expected_asic,
                 "source_sha256": receipts["asic"]["source_sha256"],
                 "consumed_headers": receipts["asic"]["consumed_headers"],
                 "rom_sha256": ROM_SHA256, "bounded_yosys_command": expected_command,
                 "saved_log_sha256": hashlib.sha256(raw_log).hexdigest(),
                 "profile": "bounded-Yosys-synthesis; ORFS checked separately"},
        "fpga_metrics": {"source_files": expected_fpga,
                         "source_sha256": receipts["fpga_metrics"]["source_sha256"],
                         "consumed_headers": receipts["fpga_metrics"]["consumed_headers"],
                         "defines": receipts["fpga_metrics"]["defines"],
                         "final_script_sha256": _sha(fpga_run / "yosys_verilog.tcl"),
                         "final_log_sha256": _sha(fpga_log),
                         "effective_parser": "read_verilog_sv"},
        "comparison": comparison,
        "publication_status": "unpublished; FPGA metric drift and target constraints remain",
    }
    if orfs_scratch is not None:
        work = orfs_scratch.resolve(strict=True) / "prepared"
        filelist = work / "src/rtl.f"
        config = work / "src/openroad.mk"
        orfs_files = []
        for line in filelist.read_text().splitlines():
            if not line.startswith("/work/prepared/"):
                raise SourceDiscoveryError("ORFS filelist escaped prepared mount")
            relative = line.removeprefix("/work/prepared/")
            path = (work / relative).resolve(strict=True)
            if not path.is_relative_to(work):
                raise SourceDiscoveryError("ORFS source escaped prepared tree")
            if _sha(path) != receipts["asic"]["source_sha256"].get(relative):
                raise SourceDiscoveryError(f"ORFS source bytes differ: {relative}")
            orfs_files.append(relative)
        _same_sources(orfs_files, expected_asic, stage="ORFS filelist")
        if _sha(work / "rom.txt") != ROM_SHA256:
            raise SourceDiscoveryError("ORFS ROM asset differs")
        config_text = config.read_text()
        required = ("export DESIGN_NAME     = riscv",
                    "export SYNTH_HDL_FRONTEND = slang",
                    "export VERILOG_FILES_FILE = /work/prepared/src/rtl.f",
                    "export VERILOG_INCLUDE_DIRS = /work/prepared/src",
                    "-F $(VERILOG_FILES_FILE)")
        if any(item not in config_text for item in required):
            raise SourceDiscoveryError("ORFS generated config differs")
        log = work / "src/logs/asap7/riscv/base/1_1_yosys_canonicalize.log"
        log_text = log.read_text()
        first_error = "mandelbrot.v:66: ERROR: blocking assignment to variable 'state' is not supported after previous non-blocking assignment"
        if "Executing SLANG frontend." not in log_text or first_error not in log_text:
            raise SourceDiscoveryError("ORFS failure log differs from observed boundary")
        result["orfs_attempt"] = {
            "status": "failed during Slang elaboration; no mapped ASIC output",
            "source_files": orfs_files, "consumed_core_headers": [],
            "rom_sha256": ROM_SHA256, "filelist_sha256": _sha(filelist),
            "config_sha256": _sha(config), "canonicalize_log_sha256": _sha(log),
            "first_error": first_error,
            "note": "ORFS adds SYNTHESIS and an asap7 clock-gate target source; this attempt does not qualify final ASIC synthesis",
            "command_evidence": _orfs_command(orfs_scratch),
        }
    if (candidate_asic is None) != (candidate_fpga is None):
        raise SourceDiscoveryError("private candidate requires both stage runs")
    if candidate_asic is not None and candidate_fpga is not None:
        if orfs_scratch is not None and _sha(candidate_asic / "prepared/src/openroad.mk") != _sha(orfs_scratch / "prepared/src/openroad.mk"):
            raise SourceDiscoveryError("private candidate ORFS config changed")
        result["private_correction"] = verify_private_correction(
            original_root=root, asic_scratch=candidate_asic,
            fpga_run=candidate_fpga, spec=spec, yosys=yosys,
        )
        result["private_correction"]["orfs_command_evidence"] = _orfs_command(candidate_asic)
    return result


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source_root", type=Path)
    parser.add_argument("fpga_run", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument("--yosys", type=Path, default=Path("/opt/oss-cad-suite/bin/yosys"))
    parser.add_argument("--asic-log", type=Path)
    parser.add_argument("--orfs-scratch", type=Path)
    parser.add_argument("--candidate-asic", type=Path)
    parser.add_argument("--candidate-fpga", type=Path)
    args = parser.parse_args()
    result = verify(source_root=args.source_root, fpga_run=args.fpga_run,
                    yosys=args.yosys, asic_log=args.asic_log,
                    orfs_scratch=args.orfs_scratch,
                    candidate_asic=args.candidate_asic,
                    candidate_fpga=args.candidate_fpga)
    args.output.write_text(json.dumps(result, indent=2) + "\n")
