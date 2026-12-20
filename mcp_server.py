"""Optional stdio MCP facade over the same selected Perf CLI service."""

from __future__ import annotations

import argparse
import hashlib
import subprocess
import sys
from pathlib import Path

MAX_OUTPUT = 512 * 1024


def create_server(*, catalog: str, cli_argv: list[str] | None = None):
    # A missing optional dependency cannot affect `python main.py`.
    from fastmcp import FastMCP

    catalog_path = str(Path(catalog).resolve(strict=True))
    catalog_sha256 = hashlib.sha256(Path(catalog_path).read_bytes()).hexdigest()
    prefix = cli_argv or [sys.executable, "-m", "scripts.job_cli"]
    server = FastMCP("ProcessorCI Perf selected jobs")

    def call(operation: str, *, stage: str | None = None,
             target: str | None = None, job_id: str | None = None,
             candidate_catalog: str | None = None) -> str:
        if hashlib.sha256(Path(catalog_path).read_bytes()).hexdigest() != catalog_sha256:
            raise ValueError("selection catalog changed")
        if operation not in {"inspect", "plan", "start", "status", "result", "repair",
                             "asic-inspect", "asic-plan", "asic-start", "asic-status",
                             "asic-result", "asic-repair", "asic-replay",
                             "metrics-inspect", "metrics-plan", "metrics-start",
                             "metrics-status", "metrics-result", "metrics-repair",
                             "metrics-classify", "metrics-propose", "metrics-replay",
                             "hardware-inspect", "hardware-plan", "hardware-start",
                             "hardware-status", "hardware-result",
                             "hardware-classify", "hardware-propose",
                             "hardware-replay"}:
            raise ValueError("unsupported operation")
        argv = [*prefix, "--catalog", catalog_path, operation]
        if operation in {"inspect", "plan", "start"}:
            if stage not in {"asic", "fpga_metrics", "fpga_hardware"}:
                raise ValueError("unsupported stage")
            if not target or len(target) > 128:
                raise ValueError("invalid target")
            argv.extend(("--stage", stage, "--target", target))
        elif operation in {"asic-inspect", "asic-plan", "asic-start",
                           "metrics-inspect", "metrics-plan", "metrics-start",
                           "hardware-inspect", "hardware-plan", "hardware-start"}:
            if not target or len(target) > 128:
                raise ValueError("invalid target")
            argv.extend(("--target", target))
        elif operation in {"asic-replay", "metrics-replay", "hardware-replay"}:
            if not job_id or len(job_id) > 128 or not target or len(target) > 128:
                raise ValueError("invalid replay selection")
            argv.extend(("--job-id", job_id, "--target", target))
            if operation in {"asic-replay", "metrics-replay", "hardware-replay"} and candidate_catalog is not None:
                argv.extend(("--candidate-catalog",
                             str(Path(candidate_catalog).resolve(strict=True))))
        else:
            if not job_id or len(job_id) > 128:
                raise ValueError("invalid job ID")
            argv.extend(("--job-id", job_id))
        completed = subprocess.run(argv, stdin=subprocess.DEVNULL,
                                   capture_output=True, timeout=30, check=False)
        if len(completed.stdout) > MAX_OUTPUT:
            raise ValueError("CLI response exceeds byte limit")
        if completed.returncode not in (0, 2):
            raise RuntimeError("Perf CLI failed")
        return completed.stdout.decode("utf-8")

    @server.tool
    def inspect_job(stage: str, target: str) -> str:
        """Inspect one pinned neutral effective job and target without synthesis."""
        return call("inspect", stage=stage, target=target)

    @server.tool
    def plan_job(stage: str, target: str) -> str:
        """Plan one pinned job without launching a tool."""
        return call("plan", stage=stage, target=target)

    @server.tool
    def start_job(stage: str, target: str) -> str:
        """Queue one pinned bounded job and return its durable ID."""
        return call("start", stage=stage, target=target)

    @server.tool
    def get_job(job_id: str) -> str:
        """Read durable progress after a client disconnect or restart."""
        return call("status", job_id=job_id)

    @server.tool
    def get_result(job_id: str) -> str:
        """Read the normalized result and raw report references."""
        return call("result", job_id=job_id)

    @server.tool
    def propose_repair(job_id: str) -> str:
        """Read a bounded diagnosis proposal without changing any source."""
        return call("repair", job_id=job_id)

    @server.tool
    def inspect_asic_job(target: str) -> str:
        """Inspect one explicit ASIC target and its pinned neutral source job."""
        return call("asic-inspect", target=target)

    @server.tool
    def plan_asic(target: str) -> str:
        """Return the exact selected ASIC plan without synthesis."""
        return call("asic-plan", target=target)

    @server.tool
    def start_asic(target: str) -> str:
        """Queue one resource-bounded ASIC job and return its ID."""
        return call("asic-start", target=target)

    @server.tool
    def status_asic(job_id: str) -> str:
        """Read one durable ASIC job status."""
        return call("asic-status", job_id=job_id)

    @server.tool
    def result_asic(job_id: str) -> str:
        """Read one normalized ASIC result and its pinned raw reports."""
        return call("asic-result", job_id=job_id)

    @server.tool
    def repair_asic(job_id: str) -> str:
        """Classify the exact failed ASIC command without changing its inputs."""
        return call("asic-repair", job_id=job_id)

    @server.tool
    def replay_asic(job_id: str, target: str,
                    candidate_catalog: str | None = None) -> str:
        """Start a catalogued, reviewed single-change candidate in new scratch."""
        return call("asic-replay", job_id=job_id, target=target,
                    candidate_catalog=candidate_catalog)

    @server.tool
    def inspect_metrics(target: str) -> str:
        """Inspect one pinned FPGA metrics source job and target without synthesis."""
        return call("metrics-inspect", target=target)

    @server.tool
    def plan_metrics(target: str) -> str:
        """Return the exact selected FPGA metrics plan without synthesis."""
        return call("metrics-plan", target=target)

    @server.tool
    def start_metrics(target: str) -> str:
        """Start one bounded FPGA metrics job with a saved inspection receipt."""
        return call("metrics-start", target=target)

    @server.tool
    def status_metrics(job_id: str) -> str:
        """Read durable status for one selected FPGA metrics job."""
        return call("metrics-status", job_id=job_id)

    @server.tool
    def result_metrics(job_id: str) -> str:
        """Read normalized FPGA metrics with pinned raw evidence."""
        return call("metrics-result", job_id=job_id)

    @server.tool
    def repair_metrics(job_id: str) -> str:
        """Classify an exact FPGA metrics failure without modifying inputs."""
        return call("metrics-repair", job_id=job_id)

    @server.tool
    def classify_metrics(job_id: str) -> str:
        """Return the first attributed FPGA metrics failure and owner."""
        return call("metrics-classify", job_id=job_id)

    @server.tool
    def propose_metrics(job_id: str) -> str:
        """Return a bounded review-only FPGA metrics repair proposal."""
        return call("metrics-propose", job_id=job_id)

    @server.tool
    def replay_metrics(job_id: str, target: str,
                       candidate_catalog: str | None = None) -> str:
        """Start a separately catalogued and reviewed FPGA metrics candidate."""
        return call("metrics-replay", job_id=job_id, target=target,
                    candidate_catalog=candidate_catalog)

    @server.tool
    def inspect_fpga_hardware(target: str) -> str:
        """Inspect selected board sources, target, and Wrapper evidence without building."""
        return call("hardware-inspect", target=target)

    @server.tool
    def plan_fpga_hardware(target: str) -> str:
        """Return the exact selected hardware plan when its evidence is admitted."""
        return call("hardware-plan", target=target)

    @server.tool
    def build_fpga_hardware(target: str) -> str:
        """Start a bounded board-level build through the shared Perf runner."""
        return call("hardware-start", target=target)

    @server.tool
    def status_fpga_hardware(job_id: str) -> str:
        """Read durable status for one selected board-level build."""
        return call("hardware-status", job_id=job_id)

    @server.tool
    def result_fpga_hardware(job_id: str) -> str:
        """Read the pinned bitstream result or the exact incomplete stage."""
        return call("hardware-result", job_id=job_id)

    @server.tool
    def classify_fpga_hardware(job_id: str) -> str:
        """Classify a pinned terminal hardware build and name its owner."""
        return call("hardware-classify", job_id=job_id)

    @server.tool
    def propose_fpga_hardware(job_id: str) -> str:
        """Read a candidate-only hardware repair proposal, if one is supported."""
        return call("hardware-propose", job_id=job_id)

    @server.tool
    def replay_fpga_hardware(job_id: str, target: str,
                             candidate_catalog: str | None = None) -> str:
        """Start a reviewed single-axis candidate in new disposable scratch."""
        return call("hardware-replay", job_id=job_id, target=target,
                    candidate_catalog=candidate_catalog)

    return server


def main(argv: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(description="Optional Perf MCP stdio server")
    parser.add_argument("--catalog", required=True)
    args = parser.parse_args(argv)
    create_server(catalog=args.catalog).run(transport="stdio")


if __name__ == "__main__":
    main()
