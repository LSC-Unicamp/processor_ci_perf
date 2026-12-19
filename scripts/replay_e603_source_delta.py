"""Replay the pinned e603 fixed-top graph with a discovery-only cell model."""

from __future__ import annotations

import argparse
import hashlib
import json
import shutil
import tempfile
from pathlib import Path

if __package__ in (None, ""):
    import sys

    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))


from core.discovery.frontend_inputs import capture_frontend_inputs, compare_compile_inputs
from core.discovery.verilog import (
    SourceDiscoveryError,
    discover_verilog_sources,
    verify_candidate_hashes,
)


ARTIFACTS = Path(__file__).resolve().parents[1] / "docs/phase0/artifacts"


def _sha(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def replay(source_root: Path, *, yosys: Path, slang: Path) -> dict:
    spec = json.loads((ARTIFACTS / "e603_pinned_discovery_inputs.json").read_text())
    root = source_root.resolve(strict=True)
    files = spec["candidate_files"]
    model_info = spec["asic_graph_model"]
    tech = model_info["source"]
    model = ARTIFACTS / model_info["file"]
    if model.name != model_info["file"] or _sha(model) != model_info["sha256"]:
        raise SourceDiscoveryError("e603 discovery model changed")
    verify_candidate_hashes(
        source_root=root, candidate_files=files,
        expected_sha256=spec["candidate_sha256"],
    )
    for name, expected in spec["consumed_header_sha256"].items():
        if _sha(root / name) != expected:
            raise SourceDiscoveryError(f"e603 header changed: {name}")

    # Yosys cannot parse the original cell UDPs. The model supplies only the
    # interfaces of the two reachable cells for graph selection. The checked
    # ASIC frontend below compiles the unchanged original library with Slang.
    with tempfile.TemporaryDirectory(prefix="perf-e603-graph-") as temporary:
        graph_root = Path(temporary)
        for name in [*files, *spec["consumed_header_sha256"]]:
            target = graph_root / name
            target.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(root / name, target)
        shutil.copy2(model, graph_root / tech)
        asic_graph = discover_verilog_sources(
            source_root=graph_root, candidate_files=files,
            include_dirs=spec["include_dirs"], defines=spec["stages"]["asic"]["defines"],
            top=spec["top"], yosys=yosys,
        )
    fpga_eligible = spec["stages"]["fpga_metrics"]["candidate_files"]
    if fpga_eligible != [name for name in files if name != tech]:
        raise SourceDiscoveryError("e603 FPGA eligibility changed")
    fpga_graph = discover_verilog_sources(
        source_root=root, candidate_files=fpga_eligible,
        include_dirs=spec["include_dirs"],
        defines=spec["stages"]["fpga_metrics"]["defines"],
        top=spec["top"], yosys=yosys,
    )
    if asic_graph["selected_files"] != files:
        raise SourceDiscoveryError("e603 ASIC graph selection changed")
    modeled_providers = {
        name.rsplit("\\", 1)[-1]
        for name, source in asic_graph["module_providers"].items()
        if source == tech
    }
    if modeled_providers != {"LVT_MUX2_X2", "LVT_CLKGATETST_X4"}:
        raise SourceDiscoveryError("e603 modeled cell reachability changed")

    def job(frontend: str, candidates: list[str], defines: list[str]) -> dict:
        return {
            "top": spec["top"], "frontend": frontend, "rtl_files": candidates,
            "include_dirs": spec["include_dirs"],
            "tool_options": {"defines": defines},
        }

    asic = capture_frontend_inputs(
        source_root=root, job=job("slang", files, []), selected_files=files,
        yosys=yosys, slang=slang,
    )
    fpga = capture_frontend_inputs(
        source_root=root,
        job=job("yosys", fpga_eligible, ["FPGA_SOURCE"]),
        selected_files=fpga_graph["selected_files"],
        yosys=yosys, slang=slang,
    )
    for receipt in (asic, fpga):
        if receipt["consumed_header_sha256"] != spec["consumed_header_sha256"]:
            raise SourceDiscoveryError("e603 frontend header set changed")
    verify_candidate_hashes(
        source_root=root, candidate_files=files,
        expected_sha256=spec["candidate_sha256"],
    )
    return {
        "kind": "e603-model-assisted-fixed-top-delta",
        "source_revision": spec["source_revision"],
        "prepared_patch_sha256": spec["prepared_patch_sha256"],
        "top": spec["top"],
        "original_technology_sha256": spec["candidate_sha256"][tech],
        "discovery_model_sha256": model_info["sha256"],
        "asic_graph": {
            "selected_files": asic_graph["selected_files"],
            "unreachable_files": asic_graph["unreachable_files"],
            "tool_sha256": asic_graph["yosys_sha256"],
        },
        "fpga_graph": {
            "selected_files": fpga_graph["selected_files"],
            "unreachable_files": fpga_graph["unreachable_files"],
            "tool_sha256": fpga_graph["yosys_sha256"],
        },
        "asic_frontend": {
            "selected_files": asic["selected_files"],
            "source_sha256": asic["source_sha256"],
            "consumed_header_sha256": asic["consumed_header_sha256"],
            "tool_sha256": asic["tool_sha256"],
        },
        "fpga_frontend": {
            "selected_files": fpga["selected_files"],
            "source_sha256": fpga["source_sha256"],
            "consumed_header_sha256": fpga["consumed_header_sha256"],
            "tool_sha256": fpga["tool_sha256"],
        },
        "comparison": compare_compile_inputs({"asic": asic, "fpga_metrics": fpga}),
    }


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source_root", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument("--yosys", type=Path, default=Path("/opt/oss-cad-suite/bin/yosys"))
    parser.add_argument("--slang", type=Path, default=Path("/opt/oss-cad-suite/bin/slang"))
    args = parser.parse_args()
    args.output.write_text(json.dumps(replay(
        args.source_root, yosys=args.yosys, slang=args.slang,
    ), indent=2) + "\n")
