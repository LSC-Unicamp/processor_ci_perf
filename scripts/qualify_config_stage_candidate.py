"""Prove one stage source candidate and replay its exact generic frontend job."""

from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path

if __package__ in (None, ""):
    import sys

    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))


from core.discovery.proof import prove_candidate
from core.discovery.candidates import verify_candidate_index
from core.discovery.qualification import qualify_stage_candidate


def _digest(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("baseline_receipt", type=Path)
    parser.add_argument("triage_receipt", type=Path)
    parser.add_argument("config", type=Path)
    parser.add_argument("profile", type=Path)
    parser.add_argument("source_root", type=Path)
    parser.add_argument("stage", choices=("asic", "fpga_metrics"))
    parser.add_argument("candidate_path", help="one tracked in-root HDL source candidate")
    parser.add_argument("output", type=Path)
    parser.add_argument("--yosys", type=Path, default=Path("/opt/oss-cad-suite/bin/yosys"))
    parser.add_argument("--timeout-seconds", type=int, default=120)
    args = parser.parse_args()
    if args.timeout_seconds < 1:
        parser.error("timeout must be positive")
    baseline_bytes = args.baseline_receipt.read_bytes()
    triage_bytes = args.triage_receipt.read_bytes()
    baseline = json.loads(baseline_bytes)
    triage = json.loads(triage_bytes)
    config = json.loads(args.config.read_text(encoding="utf-8"))
    profile = json.loads(args.profile.read_text(encoding="utf-8"))
    if (baseline.get("discover_input", {}).get("kind") != "perf-discover-simulation-input"
            or baseline.get("baselines", {}).get("kind") != "perf-config-stage-baselines"
            or triage.get("kind") != "perf-config-stage-triage"
            or triage.get("baseline_receipt_sha256") != _digest(baseline_bytes)):
        parser.error("baseline and triage receipts do not match")
    profile_digest = _digest(json.dumps(profile, sort_keys=True, separators=(",", ":"),
                                        ensure_ascii=False).encode("utf-8"))
    if baseline["baselines"].get("profile_canonical_sha256") != profile_digest:
        parser.error("stage profile differs from baseline probe")
    verify_candidate_index(triage["candidate_index"], baseline["discover_input"],
                           config, source_root=args.source_root)
    proof = prove_candidate(
        baseline["discover_input"], baseline["baselines"], triage, config,
        stage=args.stage, candidate_path=args.candidate_path,
        source_root=args.source_root, yosys=args.yosys,
        timeout_seconds=args.timeout_seconds)
    qualification = qualify_stage_candidate(
        proof, baseline["discover_input"], baseline["baselines"], config, profile,
        source_root=args.source_root, yosys=args.yosys,
        timeout_seconds=args.timeout_seconds)
    result = {"kind": "perf-config-stage-candidate-review", "schema_version": "1.0.0",
              "baseline_receipt_sha256": _digest(baseline_bytes),
              "triage_receipt_sha256": _digest(triage_bytes),
              "proof": proof, "qualification": qualification,
              "publication": "blocked",
              "publication_blockers": [
                  *([] if qualification.get("outcome") == "generic_frontend_candidate_passed"
                    else ["generic_frontend_not_qualified"]),
                  "independent_candidate_review",
                  "target_stage_qualification",
              ]}
    args.output.write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
