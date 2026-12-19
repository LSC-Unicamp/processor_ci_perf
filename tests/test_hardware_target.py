"""Selected hardware top and asset validation before a Yosys launch."""

from __future__ import annotations

import hashlib
from copy import deepcopy

import pytest

from processor_ci_configuration_contracts import canonical_digest, load_core, resolve_job

from core.backends.fpga.target import HardwareTargetError, project_yosys_hardware


def _pin(path):
    raw = path.read_bytes()
    return {"sha256": hashlib.sha256(raw).hexdigest(), "bytes": len(raw)}


def _fixture(tmp_path):
    source = tmp_path / "source"
    rv_bench = tmp_path / "bench"
    perf = tmp_path / "perf"
    generated = tmp_path / "generated"
    for path in (source, rv_bench, perf / "constraints", perf / "core", generated):
        path.mkdir(parents=True)
    (source / "cpu.v").write_text("module cpu; endmodule\n")
    (rv_bench / "wrapper.sv").write_text("module fpga_top; endmodule\n")
    (rv_bench / "shared.sv").write_text("module shared; endmodule\n")
    (perf / "constraints" / "board.lpf").write_text("LOCATE COMP \"clk\" SITE \"A1\";\n")
    (perf / "core" / "board_defines.py").write_text("BOARD = 1\n")
    (generated / "board.vh").write_text("`define BOARD 1\n")
    core = load_core({
        "kind": "core-config", "schema_version": "1.1.0", "config_key": "cpu",
        "name": "cpu", "folder": "cpu", "repository": "https://example.invalid/cpu",
        "source_revision": "pin", "source_sets": {"files": ["cpu.v"],
        "stages": {"fpga_hardware": {"include": [], "exclude": []}}},
        "elaboration": {"top": "cpu"},
    })
    job = resolve_job(core, stage="fpga_hardware", source_revision="pin",
                      source_root=source, catalog=None, defaults={},
                      request={"frontend": "yosys", "frontend_version": "pinned"},
                      consumer="perf").raw
    profile = {
        "kind": "perf-fpga-hardware-target-profile", "schema_version": "1.0.0",
        "config_key": "cpu", "stage": "fpga_hardware", "backend": "yosys",
        "core_revision": "pin", "core_top": "cpu", "integration_top": "fpga_top",
        "ordered_external_assets": [
            {"role": "wrapper", "path": "wrapper.sv", **_pin(rv_bench / "wrapper.sv")},
            {"role": "shared_wrapper", "path": "shared.sv", **_pin(rv_bench / "shared.sv")},
        ],
        "constraint": {"path": "constraints/board.lpf",
                       **_pin(perf / "constraints" / "board.lpf")},
        "generated_header": {"path": "board.vh",
                             "sha256": _pin(generated / "board.vh")["sha256"],
                             "generator": "core/board_defines.py",
                             "generator_sha256": _pin(perf / "core" / "board_defines.py")["sha256"]},
    }
    roots = dict(source_root=source, rv_bench_root=rv_bench,
                 perf_root=perf, generated_header=generated / "board.vh")
    return job, profile, roots


def test_hardware_projection_keeps_core_top_and_checks_order(tmp_path):
    job, profile, roots = _fixture(tmp_path)
    result = project_yosys_hardware(
        job, profile, expected_profile_digest=canonical_digest(profile), **roots)
    assert result["core_top"] == "cpu"
    assert result["integration_top"] == "fpga_top"
    assert [entry["role"] for entry in result["ordered_inputs"]] == [
        "core", "wrapper", "shared_wrapper"]
    assert "hierarchy -check -top fpga_top\n" in result["script"]
    assert job["top"] == "cpu"


def test_hardware_projection_rejects_drift_and_top_replacement(tmp_path):
    job, profile, roots = _fixture(tmp_path)
    digest = canonical_digest(profile)
    changed = deepcopy(profile)
    changed["ordered_external_assets"].clear()
    with pytest.raises(HardwareTargetError, match="profile_digest_mismatch"):
        project_yosys_hardware(job, changed, expected_profile_digest=digest, **roots)

    reordered = deepcopy(profile)
    reordered["ordered_external_assets"].reverse()
    with pytest.raises(HardwareTargetError, match="profile_digest_mismatch"):
        project_yosys_hardware(job, reordered, expected_profile_digest=digest, **roots)

    (roots["rv_bench_root"] / "wrapper.sv").write_text("module changed; endmodule\n")
    with pytest.raises(HardwareTargetError, match="changed_file"):
        project_yosys_hardware(job, profile, expected_profile_digest=digest, **roots)
    (roots["rv_bench_root"] / "wrapper.sv").write_text("module fpga_top; endmodule\n")

    replaced = deepcopy(job)
    replaced["top"] = "fpga_top"
    with pytest.raises(HardwareTargetError, match="profile_job_mismatch"):
        project_yosys_hardware(replaced, profile, expected_profile_digest=digest, **roots)

    unrendered = deepcopy(job)
    unrendered["tool_options"]["defines"] = ["SYNTHESIS"]
    with pytest.raises(HardwareTargetError, match="unsupported_frontend_option"):
        project_yosys_hardware(unrendered, profile, expected_profile_digest=digest, **roots)

    (roots["generated_header"]).write_text("`define BOARD 0\n")
    with pytest.raises(HardwareTargetError, match="changed_file"):
        project_yosys_hardware(job, profile, expected_profile_digest=digest, **roots)
