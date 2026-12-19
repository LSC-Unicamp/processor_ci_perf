"""Resolve an unpublished Phase 0 source candidate through shared contracts.

This is a structural gate.  It does not inspect active HDL dependencies,
capture final frontend argv, or publish a neutral core document.
"""

from __future__ import annotations

import json
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Mapping

from processor_ci_configuration_contracts import (
    canonical_digest, load_core, resolve_core_sources, resolve_job,
)

from core.discovery.proposal import (
    OrderEvidence, StageProposal, propose_stage_delta,
)


class CandidateResolutionError(ValueError):
    def __init__(self, code: str, path: str):
        self.code = code
        self.path = path
        super().__init__(f"{code}: {path}")


@dataclass(frozen=True)
class CandidateResolution:
    original_core_digest: str
    candidate_core_digest: str
    effective_job: dict[str, Any]
    status: str = "unpublished_candidate_requires_frontend_review"


def _detached(document: Mapping[str, Any]) -> dict[str, Any]:
    try:
        value = json.loads(json.dumps(document, ensure_ascii=False,
                                      allow_nan=False))
    except (TypeError, ValueError) as exc:
        raise CandidateResolutionError("invalid_document", "$") from exc
    if not isinstance(value, dict):
        raise CandidateResolutionError("invalid_document", "$")
    return value


def _order_from_patch(patch: Mapping[str, object]) -> OrderEvidence | None:
    if "ordered_override" not in patch:
        return None
    value = patch["ordered_override"]
    if not isinstance(value, dict):
        raise CandidateResolutionError("invalid_order_evidence", "ordered_override")
    try:
        return OrderEvidence(value["reason"], value["evidence_ref"],
                             value["review_target"])
    except KeyError as exc:
        raise CandidateResolutionError("invalid_order_evidence", "ordered_override") from exc


def resolve_stage_candidate(
    document: Mapping[str, Any], proposal: StageProposal, *,
    expected_core_digest: str,
    source_root: Path, frontend: str, frontend_version: str,
    defaults: Mapping[str, Any] | None = None,
    catalog: Mapping[str, Any] | None = None,
) -> CandidateResolution:
    """Apply and resolve a pinned candidate without mutating ``document``.

    The candidate is recomputed against current source bytes and the current
    neutral base before applying it.  Existing stage declarations are never
    overwritten.  The returned effective job is still only a candidate.
    """
    if not isinstance(proposal, StageProposal):
        raise CandidateResolutionError("invalid_candidate", "proposal")
    raw = _detached(document)
    original = load_core(raw)
    if original.core_digest != expected_core_digest:
        raise CandidateResolutionError("core_digest_mismatch", "document")
    stages = raw["source_sets"].setdefault("stages", {})
    if proposal.stage in stages:
        raise CandidateResolutionError("stage_already_declared", proposal.stage)

    base = resolve_core_sources(raw, stage="normal", source_root=source_root)
    recomputed = propose_stage_delta(
        source_root=source_root, stage=proposal.stage,
        base_files=base["rtl_files"],
        observed_core_files=proposal.final_core_files,
        changes=proposal.change_evidence,
        order=_order_from_patch(proposal.patch),
    )
    if (recomputed != proposal
            or list(recomputed.input_hashes) != list(proposal.input_hashes)):
        raise CandidateResolutionError("candidate_mismatch", proposal.stage)

    stages[proposal.stage] = json.loads(json.dumps(proposal.patch))
    candidate = load_core(raw)
    sources = resolve_core_sources(raw, stage=proposal.stage,
                                   source_root=source_root)
    if tuple(sources["rtl_files"]) != proposal.final_core_files:
        raise CandidateResolutionError("resolved_order_mismatch", proposal.stage)
    if sources["include_dirs"] != base["include_dirs"]:
        raise CandidateResolutionError("include_dirs_changed", proposal.stage)
    for path, library in base["vhdl_libraries"].items():
        if path in sources["rtl_files"] and sources["vhdl_libraries"].get(path) != library:
            raise CandidateResolutionError("library_changed", path)
    for path, evidence in proposal.change_evidence.items():
        if evidence.library is not None and sources["vhdl_libraries"].get(path) != evidence.library:
            raise CandidateResolutionError("library_mismatch", path)

    job = resolve_job(
        candidate, stage=proposal.stage,
        source_revision=raw["source_revision"], source_root=source_root,
        catalog=catalog, defaults=dict(defaults or {}),
        request={"frontend": frontend, "frontend_version": frontend_version},
        consumer="perf",
    ).raw
    if (job["rtl_files"] != sources["rtl_files"]
            or job["include_dirs"] != sources["include_dirs"]
            or job["vhdl_libraries"] != sources["vhdl_libraries"]):
        raise CandidateResolutionError("effective_job_mismatch", proposal.stage)
    return CandidateResolution(original.core_digest,
                               canonical_digest(raw), job)
