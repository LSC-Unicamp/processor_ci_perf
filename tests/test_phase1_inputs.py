"""Phase 1A neutral input resolution and prelaunch drift boundary."""

from __future__ import annotations

import json
import subprocess
from pathlib import Path

import pytest

from core.phase1_inputs import Phase1InputError, resolve_inputs, verify_inputs


PROFILE_ROOT = Path(__file__).parent / "fixtures" / "phase1"
PROFILE = PROFILE_ROOT / "fpga_metrics_target.json"


def _fixture(tmp_path: Path) -> tuple[Path, Path]:
    source = tmp_path / "source"
    source.mkdir()
    (source / "top.v").write_text("module top(input clk); endmodule\n")
    (source / "helper.v").write_text("module helper; endmodule\n")
    subprocess.run(["git", "init", "-q", str(source)], check=True)
    subprocess.run(["git", "-C", str(source), "add", "top.v", "helper.v"], check=True)
    subprocess.run(["git", "-C", str(source), "-c", "user.name=Test", "-c",
                    "user.email=test@example.invalid", "commit", "-qm", "fixture"], check=True)
    revision = subprocess.check_output(["git", "-C", str(source), "rev-parse", "HEAD"], text=True).strip()
    config = {
        "kind": "core-config", "schema_version": "1.1.0", "config_key": "top",
        "name": "top", "folder": "top", "repository": "https://example.invalid/top",
        "source_revision": revision,
        "source_sets": {"files": ["top.v", "helper.v"], "stages": {
            "fpga_metrics": {"include": [], "exclude": []}}},
        "elaboration": {"top": "top"},
        "tool_options": {"fpga_metrics": {"defines": ["SYNTHESIS"]}},
    }
    config_path = tmp_path / "core.json"
    config_path.write_text(json.dumps(config))
    return source, config_path


def _resolve(config: Path, source: Path, profile: Path = PROFILE) -> dict:
    return resolve_inputs(config, profile, "fpga_metrics", source_root=source,
                          target_root=PROFILE_ROOT)


def test_neutral_job_preserves_stage_inputs_and_rechecks_pins(tmp_path: Path) -> None:
    source, config = _fixture(tmp_path)
    receipt = _resolve(config, source)
    assert receipt["effective_job"]["rtl_files"] == ["top.v", "helper.v"]
    assert receipt["effective_job"]["top"] == "top"
    assert receipt["effective_job"]["tool_options"]["defines"] == ["SYNTHESIS"]
    assert receipt["effective_job"]["provenance"]
    assert receipt["source_snapshot"]["ordered_rtl"][0]["path"] == "top.v"
    assert receipt["source_snapshot"]["authored_sources"] == []
    assert receipt["target_profile"]["clock"]["period_ns"] == 10
    verify_inputs(receipt, config, PROFILE, "fpga_metrics", source_root=source,
                  target_root=PROFILE_ROOT)

    (source / "helper.v").write_text("module changed; endmodule\n")
    with pytest.raises(Phase1InputError) as error:
        _resolve(config, source)
    assert (error.value.code, error.value.path) == ("tracked_source_dirty", "helper.v")


def test_legacy_and_target_override_fail_before_tool_launch(tmp_path: Path) -> None:
    source, config = _fixture(tmp_path)
    legacy = tmp_path / "legacy.json"
    legacy.write_text(json.dumps({"files": ["top.v"], "top_module": "top"}))
    with pytest.raises(Phase1InputError) as error:
        _resolve(legacy, source)
    assert error.value.code == "unsupported_legacy_job"

    target = json.loads(PROFILE.read_text())
    target["top"] = "wrong_top"
    changed = tmp_path / "target.json"
    changed.write_text(json.dumps(target))
    with pytest.raises(Phase1InputError) as error:
        _resolve(config, source, changed)
    assert error.value.code == "invalid_target_profile"

    target.pop("top")
    target["backend"] = "unknown-backend"
    changed.write_text(json.dumps(target))
    with pytest.raises(Phase1InputError) as error:
        _resolve(config, source, changed)
    assert error.value.code == "unsupported_target_backend"


def test_target_asset_drift_and_escape_fail_with_path(tmp_path: Path) -> None:
    source, config = _fixture(tmp_path)
    target_root = tmp_path / "target"
    target_root.mkdir()
    (target_root / "clock.sdc").write_bytes((PROFILE_ROOT / "clock.sdc").read_bytes())
    receipt = resolve_inputs(config, PROFILE, "fpga_metrics", source_root=source,
                             target_root=target_root)
    (target_root / "clock.sdc").write_text("changed")
    with pytest.raises(Phase1InputError) as error:
        verify_inputs(receipt, config, PROFILE, "fpga_metrics", source_root=source,
                      target_root=target_root)
    assert (error.value.code, error.value.path) == ("target_asset_changed", "clock.sdc")

    target = json.loads(PROFILE.read_text())
    target["assets"][0]["path"] = "../escape.sdc"
    escaped = tmp_path / "escaped.json"
    escaped.write_text(json.dumps(target))
    with pytest.raises(Phase1InputError) as error:
        resolve_inputs(config, escaped, "fpga_metrics", source_root=source,
                       target_root=target_root)
    assert error.value.code == "outside_target_root"
