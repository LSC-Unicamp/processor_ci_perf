"""Selected source-only riscv_fpga macro transformation evidence."""

from __future__ import annotations

from pathlib import Path

import pytest

from core.phase2_asic_macro_inspect import MacroInspectError, inspect_selected_macro_handoff


ROOT = Path("/home/gabcro/.cache/processorci-perf/macro-riscv-neutral/handoff")
CONFIG = Path("/home/gabcro/Code/Processor_CI/processor_ci_discover/published/core-config/perf/v1/riscv_fpga.json")


@pytest.mark.skipif(not (ROOT / "handoff.json").exists() or not CONFIG.exists(),
                    reason="selected local macro handoff is not prepared")
def test_selected_handoff_checks_one_replacement_and_keeps_clock_unbound(tmp_path: Path):
    args = {
        "neutral_config": CONFIG,
        "handoff_path": ROOT / "handoff.json",
        "preflight_path": ROOT / "job-preflight.json",
        "run_script_path": ROOT / "run-bounded-p2c.sh",
        "patch_path": ROOT.parent / "reviewed.patch",
        "generator_source": Path("/tmp/orfs-phase2-generator/tools/FakeRAM2.0/run.py"),
        "generator_shape": Path("/tmp/perf-phase2c-fakeram-307a245/shape.json"),
    }
    receipt = inspect_selected_macro_handoff(**args)
    assert receipt["status"] == "source_bound_unexecuted"
    assert [r["logical_path"] for r in receipt["ordered_transform"] if r["replaced"]] == ["src/ram.v"]
    assert len(receipt["ordered_transform"]) == 9
    assert receipt["clock_binding"]["reason"] == "CLK_PORT_not_set_in_selected_job"
    changed = tmp_path / "handoff.json"
    changed.write_bytes((ROOT / "handoff.json").read_bytes() + b" ")
    with pytest.raises(MacroInspectError, match="changed_input: handoff"):
        inspect_selected_macro_handoff(**{**args, "handoff_path": changed})
