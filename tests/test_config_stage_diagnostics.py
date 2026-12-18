"""Classify real baseline receipts and source-grounded negative controls."""

from __future__ import annotations

import base64
import copy
import gzip
import hashlib
import json
from pathlib import Path

import pytest

from core.config_stage_diagnostics import DiagnosticError, classify_stage_diagnostics


_SAVED = Path(__file__).resolve().parents[1] / "docs/phase0/artifacts/picorv32_config_stage_baseline_receipt.json"


def _baseline() -> dict:
    return copy.deepcopy(json.loads(_SAVED.read_text(encoding="utf-8"))["baselines"])


def _failure(base: dict, message: str) -> None:
    stage = base["stages"]["fpga_metrics"]
    probe = stage["structural"]
    raw = message.encode("utf-8")
    probe["stderr_gzip_base64"] = base64.b64encode(gzip.compress(raw)).decode("ascii")
    probe["stderr_sha256"] = hashlib.sha256(raw).hexdigest()
    probe["stderr_tail"] = message[-2000:]
    probe["stderr_size_bytes"] = len(raw)
    probe["exit_code"] = 1
    stage["synthesis"] = None
    stage["disposition"] = "blocked_ambiguous"


def _index(base: dict, providers: list[str]) -> dict:
    selected = base["ordered_rtl"][0]
    selected_sha = base["source_sha256"][selected]
    candidates = [{"path": selected, "sha256": selected_sha,
                   "declarations": [{"kind": "module", "name": base["top"]}]}]
    hints = []
    for number, path in enumerate(providers):
        sha = f"{number + 1:064x}"
        candidates.append({"path": path, "sha256": sha,
                           "declarations": [{"kind": "module", "name": "missing_provider"}]})
        hints.append({"path": path, "sha256": sha})
    return {"kind": "perf-config-candidate-index", "schema_version": "1.0.0",
            "core_digest": base["core_digest"], "source_revision": base["source_revision"],
            "source_root": base["source_root"], "top": base["top"],
            "ordered_simulation_rtl": base["ordered_rtl"],
            "candidates": candidates,
            "provider_hints": {"module:missing_provider": hints}}


def test_saved_success_and_source_grounded_missing_provider() -> None:
    base = _baseline()
    passed = classify_stage_diagnostics(base)
    assert {s: r["disposition"] for s, r in passed["stages"].items()} == {
        "asic": "no_delta_candidate", "fpga_metrics": "no_delta_candidate"}
    assert passed["stages"]["asic"]["log_coverage"]["structural.stdout"] == "complete_stream"

    _failure(base, "rtl/top.sv:42: ERROR: unknown module 'missing_provider'\n"
                   "ERROR: Design elaboration failed; see full log for details\n")
    plain = classify_stage_diagnostics(base)["stages"]["fpga_metrics"]
    assert plain["disposition"] == "blocked_ambiguous"
    assert plain["source_search_required"] is True
    assert plain["first_visible_failure"]["object"] == "missing_provider"
    assert plain["first_visible_failure"]["location"] == {
        "path": "rtl/top.sv", "line": 42, "column": None}
    unique = classify_stage_diagnostics(base, candidate_index=_index(base, ["candidate.v"]))["stages"]["fpga_metrics"]
    assert unique["disposition"] == "source_delta_candidate"
    assert unique["candidate_matches"]["module:missing_provider"]["matches"] == [
        {"path": "candidate.v", "sha256": f"{1:064x}"}]
    assert unique["qualification"] == "none"
    ambiguous = classify_stage_diagnostics(base, candidate_index=_index(base, ["a.v", "b.v"]))["stages"]["fpga_metrics"]
    assert ambiguous["disposition"] == "blocked_ambiguous"
    _failure(base, "rtl/top.sv:42: ERROR: unknown module 'missing_provider'\n"
                   "rtl/top.sv:50: ERROR: syntax error, unexpected TOK_USER_TYPE\n")
    mixed = classify_stage_diagnostics(base, candidate_index=_index(base, ["candidate.v"]))["stages"]["fpga_metrics"]
    assert mixed["disposition"] == "blocked_ambiguous"
    assert {item["code"] for item in mixed["diagnostics"] if item["severity"] == "error"} >= {
        "missing_module", "syntax_or_dialect"}


def test_non_delta_failure_routing_and_archive_integrity() -> None:
    base = _baseline()
    _failure(base, "ERROR: memory limit exceeded while mapping array\n")
    resource = classify_stage_diagnostics(base)["stages"]["fpga_metrics"]
    assert resource["disposition"] == "repair_candidate"
    assert resource["diagnostics"][-1]["code"] == "resource_limit"

    _failure(base, "rtl/core.sv:9: ERROR: syntax error, unexpected TOK_USER_TYPE\n")
    syntax = classify_stage_diagnostics(base)["stages"]["fpga_metrics"]
    assert syntax["disposition"] == "blocked_ambiguous"
    assert syntax["diagnostics"][-1]["code"] == "syntax_or_dialect"

    base["stages"]["fpga_metrics"]["structural"]["stderr_sha256"] = "0" * 64
    with pytest.raises(DiagnosticError, match="log_hash_mismatch"):
        classify_stage_diagnostics(base)
