"""Probe ASIC and FPGA metrics baselines from one Discover lint-backed config."""

from __future__ import annotations

import argparse
import json
from pathlib import Path

if __package__ in (None, ""):
    import sys

    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))


from core.discovery.baseline import adapt_discover_input, probe_stage_baselines


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("config", type=Path, help="Discover neutral core-config JSON")
    parser.add_argument("discover_report", type=str,
                        help="same selection's successful lint report, or - for exact config lint replay")
    parser.add_argument("source_root", type=Path, help="prepared source checkout at config revision")
    parser.add_argument("profile", type=Path, help="versioned ASIC/FPGA baseline target profile")
    parser.add_argument("output", type=Path, help="JSON receipt destination")
    parser.add_argument("--yosys", type=Path, default=Path("/opt/oss-cad-suite/bin/yosys"))
    parser.add_argument("--verilator", type=Path, default=Path("/usr/bin/verilator"))
    parser.add_argument("--timeout-seconds", type=int, default=120)
    args = parser.parse_args()
    if args.timeout_seconds < 1:
        parser.error("timeout must be positive")
    config = json.loads(args.config.read_text(encoding="utf-8"))
    report = None if args.discover_report == "-" else json.loads(
        Path(args.discover_report).read_text(encoding="utf-8"))
    profile = json.loads(args.profile.read_text(encoding="utf-8"))
    selected = adapt_discover_input(config, report, source_root=args.source_root,
                                    verilator=args.verilator if report is None else None,
                                    timeout_seconds=args.timeout_seconds)
    result = {"discover_input": selected,
              "baselines": probe_stage_baselines(selected, config, profile,
                                                 source_root=args.source_root,
                                                 yosys=args.yosys,
                                                 timeout_seconds=args.timeout_seconds)}
    args.output.write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
