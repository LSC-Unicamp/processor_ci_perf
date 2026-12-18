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
    prefix = cli_argv or [sys.executable, "-m", "scripts.phase1_cli"]
    server = FastMCP("ProcessorCI Perf selected jobs")

    def call(operation: str, *, stage: str | None = None,
             target: str | None = None, job_id: str | None = None) -> str:
        if hashlib.sha256(Path(catalog_path).read_bytes()).hexdigest() != catalog_sha256:
            raise ValueError("selection catalog changed")
        if operation not in {"inspect", "plan", "start", "status", "result", "repair"}:
            raise ValueError("unsupported operation")
        argv = [*prefix, "--catalog", catalog_path, operation]
        if operation in {"inspect", "plan", "start"}:
            if stage not in {"asic", "fpga_metrics", "fpga_hardware"}:
                raise ValueError("unsupported stage")
            if not target or len(target) > 128:
                raise ValueError("invalid target")
            argv.extend(("--stage", stage, "--target", target))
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

    return server


def main(argv: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(description="Optional Perf MCP stdio server")
    parser.add_argument("--catalog", required=True)
    args = parser.parse_args(argv)
    create_server(catalog=args.catalog).run(transport="stdio")


if __name__ == "__main__":
    main()
