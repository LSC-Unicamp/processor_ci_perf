"""Selected neutral Perf job commands; legacy main.py flags remain valid."""

from __future__ import annotations

import argparse
import json
import sys

from core.phase1_service import Phase1Service


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Perf selected neutral job service")
    parser.add_argument("--catalog", required=True,
                        help="Operator-owned fixed stage/target selection catalog")
    sub = parser.add_subparsers(dest="operation", required=True)
    for name in ("inspect", "plan", "start"):
        action = sub.add_parser(name)
        action.add_argument("--stage", required=True)
        action.add_argument("--target", required=True)
    for name in ("status", "result", "repair"):
        action = sub.add_parser(name)
        action.add_argument("--job-id", required=True)
    args = parser.parse_args(argv)
    service = Phase1Service.from_file(args.catalog)
    try:
        if args.operation == "inspect":
            result = service.inspect_job(args.stage, args.target)
        elif args.operation == "plan":
            result = service.plan_job(args.stage, args.target)
        elif args.operation == "start":
            result = service.start_job(args.stage, args.target)
        elif args.operation == "status":
            result = service.get_job(args.job_id)
        elif args.operation == "result":
            result = service.get_result(args.job_id)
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
