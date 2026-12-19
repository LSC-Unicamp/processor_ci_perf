"""Conservative methodology and structural-preservation evidence for Perf results.

The functions here annotate already verified Phase 2/3 results. They never
promote a raw report, a source name, or a successful process exit into a
measured timing, power, or functional-equivalence claim.
"""

from __future__ import annotations

import gzip
import hashlib
import json
import re
from collections import Counter
from pathlib import Path
from typing import Any, Mapping


class MethodologyError(ValueError):
    def __init__(self, code: str, detail: str = "") -> None:
        self.code = code
        super().__init__(f"{code}: {detail}" if detail else code)


_SHA = re.compile(r"[0-9a-f]{64}\Z")


def _pinned(path: Path, sha256: str) -> bytes:
    if (not isinstance(path, Path) or not path.is_file() or path.is_symlink()
            or not isinstance(sha256, str) or _SHA.fullmatch(sha256) is None):
        raise MethodologyError("missing_pinned_evidence", str(path))
    data = path.read_bytes()
    if hashlib.sha256(data).hexdigest() != sha256:
        raise MethodologyError("changed_evidence", str(path))
    return data


def _json(path: Path, sha256: str, *, compressed: bool = False) -> Mapping[str, Any]:
    data = _pinned(path, sha256)
    try:
        obj = json.loads(gzip.decompress(data) if compressed else data)
    except (OSError, ValueError, UnicodeError) as exc:
        raise MethodologyError("invalid_evidence", str(path)) from exc
    if not isinstance(obj, Mapping):
        raise MethodologyError("invalid_evidence", str(path))
    return obj


def _bound_digests(plan: Mapping[str, Any], inspection: Mapping[str, Any],
                   result: Mapping[str, Any] | None) -> None:
    if (inspection.get("plan_digest") is not None
            and inspection["plan_digest"] != plan.get("plan_digest")):
        raise MethodologyError("plan_mismatch")
    if result is None:
        return
    for observed, planned in (("source_digest", "neutral_digest"),
                              ("target_digest", "target_digest")):
        value = result.get(observed)
        if value is not None and value != plan.get(planned):
            raise MethodologyError("result_identity_mismatch", observed)


def _constraints(inspection: Mapping[str, Any], result: Mapping[str, Any] | None
                 ) -> dict[str, Any]:
    binding = inspection.get("clock_binding")
    if not isinstance(binding, Mapping):
        binding = {}
    asic = "sdc_sha256" in binding
    primary_verified = (binding.get("verified") is True if asic else
                        binding.get("source_verified") is True
                        and binding.get("constraint_verified") is True)
    port = binding.get("source_port") if asic else binding.get("port")
    if not isinstance(port, str) or not port:
        port = None
        primary_verified = False
    constraint_sha = (binding.get("sdc_sha256") if asic else
                      binding.get("constraint_sha256"))
    if not isinstance(constraint_sha, str) or _SHA.fullmatch(constraint_sha) is None:
        primary_verified = False
        constraint_sha = None
    timing = result.get("timing") if isinstance(result, Mapping) else None
    measured_timing = (isinstance(timing, Mapping)
                       and timing.get("status") in {"measured", "measured_ooc_internal_clock"})
    # This is at most a selected primary-clock or OOC estimate. No inspected
    # evidence verifies generated clocks, I/O path coverage or async groups.
    return {
        "clocks": ([{"port": port, "constraint_sha256": constraint_sha,
                     "status": "source_and_constraint_verified"}]
                   if primary_verified else []),
        "generated_clocks": None,
        "io_paths": None,
        "asynchronous_groups": None,
        "timing_qualified": bool(primary_verified and measured_timing),
        "timing_scope": ("primary_clock_only" if asic else "out_of_context_internal_clock")
                        if primary_verified and measured_timing else None,
        "reason": ("unbound_clock" if not primary_verified else
                   "implementation_timing_unavailable" if not measured_timing else
                   "io_generated_async_coverage_unverified"),
    }


def _method(plan: Mapping[str, Any], inspection: Mapping[str, Any],
            execution: Mapping[str, Any]
            ) -> dict[str, Any]:
    assumptions = inspection.get("assumptions")
    if not isinstance(assumptions, Mapping):
        assumptions = {}
    tool_files = inspection.get("tool_files")
    if not isinstance(tool_files, list):
        tool_files = inspection.get("target_assets", [])
    versions = {item["role"]: item["version"] for item in tool_files
                if isinstance(item, Mapping) and isinstance(item.get("role"), str)
                and isinstance(item.get("version"), str) and item["version"]}
    tool_digests = {item["role"]: item["sha256"] for item in tool_files
                    if isinstance(item, Mapping) and isinstance(item.get("role"), str)
                    and isinstance(item.get("sha256"), str)
                    and _SHA.fullmatch(item["sha256"])}
    argv = plan.get("argv")
    inspected_argv = inspection.get("argv")
    if (isinstance(argv, list) and isinstance(inspected_argv, list)
            and argv != inspected_argv):
        raise MethodologyError("method_argv_mismatch")
    exact_argv = (isinstance(argv, list) and bool(argv)
                  and all(isinstance(x, str) for x in argv)
                  and isinstance(inspected_argv, list) and argv == inspected_argv
                  and bool(tool_digests))
    argv_sha = hashlib.sha256(json.dumps(argv, separators=(",", ":")).encode()).hexdigest() if exact_argv else None
    seed: int | str | None = "tool_default_unrecorded" if exact_argv else None
    if exact_argv:
        for i, item in enumerate(argv):
            if item == "--seed" or item.startswith("--seed="):
                raw_seed = (argv[i + 1] if item == "--seed" and i + 1 < len(argv)
                            else item.removeprefix("--seed="))
                if not re.fullmatch(r"[0-9]+", raw_seed):
                    raise MethodologyError("invalid_method_seed")
                seed = int(raw_seed)
            elif item == "--randomize-seed":
                seed = None
    flow = execution.get("frontend_flow")
    selected = None
    attempts: list[dict[str, Any]] = []
    fallback_reason = None
    if flow is not None:
        if not isinstance(flow, Mapping) or not isinstance(flow.get("attempts"), list):
            raise MethodologyError("invalid_frontend_flow")
        raw_selected = flow.get("selected")
        if raw_selected is not None and not isinstance(raw_selected, Mapping):
            raise MethodologyError("invalid_frontend_flow")
        selected = dict(raw_selected) if raw_selected is not None else None
        attempts = [dict(a) for a in flow["attempts"] if isinstance(a, Mapping)]
        if len(attempts) != len(flow["attempts"]):
            raise MethodologyError("invalid_frontend_flow")
        if selected is not None and not any(
                all(a.get(k) == selected.get(k) for k in ("parser", "mapping", "script"))
                and a.get("return_code") == 0 for a in attempts):
            raise MethodologyError("unmatched_selected_frontend")
        if len(attempts) > 1:
            fallback_reason = flow.get("fallback_reason") or "prior_attempt_not_selected"
    frontend_path = inspection.get("frontend_path")
    if selected is None and isinstance(frontend_path, Mapping):
        frontend = frontend_path.get("mode")
    else:
        frontend = selected.get("parser") if selected else None
    return {
        # The checked command and pinned producer/tool bytes select a stable
        # backend-default mode. They do not reveal a numeric seed or effort.
        "optimization_effort": "tool_default_unrecorded" if exact_argv else None,
        "placement_density": assumptions.get("place_density"),
        "hierarchy": "tool_default_unrecorded" if exact_argv else None,
        "seed": seed,
        "frontend": frontend,
        "mapping_engine": selected.get("mapping") if selected else None,
        "attempts": attempts,
        "fallback_reason": fallback_reason,
        "tool_versions": versions,
        "tool_digests": tool_digests,
        "exact_argv_sha256": argv_sha,
    }


def _area(result: Mapping[str, Any] | None) -> dict[str, Any]:
    area = result.get("area") if isinstance(result, Mapping) else None
    if not isinstance(area, Mapping) or area.get("status") != "measured":
        return {"status": "unavailable", "unit": None,
                "standard_cell": None, "sequential_cell": None, "macro": None,
                "physical_footprint": None, "filler_tap": None}
    return {"status": "measured", "unit": area.get("unit"),
            "standard_cell": area.get("standard_cell_area"),
            "sequential_cell": area.get("sequential_cell_area"),
            "macro": area.get("macro_area"),
            "physical_footprint": area.get("physical_footprint_area"),
            "filler_tap": area.get("filler_tap_area")}


def _activity(result: Mapping[str, Any] | None) -> dict[str, Any] | None:
    power = result.get("power") if isinstance(result, Mapping) else None
    if not isinstance(power, Mapping) or power.get("status") != "estimated":
        return None
    source = power.get("activity_source")
    if (not isinstance(source, Mapping) or source.get("kind") not in
            {"vectorless", "vcd", "saif"} or not isinstance(source.get("sha256"), str)
            or _SHA.fullmatch(source["sha256"]) is None):
        raise MethodologyError("unqualified_activity")
    return {"kind": source["kind"], "sha256": source["sha256"],
            "voltage_v": power.get("voltage_v"), "corner": power.get("corner")}


def derive_methodology(*, plan: Mapping[str, Any], inspection: Mapping[str, Any],
                       result: Mapping[str, Any] | None,
                       execution: Mapping[str, Any]) -> dict[str, Any]:
    """Annotate one already normalized result without filling unsupported facts."""
    if not all(isinstance(v, Mapping) for v in (plan, inspection, execution)):
        raise MethodologyError("invalid_methodology_inputs")
    if result is not None and not isinstance(result, Mapping):
        raise MethodologyError("invalid_methodology_inputs")
    _bound_digests(plan, inspection, result)
    inspected_assumptions = inspection.get("assumptions")
    measured_assumptions = result.get("assumptions") if result is not None else None
    if (isinstance(measured_assumptions, Mapping)
            and isinstance(inspected_assumptions, Mapping)
            and dict(measured_assumptions) != dict(inspected_assumptions)):
        raise MethodologyError("assumption_mismatch")
    preservation = execution.get("preservation_evidence")
    if not isinstance(preservation, Mapping):
        preservation = {"status": "unavailable", "reasons": ["no_pinned_netlist_review"],
                        "evidence": None}
    else:
        if preservation.get("status") not in {"verified_structural", "partial", "unavailable"}:
            raise MethodologyError("invalid_preservation_evidence")
        preservation = dict(preservation)
    memory = result.get("memory") if isinstance(result, Mapping) else None
    ancillary = inspection.get("ancillary_assets")
    ordered = inspection.get("ordered_rtl")
    target_assets = inspection.get("target_assets")
    source_bound = (isinstance(ordered, list) and bool(ordered)
                    and all(isinstance(row, Mapping) and isinstance(row.get("sha256"), str)
                            and _SHA.fullmatch(row["sha256"]) for row in ordered))
    no_selected_models = (isinstance(ancillary, Mapping)
                          and ancillary.get("primitive_models") == []
                          and ancillary.get("memory_images") == [])
    no_asic_macro_model = (isinstance(target_assets, list)
                           and not any(isinstance(row, Mapping) and "macro" in
                                       str(row.get("role", "")).lower() for row in target_assets)
                           and isinstance(result, Mapping)
                           and isinstance(result.get("area"), Mapping)
                           and result["area"].get("macro_area") is None)
    memory_fidelity = (
        "substituted_unverified" if isinstance(memory, Mapping)
        and memory.get("functional_equivalence") == "unqualified" else
        "native_rtl_no_substituted_memory" if source_bound
        and (no_selected_models or no_asic_macro_model) else None)
    assumptions = inspected_assumptions if isinstance(inspected_assumptions, Mapping) else {}
    return {"constraint_coverage": _constraints(inspection, result),
            "memory_model_fidelity": memory_fidelity,
            "activity_source": _activity(result),
            "voltage_v": assumptions.get("voltage_v"),
            "corner": assumptions.get("corner"),
            "area_components": _area(result),
            "method": _method(plan, inspection, execution),
            "design_preservation": preservation}


def qualify_pico_fpga_preservation(*, inspection: Mapping[str, Any],
                                    source_graph_path: Path, source_graph_sha256: str,
                                    synth_json_path: Path, synth_json_sha256: str,
                                    synth_json_compressed: bool = True,
                                    ) -> dict[str, Any]:
    """Check pinned Pico top, clock and register-file mapping across frontends."""
    source = _json(source_graph_path, source_graph_sha256)
    synth = _json(synth_json_path, synth_json_sha256,
                  compressed=synth_json_compressed)
    top = inspection.get("top")
    ordered = inspection.get("ordered_rtl")
    if (top != "picorv32" or not isinstance(ordered, list) or len(ordered) != 1
            or source.get("top") != top or source.get("stage") != "fpga_metrics"
            or source.get("input_and_output_sha256", {}).get("source")
            != ordered[0].get("sha256")):
        raise MethodologyError("preservation_source_mismatch")
    expected = source.get("result", {})
    modules = synth.get("modules", {})
    mapped = modules.get(top) if isinstance(modules, Mapping) else None
    if not isinstance(mapped, Mapping):
        raise MethodologyError("mapped_top_missing")
    top_modules = [name for name, mod in modules.items()
                   if isinstance(mod, Mapping) and
                   str(mod.get("attributes", {}).get("top", "")).endswith("1")]
    if top_modules != [top] or expected.get("top_retained") is not True:
        raise MethodologyError("mapped_top_mismatch")
    ports = mapped.get("ports", {})
    if (not isinstance(ports, Mapping) or "clk" not in ports
            or ports["clk"].get("direction") != "input"
            or len(ports["clk"].get("bits", [])) != 1):
        raise MethodologyError("mapped_clock_missing")
    clk = ports["clk"]["bits"]
    cells = mapped.get("cells", {})
    if not isinstance(cells, Mapping) or not cells:
        raise MethodologyError("mapped_design_empty")
    counts = Counter(c.get("type") for c in cells.values() if isinstance(c, Mapping))
    if sum(counts.values()) != len(cells) or any(
            name not in {"LUT4", "TRELLIS_FF", "CCU2C", "PFUMX",
                         "TRELLIS_DPR16X4", "L6MUX21"} for name in counts):
        raise MethodologyError("unexpected_mapped_cell")
    ff = [c for c in cells.values() if c["type"] == "TRELLIS_FF"]
    ram = [c for c in cells.values() if c["type"] == "TRELLIS_DPR16X4"]
    if (not ff or not ram or any(c.get("connections", {}).get("CLK") != clk for c in ff)
            or any(c.get("connections", {}).get("WCK") != clk for c in ram)):
        raise MethodologyError("clock_or_memory_mapping_mismatch")
    source_memories = expected.get("memories", {})
    if (source_memories.get("cpuregs", {}).get("bits") != 1024
            or expected.get("blackbox_modules") != [] or expected.get("check_problems") != 0):
        raise MethodologyError("source_graph_unqualified")
    return {"status": "verified_structural", "reasons": [],
            "evidence": {"source_graph_sha256": source_graph_sha256,
                         "synth_json_sha256": synth_json_sha256,
                         "top": top, "clock_port": "clk",
                         "source_register_file_bits": 1024,
                         "mapped_distributed_ram_cells": len(ram),
                         "mapped_flip_flops": len(ff),
                         "functional_equivalence": "unqualified"}}


def qualify_pico_asic_preservation(*, inspection: Mapping[str, Any],
                                    source_graph_path: Path, source_graph_sha256: str,
                                    final_netlist_path: Path, final_netlist_sha256: str,
                                    run_receipt_path: Path, run_receipt_sha256: str,
                                    synth_check_path: Path, synth_check_sha256: str
                                    ) -> dict[str, Any]:
    """Check selected mapped Pico ASIC top, clock-tree flops and register file."""
    source = _json(source_graph_path, source_graph_sha256)
    receipt = _json(run_receipt_path, run_receipt_sha256)
    try:
        netlist = gzip.decompress(_pinned(final_netlist_path, final_netlist_sha256)).decode()
        check = _pinned(synth_check_path, synth_check_sha256).decode()
    except (OSError, UnicodeError) as exc:
        raise MethodologyError("invalid_evidence", "asic_netlist") from exc
    ordered = inspection.get("ordered_rtl")
    if (inspection.get("top") != "picorv32" or not isinstance(ordered, list)
            or len(ordered) != 1 or source.get("input_and_output_sha256", {}).get("source")
            != ordered[0].get("sha256") or source.get("top") != "picorv32"):
        raise MethodologyError("preservation_source_mismatch")
    if (re.findall(r"(?m)^module\s+(\w+)\s*\(", netlist) != ["picorv32"]
            or re.search(r"(?m)^\s*input\s+clk\s*;", netlist) is None
            or "blackbox" in netlist.lower()):
        raise MethodologyError("mapped_top_or_clock_mismatch")
    expected = source.get("result", {}).get("memories", {}).get("cpuregs", {})
    size, width = expected.get("size"), expected.get("width")
    if size != 32 or width != 32:
        raise MethodologyError("source_graph_unqualified")
    cpuregs = {(int(i), int(j)) for i, j in re.findall(
        r"(?m)^\s*wire\s+\\cpuregs\[(\d+)\]\[(\d+)\]\s*;", netlist)}
    if cpuregs != {(i, j) for i in range(size) for j in range(width)}:
        raise MethodologyError("mapped_memory_missing")
    flops = re.findall(r"(?m)^\s*DFF\w+_ASAP7\S*\s+\S+\s*\(\.CLK\(([^)]+)\)", netlist)
    outcome = receipt.get("outcome", {})
    if (len(flops) != outcome.get("mapped_flip_flops") or not flops
            or any(not n.startswith("clknet_leaf_") for n in flops)
            or outcome.get("yosys_check_problems") != 0
            or "Found and reported 0 problems." not in check):
        raise MethodologyError("mapped_clock_or_check_mismatch")
    artifacts = receipt.get("artifacts", {})
    if (artifacts.get(final_netlist_path.name, {}).get("sha256") != final_netlist_sha256
            or artifacts.get(synth_check_path.name, {}).get("sha256") != synth_check_sha256):
        raise MethodologyError("run_artifact_mismatch")
    return {"status": "verified_structural", "reasons": [],
            "evidence": {"source_graph_sha256": source_graph_sha256,
                         "run_receipt_sha256": run_receipt_sha256,
                         "final_netlist_sha256": final_netlist_sha256,
                         "synth_check_sha256": synth_check_sha256,
                         "top": "picorv32", "clock_port": "clk",
                         "mapped_flip_flops": len(flops),
                         "register_file_bit_wires": len(cpuregs),
                         "functional_equivalence": "unqualified"}}


def qualify_neorv32_fpga_preservation(*, inspection_path: Path,
                                       inspection_sha256: str,
                                       source_receipt_path: Path,
                                       source_receipt_sha256: str,
                                       synth_json_gzip_path: Path,
                                       synth_json_gzip_sha256: str,
                                       run_checkpoint_path: Path,
                                       run_checkpoint_sha256: str
                                       ) -> dict[str, Any]:
    """Review the selected 20-source NEORV32 synthesis-only graph."""
    inspection = _json(inspection_path, inspection_sha256)
    source_receipt = _json(source_receipt_path, source_receipt_sha256)
    checkpoint = _json(run_checkpoint_path, run_checkpoint_sha256)
    raw = _pinned(synth_json_gzip_path, synth_json_gzip_sha256)
    try:
        synth_bytes = gzip.decompress(raw)
        synth = json.loads(synth_bytes)
    except (OSError, UnicodeError, ValueError) as exc:
        raise MethodologyError("invalid_evidence", "neorv32_synth") from exc
    recorded = checkpoint.get("artifact_sha256", {})
    if (recorded.get("metrics_inspection.json", {}).get("sha256") != inspection_sha256
            or recorded.get("results/build/colorlight_i9.synth.json", {}).get("sha256")
            != hashlib.sha256(synth_bytes).hexdigest()
            or recorded.get("results/build/colorlight_i9.synth.json", {}).get("bytes")
            != len(synth_bytes)):
        raise MethodologyError("run_artifact_mismatch")
    ordered = inspection.get("ordered_rtl")
    binding = inspection.get("clock_binding", {})
    conversion = inspection.get("vhdl_execution_plan", {})
    if (inspection.get("status") != "supported" or inspection.get("top") != "neorv32_cpu"
            or not isinstance(ordered, list) or len(ordered) != 20
            or len({row.get("path") for row in ordered if isinstance(row, Mapping)}) != 20
            or any(not isinstance(row, Mapping) or not isinstance(row.get("sha256"), str)
                   or _SHA.fullmatch(row["sha256"]) is None for row in ordered)
            or source_receipt.get("top") != "neorv32_cpu"
            or source_receipt.get("status") != "accepted_source_stage_only"
            or source_receipt.get("ordered_sources") != [
                {"path": row["path"], "sha256": row["sha256"],
                 "size": row["size"], "library": "neorv32"} for row in ordered]
            or conversion.get("top") != "neorv32_cpu"
            or not isinstance(conversion.get("ordered_sources"), list)
            or len(conversion["ordered_sources"]) != 20
            or any(not isinstance(src, str) or not src.endswith("/" + row["path"])
                   for src, row in zip(conversion["ordered_sources"], ordered))
            or inspection.get("vhdl_libraries") != {row["path"]: "neorv32"
                                                   for row in ordered}
            or conversion.get("source_receipt_sha256") != inspection.get("source_stage_receipt_sha256")
            or inspection.get("source_stage_receipt_sha256") != source_receipt_sha256
            or binding.get("source_sha256") not in {row["sha256"] for row in ordered}
            or binding.get("port") != "clk_i" or binding.get("source_verified") is not True
            or binding.get("constraint_verified") is not True):
        raise MethodologyError("preservation_source_mismatch")
    modules = synth.get("modules", {})
    mapped = modules.get("neorv32_cpu") if isinstance(modules, Mapping) else None
    if not isinstance(mapped, Mapping):
        raise MethodologyError("mapped_top_missing")
    tops = [name for name, mod in modules.items() if isinstance(mod, Mapping)
            and str(mod.get("attributes", {}).get("top", "")).endswith("1")]
    if tops != ["neorv32_cpu"]:
        raise MethodologyError("mapped_top_mismatch")
    clk = mapped.get("ports", {}).get("clk_i", {})
    if clk.get("direction") != "input" or len(clk.get("bits", [])) != 1:
        raise MethodologyError("mapped_clock_missing")
    cells = mapped.get("cells", {})
    if not isinstance(cells, Mapping) or not cells:
        raise MethodologyError("mapped_design_empty")
    counts = Counter(cell.get("type") for cell in cells.values()
                     if isinstance(cell, Mapping))
    if (sum(counts.values()) != len(cells)
            or set(counts) - {"LUT4", "TRELLIS_FF", "PFUMX", "CCU2C",
                              "TRELLIS_DPR16X4", "L6MUX21"}):
        raise MethodologyError("unexpected_mapped_cell")
    ff = [cell for cell in cells.values() if cell["type"] == "TRELLIS_FF"]
    ram = [cell for cell in cells.values() if cell["type"] == "TRELLIS_DPR16X4"]
    if (not ff or not ram
            or any(cell.get("connections", {}).get("CLK") != clk["bits"] for cell in ff)
            or any(cell.get("connections", {}).get("WCK") != clk["bits"] for cell in ram)
            or checkpoint.get("typed", {}).get("unreported_mapped_cells", {}).get(
                "TRELLIS_DPR16X4") != len(ram)
            or checkpoint.get("typed", {}).get("timing_status") != "unavailable"):
        raise MethodologyError("clock_or_memory_mapping_mismatch")
    return {"status": "verified_structural", "reasons": [],
            "evidence": {"inspection_sha256": inspection_sha256,
                         "source_receipt_sha256": source_receipt_sha256,
                         "synth_json_gzip_sha256": synth_json_gzip_sha256,
                         "synth_json_raw_sha256": hashlib.sha256(synth_bytes).hexdigest(),
                         "run_checkpoint_sha256": run_checkpoint_sha256,
                         "source_stage_receipt_sha256": inspection["source_stage_receipt_sha256"],
                         "ordered_source_count": len(ordered), "top": "neorv32_cpu",
                         "clock_port": "clk_i", "mapped_flip_flops": len(ff),
                         "mapped_distributed_ram_cells": len(ram),
                         "timing": "unavailable",
                         "functional_equivalence": "unqualified"}}
