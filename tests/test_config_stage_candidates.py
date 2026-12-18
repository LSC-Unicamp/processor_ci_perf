"""Pinned repository candidate search without automatic source selection."""

from __future__ import annotations

import shutil
import subprocess
from pathlib import Path

import pytest

from core.config_stage_baseline import adapt_discover_input
from core.config_stage_candidates import (
    CandidateIndexError, index_config_candidates, lookup_candidates,
    verify_candidate_index,
)


def _fixture(root: Path) -> tuple[dict, dict]:
    source = root / "src"
    source.mkdir()
    (source / "top.v").write_text(
        '`include "defs.svh"\nmodule top(input clk, output wire ready);\n'
        '`ifdef ASIC\n  mem m();\n`endif\nassign ready = 1\'b1;\nendmodule\n',
        encoding="utf-8",
    )
    (source / "defs.svh").write_text("`define FEATURE 1\n", encoding="utf-8")
    (source / "asic_mem.v").write_text("module mem; endmodule\n", encoding="utf-8")
    (source / "fpga_mem.v").write_text("module mem; endmodule\n", encoding="utf-8")
    (source / "unused.v").write_text("module unrelated; endmodule\n", encoding="utf-8")
    subprocess.run(["git", "init", "-q", str(root)], check=True)
    subprocess.run(["git", "-C", str(root), "add", "src"], check=True)
    subprocess.run(["git", "-C", str(root), "-c", "user.name=Test", "-c",
                    "user.email=test@example.invalid", "commit", "-qm", "fixture"], check=True)
    revision = subprocess.check_output(["git", "-C", str(root), "rev-parse", "HEAD"], text=True).strip()
    config = {"kind": "core-config", "schema_version": "1.1.0", "config_key": "top",
              "name": "top", "folder": "top", "repository": "https://example.invalid/top",
              "source_revision": revision,
              "source_sets": {"files": ["src/top.v"], "include_dirs": ["src"],
                              "stages": {"asic": {"include": ["src/asic_mem.v"],
                                                  "exclude": []}}},
              "elaboration": {"top": "top"}}
    receipt = adapt_discover_input(config, None, source_root=root,
                                   verilator=Path(shutil.which("verilator")))
    return config, receipt


def test_pinned_candidate_pool_keeps_duplicates_and_includes_unverified(tmp_path: Path) -> None:
    if not shutil.which("verilator"):
        pytest.skip("Verilator required for the lint-backed fixture")
    config, receipt = _fixture(tmp_path)
    index = index_config_candidates(receipt, config, source_root=tmp_path)
    assert index["candidate_count"] == 5
    assert index["ordered_simulation_rtl"] == ["src/top.v"]
    assert index["qualification"] == "unverified_candidates_no_automatic_selection"
    assert index["duplicate_provider_hints"] == ["module:mem"]
    mem = lookup_candidates(index, kind="module", name="mem")
    assert mem["status"] == "ambiguous_unverified_hints"
    assert {entry["path"] for entry in mem["matches"]} == {
        "src/asic_mem.v", "src/fpga_mem.v"}
    assert mem["selected_source"] is None
    assert lookup_candidates(index, kind="module", name="missing")["status"] == "absent"
    assert index["textual_include_hints"] == [{
        "from": "src/top.v", "literal": "defs.svh",
        "possible_tracked_paths": ["src/defs.svh"],
        "resolution": "single_lexical_hint"}]
    asic = next(item for item in index["candidates"] if item["path"] == "src/asic_mem.v")
    fpga = next(item for item in index["candidates"] if item["path"] == "src/fpga_mem.v")
    assert "declared_asic" in asic["provenance"]
    assert fpga["provenance"] == ["git_tracked"]
    verify_candidate_index(index, receipt, config, source_root=tmp_path)


def test_candidate_mutation_and_scan_limit_fail_closed(tmp_path: Path) -> None:
    if not shutil.which("verilator"):
        pytest.skip("Verilator required for the lint-backed fixture")
    config, receipt = _fixture(tmp_path)
    index = index_config_candidates(receipt, config, source_root=tmp_path)
    with pytest.raises(CandidateIndexError, match="candidate_budget_exceeded"):
        index_config_candidates(receipt, config, source_root=tmp_path, max_files=4)
    (tmp_path / "src" / "fpga_mem.v").write_text("module other; endmodule\n", encoding="utf-8")
    with pytest.raises(CandidateIndexError, match="tracked_source_dirty"):
        verify_candidate_index(index, receipt, config, source_root=tmp_path)
