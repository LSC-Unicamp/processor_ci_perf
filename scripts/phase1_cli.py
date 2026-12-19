"""Selected neutral Perf job commands; legacy main.py flags remain valid."""

from __future__ import annotations

import argparse
import json
import sys

from core.phase1_service import Phase1Service
from core.phase2_asic_service import AsicService


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Perf selected neutral job service")
    parser.add_argument("--catalog", required=True,
                        help="Operator-owned fixed stage/target selection catalog")
    sub = parser.add_subparsers(dest="operation", required=True)
    for name in ("inspect", "plan", "start", "asic-inspect", "asic-plan", "asic-start"):
        action = sub.add_parser(name)
        if not name.startswith("asic-"):
            action.add_argument("--stage", required=True)
        action.add_argument("--target", required=True)
    for name in ("status", "result", "repair", "asic-status", "asic-result", "asic-repair"):
        action = sub.add_parser(name)
        action.add_argument("--job-id", required=True)
    replay = sub.add_parser("asic-replay")
    replay.add_argument("--job-id", required=True)
    replay.add_argument("--target", required=True)
    args = parser.parse_args(argv)
    service = AsicService.from_file(args.catalog) if args.operation.startswith("asic-") else Phase1Service.from_file(args.catalog)
    try:
        if args.operation == "inspect":
            result = service.inspect_job(args.stage, args.target)
        elif args.operation == "plan":
            result = service.plan_job(args.stage, args.target)
        elif args.operation == "start":
            result = service.start_job(args.stage, args.target)
        elif args.operation == "asic-inspect":
            result = service.inspect_asic_job(args.target)
        elif args.operation == "asic-plan":
            result = service.plan_asic(args.target)
        elif args.operation == "asic-start":
            result = service.start_asic_job(args.target)
        elif args.operation == "asic-replay":
            result = service.replay_job(args.job_id, args.target)
        elif args.operation == "status":
            result = service.get_job(args.job_id)
        elif args.operation == "asic-status":
            result = service.status_asic(args.job_id)
        elif args.operation == "result":
            result = service.get_result(args.job_id)
        elif args.operation == "asic-result":
            result = service.get_asic_result(args.job_id)
        elif args.operation == "asic-repair":
            result = service.classify_job(args.job_id)
        else:
            result = service.get_repair(args.job_id)
    except Exception as exc:
        code = getattr(exc, "code", type(exc).__name__)
        print(json.dumps({"status": "error", "code": code, "detail": str(exc)}))
        return 2
    print(json.dumps(result, sort_keys=True, allow_nan=False))
    return 0


if __name__ == "__main__":
    sys.exit(main())
