"""Selected saved macro result and fail-closed boundary."""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from core.backends.asic.macro_service import MacroServiceError, SelectedMacroService


CATALOG = (Path(__file__).resolve().parents[1] / "profiles" / "asic"
           / "riscv_fpga_macro_area_selection.json")


def test_selected_saved_result_and_changed_report(tmp_path: Path) -> None:
    selected = json.loads(CATALOG.read_text())
    if not Path(selected["scratch"]).is_dir():
        pytest.skip("selected local macro scratch is absent")
    service = SelectedMacroService.from_file(CATALOG)
    inspection = service.inspect_macro_job(selected["target_id"])
    result = service.get_macro_result(selected["target_id"])
    assert inspection["selection_digest"] == result["selection_digest"]
    assert service.status_macro_job(selected["target_id"])["status"] == "saved_succeeded"
    assert result["area"]["total_hierarchical_cell_area"] == 5056.135216
    assert result["area"]["macro_count"] == 8
    assert result["timing"]["status"] == "unavailable"
    assert result["functional_equivalence"] == "unqualified"
    with pytest.raises(MacroServiceError, match="macro_start_unsupported"):
        service.start_macro_job(selected["target_id"])

    stat = tmp_path / "changed_stat.txt"
    stat.write_bytes(Path(selected["outputs"]["synth_stat"]["path"]).read_bytes() + b"\n")
    selected["outputs"]["synth_stat"]["path"] = str(stat)
    changed = SelectedMacroService(selected)
    with pytest.raises(MacroServiceError, match="changed_pinned_file: synth_stat"):
        changed.get_macro_result(selected["target_id"])
    selected["inputs"]["lef"]["path"] = str(tmp_path / "missing_macro.lef")
    missing_view = SelectedMacroService(selected)
    with pytest.raises(MacroServiceError, match="missing_pinned_file: lef"):
        missing_view.inspect_macro_job(selected["target_id"])


def test_unknown_target_fails_before_inspection() -> None:
    service = SelectedMacroService.from_file(CATALOG)
    with pytest.raises(MacroServiceError, match="unsupported_macro_target"):
        service.plan_macro_job("other")
