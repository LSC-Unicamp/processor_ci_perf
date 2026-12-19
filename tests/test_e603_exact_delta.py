"""One pinned e603 source and active-interface proof with a byte-drift control."""

from __future__ import annotations

import json
import os
import shutil
from pathlib import Path

import pytest

from core.qualification.e603_delta import (
    ARTIFACTS, E603DeltaError, HEADER, prove_e603_exact_delta,
)


def test_e603_original_core_ram_and_target_library_boundary(tmp_path: Path) -> None:
    root = Path(os.environ.get("PERF_E603_PREPARED_ROOT", "/tmp/perf-e603-stage"))
    yosys = Path("/opt/oss-cad-suite/bin/yosys")
    if not root.is_dir() or not yosys.is_file():
        pytest.skip("pinned prepared e603 source and Yosys Slang are required")
    if shutil.disk_usage(tmp_path).free < 1024 * 1024 * 1024:
        pytest.skip("one GiB of scratch is required for the bounded JSON witness")
    meminfo = Path("/proc/meminfo")
    if meminfo.is_file():
        available = next((int(line.split()[1]) for line in meminfo.read_text().splitlines()
                          if line.startswith("MemAvailable:")), 0)
        if available < 4 * 1024 * 1024:
            pytest.skip("four GiB MemAvailable is required for the JSON parse")
    proof = prove_e603_exact_delta(root, yosys=yosys)
    assert proof["status"] == "active_core_ram_proven_target_library_membership_pinned"
    assert proof["delta"] == {
        "relative_to": "selected_fpga_metrics_graph",
        "asic_only_core_source": ["design/tech/e603_gnrl_tech_ram.v"],
        "target_library": ["syn/techlib/library/std_lvt/verilog/std_lvt.v"],
        "library_binding": "not_active_under_selected_defines",
    }
    assert proof["neutral_stage_patch"] == "not_derived_without_lint_backed_discover_base"
    assert proof["active_ram_binding"]["ram_instance_count"] == 18
    assert proof["active_ram_binding"]["memory_declaration_count"] == 18
    assert proof["active_ram_binding"]["reachable_blackbox_count"] == 0
    assert proof["frontend"]["consumed_headers"] == [HEADER]
    assert len(proof["unresolved_frontend_warnings"]) == 10
    assert proof["neutral_config_publication"] == "blocked"
    (tmp_path / "proof.json").write_text(json.dumps(proof, indent=2) + "\n")

    spec = json.loads((ARTIFACTS / "e603_pinned_discovery_inputs.json").read_text())
    copied = tmp_path / "changed_source"
    for name in [*spec["candidate_files"], HEADER]:
        destination = copied / name
        destination.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(root / name, destination)
    with (copied / HEADER).open("a", encoding="utf-8") as stream:
        stream.write("\n// later source drift\n")
    with pytest.raises(E603DeltaError, match="source_hash_mismatch"):
        prove_e603_exact_delta(copied, yosys=yosys)
