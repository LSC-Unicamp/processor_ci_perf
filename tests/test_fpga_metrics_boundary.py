"""Selected ECP5 report truth and one reviewed FPGA repair boundary."""

from __future__ import annotations

import gzip
import hashlib
import json
from pathlib import Path

import pytest

from core.backends.fpga.artifact_selection import HardwareArtifactError, select_hardware_bitstream

from core.backends.fpga.metrics_repair import (FpgaRepairError, classify_fpga_failure,
                                    same_metrics_source_for_target_repair, validate_fpga_replay)
from core.backends.fpga.metrics_results import FpgaMetricsError, normalize_fpga_metrics
from core.backends.fpga.metrics_service import _implementation_evidence
from core.fpga import _record_port_netlist


ARTIFACTS = Path(__file__).resolve().parents[1] / "docs/phase0/artifacts"
SHA = lambda raw: hashlib.sha256(raw).hexdigest()


def _placed(tmp_path: Path):
    raw = gzip.decompress((ARTIFACTS / "picorv32_metrics_final_report.csv.gz").read_bytes())
    csv = tmp_path / "report.csv"
    csv.write_bytes(raw)
    pnr = (ARTIFACTS / "picorv32_metrics_final_pnr_report.json").resolve()
    arguments = {"report_path": csv, "report_sha256": SHA(raw),
                 "pnr_path": pnr, "pnr_sha256": SHA(pnr.read_bytes()),
                 "source_digest": "a" * 64, "target_digest": "b" * 64,
                 "target_clock_mhz": 25,
                 "clock_binding": {"port": "clk", "source_verified": True,
                                   "constraint_verified": True},
                 "last_stage": "route"}
    return arguments


def test_actual_placed_report_keeps_fmax_out_of_resources(tmp_path: Path) -> None:
    args = _placed(tmp_path)
    result = normalize_fpga_metrics(**args)
    assert result["measurement_status"] == "measured_ooc"
    assert "FMAX" not in result["resources"]
    assert result["summary"]["lut"]["used"] == 1826
    assert result["summary"]["register"]["used"] == 573
    assert result["summary"]["block_ram"]["used"] == 0
    assert result["summary"]["distributed_ram_write"]["used"] == 32
    assert result["timing"]["achieved_fmax_mhz"] == pytest.approx(101.55377197)
    assert result["timing"]["requested_clock_mhz"] == 25
    assert result["timing"]["wns_ns"] is None
    assert result["bitstream"]["status"] == "unavailable"
    with pytest.raises(FpgaMetricsError, match="unbound_implementation_clock"):
        normalize_fpga_metrics(**{**args, "clock_binding": {"port": "clk"}})
    with pytest.raises(FpgaMetricsError, match="changed_report"):
        normalize_fpga_metrics(**{**args, "report_sha256": "0" * 64})


def test_missed_clock_target_accepts_fmax_ratio_above_100_percent(tmp_path: Path) -> None:
    args = _placed(tmp_path)
    report = json.loads(args["pnr_path"].read_text())
    report["fmax"]["clk"] = {"achieved": 50.0, "constraint": 100.0}
    pnr = tmp_path / "missed_target.json"
    pnr.write_text(json.dumps(report))
    csv = args["report_path"]
    csv.write_text("\n".join("FMAX,100.00,50.00,200.00%" if line.startswith("FMAX,")
                             else line for line in csv.read_text().splitlines()) + "\n")
    result = normalize_fpga_metrics(**{**args,
        "report_sha256": SHA(csv.read_bytes()), "pnr_path": pnr,
        "pnr_sha256": SHA(pnr.read_bytes()), "target_clock_mhz": 100})
    assert result["timing"]["timing_objective"] == "failed"
    assert result["timing"]["achieved_fmax_mhz"] == 50


def test_completed_synthesis_with_no_placeable_cells_is_classified(tmp_path: Path) -> None:
    stdout = tmp_path / "stdout.log"
    stderr = tmp_path / "stderr.log"
    stdout.write_text("ERROR: Unable to place cell 'x', no BELs remaining to implement cell type 'TRELLIS_COMB'\n")
    stderr.write_text("")
    execution = {name: {"path": str(path.resolve()), "sha256": SHA(path.read_bytes())}
                 for name, path in (("stdout", stdout), ("stderr", stderr))}
    evidence = _implementation_evidence(execution, pnr_present=False,
                                         flow={"attempts": [{"read_completed": True}]},
                                         synth_present=True)
    assert evidence["last_qualified_stage"] == "synth"
    assert evidence["attempted_stage"] == "place"
    assert evidence["first_diagnostic"]["line_number"] == 1
    classified = classify_fpga_failure(
        plan_digest="a" * 64, source_digest="b" * 64, target_digest="c" * 64,
        execution_status="succeeded", last_stage="place", backend_failed=True,
        stdout_path=stdout, stdout_sha256=execution["stdout"]["sha256"],
        stderr_path=stderr, stderr_sha256=execution["stderr"]["sha256"])
    assert (classified["code"], classified["owner"]) == ("no_fit", "design_result")


def test_two_source_bound_ooc_clocks_require_exact_report_coverage(tmp_path: Path) -> None:
    args = _placed(tmp_path)
    pnr = json.loads(args["pnr_path"].read_text())
    pnr["fmax"] = {"gclk2": {"achieved": 102.0, "constraint": 50.0},
                   "clk2": {"achieved": 171.0, "constraint": 50.0}}
    report = tmp_path / "two_clocks.json"
    report.write_text(json.dumps(pnr))
    csv = args["report_path"]
    csv.write_text("\n".join(line for line in csv.read_text().splitlines()
                             if not line.startswith("FMAX,")) + "\n")
    args.update(report_sha256=SHA(csv.read_bytes()), pnr_path=report,
                pnr_sha256=SHA(report.read_bytes()), target_clock_mhz=50,
                clock_binding={"ports": ["gclk2", "clk2"],
                               "source_verified": True, "constraint_verified": True})
    timing = normalize_fpga_metrics(**args)["timing"]
    assert timing["achieved_fmax_mhz"] == 102
    assert timing["per_clock"]["clk2"]["achieved_fmax_mhz"] == 171
    assert timing["timing_objective"] == "met"
    with pytest.raises(FpgaMetricsError, match="ambiguous_implementation_clock"):
        normalize_fpga_metrics(**{**args, "clock_binding": {
            **args["clock_binding"], "ports": ["gclk2"]}})
    pnr["fmax"]["clk2"]["constraint"] = 25
    report.write_text(json.dumps(pnr))
    with pytest.raises(FpgaMetricsError, match="target_clock_mismatch"):
        normalize_fpga_metrics(**{**args, "pnr_sha256": SHA(report.read_bytes())})


def test_record_port_export_changes_only_top_labels(tmp_path: Path) -> None:
    original = {"modules": {"top": {"ports": {
        "clk": {"direction": "input", "bits": [1]},
        "ahbi[hgrant]": {"direction": "input", "bits": [2]}},
        "cells": {"u": {"type": "LUT4", "connections": {"A": [2]}}}}}}
    source, target = tmp_path / "mapped.json", tmp_path / "nextpnr.json"
    constraint, mapping = tmp_path / "clock.lpf", tmp_path / "map.json"
    source.write_text(json.dumps(original))
    constraint.write_text('FREQUENCY PORT "clk" 50.0 MHz;\n')
    _record_port_netlist(str(source), "top", str(constraint), str(target), str(mapping))
    derived = json.loads(target.read_text())
    names = json.loads(mapping.read_text())["port_names"]
    assert names == {"ahbi[hgrant]": "ahbi__field_hgrant__"}
    derived["modules"]["top"]["ports"] = {
        next((old for old, new in names.items() if new == name), name): value
        for name, value in derived["modules"]["top"]["ports"].items()}
    assert derived == original
    constraint.write_text('FREQUENCY PORT "ahbi[hgrant]" 50.0 MHz;\n')
    with pytest.raises(ValueError, match="constrained_record_port"):
        _record_port_netlist(str(source), "top", str(constraint), str(target), str(mapping))


def test_synthesis_only_keeps_resources_partial_and_timing_unavailable(tmp_path: Path) -> None:
    args = _placed(tmp_path)
    args.pop("pnr_path")
    args.pop("pnr_sha256")
    args["last_stage"] = "synth"
    result = normalize_fpga_metrics(**args)
    assert result["measurement_status"] == "partial_synthesis"
    assert result["summary"]["lut"]["used"] == 1826
    assert result["timing"]["achieved_fmax_mhz"] is None
    raw = args["report_path"].read_text().replace("TRELLIS_FF,573,43848,1%",
                                                  "TRELLIS_FF,NaN,43848,1%")
    args["report_path"].write_text(raw)
    args["report_sha256"] = SHA(raw.encode())
    with pytest.raises(FpgaMetricsError, match="invalid_metric"):
        normalize_fpga_metrics(**args)


def test_neorv32_partial_csv_does_not_turn_missing_memory_into_zero(tmp_path: Path):
    saved = ARTIFACTS.parent.parent / "phase3/artifacts/neorv32_synthesis_partial.csv.gz"
    report = tmp_path / "neorv32_synthesis_partial.csv"
    report.write_bytes(gzip.decompress(saved.read_bytes()))
    assert SHA(report.read_bytes()) == "795d2c693e3a91ad6110cbcc691550838e6594e505dc0fea19b5e8d40ccac95a"
    result = normalize_fpga_metrics(
        report_path=report.resolve(), report_sha256=SHA(report.read_bytes()),
        source_digest="a" * 64, target_digest="b" * 64,
        target_clock_mhz=25, clock_binding={}, last_stage="synth")
    assert result["summary"]["lut"]["used"] == 1455
    assert result["summary"]["register"]["used"] == 716
    assert result["summary"]["block_ram"]["status"] == "unavailable"
    assert result["summary"]["distributed_ram_write"]["status"] == "unavailable"
    assert result["timing"]["achieved_fmax_mhz"] is None


def test_synthesis_json_identifies_mapped_memory_omitted_by_csv(tmp_path: Path):
    report = tmp_path / "report.csv"
    report.write_text("Resource,Used,Available,Utilization %\n"
                      "TRELLIS_COMB,1,100,1%\nTRELLIS_FF,1,100,1%\n")
    synth = tmp_path / "synth.json"
    synth.write_text(json.dumps({"modules": {"top": {"cells": {
        "lut": {"type": "LUT4"}, "ff": {"type": "TRELLIS_FF"},
        "ram": {"type": "TRELLIS_DPR16X4"}}}}}))
    args = {"report_path": report.resolve(), "report_sha256": SHA(report.read_bytes()),
            "synth_json_path": synth.resolve(), "synth_json_sha256": SHA(synth.read_bytes()),
            "mapped_top": "top", "source_digest": "a" * 64,
            "target_digest": "b" * 64, "target_clock_mhz": 25,
            "clock_binding": {}, "last_stage": "synth"}
    result = normalize_fpga_metrics(**args)
    assert result["unreported_mapped_cells"] == {"TRELLIS_DPR16X4": 1}
    assert result["unsupported_resources"] == ["TRELLIS_DPR16X4"]
    assert result["summary"]["block_ram"]["status"] == "unavailable"
    synth.write_text(synth.read_text().replace('"LUT4"', '"TRELLIS_FF"'))
    with pytest.raises(FpgaMetricsError, match="synthesis_accounting_mismatch"):
        normalize_fpga_metrics(**{**args, "synth_json_sha256": SHA(synth.read_bytes())})


def test_actual_frontend_failure_and_bounded_owner_rules(tmp_path: Path) -> None:
    stdout = tmp_path / "stdout.log"
    stderr = tmp_path / "stderr.log"
    stdout.write_text("No latch inferred for unrelated signal\n")
    actual = gzip.decompress(
        (ARTIFACTS / "riscuinho_fpga_metrics_frontend_stderr.log.gz").read_bytes())
    stderr.write_bytes(actual)
    args = {"plan_digest": "a" * 64, "source_digest": "b" * 64,
            "target_digest": "c" * 64, "execution_status": "failed",
            "last_stage": "synth", "stdout_path": stdout,
            "stdout_sha256": SHA(stdout.read_bytes()), "stderr_path": stderr,
            "stderr_sha256": SHA(stderr.read_bytes())}
    result = classify_fpga_failure(**args)
    assert result["code"] == "synthesis_failure"
    assert result["first_failing_stage"] == "synth"
    assert "check -assert" in result["first_diagnostic"]["line"]
    assert result["repair_proposal"] is None
    for line, expected, owner in (
        ("ERROR: readmemh rom.hex: No such file", "missing_image", "source_owner"),
        ("picorv32.v:163: ERROR:Can not open file `program.hex` for $readmemh.",
         "missing_image", "source_owner"),
        ("ERROR: failed to meet timing", "timing_failure", "design_result"),
        ("ERROR: design does not fit", "no_fit", "design_result"),
        ("ERROR: out of memory", "resource_exhaustion", "execution_profile"),
        ("terminate called after throwing std::invalid_argument: stoi", "backend_crash", "target_owner"),
    ):
        stderr.write_text(line + "\n")
        selected = classify_fpga_failure(**{**args,
            "stderr_sha256": SHA(stderr.read_bytes())})
        assert (selected["code"], selected["owner"]) == (expected, owner)
        if expected == "backend_crash":
            assert selected["repair_proposal"]["change_kind"] == "target"

    # Perf's outer process can exit zero after a failed backend and a valid
    # synthesis fallback; only the caller's verified backend status allows it.
    stderr.write_text("")
    stdout.write_text("unrecognised option '--processorci-partial-probe-unsupported'\n")
    partial = classify_fpga_failure(**{**args,
        "execution_status": "succeeded", "last_stage": "place",
        "backend_failed": True, "stdout_sha256": SHA(stdout.read_bytes()),
        "stderr_sha256": SHA(stderr.read_bytes())})
    assert partial["code"] == "backend_option_rejected"
    assert partial["first_failing_stage"] == "place"
    assert partial["first_diagnostic"]["sha256"] == SHA(stdout.read_bytes())
    assert classify_fpga_failure(**{**args,
        "execution_status": "succeeded", "stdout_sha256": SHA(stdout.read_bytes()),
        "stderr_sha256": SHA(stderr.read_bytes())})["code"] == "none"


def test_reviewed_replay_pins_original_and_one_axis(tmp_path: Path) -> None:
    original = {"stage": "fpga_metrics", "job_id": "1" * 64,
                "plan_digest": "2" * 64, "neutral_digest": "3" * 64,
                "target_digest": "4" * 64}
    original_receipt = tmp_path / "original.json"
    original_receipt.write_text(json.dumps({"job_id": original["job_id"],
                                            "plan_digest": original["plan_digest"]}))
    state = tmp_path / "jobs"
    candidate = {**original, "job_id": "5" * 64, "plan_digest": "6" * 64,
                 "target_digest": "7" * 64, "state_root": str(state),
                 "cwd": str(state / ("5" * 64) / "scratch"),
                 "results_dir": str(state / ("5" * 64) / "results")}
    proposal = {"kind": "perf-fpga-repair-proposal", "schema_version": "1.0.0",
                "status": "candidate_only", "failing_plan_digest": original["plan_digest"],
                "original_source_digest": original["neutral_digest"],
                "original_target_digest": original["target_digest"],
                "change_kind": "target"}
    review = tmp_path / "review.json"
    review.write_text(json.dumps({"kind": "perf-fpga-reviewed-change",
                                  "failing_plan_digest": original["plan_digest"],
                                  "candidate_plan_digest": candidate["plan_digest"],
                                  "change_kind": "target",
                                  "before_sha256": original["target_digest"],
                                  "after_sha256": candidate["target_digest"]}))
    selected = {"kind": "target", "before_sha256": original["target_digest"],
                "after_sha256": candidate["target_digest"],
                "candidate_plan_digest": candidate["plan_digest"],
                "review_receipt": str(review), "review_sha256": SHA(review.read_bytes())}
    kwargs = {"original_receipt_path": original_receipt,
              "original_receipt_sha256": SHA(original_receipt.read_bytes()),
              "reviewed_change": selected, "candidate_plan": candidate}
    admitted = validate_fpga_replay(proposal, original, **kwargs)
    assert admitted["status"] == "admitted_for_disposable_replay"
    with pytest.raises(FpgaRepairError, match="multiple_or_unreviewed_changes"):
        validate_fpga_replay(proposal, original,
                             **{**kwargs, "candidate_plan": {**candidate,
                                "neutral_digest": "8" * 64}})


def test_target_execution_change_keeps_exact_source_selection() -> None:
    source = {"ordered_rtl": [{"path": "core.v", "sha256": "a" * 64}],
              "effective_job_digest": "b" * 64}
    job = {"rtl_files": ["core.v"], "execution": {},
           "provenance": {"rtl_files": {"value": ["core.v"]}}}
    original = {"neutral_digest": "b" * 64,
                "input_receipt": {"config_sha256": "c" * 64, "source_root": "/src",
                                  "effective_job": job, "source_snapshot": source}}
    candidate = {"neutral_digest": "d" * 64,
                 "input_receipt": {"config_sha256": "c" * 64, "source_root": "/src",
                                   "effective_job": {**job, "execution": {"omit_pnr_json": True},
                                                     "provenance": {**job["provenance"],
                                                                    "execution.omit_pnr_json": {"value": True}}},
                                   "source_snapshot": {**source, "effective_job_digest": "d" * 64}}}
    assert same_metrics_source_for_target_repair(original, candidate)
    candidate["input_receipt"]["source_snapshot"]["ordered_rtl"] = [
        {"path": "core.v", "sha256": "e" * 64}]
    assert not same_metrics_source_for_target_repair(original, candidate)


def test_metrics_result_cannot_select_hardware_bitstream():
    with pytest.raises(HardwareArtifactError, match="not_qualified_hardware_result"):
        select_hardware_bitstream({"kind": "perf-job-result", "stage": "fpga_metrics",
                                   "execution_status": "succeeded", "raw": {
                                       "artifacts": [{"path": "/tmp/not-a-bitstream.bit",
                                                      "sha256": "0" * 64}]}})
