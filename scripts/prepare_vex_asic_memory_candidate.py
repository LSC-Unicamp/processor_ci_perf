"""Prepare one source-pinned VexRiscv ASIC memory replay catalog.

The failed job and original catalog remain untouched. This only selects an
increased ORFS memory cap; it does not claim physical ASIC qualification.
"""

from __future__ import annotations

import argparse
import hashlib
import json
from copy import deepcopy
from pathlib import Path

from core.backends.asic.repair import classify_asic_failure
from scripts.asic_corpus_memory import select_memory_profile

REVIEW = Path(__file__).resolve().parents[1] / "profiles/asic/vexriscv_url_memory_review.json"
KEY = "asic:asap7-orfs"


def _sha(raw: bytes) -> str:
    return hashlib.sha256(raw).hexdigest()


def prepare(failed_job: Path, catalog_path: Path, output: Path) -> dict:
    if output.resolve() == catalog_path.resolve():
        raise ValueError("candidate_must_use_new_path")
    review_raw = REVIEW.read_bytes()
    review = json.loads(review_raw)
    plan = json.loads((failed_job / "plan.json").read_text())
    receipt = json.loads((failed_job / "receipt.json").read_text())
    stdout = (failed_job / "results/stdout.log").read_bytes()
    stderr = (failed_job / "results/stderr.log").read_bytes()
    if (review["kind"] != "perf-asic-memory-review"
            or review["scope"] != "exploratory_synthesis_only"
            or failed_job.name != review["failed_job_id"]
            or plan["plan_digest"] != review["failed_plan_digest"]
            or _sha(stdout) != review["failed_stdout_sha256"]
            or receipt["exit_code"] == 0):
        raise ValueError("failed_memory_evidence_changed")
    diagnosis = classify_asic_failure(
        plan_digest=plan["plan_digest"], input_digest=plan["neutral_digest"],
        argv=plan["argv"], last_stage=receipt["last_stage"],
        stdout=stdout, stderr=stderr, execution_status="failed")
    if diagnosis["code"] != "memory_size_limit":
        raise ValueError("not_memory_size_limit")
    catalog = json.loads(catalog_path.read_text())
    if (catalog.get("kind") != "perf-phase1-catalog"
            or catalog.get("schema_version") != "1.0.0"
            or KEY not in catalog.get("selections", {})):
        raise ValueError("wrong_catalog")
    candidate = deepcopy(catalog)
    selection = candidate["selections"][KEY]
    config_path = Path(selection["config"])
    source_root = Path(selection["source_root"])
    config_raw = config_path.read_bytes()
    config = json.loads(config_raw)
    source = source_root / "VexRiscv.v"
    if (_sha(config_raw) != review["config_sha256"]
            or config.get("config_key") != review["config_key"]
            or config.get("source_revision") != review["source_revision"]
            or source.is_symlink() or _sha(source.read_bytes()) != review["source_sha256"]):
        raise ValueError("source_or_config_changed")
    row = {"config_key": review["config_key"],
           "config_sha256": review["config_sha256"],
           "source_revision": review["source_revision"], "top_module": review["top"]}
    policy = select_memory_profile(row, config, source_root, ["VexRiscv.v"])
    if (int(policy["synth_memory_max_bits"]) != review["synth_memory_max_bits"]
            or policy["largest_memory_bits"] != review["largest_memory_bits"]
            or policy["total_memory_bits"] != review["total_memory_bits"]):
        raise ValueError("memory_policy_changed")
    argv = selection["argv"]
    marker = "CLK_PORT=clk"
    if (argv.count(marker) != 1 or any("SYNTH_MEMORY_MAX_BITS" in x for x in argv)
            or [item.replace("{scratch}", plan["cwd"])
                .replace("{results}", plan["results_dir"]) for item in argv] != plan["argv"]
            or plan["input_receipt"]["profile_sha256"] != _sha(Path(selection["target_profile"]).read_bytes())):
        raise ValueError("target_command_changed")
    insert = argv.index(marker) + 1
    argv[insert:insert] = ["--env", f"SYNTH_MEMORY_MAX_BITS={review['synth_memory_max_bits']}"]
    selection["memory_profile_digest"] = _sha(review_raw)
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(json.dumps(candidate, indent=2, sort_keys=True) + "\n")
    return {"catalog_path": str(output), "memory_profile_digest": selection["memory_profile_digest"],
            "synth_memory_max_bits": review["synth_memory_max_bits"],
            "source_sha256": review["source_sha256"], "failed_job_id": review["failed_job_id"]}


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--failed-job", type=Path, required=True)
    parser.add_argument("--catalog", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    print(json.dumps(prepare(args.failed_job, args.catalog, args.output), sort_keys=True))


if __name__ == "__main__":
    main()
