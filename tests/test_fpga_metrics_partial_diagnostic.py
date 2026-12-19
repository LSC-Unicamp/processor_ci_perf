"""Replay one saved synthesis-only diagnostic without launching a tool."""

from __future__ import annotations

import gzip
import hashlib
import json
from pathlib import Path

from core.backends.fpga.metrics_results import normalize_fpga_metrics


ARTIFACTS = (Path(__file__).resolve().parents[1]
             / "docs/phase3/artifacts/pico_partial_diagnostic")


def test_saved_partial_probe_is_real_synthesis_with_unqualified_target(tmp_path: Path) -> None:
    plan = json.loads((ARTIFACTS / "plan.json").read_text())
    receipt = json.loads((ARTIFACTS / "receipt.json").read_text())
    flow = json.loads((ARTIFACTS / "flow.json").read_text())
    inspection = json.loads((ARTIFACTS / "inspection.json").read_text())
    raw = {name: gzip.decompress((ARTIFACTS / (name + ".gz")).read_bytes())
           for name in ("stdout.log", "stderr.log", "synthesis.log", "synth.json")}
    sha = lambda data: hashlib.sha256(data).hexdigest()
    assert receipt["status"] == "succeeded" and receipt["exit_code"] == 0
    assert receipt["plan_digest"] == plan["plan_digest"]
    assert receipt["stdout"]["sha256"] == sha(raw["stdout.log"])
    assert receipt["stderr"]["sha256"] == sha(raw["stderr.log"])
    assert flow["selected"]["mapping"] == "abc9"
    assert len(flow["attempts"]) == 1 and flow["attempts"][0]["return_code"] == 0
    assert "unrecognised option '--processorci-partial-probe-unsupported'" in raw["stdout.log"].decode()
    assert any(entry["sha256"] == sha(raw["synth.json"])
               for entry in receipt["artifacts"])
    assert not any("place_route" in entry["path"] or ".pnr.json" in entry["path"]
                   for entry in receipt["artifacts"])

    csv = tmp_path / "utilization.csv"
    csv.write_bytes(gzip.decompress((ARTIFACTS / "utilization.csv.gz").read_bytes()))
    result = normalize_fpga_metrics(
        report_path=csv, report_sha256=sha(csv.read_bytes()),
        source_digest=plan["neutral_digest"], target_digest=plan["target_digest"],
        target_clock_mhz=25, clock_binding={"port": "clk", "source_verified": True,
                                             "constraint_verified": False},
        last_stage="synth",
    )
    assert result["measurement_status"] == "partial_synthesis"
    assert result["resources"]["TRELLIS_COMB"]["used"] == 1240
    assert result["resources"]["TRELLIS_FF"]["used"] == 573
    assert result["timing"]["status"] == "unavailable"
    assert result["bitstream"]["status"] == "unavailable"
    # This inspected plan was later found not to forward the selected LPF.
    assert inspection["status"] == "supported"
    assert "constraints/colorlight_i9.lpf" in raw["stdout.log"].decode()
