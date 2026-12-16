"""Phase 0D pre-promotion input-drift boundaries."""

from copy import deepcopy
import hashlib
import json

import pytest

from core.source_receipt import (SourceReceiptError, capture_source_snapshot,
                                 verify_source_snapshot)


def _stage_digest(job):
    sources = {"rtl_files": job["rtl_files"], "source_files": job["source_files"],
               "include_dirs": job["include_dirs"],
               "vhdl_libraries": job["vhdl_libraries"]}
    return hashlib.sha256(json.dumps(
        sources, sort_keys=True, separators=(",", ":"), ensure_ascii=False,
    ).encode()).hexdigest()


def _job():
    job = {
        "kind": "effective-job", "stage": "fpga_metrics",
        "core_digest": "base-pin",
        "source_revision": "revision-pin", "top": "core_top",
        "frontend": "yosys", "frontend_version": "pinned",
        "rtl_files": ["a.sv", "b.sv"], "source_files": [],
        "include_dirs": ["headers"], "vhdl_libraries": {},
    }
    job["source_list_digest"] = _stage_digest(job)
    return job


def test_selected_bytes_stage_order_and_target_asset_drift_fail_closed(tmp_path):
    source_root = tmp_path / "prepared"
    source_root.mkdir()
    (source_root / "headers").mkdir()
    (source_root / "a.sv").write_text("module a; endmodule\n")
    (source_root / "b.sv").write_text("module b; endmodule\n")
    target = tmp_path / "board.xdc"
    target.write_text("set_property LOC A1 [get_ports clk]\n")
    assets = {"board_constraints": target}
    job = _job()
    saved = capture_source_snapshot(job, source_root=source_root,
                                    target_assets=assets)
    assert saved["include_closure"] == "unverified"
    assert saved["compile_outcome"] == "not_run"
    verify_source_snapshot(saved, job, source_root=source_root,
                           target_assets=assets)

    (source_root / "a.sv").write_text("module changed; endmodule\n")
    with pytest.raises(SourceReceiptError) as error:
        verify_source_snapshot(saved, job, source_root=source_root,
                               target_assets=assets)
    assert error.value.code == "source_changed"
    (source_root / "a.sv").write_text("module a; endmodule\n")

    reordered = deepcopy(job)
    reordered["rtl_files"].reverse()
    with pytest.raises(SourceReceiptError) as error:
        verify_source_snapshot(saved, reordered, source_root=source_root,
                               target_assets=assets)
    assert error.value.code == "stage_digest_mismatch"
    reordered["source_list_digest"] = _stage_digest(reordered)
    with pytest.raises(SourceReceiptError) as error:
        verify_source_snapshot(saved, reordered, source_root=source_root,
                               target_assets=assets)
    assert error.value.code == "job_changed"

    target.write_text("set_property LOC B1 [get_ports clk]\n")
    with pytest.raises(SourceReceiptError) as error:
        verify_source_snapshot(saved, job, source_root=source_root,
                               target_assets=assets)
    assert error.value.code == "target_asset_changed"


def test_source_path_cannot_escape_prepared_root(tmp_path):
    source_root = tmp_path / "prepared"
    source_root.mkdir()
    (source_root / "headers").mkdir()
    (source_root / "a.sv").write_text("module a; endmodule\n")
    outside = tmp_path / "outside.sv"
    outside.write_text("module b; endmodule\n")
    (source_root / "b.sv").symlink_to(outside)
    with pytest.raises(SourceReceiptError) as error:
        capture_source_snapshot(_job(), source_root=source_root)
    assert error.value.code == "outside_source_root"
