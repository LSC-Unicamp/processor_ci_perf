"""Selected FPGA metrics input receipt must reject drift before tool launch."""

from copy import deepcopy
import hashlib

import pytest

from processor_ci_configuration_contracts import load_core, resolve_job

from core.jobs.metrics_prelaunch import (MetricsPrelaunchError,
                                    capture_metrics_prelaunch,
                                    verify_metrics_prelaunch)
from core.jobs.source_receipt import SourceReceiptError


def _sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def _fixture(tmp_path):
    source = tmp_path / "source"
    perf = tmp_path / "perf"
    tools = tmp_path / "tools"
    source.mkdir()
    tools.mkdir()
    for directory in (perf / "core", perf / "templates", perf / "constraints"):
        directory.mkdir(parents=True)
    (source / "cpu.v").write_text("module cpu(input clk); endmodule\n")
    (perf / "main.py").write_text("print('selected')\n")
    (perf / "core" / "fpga.py").write_text("FLOW = 'fpga'\n")
    (perf / "core" / "board_defines.py").write_text("BOARD = 'test'\n")
    (perf / "templates" / "yosys.j2").write_text("synth_ecp5\n")
    constraint = perf / "constraints" / "board.lpf"
    constraint.write_text('FREQUENCY PORT "clk" 25 MHz;\n')
    tool_paths = {}
    for role in ("python", "yosys", "nextpnr"):
        path = tools / role
        path.write_text(role + "\n")
        tool_paths[role] = path
    core = load_core({
        "kind": "core-config", "schema_version": "1.1.0", "config_key": "cpu",
        "name": "cpu", "folder": "cpu", "repository": "https://example.invalid/cpu",
        "source_revision": "pin", "source_sets": {"files": ["cpu.v"],
        "stages": {"fpga_metrics": {"include": [], "exclude": []}}},
        "elaboration": {"top": "cpu"},
    })
    job = resolve_job(core, stage="fpga_metrics", source_revision="pin",
                      source_root=source, catalog=None, defaults={},
                      request={"frontend": "yosys", "frontend_version": "pinned"},
                      consumer="perf").raw
    profile = {
        "kind": "phase0-unpublished-fpga-metrics-target-candidate",
        "stage": "fpga_metrics", "board": "test_board", "backend": "yosys",
        "core_top": "cpu", "constraint": {"path": "constraints/board.lpf",
                                             "sha256": _sha(constraint)},
        "frontend": "Yosys read_verilog_sv", "frontend_version": "pinned",
        "placement": "nextpnr-ecp5 out-of-context", "mapping": "abc9",
        "top_parameters": {}, "defines": [], "include_dirs": [],
        "bitstream": False, "nextpnr_timeout_seconds": 60,
        "status": "unpublished_current_candidate",
    }
    roots = dict(source_root=source, perf_root=perf, tool_paths=tool_paths,
                 report_path="reports")
    return job, profile, roots, constraint


def test_metrics_prelaunch_rechecks_selected_bytes_profile_and_argv(tmp_path):
    job, profile, roots, constraint = _fixture(tmp_path)
    saved = capture_metrics_prelaunch(job, profile, **roots)
    assert saved["argv"][-1] == str(roots["source_root"] / "cpu.v")
    verify_metrics_prelaunch(saved, job, profile, actual_argv=saved["argv"], **roots)

    (roots["source_root"] / "cpu.v").write_text("module changed; endmodule\n")
    with pytest.raises(SourceReceiptError, match="source_changed"):
        verify_metrics_prelaunch(saved, job, profile, actual_argv=saved["argv"], **roots)
    (roots["source_root"] / "cpu.v").write_text("module cpu(input clk); endmodule\n")

    constraint.write_text('FREQUENCY PORT "clk" 50 MHz;\n')
    with pytest.raises(SourceReceiptError, match="target_asset_changed"):
        verify_metrics_prelaunch(saved, job, profile, actual_argv=saved["argv"], **roots)
    constraint.write_text('FREQUENCY PORT "clk" 25 MHz;\n')

    (roots["tool_paths"]["yosys"]).write_text("different tool\n")
    with pytest.raises(SourceReceiptError, match="target_asset_changed"):
        verify_metrics_prelaunch(saved, job, profile, actual_argv=saved["argv"], **roots)
    (roots["tool_paths"]["yosys"]).write_text("yosys\n")

    changed_profile = deepcopy(profile)
    changed_profile["nextpnr_timeout_seconds"] = 30
    with pytest.raises(MetricsPrelaunchError, match="profile_changed"):
        verify_metrics_prelaunch(saved, job, changed_profile,
                                 actual_argv=saved["argv"], **roots)

    changed_argv = list(saved["argv"])
    changed_argv[changed_argv.index("--top") + 1] = "other"
    with pytest.raises(MetricsPrelaunchError, match="argv_or_receipt_changed"):
        verify_metrics_prelaunch(saved, job, profile,
                                 actual_argv=changed_argv, **roots)
