"""Behavioral boundaries for candidate-only Phase 0 source proposals."""

import hashlib

import pytest

from core.discovery.proposal import (
    ChangeEvidence, OrderEvidence, ProposalError, propose_stage_delta,
)


def _source(root, name, data):
    path = root / name
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(data)
    return hashlib.sha256(data.encode()).hexdigest()


def _change(role, digest, *, replaces=None, library=None):
    return ChangeEvidence(role, "source review", "top.u_child",
                          "review#1", digest, replaces, library)


def test_replacement_requires_reviewed_order_and_stays_candidate(tmp_path):
    old_hash = _source(tmp_path, "old.sv", "module old; endmodule\n")
    _source(tmp_path, "consumer.sv", "module consumer; endmodule\n")
    new_hash = _source(tmp_path, "new.sv", "module new; endmodule\n")
    args = dict(
        source_root=tmp_path, stage="asic",
        base_files=["old.sv", "consumer.sv"],
        observed_core_files=["new.sv", "consumer.sv"],
        changes={
            "old.sv": _change("stage_exclusion", old_hash),
            "new.sv": _change("replacement", new_hash, replaces="old.sv"),
        },
    )
    with pytest.raises(ProposalError, match="order_review_required"):
        propose_stage_delta(**args)
    proposal = propose_stage_delta(
        **args, order=OrderEvidence("compile order", "frontend.log#inputs", "ASIC review"),
    )
    assert proposal.patch == {
        "include": ["new.sv"], "exclude": ["old.sv"],
        "ordered_override": {
            "files": ["new.sv", "consumer.sv"], "reason": "compile order",
            "evidence_ref": "frontend.log#inputs", "review_target": "ASIC review",
        },
    }
    assert proposal.status == "candidate_requires_graph_and_frontend_review"
    assert proposal.input_hashes["old.sv"] == old_hash
    assert proposal.change_evidence["new.sv"].replaces == "old.sv"


@pytest.mark.parametrize("role,code", [
    ("common_source", "requires_discover_publication"),
    ("target_asset", "external_asset_in_core_delta"),
    ("generated_artifact", "external_asset_in_core_delta"),
])
def test_other_owners_cannot_become_core_stage_additions(tmp_path, role, code):
    _source(tmp_path, "base.sv", "module base; endmodule\n")
    digest = _source(tmp_path, "extra.sv", "module extra; endmodule\n")
    with pytest.raises(ProposalError) as failure:
        propose_stage_delta(
            source_root=tmp_path, stage="fpga_hardware",
            base_files=["base.sv"], observed_core_files=["base.sv", "extra.sv"],
            changes={"extra.sv": _change(role, digest)},
        )
    assert failure.value.code == code


def test_changed_or_unattributed_input_fails_closed(tmp_path):
    _source(tmp_path, "base.v", "module base; endmodule\n")
    digest = _source(tmp_path, "extra.v", "module extra; endmodule\n")
    args = dict(source_root=tmp_path, stage="fpga_metrics",
                base_files=["base.v"], observed_core_files=["base.v", "extra.v"])
    with pytest.raises(ProposalError, match="incomplete_change_evidence"):
        propose_stage_delta(**args, changes={})
    (tmp_path / "extra.v").write_text("module other; endmodule\n")
    with pytest.raises(ProposalError, match="source_hash_mismatch"):
        propose_stage_delta(**args, changes={"extra.v": _change("stage_core", digest)})


def test_vhdl_stage_addition_needs_explicit_library(tmp_path):
    _source(tmp_path, "top.vhd", "entity top is end; architecture rtl of top is begin end;\n")
    digest = _source(tmp_path, "pkg.vhd", "package pkg is end;\n")
    args = dict(source_root=tmp_path, stage="fpga_metrics",
                base_files=["top.vhd"], observed_core_files=["top.vhd", "pkg.vhd"])
    with pytest.raises(ProposalError, match="missing_vhdl_library"):
        propose_stage_delta(**args, changes={"pkg.vhd": _change("stage_core", digest)})
    candidate = propose_stage_delta(
        **args, changes={"pkg.vhd": _change("stage_core", digest, library="support")})
    assert candidate.patch == {
        "include": [{"file": "pkg.vhd", "library": "support"}], "exclude": [],
    }


def test_paths_cannot_escape_or_alias_source_root(tmp_path):
    _source(tmp_path, "base.v", "module base; endmodule\n")
    for bad in ("../base.v", "/tmp/base.v", "sub/../base.v", "base.v"):
        observed = [bad] if bad != "base.v" else [bad, bad]
        with pytest.raises(ProposalError):
            propose_stage_delta(source_root=tmp_path, stage="asic",
                                base_files=["base.v"], observed_core_files=observed,
                                changes={})
