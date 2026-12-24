"""ASIC diagnosis controls anchored to saved Phase 0 failures."""

from __future__ import annotations

import gzip
import hashlib
import json
import tarfile
from pathlib import Path

import pytest

from core.backends.asic.repair import (
    AsicRepairError, classify_asic_failure, validate_replay,
)
from core.backends.asic.service import AsicService, Phase1ServiceError

ARTIFACTS = Path(__file__).resolve().parents[1] / "docs" / "phase0" / "artifacts"


def _classify(stderr: bytes):
    return classify_asic_failure(
        plan_digest="a" * 64, input_digest="b" * 64,
        argv=["/usr/bin/make", "synth"], last_stage="frontend",
        stdout=b"", stderr=stderr, execution_status="failed",
    )


def test_saved_frontend_and_environment_failures_keep_owners():
    frontend = gzip.open(ARTIFACTS / "e603_asic_frontend_stderr.log.gz", "rb").read()
    missing_tool = (ARTIFACTS / "picorv32_asic_final_attempt.stderr").read_bytes()
    missing_image = gzip.open(ARTIFACTS / "riscuinho_asic_frontend_stderr.log.gz", "rb").read()
    assert _classify(frontend)["code"] == "frontend"
    macro_frontend = (b"../source/src/mandelbrot.v:66: ERROR: blocking assignment "
                      b"to variable 'state' is not supported after previous "
                      b"non-blocking assignment\n")
    assert _classify(macro_frontend)["code"] == "frontend"
    assert (_classify(missing_image)["code"], _classify(missing_image)["owner"]) == (
        "readmem_image", "Perf")
    assert _classify(missing_image)["repair_proposal"]["required_replay_gate"] == (
        "stage_pinned_image_and_replay")
    environment = _classify(missing_tool)
    assert (environment["code"], environment["owner"]) == ("environment", "execution_profile")
    assert environment["repair_proposal"]["failing_plan_digest"] == "a" * 64


@pytest.mark.parametrize(("line", "code", "gate"), [
    (b"../source/rtl/pkg.sv:26: ERROR: duplicate definition of 'RS5_pkg'\n",
     "frontend_profile", "review_compilation_unit_and_source_profile"),
    (b"../source/rtl/top.v:32: ERROR: unknown macro or compiler directive '`BR_BEQ'\n",
     "frontend_profile", "review_compilation_unit_and_source_profile"),
    (b"ERROR: '/source/RTL/Other': No such file or directory\n",
     "filelist_encoding", "quote_filelist_path_and_replay"),
    (b"../source/regfile.v:23: ERROR: non-blocking assignments unsupported in design initialization\n",
     "frontend", "same_stage_frontend_replay"),
    (b"../source/cache.v:364: ERROR: non-blocking assignment to variable 'next_state' is not supported after previous blocking assignment\n",
     "frontend", "same_stage_frontend_replay"),
    (b"ERROR: Internal frontend error at slang_frontend.cc:3562\n",
     "frontend", "same_stage_frontend_replay"),
    (b"../source/dffs.v:195: ERROR: unsynthesizable timing control (ignore with '--ignore-timing')\n",
     "frontend", "same_stage_frontend_replay"),
])
def test_corpus_frontend_failures_route_to_profile_review(line, code, gate):
    result = _classify(line)
    assert result["code"] == code
    assert result["repair_proposal"]["required_replay_gate"] == gate


def test_memory_size_and_missing_macro_are_distinct():
    with tarfile.open(ARTIFACTS / "e603_final_asic_job.tar.gz") as archive:
        saved_log = archive.extractfile("synth.stdout").read()
    limit = classify_asic_failure(plan_digest="a" * 64, input_digest="b" * 64,
                                  argv=["make", "synth"], last_stage="synth",
                                  stdout=saved_log, stderr=b"", execution_status="failed")
    binding = _classify(b"ERROR: macro SRAM32x1024 unbound: missing Liberty view\n")
    assert limit["code"] == "memory_size_limit"
    assert binding["code"] == "missing_macro_binding"
    assert limit["repair_proposal"]["required_replay_gate"] == "memory_organization_review"
    assert binding["repair_proposal"]["required_replay_gate"] == "macro_binding_and_memdiag_replay"
    no_lef = _classify(
        b"[ERROR ORD-2013] instance memory_bus_0/ram_0/lane_0 "
        b"LEF master fakeram7_1024x8 not found.\n")
    assert no_lef["code"] == "missing_macro_binding"


def test_tool_memory_error_precedes_launcher_command_traceback():
    result = classify_asic_failure(
        plan_digest="a" * 64, input_digest="b" * 64,
        argv=["make", "synth", "floorplan", "route"], last_stage="process",
        stdout=(b"- SYNTH_MEMORY_MAX_BITS: 4096\n- Status: FAIL\n"
                b"Error: Synthesized memory size 4096 exceeds SYNTH_MEMORY_MAX_BITS\n"),
        stderr=(b"subprocess.CalledProcessError: Command '['make', 'synth', "
                b"'floorplan', 'route']' returned non-zero exit status 2.\n"),
        execution_status="failed",
    )
    assert result["code"] == "memory_size_limit"
    assert result["owner"] == "Perf"
    assert result["repair_proposal"]["change_kind"] == "memory"


def test_macro_service_classifies_pinned_synthesis_log(tmp_path: Path, monkeypatch):
    results = tmp_path / "results"
    results.mkdir()
    log = results / "synth.log"
    log.write_text("[WARNING ORD-2012] Liberty cell fakeram has no LEF master.\n"
                   "[ERROR ORD-2013] instance ram LEF master fakeram not found.\n")
    stdout = results / "stdout.log"
    stderr = results / "stderr.log"
    stdout.write_bytes(b"")
    stderr.write_bytes(b"")
    receipt = lambda path: {"path": str(path),
                            "sha256": hashlib.sha256(path.read_bytes()).hexdigest()}
    plan = {"stage": "asic", "plan_digest": "a" * 64,
            "neutral_digest": "b" * 64, "argv": ["make", "synth"],
            "results_dir": str(results), "expected_outputs": ["synth.log"]}
    execution = {"status": "failed", "last_stage": "process",
                 "stdout": receipt(stdout), "stderr": receipt(stderr),
                 "artifacts": [receipt(log)]}
    service = AsicService({"kind": "perf-phase1-catalog", "schema_version": "1.0.0",
                           "state_root": str(tmp_path), "selections": {}})
    monkeypatch.setattr(service, "get_job", lambda _: {"status": "failed",
                        "plan": plan, "execution": execution})
    monkeypatch.setattr(service, "get_result", lambda _: {})
    job_dir = tmp_path / "failed-macro"
    job_dir.mkdir()
    (job_dir / "asic_inspection.json").write_text(
        json.dumps({"asic_inspection_kind": "selected_macro_area"}))
    diagnosis = service.classify_job("failed-macro")
    assert diagnosis["code"] == "missing_macro_binding"
    assert diagnosis["first_match"] == {
        "stream": "synth.log", "line": 2,
        "text": "[ERROR ORD-2013] instance ram LEF master fakeram not found.",
        "log_sha256": receipt(log)["sha256"]}
    assert diagnosis["repair_proposal"]["change_kind"] == "memory"
    log.write_text(log.read_text() + "changed\n")
    with pytest.raises(Phase1ServiceError, match="changed_log"):
        service.classify_job("failed-macro")


@pytest.mark.parametrize(("line", "code"), [
    (b"ERROR: PDN power grid violation\n", "pdn"),
    (b"ERROR: floorplan overflow\n", "floorplan"),
    (b"ERROR: routing congestion\n", "cts_or_route"),
    (b"ERROR: out of memory\n", "resource"),
])
def test_physical_and_resource_failures_keep_distinct_replay_gates(line, code):
    finding = _classify(line)
    assert finding["code"] == code
    assert finding["repair_proposal"]["change_kind"] == "target"


def test_replay_requires_one_reviewed_digest_delta(tmp_path: Path):
    proposal = _classify(b"ERROR: resource exhausted\n")["repair_proposal"]
    plan = {"stage": "asic", "job_id": "j", "plan_digest": "a" * 64,
            "neutral_digest": "b" * 64, "target_digest": "c" * 64}
    candidate = {"stage": "asic", "plan_digest": "f" * 64,
                 "neutral_digest": "b" * 64, "target_digest": "d" * 64}
    review_path = tmp_path / "review.json"
    review_path.write_text(json.dumps({
        "kind": "perf-asic-reviewed-change", "failing_plan_digest": "a" * 64,
        "change_kind": "target", "before_sha256": "c" * 64,
        "after_sha256": "d" * 64, "candidate_plan_digest": "f" * 64,
    }))
    change = {"kind": "target", "before_sha256": "c" * 64,
              "after_sha256": "d" * 64, "candidate_plan_digest": "f" * 64,
              "review_receipt": str(review_path),
              "review_sha256": hashlib.sha256(review_path.read_bytes()).hexdigest()}
    assert validate_replay(proposal, plan, reviewed_change=change,
                           candidate_plan=candidate)["status"] == "admitted_for_disposable_replay"
    with pytest.raises(AsicRepairError, match="change_digest_mismatch"):
        validate_replay(proposal, plan, reviewed_change={**change, "before_sha256": "e" * 64},
                        candidate_plan=candidate)
    with pytest.raises(AsicRepairError, match="invalid_reviewed_change"):
        validate_replay(proposal, plan, reviewed_change={**change, "second_change": "x"},
                        candidate_plan=candidate)
    review_path.write_text(review_path.read_text() + "\n")
    with pytest.raises(AsicRepairError, match="changed_review_receipt"):
        validate_replay(proposal, plan, reviewed_change=change, candidate_plan=candidate)


def test_memory_replay_requires_only_reviewed_memory_identity_change(tmp_path: Path):
    proposal = _classify(b"ERROR: Liberty cell fakeram has no LEF master\n")["repair_proposal"]
    assert proposal["change_kind"] == "memory"
    original = {"stage": "asic", "job_id": "original", "plan_digest": "a" * 64,
                "neutral_digest": "b" * 64, "target_digest": "c" * 64,
                "memory_profile_digest": "d" * 64}
    candidate = {**original, "job_id": "candidate", "plan_digest": "f" * 64,
                 "memory_profile_digest": "e" * 64}
    review_path = tmp_path / "memory-review.json"
    review_path.write_text(json.dumps({
        "kind": "perf-asic-reviewed-change", "failing_plan_digest": "a" * 64,
        "change_kind": "memory", "before_sha256": "d" * 64,
        "after_sha256": "e" * 64, "candidate_plan_digest": "f" * 64,
    }))
    change = {"kind": "memory", "before_sha256": "d" * 64,
              "after_sha256": "e" * 64, "candidate_plan_digest": "f" * 64,
              "review_receipt": str(review_path),
              "review_sha256": hashlib.sha256(review_path.read_bytes()).hexdigest()}
    assert validate_replay(proposal, original, reviewed_change=change,
                           candidate_plan=candidate)["status"] == "admitted_for_disposable_replay"
    with pytest.raises(AsicRepairError, match="multiple_changes"):
        validate_replay(proposal, original, reviewed_change=change,
                        candidate_plan={**candidate, "target_digest": "9" * 64})
    with pytest.raises(AsicRepairError, match="multiple_changes"):
        validate_replay(proposal, original, reviewed_change=change,
                        candidate_plan={**candidate, "neutral_digest": "9" * 64})
    with pytest.raises(AsicRepairError, match="candidate_change_mismatch"):
        validate_replay(proposal, original, reviewed_change=change,
                        candidate_plan={**candidate, "memory_profile_digest": "8" * 64})
