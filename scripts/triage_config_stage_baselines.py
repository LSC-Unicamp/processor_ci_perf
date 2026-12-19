"""Join a saved baseline receipt with tracked HDL candidates and diagnostics."""

from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path

if __package__ in (None, ""):
    import sys

    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))


from core.discovery.candidates import index_config_candidates
from core.discovery.diagnostics import classify_stage_diagnostics


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("baseline_receipt", type=Path)
    parser.add_argument("config", type=Path)
    parser.add_argument("source_root", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument("--max-files", type=int, default=10000)
    parser.add_argument("--max-bytes", type=int, default=256 * 1024 * 1024)
    args = parser.parse_args()
    receipt_bytes = args.baseline_receipt.read_bytes()
    receipt = json.loads(receipt_bytes)
    if not isinstance(receipt, dict) or set(receipt) != {"discover_input", "baselines"}:
        parser.error("expected a config-stage baseline receipt")
    config = json.loads(args.config.read_text(encoding="utf-8"))
    candidates = index_config_candidates(
        receipt["discover_input"], config, source_root=args.source_root,
        max_files=args.max_files, max_bytes=args.max_bytes)
    diagnostics = classify_stage_diagnostics(receipt["baselines"], candidate_index=candidates)
    result = {"kind": "perf-config-stage-triage", "schema_version": "1.0.0",
              "baseline_receipt_sha256": hashlib.sha256(receipt_bytes).hexdigest(),
              "candidate_index": candidates, "diagnostics": diagnostics,
              "qualification": "none_source_candidates_and_diagnostics_only"}
    args.output.write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
