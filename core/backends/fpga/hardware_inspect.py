"""Source-bound admission of the selected PicoRV32 board integration graph.

The Phase 0 bitstream demonstrates compilation. It does not establish Wrapper
behavior or physical board operation, so those require separate evidence.
"""

from __future__ import annotations

import gzip
import hashlib
import json
import os
import re
import subprocess
import sys
from pathlib import Path
from typing import Any, Mapping

from processor_ci_configuration_contracts import canonical_digest

from core.board_defines import DEFINES_BY_BOARD
from core.jobs.service import Phase1ServiceError


_CONFIG_SHA = "71b671e2b0ababa573fcfc40dcabff08a7139ec567f0e9008acc76da7ed86867"
_SELECTION_SHA = "6b5f7502292bb2b8f44a46ff96d7573f44a8119f4a550124de2c56930d4e6811"
_V2_RECEIPT_SHA = "255b7b58034c9fbe9b813f8516e09f7153aed85a6c5f74e06c5cb8a7041265d2"
_V2_PROFILE_SHA = "6491b9149aebb0a120f598838e08da11531af12496b782fc8718b023e473c45c"
_LOADER_SHA = "63f66e9321475dfc9cd69149d062f37ed1dbb0f275abf86a1bd5eeb564b6d7b7"
_CORE_SHA = "0836050971b3c6cdd28ac3b1e5719a67fb645161912bef1e472e63995ceb0622"
_WRAPPER_SHA = "094d95ed676e5989dc1d28146ecb569b14baedd1f392e6d957bb40bcf7ff0d58"
_TOOL_SHA = {"yosys": "7c3e3396b38c129dd7485be5a0a0f0da8e495a94c8fd486059e3bea043a588d6",
             "nextpnr-ecp5": "ca7e27ea434997fd00996f80354e2e16f166070692c292678fe305761915d836",
             "ecppack": "3485a54d9015b8f08a6ed1c22155ddc9b8b2d1f210997dd1c9a7c7e95ce86aec"}
_BENCH_REVISION = "28c952785eb2a98d0bbd4bfca1e2750dcc234f5c"
_CORE_REVISION = "87c89acc18994c8cf9a2311e871818e87d304568"
_PORTS = {"clk", "rst", "rx", "tx", "sck", "cs", "mosi", "miso", "rw", "intr"}
_OUTPUTS = {"tx", "miso", "intr"}
_PICO_REPORT_SHA = "10b57fc54e173dc3f1cb917e6e51a69229f92c7164148d22169c2454279317ea"
_PICO_REFERENCE_SHA = "b2973a417f7ae3b142165bc1bb665091928ea6d54dd5f775e07bd66d65f1a81d"
_PICO_REPORT_ID = "d3dc6d8a9bff83a8824ffd4aa5462255868e8524f8a0ff0517c71d035d9b9df7"
_PICO_REFERENCE_ID = "46ccda95e8e7e009f08303e74ac72dfb2fc6efc4d3905cf52fb9b74be9750038"
_WRAPPER_VERIFIER_SOURCE_SHA = {
    "core/reporting/pico_directed.py": "50ff3affa9ee3d553acb2a37f3f96c168025a340a0b42c10466f0bc8dc05f88d",
    "core/reporting/pico_directed_cli.py": "1ac9fe7bbf9ae1c47f651368b57c0330dbbcf5644d1a569e036a77d133711dc8",
    "core/reporting/integration.py": "4a95abc3c071851258f4d6d8907495c4cf365262428f0c2d4a88ad33523c8650",
    "core/workflow/pico_validation.py": "35cf40d02c5681f8c78be8f09126441223e2336b5f1d0bdd1efcad5ac6323e17",
    "core/validation/wishbone_response_monitor.py": "ff67afdf1a9d175c0b92bae2a3353584fab78c1a8d1e59f73adcbd3f73722d6b",
    "core/inputs/neutral_input.py": "1244715cbcf1d37fea3f4768a57848b9cff7b84b624628cc09beeb5b6f35794e",
    "core/neutral_validation.py": "c5fe97e92778a7a4bf9874354b15ef74f4b36be2a9b2edf780cafb91afc650d5",
    "core/hdl_process.py": "56d842a568ef4e25c23e14b260d2698366c11535e718d736e08abd5b19177cbc",
}
_RESET_EVIDENCE = {
    "reset_probe_log": ("docs/phase4/artifacts/picorv32_split_reset_run.stdout",
                        "d8b7b2b86c1074a5ff51063f7e2838c75f3000d134c1fdc156a6fa3636a75ea1"),
    "reset_probe_fixture": ("tests/fixtures/picorv32_reset_latched_tb.sv",
                            "b94b70b677ed5f00273ec9a8a599f22b2c0c7907f5011aedfa68ad76f0ce9030"),
    "reset_probe_sources": ("docs/phase4/artifacts/picorv32_split_reset_sources.f",
                            "d61877b89f8af248c012d465f69ddae0ed37357668add655801f9c4043a98de7"),
    "reset_probe_compile_argv": ("docs/phase4/artifacts/picorv32_split_reset_compile.argv",
                                 "491022fcf8be077ee9121478b0467244eb149c1f1dd90014c27997d38718cef1"),
    "reset_communication_source": ("docs/phase4/artifacts/picorv32_split_reset_serial.py",
                                   "2fb6b98e4cdc8b4de4b6bc7961a329394a3eef44802df9d477f444a51b125156"),
}
_ARCHIVED_RESET_FIXTURE_PATH = "tests/fixtures/phase4_picorv32_reset_latched_tb.sv"
_RESET_SOURCE_SHA = {
    "overlay/picorv32/wrappers/picorv32.sv": _WRAPPER_SHA,
    "tools/controller/rtl/controller.sv": "6e11e1206a1a97da739f084f5bb83f1ae751fdb9582cce850eaf84aff0f94463",
    "tools/controller/rtl/interpreter.sv": "c35fc2d5e8cf4dbf9f08dbf7631ec640ef6740501b9761398d0ab11372729d21",
    "tools/controller/rtl/clk_divider.sv": "80692e0860abb62fd8b82b3995df9e62aac2033952272e8bf23646fc78e0f695",
    "tools/controller/rtl/reset.sv": "83618269fa0c1524163f0ff1e82058b9631c11a54487548ebef078cbd9be4161",
    "overlay/_shared/wrappers/fpga_top.sv": "ce516241191fcec01d45715e5a76ec4a629185ecde96002587e7ea340a50c919",
}


def _sha(raw: bytes) -> str:
    return hashlib.sha256(raw).hexdigest()


def _pinned(path: Any, digest: str, label: str) -> bytes:
    selected = Path(path) if isinstance(path, (str, Path)) else Path("")
    if (not selected.is_absolute() or selected.is_symlink() or not selected.is_file()
            or not isinstance(digest, str) or not re.fullmatch(r"[0-9a-f]{64}", digest)):
        raise Phase1ServiceError("missing_hardware_evidence", label)
    raw = selected.read_bytes()
    if _sha(raw) != digest:
        raise Phase1ServiceError("changed_hardware_evidence", label)
    return raw


def _document(record: Mapping[str, Any], key: str, expected: str,
              kind: str) -> dict[str, Any]:
    if record.get(key + "_sha256") != expected:
        raise Phase1ServiceError("unreviewed_hardware_evidence", key)
    try:
        value = json.loads(_pinned(record.get(key), expected, key))
    except (UnicodeError, ValueError) as exc:
        raise Phase1ServiceError("invalid_hardware_evidence", key) from exc
    if not isinstance(value, dict) or value.get("kind") != kind:
        raise Phase1ServiceError("invalid_hardware_evidence", key)
    return value


def _source_graph(record: Mapping[str, Any], inputs: Mapping[str, Any],
                  profile: Mapping[str, Any], selected: Mapping[str, Any],
                  v2: Mapping[str, Any]) -> dict[str, Any]:
    source = inputs["source_snapshot"]["ordered_rtl"]
    job = inputs["effective_job"]
    if (inputs.get("config_sha256") != _CONFIG_SHA
            or job.get("source_revision") != _CORE_REVISION
            or job.get("top") != "picorv32"
            or job.get("source_list_digest") != selected["stages"]["fpga_hardware"]["stage_digest"]
            or len(source) != 1
            or source[0]["path"] != "picorv32.v"
            or source[0]["sha256"] != _CORE_SHA
            or profile.get("rv_bench_revision") != _BENCH_REVISION
            or profile.get("core_revision") != _CORE_REVISION
            or profile.get("integration_top") != "fpga_top"
            or v2.get("profile_digest") != canonical_digest(dict(profile))
            or not v2.get("ordered_inputs")
            or v2["ordered_inputs"][0].get("sha256") != _CORE_SHA):
        raise Phase1ServiceError("hardware_source_selection_mismatch", "picorv32")
    root = Path(record["rv_bench_root"])
    if not root.is_dir() or root.is_symlink():
        raise Phase1ServiceError("missing_hardware_evidence", "rv_bench_root")
    for checkout, expected, label in ((root, _BENCH_REVISION, "rv_bench_root"),
                                      (Path(inputs["source_root"]), _CORE_REVISION,
                                       "source_root")):
        try:
            observed = subprocess.run(["git", "rev-parse", "HEAD"], cwd=checkout,
                                      capture_output=True, text=True,
                                      timeout=5, check=True).stdout.strip()
        except (OSError, subprocess.CalledProcessError, subprocess.TimeoutExpired) as exc:
            raise Phase1ServiceError("missing_hardware_revision", label) from exc
        if observed != expected:
            raise Phase1ServiceError("hardware_revision_changed", label)
    _pinned(Path(inputs["source_root"]) / source[0]["path"], _CORE_SHA,
            "core_source")
    ordered = profile.get("ordered_external_assets")
    retained = v2.get("ordered_inputs")
    if not isinstance(ordered, list) or not isinstance(retained, list) or len(ordered) != 15 or len(retained) != 16:
        raise Phase1ServiceError("hardware_asset_set_mismatch", "ordered_external_assets")
    checked = []
    for index, item in enumerate(ordered, 1):
        if (not isinstance(item, Mapping)
                or item.get("path") != retained[index].get("relative_path")
                or item.get("role") != retained[index].get("role")
                or item.get("sha256") != retained[index].get("sha256")
                or item.get("bytes") != retained[index].get("bytes")):
            raise Phase1ServiceError("hardware_asset_set_mismatch", str(index))
        authored_path = root / item["path"]
        path = authored_path.resolve(strict=True)
        if not path.is_relative_to(root.resolve()) or authored_path.is_symlink():
            raise Phase1ServiceError("unsafe_hardware_asset", item["path"])
        raw = _pinned(path, item["sha256"], item["path"])
        if len(raw) != item["bytes"]:
            raise Phase1ServiceError("changed_hardware_evidence", item["path"])
        checked.append({"role": item["role"], "path": item["path"],
                        "sha256": item["sha256"]})
    if checked[0]["sha256"] != _WRAPPER_SHA:
        raise Phase1ServiceError("hardware_wrapper_mismatch", "wrapper")
    return {"core": {"path": source[0]["path"], "sha256": _CORE_SHA},
            "ordered_external_assets": checked,
            "source_revision": _CORE_REVISION,
            "rv_bench_revision_at_execution": _BENCH_REVISION}


def _mapped_graph(perf_root: Path, v2: Mapping[str, Any], profile: Mapping[str, Any]) -> dict[str, Any]:
    name = "picorv32_hardware_final_v2_synth.json.gz"
    saved = v2.get("artifacts", {}).get(name)
    if not isinstance(saved, Mapping):
        raise Phase1ServiceError("missing_hardware_evidence", name)
    path = perf_root / "docs/phase0/artifacts" / name
    try:
        mapped = json.loads(gzip.decompress(_pinned(path, saved["sha256"], name)))
    except (OSError, ValueError, KeyError) as exc:
        raise Phase1ServiceError("invalid_hardware_evidence", name) from exc
    modules = mapped.get("modules") if isinstance(mapped, dict) else None
    top = modules.get("fpga_top") if isinstance(modules, dict) else None
    ports = top.get("ports") if isinstance(top, dict) else None
    netnames = top.get("netnames") if isinstance(top, dict) else None
    if (not isinstance(ports, dict) or set(ports) != _PORTS
            or any(port.get("direction") != ("output" if name in _OUTPUTS else "input")
                   or len(port.get("bits", [])) != 1 for name, port in ports.items())
            or not isinstance(netnames, dict)
            or top.get("attributes", {}).get("top") != "00000000000000000000000000000001"
            or not any(name.startswith("ptop.Processor.") for name in netnames)
            or not any(name.startswith("ptop.u_Controller.") for name in netnames)
            or netnames.get("ptop.Processor.mem_valid", {}).get("bits")
            != netnames.get("ptop.u_Controller.core_stb_i", {}).get("bits")
            or len(netnames.get("ptop.u_Controller.core_addr_i", {}).get("bits", [])) != 32
            or v2.get("mapped_undriven_wire_count") != 0
            or v2.get("mapped_top_rst_bits") != v2.get("mapped_reset_start_bits")):
        raise Phase1ServiceError("hardware_graph_mismatch", "fpga_top")
    header = profile.get("generated_header", {})
    header_bytes = DEFINES_BY_BOARD["colorlight_i9"].encode()
    if (_sha(header_bytes) != header.get("sha256")
            or b'`define MEMORY_FILE ""' not in header_bytes
            or b'`define ENABLE_SECOND_MEMORY' in header_bytes
            or b'`define DIFERENCIAL_CLK' in header_bytes):
        raise Phase1ServiceError("hardware_define_mismatch", "processor_ci_defines.vh")
    constraint = profile.get("constraint", {})
    constraint_path = perf_root / constraint.get("path", "")
    constraint_raw = _pinned(constraint_path, constraint.get("sha256"), "constraint")
    located = set(re.findall(rb'LOCATE COMP "([A-Za-z_][A-Za-z0-9_]*)"', constraint_raw))
    if (not {name.encode() for name in _PORTS} <= located
            or b'FREQUENCY PORT "clk" 25.0 MHz;' not in constraint_raw):
        raise Phase1ServiceError("board_port_constraint_mismatch", "colorlight_i9")
    return {"integration_top": "fpga_top", "board_ports": sorted(_PORTS),
            "all_board_ports_located": True,
            "core_and_controller_retained": True,
            "reset_start_structural_identity": True,
            "reset_behavior": "unqualified",
            "bus_protocol": "single_custom_wishbone_like",
            "second_memory_request_path": False,
            "memory_image": None,
            "memory_initialization": "volatile_Controller_loader_required",
            "constraint_sha256": constraint["sha256"],
            "unused_constraint_ports": sorted(name.decode() for name in located
                                              - {item.encode() for item in _PORTS})}


def _split_reset_contract(record: Mapping[str, Any], graph: Mapping[str, Any],
                          perf_root: Path) -> dict[str, Any] | None:
    """Admit only the exact observed Controller reset plus explicit core reset."""
    if not any(key in record for key in _RESET_EVIDENCE):
        return None
    checked: dict[str, bytes] = {}
    for key, (relative, digest) in _RESET_EVIDENCE.items():
        expected_path = perf_root / relative
        accepted_paths = {str(expected_path)}
        if key == "reset_probe_fixture":
            accepted_paths.add(str(perf_root / _ARCHIVED_RESET_FIXTURE_PATH))
        if (record.get(key) not in accepted_paths
                or record.get(key + "_sha256") != digest):
            raise Phase1ServiceError("unreviewed_split_reset_evidence", key)
        checked[key] = _pinned(expected_path, digest, key)
    source_pins = {item["path"]: item["sha256"]
                   for item in graph["ordered_external_assets"]}
    if (any(source_pins.get(path) != digest
            for path, digest in _RESET_SOURCE_SHA.items())
            or graph["core"].get("sha256") != _CORE_SHA):
        raise Phase1ServiceError("split_reset_source_mismatch", "selected RTL")
    names = [Path(line).name for line in
             checked["reset_probe_sources"].decode().splitlines()]
    expected_names = (["picorv32.v"]
                      + [Path(item["path"]).name for item in
                         graph["ordered_external_assets"]]
                      + ["phase4_picorv32_reset_latched_tb.sv"])
    argv = checked["reset_probe_compile_argv"].decode().splitlines()
    if (names != expected_names or argv[:5] != [
            "verilator", "--binary", "--timing", "--top-module",
            "phase4_picorv32_reset_latched_tb"]
            or argv[-2:] != ["-f", "/home/gabcro/.cache/processorci-perf/phase4-reset-latched-run/sources.f"]
            or "-j" not in argv or argv[argv.index("-j") + 1] != "1"):
        raise Phase1ServiceError("split_reset_probe_mismatch", "compile inputs")
    lines = checked["reset_probe_log"].decode().splitlines()
    if (len(lines) != 4 or lines[0] !=
            "CHAIN_RESULT rx=12 words=3 R=1 O=1 C=1 pulse=2 core_edges=28 reset_edges=21 req=2 board_reset_core_edges=0"
            or "board_reset_did_not_assert_processor_reset" not in lines[1]
            or "Assertion failed" not in lines[1]
            or b"self._send_command(0x75, 0)" not in
            checked["reset_communication_source"]):
        raise Phase1ServiceError("split_reset_probe_mismatch", "outcome")
    return {
        "kind": "perf-fpga-split-reset-contract", "schema_version": "1.0.0",
        "status": "source_and_directed_probe_qualified",
        "board_reset": "controller_reset_and_core_clock_stop",
        "board_reset_asserts_processor_reset": False,
        "next_execution": "uart_0x75_invokes_core_reset_with_clock_pulses",
        "transparent_mid_transaction_recovery": False,
        "post_board_reset_execution_test": "not_executed",
        "observed": {"core_reset_clock_edges_before_board_reset": 21,
                     "requests_before_board_reset": 2,
                     "processor_reset_edges_during_board_reset": 0},
        "evidence_sha256": {key: digest for key, (_, digest) in _RESET_EVIDENCE.items()},
        "selected_source_sha256": dict(_RESET_SOURCE_SHA),
    }


def _wrapper_admission(record: Mapping[str, Any], inputs: Mapping[str, Any]) -> tuple[str, str | None]:
    reference = record.get("wrapper_integration_reference")
    if reference:
        root = Path(record.get("wrapper_root") or "")
        if not root.is_absolute() or root.is_symlink() or not root.is_dir():
            raise Phase1ServiceError("missing_wrapper_root", "picorv32")
        expected_reference = (root / "docs/evidence/picorv32_perf"
                              / f"reference-{_PICO_REFERENCE_ID}.json")
        expected_report = (root / "docs/evidence/picorv32_perf"
                           / f"report-{_PICO_REPORT_ID}.json")
        if (Path(reference) != expected_reference
                or record.get("wrapper_integration_reference_sha256") != _PICO_REFERENCE_SHA):
            raise Phase1ServiceError("unreviewed_wrapper_reference", "picorv32")
        _pinned(expected_reference, _PICO_REFERENCE_SHA, "Pico reference")
        _pinned(expected_report, _PICO_REPORT_SHA, "Pico report")
        for relative, digest in _WRAPPER_VERIFIER_SOURCE_SHA.items():
            _pinned(root / relative, digest, relative)
        env = os.environ.copy()
        env["PYTHONPATH"] = str(root) + (os.pathsep + env["PYTHONPATH"]
                                         if env.get("PYTHONPATH") else "")
        argv = [sys.executable, "-m", "core.reporting.pico_directed_cli", "verify",
                "--reference", str(expected_reference),
                "--config", str(record["config"]),
                "--source-root", str(inputs["source_root"]),
                "--wrapper-root", str(root), "--consumer", "perf"]
        try:
            checked = subprocess.run(argv, cwd=root, env=env, capture_output=True,
                                     text=True, timeout=20, check=False)
            result = json.loads(checked.stdout)
        except (OSError, subprocess.TimeoutExpired, ValueError) as exc:
            raise Phase1ServiceError("wrapper_reference_verifier_failed", "picorv32") from exc
        identity = result.get("identity") if isinstance(result, dict) else None
        if (checked.returncode != 0 or result.get("status") != "verified"
                or not isinstance(identity, Mapping)
                or identity.get("report_id") != _PICO_REPORT_ID
                or identity.get("status_level") != "directed"
                or identity.get("consumer") != "perf"
                or identity.get("source_revision") != _CORE_REVISION
                or identity.get("wrapper_sha256") != _WRAPPER_SHA
                or identity.get("config_sha256") != _CONFIG_SHA
                or identity.get("source_list_digest") != inputs["effective_job"]["source_list_digest"]):
            raise Phase1ServiceError("unqualified_wrapper_reference", "picorv32")
        return "accepted", _PICO_REPORT_ID
    path = record.get("wrapper_integration_report")
    digest = record.get("wrapper_integration_report_sha256")
    if not path or not digest:
        return "missing_wrapper_integration_report", None
    raw = _pinned(path, digest, "wrapper_integration_report")
    try:
        report = json.loads(raw)
    except (UnicodeError, ValueError) as exc:
        raise Phase1ServiceError("invalid_wrapper_integration_report", "json") from exc
    if not isinstance(report, dict) or report.get("kind") != "processorci-wrapper-integration":
        raise Phase1ServiceError("invalid_wrapper_integration_report", "kind")
    if (not isinstance(report.get("validation"), Mapping)
            or not isinstance(report.get("failure"), Mapping)
            or not isinstance(report.get("selected_inputs"), Mapping)
            or not isinstance(report["selected_inputs"].get("wrapper"), Mapping)
            or not isinstance(report["selected_inputs"].get("config"), Mapping)):
        raise Phase1ServiceError("invalid_wrapper_integration_report", "shape")
    report_id = report.get("report_id")
    body = {key: value for key, value in report.items() if key != "report_id"}
    canonical = json.dumps(body, sort_keys=True, separators=(",", ":"),
                           ensure_ascii=False, allow_nan=False).encode()
    if (report.get("schema_version") != "1.0.0"
            or report_id != _sha(canonical)
            or report.get("status") != "directed"
            or report.get("validation", {}).get("status_level") != "directed"
            or report.get("failure", {}).get("cause") != "none"
            or report.get("source_revision") != _CORE_REVISION
            or report.get("source_list_digest") != inputs["effective_job"]["source_list_digest"]
            or report.get("selected_inputs", {}).get("wrapper", {}).get("sha256") != _WRAPPER_SHA
            or report.get("selected_inputs", {}).get("config", {}).get("sha256") != _CONFIG_SHA):
        raise Phase1ServiceError("unqualified_wrapper_integration_report", "picorv32")
    # Perf cannot admit a bare producer report without checking its saved
    # source receipt and reference through Wrapper's consumer verifier.
    return "unverified_wrapper_reference", report_id


def _loader(record: Mapping[str, Any], inputs: Mapping[str, Any]) -> dict[str, Any]:
    assets = inputs.get("target_assets", {})
    selected = assets.get("loader_descriptor") if isinstance(assets, Mapping) else None
    if selected is None:
        raise Phase1ServiceError("missing_hardware_evidence", "loader_descriptor")
    target = inputs.get("target_profile", {})
    if (not isinstance(target, Mapping)
            or target.get("target_id") != "picorv32-colorlight-i9-hardware-v2"
            or target.get("platform") != "colorlight_i9"
            or target.get("backend") != "yosys"
            or target.get("clock") != {"port": "clk", "period_ns": 40}
            or target.get("execution_limits") != {
                "wall_seconds": 240, "memory_bytes": 3221225472, "workers": 1}
            or not any(asset.get("role") == "loader_descriptor"
                       and asset.get("sha256") == _LOADER_SHA
                       for asset in target.get("assets", []))):
        raise Phase1ServiceError("unsupported_hardware_target", "colorlight_i9")
    try:
        descriptor = json.loads(_pinned(selected, _LOADER_SHA, "loader_descriptor"))
    except (UnicodeError, ValueError) as exc:
        raise Phase1ServiceError("invalid_hardware_evidence", "loader_descriptor") from exc
    if (not isinstance(descriptor, Mapping)
            or descriptor.get("kind") != "perf-fpga-loader-descriptor"
            or descriptor.get("schema_version") != "1.0.0"
            or descriptor.get("board_id") != "colorlight_i9"):
        raise Phase1ServiceError("invalid_hardware_evidence", "loader_descriptor")
    loader = descriptor["loader"]
    lock = descriptor["board_lock"]
    if (loader.get("mode") != "volatile_sram_only"
            or loader.get("argv_prefix") != ["/usr/bin/openFPGALoader", "-b", "colorlight-i9"]
            or loader.get("version") != "1.2.0"
            or lock.get("key") != "technology-and-serial-port"
            or descriptor.get("physical_board") != {
                "usb_identity": None, "serial_port": None,
                "communication_tool": None,
                "status": "unavailable_on_selected_host"}):
        raise Phase1ServiceError("unsafe_loader_profile", "colorlight_i9")
    _pinned(loader["argv_prefix"][0], loader["executable_sha256"], "openFPGALoader")
    root = Path(record["rv_bench_root"])
    for path, sha, label in (
        (loader["technology_config"], loader["technology_config_sha256"], "technology_config"),
        (loader["rv_bench_loader_source"], loader["rv_bench_loader_source_sha256"], "loader_source"),
        (lock["source"], lock["source_sha256"], "board_lock"),
    ):
        _pinned(root / path, sha, label)
    try:
        observed = subprocess.run([loader["argv_prefix"][0], "--version"],
                                  capture_output=True, text=True, timeout=5,
                                  check=True).stdout.strip()
    except (OSError, subprocess.CalledProcessError, subprocess.TimeoutExpired) as exc:
        raise Phase1ServiceError("missing_hardware_tool", "openFPGALoader") from exc
    if observed != "openFPGALoader v1.2.0":
        raise Phase1ServiceError("hardware_tool_version_changed", "openFPGALoader")
    return {"descriptor_sha256": _LOADER_SHA,
            "mode": "volatile_sram_only", "argv_prefix": loader["argv_prefix"],
            "board_lock": lock["key"],
            "physical_board": descriptor["physical_board"]}


def _tools(record: Mapping[str, Any]) -> list[dict[str, str]]:
    selected = record.get("tool_files")
    if (not isinstance(selected, list) or len(selected) != 3
            or {item.get("role") for item in selected if isinstance(item, Mapping)}
            != set(_TOOL_SHA)):
        raise Phase1ServiceError("unsupported_hardware_toolset", "tool_files")
    for item in selected:
        if item.get("sha256") != _TOOL_SHA[item["role"]]:
            raise Phase1ServiceError("hardware_tool_changed", item["role"])
        _pinned(item.get("path"), item["sha256"], item["role"])
    return [dict(item) for item in selected]


def inspect_picorv32_hardware(
    record: Mapping[str, Any], inputs: Mapping[str, Any], plan: Mapping[str, Any],
) -> dict[str, Any]:
    """Return a pinned graph and explicit unsupported boundaries without a build."""
    if (plan.get("stage") != "fpga_hardware"
            or inputs.get("stage") != "fpga_hardware"
            or plan.get("input_receipt") != inputs
            or plan.get("plan_digest") != canonical_digest({
                key: value for key, value in plan.items() if key != "plan_digest"})):
        raise Phase1ServiceError("hardware_plan_mismatch", "plan")
    baseline_target = json.loads((Path(record["target_root"]) /
        "profiles/fpga_hardware/picorv32_colorlight_i9_neutral_v1.json").read_text())
    selected_target = inputs["target_profile"]
    probe = record.get("hardware_repair_probe")
    if probe == "invalid_nextpnr_option_v1":
        expected_flag = "--processorci-hardware-repair-probe-invalid"
        if ({key: value for key, value in selected_target.items()
             if key != "execution_defaults"}
                != {key: value for key, value in baseline_target.items()
                    if key != "execution_defaults"}
                or selected_target.get("execution_defaults") != {"nextpnr_args": expected_flag}
                or plan["argv"][-1] != "--nextpnr-args=" + expected_flag):
            raise Phase1ServiceError("unreviewed_hardware_probe", "nextpnr")
    elif (probe is not None or selected_target != baseline_target
          or any(arg.startswith("--nextpnr-args") for arg in plan["argv"])):
        raise Phase1ServiceError("unreviewed_hardware_probe", "target")
    profile = _document(record, "hardware_profile", _V2_PROFILE_SHA,
                        "perf-fpga-hardware-target-profile")
    selection = _document(record, "source_selection_receipt", _SELECTION_SHA,
                          "phase0-selected-picorv32-source-selection-receipt")
    v2 = _document(record, "phase0_hardware_receipt", _V2_RECEIPT_SHA,
                   "perf-fpga-hardware-final-job-corrected")
    graph = _source_graph(record, inputs, profile, selection, v2)
    mapped = _mapped_graph(Path(record["target_root"]), v2, profile)
    reset_contract = _split_reset_contract(record, graph, Path(record["target_root"]))
    if reset_contract is not None:
        mapped["reset_behavior"] = "qualified_split_reset"
    loader = _loader(record, inputs)
    tool_files = _tools(record)
    wrapper_reason, report_id = _wrapper_admission(record, inputs)
    reasons = [wrapper_reason] if wrapper_reason != "accepted" else []
    if mapped["reset_behavior"] != "qualified_split_reset":
        reasons.append("reset_behavior_unqualified")
    return {"kind": "perf-fpga-hardware-inspection", "schema_version": "1.0.0",
            "status": "unsupported" if reasons else "supported",
            "reasons": reasons, "plan_digest": plan["plan_digest"],
            "source_digest": inputs["effective_job_digest"],
            "target_digest": inputs["target_profile_digest"],
            "core_and_external_sources": graph,
            "elaborated_graph": mapped,
            "reset_contract": reset_contract,
            "loader": loader,
            "tool_files": tool_files,
            "physical_board_status": loader["physical_board"].get("status"),
            "wrapper_report_id": report_id,
            "source_selection_receipt_sha256": _SELECTION_SHA,
            "phase0_hardware_receipt_sha256": _V2_RECEIPT_SHA,
            "hardware_profile_sha256": _V2_PROFILE_SHA,
            "planned_argv": plan["argv"]}
