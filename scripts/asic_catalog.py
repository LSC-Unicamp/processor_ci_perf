"""Recreate the selected Pico ASIC service catalog from its pinned Phase 1 plan.

The generated catalog is host-local: paths refer to the already prepared
Discover, RV-Bench and Perf checkouts. No synthesis or Docker command runs.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
from pathlib import Path

if __package__ in (None, ""):
    import sys

    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))


from core.jobs.service import Phase1Service


PINNED_PLAN_DIGEST = "c5d0c33ab54a923c588268b3f678f77ed6612c387ace24b266351d2e0786e0e6"
PINNED_JOB_ID = "29673318a9e241e4c311abd1f269f235c6bec8f9c766c19ee8d80990e8150eed"
PINNED_PROFILE_SHA256 = "018f28214d9b3d8c89085b0107790ac770d2c40600f38fd2ae657a7d9d320342"
PINNED_MANIFEST_SHA256 = "fa90b47e2b80129e1821046b5a0bcf008a23acf6a963f02310325ef98a1dab0b"
PINNED_PHASE0_SHA256 = "a13febac2fc5390d049b7f216bcfba7cfbbdc13c07537a5a1242344a386a277a"


def _sha(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def selected_catalog(plan_path: Path, repository: Path) -> dict:
    """Return one catalog only when it reconstructs the exact selected plan."""
    plan = json.loads(plan_path.read_text(encoding="utf-8"))
    inputs = plan["input_receipt"]
    profile = Path(inputs["profile_path"])
    if (plan.get("plan_digest") != PINNED_PLAN_DIGEST
            or plan.get("job_id") != PINNED_JOB_ID
            or plan.get("stage") != "asic"
            or plan.get("neutral_digest") != inputs.get("effective_job_digest")
            or inputs.get("target_profile", {}).get("target_id") != "asap7-orfs-picorv32"
            or inputs.get("catalog_path") is not None
            or _sha(profile) != PINNED_PROFILE_SHA256
            or _sha(repository / "profiles/asic/picorv32_asap7.json") != PINNED_PROFILE_SHA256):
        raise ValueError("selected Pico ASIC plan or target profile changed")
    argv = [token.replace(plan["cwd"], "{scratch}")
            .replace(plan["results_dir"], "{results}") for token in plan["argv"]]
    if not any("{scratch}" in token for token in argv):
        raise ValueError("selected command has no isolated scratch mount")
    manifest = repository / "profiles/asic/picorv32_asap7_manifest.json"
    phase0 = repository / "docs/phase0/artifacts/picorv32_asic_highmem_receipt.json"
    for path, digest in ((manifest, PINNED_MANIFEST_SHA256),
                         (phase0, PINNED_PHASE0_SHA256)):
        if not path.is_file() or path.is_symlink() or _sha(path) != digest:
            raise ValueError(f"missing pinned evidence: {path}")
    record = {
        "config": inputs["config_path"],
        "target_profile": str(profile),
        "source_root": inputs["source_root"],
        "target_root": inputs["target_root"],
        "tool_path": plan["frontend"]["path"],
        "argv": argv,
        "environment": plan["env"],
        "expected_outputs": plan["expected_outputs"],
        "expected_metrics": plan["expected_metrics"],
        "generated_files": inputs["generated_files"],
        "asic_manifest": str(manifest),
        "asic_manifest_sha256": PINNED_MANIFEST_SHA256,
        "phase0_receipt": str(phase0),
        "phase0_receipt_sha256": PINNED_PHASE0_SHA256,
    }
    catalog = {
        "kind": "perf-phase1-catalog", "schema_version": "1.0.0",
        "state_root": plan["state_root"],
        "selections": {"asic:asap7-orfs-picorv32": record},
    }
    rebuilt = Phase1Service(catalog).plan_job("asic", "asap7-orfs-picorv32")
    if rebuilt != plan:
        raise ValueError("catalog does not reconstruct the selected final plan")
    return catalog


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--plan", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    repository = Path(__file__).resolve().parents[1]
    catalog = selected_catalog(args.plan, repository)
    encoded = (json.dumps(catalog, sort_keys=True, indent=2) + "\n").encode()
    args.output.parent.mkdir(parents=True, exist_ok=True)
    temporary = args.output.with_name(f"{args.output.name}.{os.getpid()}.tmp")
    try:
        with temporary.open("xb") as stream:
            stream.write(encoded)
            stream.flush()
            os.fsync(stream.fileno())
        os.replace(temporary, args.output)
    finally:
        temporary.unlink(missing_ok=True)
    print(json.dumps({"catalog": str(args.output), "catalog_sha256": hashlib.sha256(encoded).hexdigest(),
                      "job_id": PINNED_JOB_ID, "plan_digest": PINNED_PLAN_DIGEST}, sort_keys=True))


if __name__ == "__main__":
    main()
