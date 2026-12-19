"""Focused contract checks for the bounded Phase 2C macro handoff."""

from __future__ import annotations

import hashlib
import json
import copy
from pathlib import Path

import pytest

from core.backends.asic.memory import (
    MemoryBoundaryError, diagnose_macro_netlist, inventory_memory_netlist,
    materialize_macro_handoff, qualify_riscv_fpga_area_inventory,
    diagnose_riscv_fpga_area_macro_netlist,
)


def _write(path: Path, document: dict) -> str:
    path.write_text(json.dumps(document), encoding="utf-8")
    return hashlib.sha256(path.read_bytes()).hexdigest()


def _mem(*, width: int, size: int, rd: int = 1, wr: int = 1, clock: str = "1") -> dict:
    return {"type": "$mem_v2", "parameters": {
        "WIDTH": format(width, "b"), "SIZE": format(size, "b"),
        "RD_PORTS": format(rd, "b"), "WR_PORTS": format(wr, "b"),
        "RD_CLK_ENABLE": clock}}


def _riscv_like() -> dict:
    return {"modules": {
        "riscv": {"cells": {"bus": {"type": "memory_bus"}}},
        "memory_bus": {"cells": {"ram_a": {"type": "ram"},
                                  "ram_b": {"type": "ram"},
                                  "rom": {"type": "rom"}}},
        "ram": {"cells": {f"bank_{i}": _mem(width=8, size=1024)
                          for i in range(4)}},
        "rom": {"cells": {"code": _mem(width=32, size=1024, wr=0, clock="0")}},
    }}


def test_hierarchical_memory_inventory_and_catalog(tmp_path: Path) -> None:
    path = tmp_path / "memory.json"
    digest = _write(path, _riscv_like())
    receipt = inventory_memory_netlist(path, sha256=digest, top="riscv",
                                       catalog={(1024, 8): 8, (1024, 32): 1})
    assert receipt["disposition"] == "partial_supported"
    assert receipt["organizations"] == [
        {"words": 1024, "width": 8, "instances": 8},
        {"words": 1024, "width": 32, "instances": 1}]
    assert len([a for a in receipt["arrays"] if a["interface"] == "single_port_sync_1rw"]) == 8
    assert receipt["arrays"][-1]["interface"] == "unsupported_interface"
    assert inventory_memory_netlist(path, sha256=digest, top="riscv",
                                    catalog={(1024, 8): 8})["disposition"] == "incomplete_binding"
    with pytest.raises(MemoryBoundaryError, match="input_hash_mismatch"):
        inventory_memory_netlist(path, sha256="0" * 64, top="riscv")


def test_empty_hidden_and_unresolved_inventory(tmp_path: Path) -> None:
    empty = tmp_path / "empty.json"
    unlocked = tmp_path / "unlocked.json"
    empty_sha = _write(empty, {"modules": {"riscv": {"cells": {}}}})
    unlocked_sha = _write(unlocked, {"modules": {"riscv": {"cells": {
        "bank": _mem(width=8, size=1024)}}}})
    assert inventory_memory_netlist(empty, sha256=empty_sha, top="riscv")["disposition"] == "no_arrays"
    assert inventory_memory_netlist(empty, sha256=empty_sha, top="riscv",
                                    unlocked_path=unlocked, unlocked_sha256=unlocked_sha)["disposition"] == "hidden_by_translate_off"
    unresolved_sha = _write(empty, {"modules": {"riscv": {"cells": {
        "opaque": {"type": "missing_ram"}}}}})
    assert inventory_memory_netlist(empty, sha256=unresolved_sha, top="riscv")["disposition"] == "incomplete_binding"


def test_scratch_handoff_requires_pinned_views_and_preserves_source(tmp_path: Path) -> None:
    source = tmp_path / "source"
    source.mkdir()
    (source / "ram.v").write_text("module ram; endmodule\n", encoding="utf-8")
    (source / "top.v").write_text("module top; endmodule\n", encoding="utf-8")
    hashes = {name: hashlib.sha256((source / name).read_bytes()).hexdigest()
              for name in ("top.v", "ram.v")}
    wrapper = b"module ram; fakeram7_1024x8 lane(); endmodule\n"
    views = tmp_path / "views"
    views.mkdir()
    lef = views / "fakeram7_1024x8.lef"
    liberty = views / "fakeram7_1024x8.lib"
    lef.write_bytes(b"LEF from pinned generator")
    liberty.write_bytes(b"Liberty from pinned generator")
    args = dict(source_root=source, scratch_root=tmp_path / "scratch",
                ordered_sources=["top.v", "ram.v"], source_sha256=hashes,
                replacement_source="ram.v", wrapper_bytes=wrapper,
                wrapper_sha256=hashlib.sha256(wrapper).hexdigest(),
                macro_name="fakeram7_1024x8", lef=lef,
                lef_sha256=hashlib.sha256(lef.read_bytes()).hexdigest(),
                liberty=liberty,
                liberty_sha256=hashlib.sha256(liberty.read_bytes()).hexdigest(),
                generator_id="pinned-orfs:example", expected_instances=8,
                deviations=["read latency must be independently checked"])
    with pytest.raises(MemoryBoundaryError, match="missing_regular_input"):
        materialize_macro_handoff(**dict(args, liberty=tmp_path / "absent.lib"))
    assert not (tmp_path / "scratch").exists()
    receipt = materialize_macro_handoff(**args)
    assert (source / "ram.v").read_text() == "module ram; endmodule\n"
    assert (tmp_path / "scratch" / "rtl.f").read_text().splitlines() == [
        str(source / "top.v"), str(tmp_path / "scratch" / "memory_wrapper.v")]
    assert receipt["expected_instances"] == 8
    with pytest.raises(MemoryBoundaryError, match="scratch_not_empty"):
        materialize_macro_handoff(**args)


def test_macro_netlist_requires_exact_instances_and_no_leftovers(tmp_path: Path) -> None:
    path = tmp_path / "post.json"
    document = {"modules": {"riscv": {"cells": {"ram_a": {"type": "ram"},
                                              "ram_b": {"type": "ram"}}},
                            "ram": {"cells": {f"m{i}": {"type": "fakeram7_1024x8"}
                                              for i in range(4)}}}}
    digest = _write(path, document)
    result = diagnose_macro_netlist(path, sha256=digest, top="riscv",
                                    macro_name="fakeram7_1024x8", expected_instances=8)
    assert result["disposition"] == "qualified_structure"
    assert result["instantiated_macros"] == 8
    document["modules"]["ram"]["cells"]["extra"] = _mem(width=8, size=1024)
    digest = _write(path, document)
    result = diagnose_macro_netlist(path, sha256=digest, top="riscv",
                                    macro_name="fakeram7_1024x8", expected_instances=8)
    assert result["disposition"] == "incomplete_binding"
    assert len(result["remaining_memories"]) == 2


def test_area_only_gate_requires_exact_arrays_and_output_hold_boundary(tmp_path: Path) -> None:
    modules = {"riscv": {"cells": {"memory_bus_0": {"type": "memory_bus"},
                                    "eeprom_holding": _mem(width=8, size=4, rd=4, clock="0000"),
                                    "registers": _mem(width=32, size=32, rd=3, clock="000")}},
               "memory_bus": {"cells": {"ram_0": {"type": "ram$riscv.memory_bus_0.ram_0"},
                                        "ram_1": {"type": "ram$riscv.memory_bus_0.ram_1"},
                                        "rom_0": {"type": "rom"},
                                        "peripherals_0": {"type": "peripherals"}}},
               "rom": {"cells": {"memory": _mem(width=30, size=1024, wr=0, clock="0")}},
               "peripherals": {"cells": {
                   "$auto$proc_rom.cc:155:do_switch$2": _mem(width=16, size=128, wr=0, clock="0")}}}
    for bank in range(2):
        q, d, reads = list(range(200, 232)), list(range(300, 332)), list(range(100, 132))
        cells = {f"storage_{lane}": _mem(width=8, size=1024, clock="0")
                 for lane in range(4)}
        for lane in range(4):
            cells[f"storage_{lane}"]["connections"] = {"RD_DATA": reads[lane * 8:(lane + 1) * 8]}
        cells["$driver$data_out"] = {"type": "$dff", "parameters": {"WIDTH": format(32, "b")},
                                     "connections": {"CLK": [1], "Q": q, "D": d}}
        cells["read_hold"] = {"type": "$mux", "connections": {
            "A": reads, "B": q, "S": [2], "Y": d}}
        modules[f"ram$riscv.memory_bus_0.ram_{bank}"] = {
            "cells": cells, "ports": {"clk": {"bits": [1]},
                                     "write_enable": {"bits": [2]},
                                     "data_out": {"bits": q}}}
    path = tmp_path / "inventory.json"
    digest = _write(path, {"modules": modules})
    assert qualify_riscv_fpga_area_inventory(path, sha256=digest)["disposition"] == "area_only_candidate"
    modules["riscv"]["ports"] = {"raw_clk": {"direction": "input", "bits": [1]}}
    digest = _write(path, {"modules": modules})
    mapped = copy.deepcopy(modules)
    for bank in range(2):
        cells = mapped[f"ram$riscv.memory_bus_0.ram_{bank}"]["cells"]
        for lane in range(4):
            del cells[f"storage_{lane}"]
            cells[f"lane_{lane}"] = {"type": "fakeram7_1024x8"}
    mapped_path = tmp_path / "mapped.json"
    mapped_digest = _write(mapped_path, {"modules": mapped})
    result = diagnose_riscv_fpga_area_macro_netlist(
        mapped_path, sha256=mapped_digest, inventory_path=path,
        inventory_sha256=digest)
    assert len(result["macro_instances"]) == 8
    assert len(result["unbound_arrays"]) == 4
    del mapped[f"ram$riscv.memory_bus_0.ram_0"]["cells"]["lane_0"]
    mapped_digest = _write(mapped_path, {"modules": mapped})
    with pytest.raises(MemoryBoundaryError, match="macro_structure_mismatch"):
        diagnose_riscv_fpga_area_macro_netlist(
            mapped_path, sha256=mapped_digest, inventory_path=path,
            inventory_sha256=digest)
    modules["ram$riscv.memory_bus_0.ram_0"]["cells"]["read_hold"]["connections"]["S"] = [9]
    digest = _write(path, {"modules": modules})
    with pytest.raises(MemoryBoundaryError, match="unreviewed_output_boundary"):
        qualify_riscv_fpga_area_inventory(path, sha256=digest)
