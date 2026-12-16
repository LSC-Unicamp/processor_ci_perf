"""Exact contract resolution for an unpublished Phase 0 source candidate."""

from copy import deepcopy
from dataclasses import replace
import hashlib

import pytest

from processor_ci_configuration_contracts import canonical_digest

from core.source_proposal import (
    ChangeEvidence, OrderEvidence, ProposalError, propose_stage_delta,
)
from core.stage_candidate_resolution import (
    CandidateResolutionError, resolve_stage_candidate,
)


def _fixture(tmp_path):
    (tmp_path / "headers").mkdir()
    (tmp_path / "pkg.vhd").write_text("package pkg is end;\n")
    (tmp_path / "old.vhd").write_text("entity old is end;\n")
    (tmp_path / "new.vhd").write_text("entity new is end;\n")
    document = {
        "kind": "core-config", "schema_version": "1.1.0",
        "config_key": "sample", "name": "sample", "folder": "sample",
        "repository": "https://example.invalid", "source_revision": "pin",
        "source_sets": {
            "files": [
                {"file": "pkg.vhd", "library": "support"},
                {"file": "old.vhd", "library": "core"},
            ],
            "include_dirs": ["headers"],
        },
        "elaboration": {"top": "new"},
    }
    def change(name, role, *, replaces=None, library=None):
        digest = hashlib.sha256((tmp_path / name).read_bytes()).hexdigest()
        return ChangeEvidence(role, "checked use", "new.u_pkg", "review#1",
                              digest, replaces, library)
    proposal = propose_stage_delta(
        source_root=tmp_path, stage="fpga_metrics",
        base_files=["pkg.vhd", "old.vhd"],
        observed_core_files=["new.vhd", "pkg.vhd"],
        changes={
            "old.vhd": change("old.vhd", "stage_exclusion"),
            "new.vhd": change("new.vhd", "replacement", replaces="old.vhd",
                               library="core"),
        },
        order=OrderEvidence("frontend input order", "log#inputs", "metrics review"),
    )
    return document, proposal


def _resolve(document, proposal, tmp_path, *, expected=None):
    return resolve_stage_candidate(
        document, proposal,
        expected_core_digest=expected or canonical_digest(document),
        source_root=tmp_path, frontend="ghdl", frontend_version="pinned",
    )


def test_contract_preserves_exact_order_libraries_includes_without_publication(tmp_path):
    document, proposal = _fixture(tmp_path)
    original = deepcopy(document)
    result = _resolve(document, proposal, tmp_path)
    assert document == original
    assert result.status == "unpublished_candidate_requires_frontend_review"
    assert result.original_core_digest == canonical_digest(original)
    assert result.candidate_core_digest != result.original_core_digest
    assert result.effective_job["rtl_files"] == ["new.vhd", "pkg.vhd"]
    assert result.effective_job["vhdl_libraries"] == {
        "new.vhd": "core", "pkg.vhd": "support",
    }
    assert result.effective_job["include_dirs"] == ["headers"]
    assert result.effective_job["stage"] == "fpga_metrics"


def test_changed_inputs_and_forged_candidate_fail_before_job(tmp_path):
    document, proposal = _fixture(tmp_path)
    pin = canonical_digest(document)
    altered = deepcopy(document)
    altered["source_sets"]["include_dirs"].append(".")
    with pytest.raises(CandidateResolutionError, match="core_digest_mismatch"):
        _resolve(altered, proposal, tmp_path, expected=pin)

    tampered = replace(proposal, patch={**proposal.patch, "include": []})
    with pytest.raises(CandidateResolutionError, match="candidate_mismatch"):
        _resolve(document, tampered, tmp_path)

    (tmp_path / "new.vhd").write_text("entity changed is end;\n")
    with pytest.raises(ProposalError, match="source_hash_mismatch"):
        _resolve(document, proposal, tmp_path)


def test_existing_stage_is_never_overwritten(tmp_path):
    document, proposal = _fixture(tmp_path)
    document["source_sets"]["stages"] = {"fpga_metrics": {"include": []}}
    with pytest.raises(CandidateResolutionError, match="stage_already_declared"):
        _resolve(document, proposal, tmp_path)
