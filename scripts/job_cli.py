"""Selected neutral Perf job commands; legacy main.py flags remain valid."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

if __package__ in (None, ""):
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))


from core.jobs.service import Phase1Service
from core.backends.asic.service import AsicService
from core.backends.fpga.metrics_service import FpgaMetricsService
from core.backends.fpga.hardware_service import FpgaHardwareService


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Perf selected neutral job service")
    parser.add_argument("--catalog", required=True,
                        help="Operator-owned fixed stage/target selection catalog")
    sub = parser.add_subparsers(dest="operation", required=True)
    for name in ("inspect", "plan", "start", "asic-inspect", "asic-plan", "asic-start",
                 "metrics-inspect", "metrics-plan", "metrics-start",
                 "hardware-inspect", "hardware-plan", "hardware-start"):
        action = sub.add_parser(name)
        if not name.startswith(("asic-", "metrics-", "hardware-")):
            action.add_argument("--stage", required=True)
        action.add_argument("--target", required=True)
    for name in ("status", "result", "repair", "asic-status", "asic-result", "asic-repair",
                 "metrics-status", "metrics-result", "metrics-repair",
                 "hardware-status", "hardware-result", "hardware-classify",
                 "hardware-propose"):
        action = sub.add_parser(name)
        action.add_argument("--job-id", required=True)
    for name in ("metrics-classify", "metrics-propose"):
        action = sub.add_parser(name)
        action.add_argument("--job-id", required=True)
    replay = sub.add_parser("asic-replay")
    replay.add_argument("--job-id", required=True)
    replay.add_argument("--target", required=True)
    replay.add_argument("--candidate-catalog")
    metrics_replay = sub.add_parser("metrics-replay")
    metrics_replay.add_argument("--job-id", required=True)
    metrics_replay.add_argument("--target", required=True)
    metrics_replay.add_argument("--candidate-catalog")
    hardware_replay = sub.add_parser("hardware-replay")
    hardware_replay.add_argument("--job-id", required=True)
    hardware_replay.add_argument("--target", required=True)
    hardware_replay.add_argument("--candidate-catalog")
    args = parser.parse_args(argv)
    service_type = (FpgaHardwareService if args.operation.startswith("hardware-") else
                    FpgaMetricsService if args.operation.startswith("metrics-") else
                    AsicService if args.operation.startswith("asic-") else Phase1Service)
    service = service_type.from_file(args.catalog)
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
            result = service.replay_job(
                args.job_id, args.target, candidate_catalog=args.candidate_catalog)
        elif args.operation == "metrics-inspect":
            result = service.inspect_metrics_job(args.target)
        elif args.operation == "metrics-plan":
            result = service.plan_metrics(args.target)
        elif args.operation == "metrics-start":
            result = service.start_metrics_job(args.target)
        elif args.operation == "metrics-replay":
            result = service.replay_metrics_job(
                args.job_id, args.target, candidate_catalog=args.candidate_catalog)
        elif args.operation == "hardware-inspect":
            result = service.inspect_hardware_job(args.target)
        elif args.operation == "hardware-plan":
            result = service.plan_hardware(args.target)
        elif args.operation == "hardware-start":
            result = service.start_hardware_job(args.target)
        elif args.operation == "hardware-status":
            result = service.status_hardware(args.job_id)
        elif args.operation == "hardware-result":
            result = service.get_hardware_result(args.job_id)
        elif args.operation == "hardware-classify":
            result = service.classify_hardware_job(args.job_id)
        elif args.operation == "hardware-propose":
            result = service.classify_hardware_job(args.job_id).get("repair_proposal")
        elif args.operation == "hardware-replay":
            result = service.replay_hardware_job(
                args.job_id, args.target, candidate_catalog=args.candidate_catalog)
        elif args.operation == "status":
            result = service.get_job(args.job_id)
        elif args.operation == "asic-status":
            result = service.status_asic(args.job_id)
        elif args.operation == "metrics-status":
            result = service.status_metrics(args.job_id)
        elif args.operation == "result":
            result = service.get_result(args.job_id)
        elif args.operation == "asic-result":
            result = service.get_asic_result(args.job_id)
        elif args.operation == "metrics-result":
            result = service.get_metrics_result(args.job_id)
        elif args.operation == "asic-repair":
            result = service.classify_job(args.job_id)
        elif args.operation in {"metrics-repair", "metrics-classify"}:
            result = service.classify_metrics_job(args.job_id)
        elif args.operation == "metrics-propose":
            result = service.classify_metrics_job(args.job_id).get("repair_proposal")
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
