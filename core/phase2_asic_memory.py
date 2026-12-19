"""Source-bound memory inventory and scratch-only ASIC macro handoff.

The inventory consumes a saved, pinned Yosys ``memory -nomap`` JSON result.
Physical views and behavioral equivalence are deliberately external evidence.
"""

from __future__ import annotations

import hashlib
import json
from collections import Counter
from pathlib import Path
from typing import Any, Mapping, Sequence


class MemoryBoundaryError(ValueError):
    def __init__(self, code: str, detail: str = "") -> None:
        self.code = code
        super().__init__(f"{code}: {detail}" if detail else code)


def _sha(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def _pinned_file(path: Path, digest: str) -> bytes:
    if not path.is_file() or path.is_symlink():
        raise MemoryBoundaryError("missing_regular_input", str(path))
    data = path.read_bytes()
    if _sha(data) != digest:
        raise MemoryBoundaryError("input_hash_mismatch", str(path))
    return data


def _uint(value: Any, name: str) -> int:
    # Yosys JSON parameter strings are binary, including decimal-looking 10.
    if isinstance(value, bool):
        raise MemoryBoundaryError("incomplete_memory_parameters", name)
    if isinstance(value, int):
        parsed = value
    elif isinstance(value, str) and value and set(value) <= {"0", "1"}:
        parsed = int(value, 2)
    else:
        raise MemoryBoundaryError("incomplete_memory_parameters", name)
    if parsed < 0:
        raise MemoryBoundaryError("incomplete_memory_parameters", name)
    return parsed


def inventory_memory_netlist(
    path: Path, *, sha256: str, top: str,
    catalog: Mapping[tuple[int, int], int] | None = None,
    unlocked_path: Path | None = None,
    unlocked_sha256: str | None = None,
) -> dict[str, Any]:
    """Count elaborated arrays in the selected top's instance hierarchy.

    ``unlocked_path`` is a separate diagnostic elaboration with the same top
    and source pins, supplied by the caller. It only distinguishes hidden
    arrays from a design with no arrays; it cannot qualify a macro binding.
    """
    if bool(unlocked_path) != bool(unlocked_sha256):
        raise MemoryBoundaryError("incomplete_unlocked_probe")
    try:
        document = json.loads(_pinned_file(path, sha256))
    except (json.JSONDecodeError, UnicodeError) as exc:
        raise MemoryBoundaryError("invalid_netlist", str(path)) from exc
    modules = document.get("modules")
    if not isinstance(modules, dict) or top not in modules:
        raise MemoryBoundaryError("missing_top", top)
    arrays: list[dict[str, Any]] = []
    unresolved: list[str] = []

    def visit(module_name: str, instance: str, parents: tuple[str, ...]) -> None:
        if module_name in parents:
            raise MemoryBoundaryError("recursive_hierarchy", instance)
        module = modules[module_name]
        cells = module.get("cells")
        if not isinstance(cells, dict):
            raise MemoryBoundaryError("incomplete_hierarchy", module_name)
        for cell_name, cell in sorted(cells.items()):
            if not isinstance(cell, dict) or not isinstance(cell.get("type"), str):
                raise MemoryBoundaryError("incomplete_hierarchy", instance)
            kind = cell["type"]
            child = f"{instance}/{cell_name}"
            if kind in modules:
                visit(kind, child, (*parents, module_name))
            elif kind.startswith("$mem"):
                params = cell.get("parameters")
                if not isinstance(params, dict):
                    raise MemoryBoundaryError("incomplete_memory_parameters", child)
                size = _uint(params.get("SIZE"), "SIZE")
                width = _uint(params.get("WIDTH"), "WIDTH")
                rd = _uint(params.get("RD_PORTS"), "RD_PORTS")
                wr = _uint(params.get("WR_PORTS"), "WR_PORTS")
                clock_bits = params.get("RD_CLK_ENABLE")
                if not isinstance(clock_bits, str) or len(clock_bits) != rd or set(clock_bits) - {"0", "1"}:
                    raise MemoryBoundaryError("incomplete_memory_parameters", child + ":RD_CLK_ENABLE")
                if size == 0 or width == 0:
                    raise MemoryBoundaryError("incomplete_memory_parameters", child)
                interface = "single_port_sync_1rw" if (rd, wr, clock_bits) == (1, 1, "1") else "unsupported_interface"
                arrays.append({"instance": child, "owner_module": module_name,
                               "words": size, "width": width,
                               "read_ports": rd, "write_ports": wr,
                               "read_clock_enable": clock_bits,
                               "interface": interface})
            elif not kind.startswith("$"):
                unresolved.append(f"{child}:{kind}")

    visit(top, top, ())
    if unresolved:
        disposition = "incomplete_binding"
    elif not arrays:
        disposition = "no_arrays"
    elif any(a["interface"] != "single_port_sync_1rw" for a in arrays):
        disposition = "unsupported_interface" if all(a["interface"] != "single_port_sync_1rw" for a in arrays) else "partial_supported"
    else:
        disposition = "supported"
    organizations = Counter((a["words"], a["width"]) for a in arrays)
    if catalog is not None and dict(organizations) != dict(catalog):
        disposition = "incomplete_binding"
    if disposition == "no_arrays" and unlocked_path is not None:
        unlocked = inventory_memory_netlist(unlocked_path, sha256=unlocked_sha256 or "", top=top)
        if unlocked["arrays"]:
            disposition = "hidden_by_translate_off"
    return {"top": top, "netlist_sha256": sha256, "disposition": disposition,
            "arrays": arrays,
            "organizations": [{"words": words, "width": width, "instances": count}
                              for (words, width), count in sorted(organizations.items())],
            "total_bits": sum(a["words"] * a["width"] for a in arrays),
            "unresolved_cells": unresolved}


def materialize_macro_handoff(
    *, source_root: Path, scratch_root: Path, ordered_sources: Sequence[str],
    source_sha256: Mapping[str, str], replacement_source: str,
    wrapper_bytes: bytes, wrapper_sha256: str, macro_name: str,
    lef: Path, lef_sha256: str, liberty: Path, liberty_sha256: str,
    generator_id: str, expected_instances: int,
    deviations: Sequence[str],
) -> dict[str, Any]:
    """Write a pinned wrapper and ordered filelist only inside disposable scratch.

    View generation is intentionally separate: a caller must bring real,
    hashed LEF/Liberty files from a pinned generator. This function never
    manufactures physical data or edits the prepared source checkout.
    """
    source_root = source_root.resolve(strict=True)
    scratch_root = scratch_root.resolve()
    if scratch_root == source_root or source_root in scratch_root.parents:
        raise MemoryBoundaryError("scratch_inside_source_tree")
    if not generator_id or not macro_name or expected_instances <= 0:
        raise MemoryBoundaryError("incomplete_macro_provenance")
    if not ordered_sources or len(ordered_sources) != len(set(ordered_sources)):
        raise MemoryBoundaryError("incomplete_filelist")
    if set(ordered_sources) != set(source_sha256) or replacement_source not in ordered_sources:
        raise MemoryBoundaryError("incomplete_source_snapshot")
    if _sha(wrapper_bytes) != wrapper_sha256:
        raise MemoryBoundaryError("wrapper_hash_mismatch")
    if not deviations:
        raise MemoryBoundaryError("missing_functional_deviations")
    verified: list[Path] = []
    for name in ordered_sources:
        relative = Path(name)
        if relative.is_absolute() or ".." in relative.parts or str(relative) != name:
            raise MemoryBoundaryError("invalid_source_path", name)
        path = source_root / relative
        _pinned_file(path, source_sha256[name])
        verified.append(path)
    lef_bytes = _pinned_file(lef, lef_sha256)
    liberty_bytes = _pinned_file(liberty, liberty_sha256)
    if any("\n" in str(path) or " " in str(path) for path in (*verified, lef, liberty, scratch_root)):
        raise MemoryBoundaryError("unsupported_filelist_path")
    if scratch_root.exists() and any(scratch_root.iterdir()):
        raise MemoryBoundaryError("scratch_not_empty")
    scratch_root.mkdir(parents=True, exist_ok=True)
    wrapper = scratch_root / "memory_wrapper.v"
    wrapper.write_bytes(wrapper_bytes)
    staged_lef = scratch_root / (macro_name + ".lef")
    staged_liberty = scratch_root / (macro_name + ".lib")
    staged_lef.write_bytes(lef_bytes)
    staged_liberty.write_bytes(liberty_bytes)
    filelist = scratch_root / "rtl.f"
    selected = [str(wrapper if name == replacement_source else path)
                for name, path in zip(ordered_sources, verified)]
    filelist.write_text("\n".join(selected) + "\n", encoding="utf-8")
    receipt = {"source_root": str(source_root), "ordered_sources": list(ordered_sources),
               "source_sha256": dict(source_sha256), "replacement_source": replacement_source,
               "wrapper": str(wrapper), "wrapper_sha256": wrapper_sha256,
               "filelist": str(filelist), "filelist_sha256": _sha(filelist.read_bytes()),
               "macro_name": macro_name, "expected_instances": expected_instances,
               "generator_id": generator_id, "lef": str(staged_lef), "lef_sha256": lef_sha256,
               "liberty": str(staged_liberty), "liberty_sha256": liberty_sha256,
               "view_origins": {"lef": str(lef), "liberty": str(liberty)},
               "deviations": list(deviations)}
    (scratch_root / "handoff.json").write_text(json.dumps(receipt, sort_keys=True, indent=2) + "\n", encoding="utf-8")
    return receipt


def diagnose_macro_netlist(path: Path, *, sha256: str, top: str,
                           macro_name: str, expected_instances: int) -> dict[str, Any]:
    """Compare exact instantiated macro count and leftover memories."""
    try:
        document = json.loads(_pinned_file(path, sha256))
    except (json.JSONDecodeError, UnicodeError) as exc:
        raise MemoryBoundaryError("invalid_netlist", str(path)) from exc
    modules = document.get("modules")
    if not isinstance(modules, dict) or top not in modules:
        raise MemoryBoundaryError("missing_top", top)
    count = 0
    leftovers: list[str] = []
    unresolved: list[str] = []

    def visit(name: str, instance: str, parents: tuple[str, ...]) -> None:
        nonlocal count
        if name in parents:
            raise MemoryBoundaryError("recursive_hierarchy", instance)
        cells = modules[name].get("cells")
        if not isinstance(cells, dict):
            raise MemoryBoundaryError("incomplete_hierarchy", name)
        for cell_name, cell in sorted(cells.items()):
            kind = cell.get("type")
            child = f"{instance}/{cell_name}"
            if not isinstance(kind, str):
                raise MemoryBoundaryError("incomplete_hierarchy", child)
            if kind == macro_name:
                count += 1
            elif kind in modules:
                visit(kind, child, (*parents, name))
            elif isinstance(kind, str) and kind.startswith("$mem"):
                leftovers.append(child)
            elif not isinstance(kind, str) or not kind.startswith("$"):
                unresolved.append(child)

    visit(top, top, ())
    disposition = "qualified_structure" if count == expected_instances and not leftovers and not unresolved else "incomplete_binding"
    return {"disposition": disposition, "top": top, "macro_name": macro_name,
            "expected_instances": expected_instances, "instantiated_macros": count,
            "remaining_memories": leftovers, "unresolved_cells": unresolved,
            "netlist_sha256": sha256}


def riscv_fpga_8lane_wrapper(*, ram_source: Path, ram_sha256: str) -> bytes:
    """Propose the eight-lane replacement for one pinned ``ram`` definition.

    The parent ``memory_bus`` instantiates ``ram`` twice, yielding eight macro
    cells. The mux retains the original visible output through write cycles.
    Four-state behavior of unknown controls is still a documented deviation.
    """
    _pinned_file(ram_source, ram_sha256)
    if ram_sha256 != "1ba64bccc2c147b3c25f13fee5b0f859f5e1d67fc4cdd74869d9537c49c0af30":
        raise MemoryBoundaryError("unreviewed_ram_source")
    lines = [
        "// Phase 2C area-estimate proposal for reviewed riscv_fpga ram.v",
        "module ram(input [11:0] address, input [31:0] data_in,",
        "           output [31:0] data_out, input [3:0] write_mask,",
        "           input write_enable, input clk);",
        "wire [9:0] aligned_address = address[11:2];",
        "wire [31:0] macro_read;",
        "reg [31:0] held_data;",
        "reg last_write;",
        "assign data_out = last_write ? held_data : macro_read;",
        "always @(posedge clk) begin",
        "  last_write <= write_enable;",
        "  if (write_enable) held_data <= data_out;",
        "end",
    ]
    for lane in range(4):
        high, low = lane * 8 + 7, lane * 8
        lines.extend([
            f"fakeram7_1024x8 lane_{lane} (",
            f"  .rd_out(macro_read[{high}:{low}]),",
            "  .addr_in(aligned_address),",
            f"  .we_in(write_enable && !write_mask[{lane}]),",
            f"  .wd_in(data_in[{high}:{low}]),",
            "  .clk(clk), .ce_in(1'b1));",
        ])
    lines.extend([
        "endmodule",
        "(* blackbox *) module fakeram7_1024x8(",
        "  output [7:0] rd_out, input [9:0] addr_in,",
        "  input we_in, input [7:0] wd_in, input clk, input ce_in);",
        "endmodule",
        "",
    ])
    return "\n".join(lines).encode("utf-8")


def qualify_riscv_fpga_area_inventory(path: Path, *, sha256: str) -> dict[str, Any]:
    """Admit only the measured riscv_fpga area-estimation memory boundary.

    Yosys presents asynchronous reads on eight byte arrays. A separate
    source-bound output DFF and write-hold mux implement the external clocked
    read. This structural check does not assert FakeRAM functional equivalence.
    """
    receipt = inventory_memory_netlist(path, sha256=sha256, top="riscv")
    ram_paths = {f"riscv/memory_bus_0/ram_{bank}/storage_{lane}"
                 for bank in range(2) for lane in range(4)}
    observed = {a["instance"]: a for a in receipt["arrays"]}
    other = {
        "riscv/eeprom_holding": (4, 8, 4, 1, "0000"),
        "riscv/memory_bus_0/peripherals_0/$auto$proc_rom.cc:155:do_switch$2":
            (128, 16, 1, 0, "0"),
        "riscv/memory_bus_0/rom_0/memory": (1024, 30, 1, 0, "0"),
        "riscv/registers": (32, 32, 3, 1, "000"),
    }
    if (set(observed) != ram_paths | set(other)
            or receipt["unresolved_cells"]):
        raise MemoryBoundaryError("unreviewed_memory_shape", "array paths or hierarchy")
    shape = lambda a: (a["words"], a["width"], a["read_ports"],
                       a["write_ports"], a["read_clock_enable"])
    if any(shape(observed[name]) != (1024, 8, 1, 1, "0") for name in ram_paths):
        raise MemoryBoundaryError("unreviewed_memory_shape", "RAM lane ports")
    if any(shape(observed[name]) != expected for name, expected in other.items()):
        raise MemoryBoundaryError("unreviewed_memory_shape", "other arrays")
    document = json.loads(_pinned_file(path, sha256))
    for bank in range(2):
        owner = observed[f"riscv/memory_bus_0/ram_{bank}/storage_0"]["owner_module"]
        cells = document["modules"][owner]["cells"]
        ports = document["modules"][owner]["ports"]
        if any(observed[f"riscv/memory_bus_0/ram_{bank}/storage_{lane}"]["owner_module"] != owner
               for lane in range(4)):
            raise MemoryBoundaryError("unreviewed_output_boundary", "lane owners")
        dff = cells.get("$driver$data_out")
        if not isinstance(dff, dict) or dff.get("type") != "$dff" or _uint(
                dff.get("parameters", {}).get("WIDTH"), "DFF WIDTH") != 32:
            raise MemoryBoundaryError("unreviewed_output_boundary", "data_out DFF")
        con = dff["connections"]
        if (con["CLK"] != ports["clk"]["bits"]
                or con["Q"] != ports["data_out"]["bits"]
                or len(con["Q"]) != 32):
            raise MemoryBoundaryError("unreviewed_output_boundary", "clock or output")
        reads = [bit for lane in range(4)
                 for bit in cells[f"storage_{lane}"]["connections"]["RD_DATA"]]
        matches = [cell for cell in cells.values()
                   if cell.get("type") == "$mux"
                   and cell.get("connections", {}).get("A") == reads
                   and cell["connections"].get("B") == con["Q"]
                   and cell["connections"].get("S") == ports["write_enable"]["bits"]
                   and cell["connections"].get("Y") == con["D"]]
        if len(matches) != 1:
            raise MemoryBoundaryError("unreviewed_output_boundary", "read/hold mux")
    return {"disposition": "area_only_candidate", "top": "riscv",
            "netlist_sha256": sha256, "ram_instances": sorted(ram_paths),
            "macro_name": "fakeram7_1024x8", "expected_macro_instances": 8,
            "other_arrays": sorted(other), "output_registers": 2,
            "source_memory_read_clock_enable": "0",
            "limits": ["Macro substitution is for area estimation only",
                       "Unknown/X and physical timing behavior remain unproved",
                       "Other arrays and ROM remain unbound"]}


def diagnose_riscv_fpga_area_macro_netlist(
    path: Path, *, sha256: str, inventory_path: Path, inventory_sha256: str,
) -> dict[str, Any]:
    """Check eight target macros and four separately classified other arrays.

    This reads the saved ORFS ``mem.json`` pre-mapping checkpoint. A matching
    structure does not imply a successful physical synthesis or valid timing.
    """
    baseline = qualify_riscv_fpga_area_inventory(
        inventory_path, sha256=inventory_sha256)
    try:
        document = json.loads(_pinned_file(path, sha256))
        original = json.loads(_pinned_file(inventory_path, inventory_sha256))
    except (json.JSONDecodeError, UnicodeError) as exc:
        raise MemoryBoundaryError("invalid_netlist", str(path)) from exc
    modules = document.get("modules")
    if not isinstance(modules, dict) or "riscv" not in modules:
        raise MemoryBoundaryError("missing_top", "riscv")
    def port_shape(module: Mapping[str, Any]) -> dict[str, tuple[str, int]]:
        return {name: (port["direction"], len(port["bits"]))
                for name, port in module["ports"].items()}
    if port_shape(modules["riscv"]) != port_shape(original["modules"]["riscv"]):
        raise MemoryBoundaryError("top_ports_changed")
    macros: list[str] = []
    residual: dict[str, tuple[int, int, int, int]] = {}
    unknown: list[str] = []

    def visit(name: str, instance: str, parents: tuple[str, ...]) -> None:
        if name in parents:
            raise MemoryBoundaryError("recursive_hierarchy", instance)
        cells = modules[name].get("cells")
        if not isinstance(cells, dict):
            raise MemoryBoundaryError("incomplete_hierarchy", name)
        for cell_name, cell in cells.items():
            kind = cell.get("type")
            child = f"{instance}/{cell_name}"
            if not isinstance(kind, str):
                raise MemoryBoundaryError("incomplete_hierarchy", child)
            if kind == "fakeram7_1024x8":
                macros.append(child)
            elif kind in modules:
                visit(kind, child, (*parents, name))
            elif kind.startswith("$mem"):
                params = cell.get("parameters", {})
                residual[child] = tuple(_uint(params.get(key), key) for key in
                                        ("SIZE", "WIDTH", "RD_PORTS", "WR_PORTS"))
            elif not kind.startswith("$"):
                unknown.append(child + ":" + kind)

    visit("riscv", "riscv", ())
    expected_macros = {f"riscv/memory_bus_0/ram_{bank}/lane_{lane}"
                       for bank in range(2) for lane in range(4)}
    expected_residual = {
        "riscv/eeprom_holding": (4, 8, 4, 1),
        "riscv/memory_bus_0/rom_0/memory": (1024, 30, 1, 0),
        "riscv/registers": (32, 32, 3, 1),
    }
    peripheral = [name for name in residual
                  if name.startswith("riscv/memory_bus_0/peripherals_0/$auto$proc_rom.cc:155:do_switch$")]
    if len(peripheral) == 1:
        expected_residual[peripheral[0]] = (128, 16, 1, 0)
    if (set(macros) != expected_macros or residual != expected_residual
            or unknown or len(macros) != 8 or len(residual) != 4):
        raise MemoryBoundaryError("macro_structure_mismatch")
    return {"disposition": "area_structure_candidate", "top": "riscv",
            "netlist_sha256": sha256, "inventory_sha256": inventory_sha256,
            "macro_name": baseline["macro_name"], "macro_instances": sorted(macros),
            "unbound_arrays": [{"instance": name, "words": shape[0],
                                "width": shape[1], "read_ports": shape[2],
                                "write_ports": shape[3]}
                               for name, shape in sorted(residual.items())],
            "unexpected_blackboxes": unknown,
            "limits": ["Pre-mapping structure only; physical synthesis must complete",
                       "Area estimation only; no functional or timing equivalence"]}
