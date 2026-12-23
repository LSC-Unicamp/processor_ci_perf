"""A generated RTL selection needs a pinned Discover report at every boundary."""

from __future__ import annotations

import hashlib
import json
import subprocess
from pathlib import Path

import pytest

from core.jobs.inputs import Phase1InputError, resolve_inputs, verify_inputs


ROOT = Path(__file__).parent / "fixtures" / "phase1"
PROFILE = ROOT / "fpga_metrics_target.json"


def _sha(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def _fixture(tmp_path: Path) -> tuple[Path, Path, Path, str, str]:
    source = tmp_path / "source"
    source.mkdir()
    (source / "helper.scala").write_text("object Generator {}\n")
    subprocess.run(["git", "init", "-q", str(source)], check=True)
    subprocess.run(["git", "-C", str(source), "add", "helper.scala"], check=True)
    subprocess.run(["git", "-C", str(source), "-c", "user.name=Test", "-c",
                    "user.email=test@example.invalid", "commit", "-qm", "fixture"], check=True)
    revision = subprocess.check_output(["git", "-C", str(source), "rev-parse", "HEAD"],
                                       text=True).strip()
    generated = source / "top.v"
    generated.write_text("module top(input clk); endmodule\n")
    config = {
        "kind": "core-config", "schema_version": "1.1.0", "config_key": "top",
        "name": "top", "folder": "top", "repository": "https://example.invalid/top",
        "source_revision": revision,
        "source_sets": {"files": ["top.v"], "source_files": ["helper.scala"],
                        "stages": {"fpga_metrics": {"include": [], "exclude": []}}},
        "elaboration": {"top": "top"},
    }
    config_path = tmp_path / "core.json"
    config_path.write_text(json.dumps(config))
    canonical_sha = "a" * 64
    report = {
        "report_kind": "discovery", "final_status": "success",
        "source_revision": revision, "source_dirty": False,
        "source_pin_reusable": True,
        "canonical_config_artifact": {"sha256": canonical_sha},
        "source_sets": {"files": ["top.v"], "source_files": ["helper.scala"]},
        "provenance": {
            "repository_revision": revision, "repository_dirty": False,
            "generator_tool_pins": {"generator": "b" * 64},
            "source_digests": {"top.v": _sha(generated),
                               "helper.scala": _sha(source / "helper.scala")},
        },
        "generated_lineage": {
            "lineage_id": "c" * 64,
            "generated_files": [{"path": "top.v", "sha256": _sha(generated)}],
            "authored_sources": [{"path": "helper.scala",
                                  "sha256": _sha(source / "helper.scala")}],
        },
    }
    report_path = tmp_path / "report.json"
    report_path.write_text(json.dumps(report))
    return source, config_path, report_path, _sha(report_path), canonical_sha


def _resolve(source: Path, config: Path, report: Path, report_sha: str,
             config_sha: str) -> dict:
    return resolve_inputs(
        config, PROFILE, "fpga_metrics", source_root=source, target_root=ROOT,
        discovery_report=report, discovery_report_sha256=report_sha,
        admitted_config_sha256=config_sha,
    )


def test_generated_rtl_requires_pinned_discover_lineage_at_plan_and_launch(tmp_path: Path) -> None:
    source, config, report, report_sha, config_sha = _fixture(tmp_path)
    with pytest.raises(Phase1InputError, match="untracked_selected_source"):
        resolve_inputs(config, PROFILE, "fpga_metrics", source_root=source, target_root=ROOT)
    receipt = _resolve(source, config, report, report_sha, config_sha)
    assert receipt["discover_lineage"]["generated_files"] == {"top.v": _sha(source / "top.v")}
    verify_inputs(receipt, config, PROFILE, "fpga_metrics", source_root=source,
                  target_root=ROOT, discovery_report=report,
                  discovery_report_sha256=report_sha,
                  admitted_config_sha256=config_sha)

    (source / "top.v").write_text("module changed; endmodule\n")
    with pytest.raises(Phase1InputError, match="discover_source_changed"):
        _resolve(source, config, report, report_sha, config_sha)

    (source / "top.v").write_text("module top(input clk); endmodule\n")
    report.write_text(report.read_text() + "\n")
    with pytest.raises(Phase1InputError, match="discover_report_changed"):
        _resolve(source, config, report, report_sha, config_sha)


def test_unrelated_untracked_rtl_cannot_use_the_same_report(tmp_path: Path) -> None:
    source, config, report, report_sha, config_sha = _fixture(tmp_path)
    (source / "other.v").write_text("module other; endmodule\n")
    raw = json.loads(config.read_text())
    raw["source_sets"]["files"].append("other.v")
    config.write_text(json.dumps(raw))
    with pytest.raises(Phase1InputError, match="discover_selection_mismatch"):
        _resolve(source, config, report, report_sha, config_sha)
