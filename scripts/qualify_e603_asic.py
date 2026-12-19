"""Recheck the pinned e603 ASIC source delta and saved ORFS synthesis job."""

from __future__ import annotations

import argparse
import json
from pathlib import Path

if __package__ in (None, ""):
    import sys

    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))


from core.qualification.e603_delta import ARTIFACTS, prove_e603_exact_delta
from core.qualification.e603_target import qualify_e603_asic_target


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source_root", type=Path, help="prepared pinned e603 source tree")
    parser.add_argument("output_dir", type=Path, help="new directory for paired JSON receipts")
    parser.add_argument("--yosys", type=Path, default=Path("/opt/oss-cad-suite/bin/yosys"))
    parser.add_argument("--artifacts", type=Path, default=ARTIFACTS)
    parser.add_argument("--timeout-seconds", type=int, default=120)
    args = parser.parse_args()
    if args.timeout_seconds < 1:
        parser.error("timeout must be positive")
    proof = prove_e603_exact_delta(
        args.source_root, yosys=args.yosys, artifacts_dir=args.artifacts,
        timeout_seconds=args.timeout_seconds,
    )
    target = qualify_e603_asic_target(
        proof, source_root=args.source_root, artifacts=args.artifacts,
    )
    out = args.output_dir.resolve()
    out.mkdir(parents=True, exist_ok=False)
    (out / "source-proof.json").write_text(json.dumps(proof, indent=2) + "\n", encoding="utf-8")
    (out / "target-qualification.json").write_text(
        json.dumps(target, indent=2) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
