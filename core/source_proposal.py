"""Fail-closed Phase 0B candidate stage deltas from reviewed input evidence.

This does not infer HDL dependencies or certify a synthesis job.  Its output
requires separate active-define source-graph and frontend review before a
neutral document may be published.
"""

from __future__ import annotations

import hashlib
import stat
from dataclasses import dataclass
from pathlib import Path, PurePosixPath
from typing import Mapping, Sequence


STAGES = frozenset({"asic", "fpga_metrics", "fpga_hardware"})


class ProposalError(ValueError):
    def __init__(self, code: str, path: str):
        self.code = code
        self.path = path
        super().__init__(f"{code}: {path}")


@dataclass(frozen=True)
class ChangeEvidence:
    role: str
    reason: str
    dependency: str
    evidence_ref: str
    sha256: str
    replaces: str | None = None
    library: str | None = None


@dataclass(frozen=True)
class OrderEvidence:
    reason: str
    evidence_ref: str
    review_target: str


@dataclass(frozen=True)
class StageProposal:
    stage: str
    patch: dict[str, object]
    input_hashes: dict[str, str]
    classifications: dict[str, str]
    change_evidence: dict[str, ChangeEvidence]
    final_core_files: tuple[str, ...]
    status: str = "candidate_requires_graph_and_frontend_review"


def _safe_file(root: Path, name: str) -> Path:
    if not isinstance(name, str) or not name or "\\" in name or any(ord(c) < 32 for c in name):
        raise ProposalError("invalid_path", str(name))
    parts = PurePosixPath(name)
    if parts.is_absolute() or ".." in parts.parts or name != parts.as_posix():
        raise ProposalError("invalid_path", name)
    path = root / name
    if not path.resolve().is_relative_to(root):
        raise ProposalError("outside_source_root", name)
    try:
        mode = path.lstat().st_mode
    except FileNotFoundError as exc:
        raise ProposalError("missing_source", name) from exc
    if not stat.S_ISREG(mode):
        raise ProposalError("nonregular_source", name)
    return path


def _sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def _unique_paths(paths: Sequence[str], label: str) -> tuple[str, ...]:
    if isinstance(paths, (str, bytes)):
        raise ProposalError("invalid_path_list", label)
    values = tuple(paths)
    if any(not isinstance(value, str) for value in values):
        raise ProposalError("invalid_path_list", label)
    if len(values) != len(set(values)):
        raise ProposalError("duplicate_path", label)
    return values


def propose_stage_delta(
    *,
    source_root: Path,
    stage: str,
    base_files: Sequence[str],
    observed_core_files: Sequence[str],
    changes: Mapping[str, ChangeEvidence],
    order: OrderEvidence | None = None,
) -> StageProposal:
    """Validate a candidate core-only delta against exact observed file order.

    ``observed_core_files`` must come from an attributed final frontend input
    receipt, already separated from Wrapper/Controller/PDK/board assets and
    generated conversion outputs.  ``changes`` supplies one decision per
    added or removed path.  Return status is always candidate, never accepted.
    """
    if not isinstance(stage, str) or stage not in STAGES:
        raise ProposalError("unsupported_stage", str(stage))
    root = source_root.resolve()
    if not root.is_dir():
        raise ProposalError("missing_source_root", str(source_root))
    base = _unique_paths(base_files, "base_files")
    observed = _unique_paths(observed_core_files, "observed_core_files")
    if not base or not observed:
        raise ProposalError("empty_source_stage", stage)
    base_set = set(base)
    observed_set = set(observed)
    removed = tuple(path for path in base if path not in observed_set)
    added = tuple(path for path in observed if path not in base_set)
    changed = set(removed) | set(added)
    if set(changes) != changed:
        raise ProposalError("incomplete_change_evidence", ",".join(sorted(changed ^ set(changes))))

    hashes = {name: _sha256(_safe_file(root, name)) for name in (*base, *added)}
    classifications: dict[str, str] = {}
    replaced: set[str] = set()
    for name in (*removed, *added):
        evidence = changes[name]
        if not isinstance(evidence, ChangeEvidence) or not all(
            isinstance(value, str) and value.strip()
            for value in (evidence.role, evidence.reason, evidence.dependency,
                          evidence.evidence_ref, evidence.sha256)
        ):
            raise ProposalError("incomplete_change_evidence", name)
        if evidence.sha256 != hashes[name]:
            raise ProposalError("source_hash_mismatch", name)
        if name in removed:
            if evidence.role != "stage_exclusion" or evidence.replaces is not None or evidence.library is not None:
                raise ProposalError("invalid_exclusion_role", name)
        elif evidence.role == "replacement":
            if evidence.replaces not in removed or evidence.replaces in replaced:
                raise ProposalError("invalid_replacement", name)
            replaced.add(evidence.replaces)
        elif evidence.role == "common_source":
            raise ProposalError("requires_discover_publication", name)
        elif evidence.role in {"target_asset", "generated_artifact"}:
            raise ProposalError("external_asset_in_core_delta", name)
        elif evidence.role != "stage_core" or evidence.replaces is not None:
            raise ProposalError("invalid_addition_role", name)
        if name in added:
            is_vhdl = Path(name).suffix.lower() in {".vhd", ".vhdl"}
            if is_vhdl and (not isinstance(evidence.library, str) or not evidence.library.strip()):
                raise ProposalError("missing_vhdl_library", name)
            if not is_vhdl and evidence.library is not None:
                raise ProposalError("invalid_library", name)
        classifications[name] = evidence.role

    expected = tuple(path for path in base if path not in removed) + added
    patch: dict[str, object] = {
        "include": [
            {"file": name, "library": changes[name].library}
            if changes[name].library is not None else name
            for name in added
        ],
        "exclude": list(removed),
    }
    if observed != expected:
        if not isinstance(order, OrderEvidence) or not all(isinstance(value, str) and value.strip() for value in
                                    (order.reason, order.evidence_ref, order.review_target)):
            raise ProposalError("order_review_required", stage)
        patch["ordered_override"] = {
            "files": list(observed), "reason": order.reason,
            "evidence_ref": order.evidence_ref,
            "review_target": order.review_target,
        }
    elif order is not None:
        raise ProposalError("unneeded_order_override", stage)
    return StageProposal(
        stage=stage, patch=patch, input_hashes=hashes,
        classifications=classifications,
        change_evidence={name: changes[name] for name in (*removed, *added)},
        final_core_files=observed,
    )
