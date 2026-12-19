import hashlib
import json
import subprocess
import sys
from pathlib import Path

import pytest

from core.backends.fpga.vhdl_catalog import _accepted_source_receipt
from core.backends.fpga.vhdl_catalog import build_neorv32_published_catalog
from core.backends.fpga.metrics_service import FpgaMetricsService
from core.jobs.service import Phase1ServiceError
from scripts.phase3_vhdl_metrics_job import make_plan


def _sha(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def test_vhdl_plan_pins_ordered_sources_and_rejects_drift(tmp_path: Path) -> None:
    root = tmp_path / "core"
    root.mkdir()
    subprocess.run(["git", "init", "-q", str(root)], check=True)
    records = []
    for number in range(20):
        source = root / f"unit_{number:02}.vhd"
        source.write_text(f"-- source {number}\n")
        records.append({"path": source.name, "sha256": _sha(source),
                        "size": source.stat().st_size, "library": "neorv32"})
    subprocess.run(["git", "-C", str(root), "add", "."], check=True)
    subprocess.run(["git", "-C", str(root), "-c", "user.name=Test",
                    "-c", "user.email=test@example.invalid", "commit", "-qm", "pin"], check=True)
    revision = subprocess.check_output(["git", "-C", str(root), "rev-parse", "HEAD"], text=True).strip()
    manifest = tmp_path / "manifest.json"
    manifest.write_text(json.dumps({"kind": "phase3-neorv32-source-stage-candidate",
                                    "top": "neorv32_cpu", "standard": "08",
                                    "source_revision": revision,
                                    "ordered_sources": records}))
    tools = tmp_path / "tools"
    bin_dir = tools / "bin"
    plugin = tools / "share/yosys/plugins/ghdl.so"
    plugin.parent.mkdir(parents=True)
    bin_dir.mkdir(parents=True)
    yosys = bin_dir / "yosys"
    nextpnr = bin_dir / "nextpnr-ecp5"
    perf_main = tmp_path / "main.py"
    constraint = tmp_path / "clock.lpf"
    for path in (yosys, nextpnr, plugin, perf_main, constraint):
        path.write_text(path.name + "\n")
    kwargs = dict(
        manifest_path=manifest, source_root=root, yosys=yosys,
        yosys_sha256=_sha(yosys), plugin_sha256=_sha(plugin),
        nextpnr=nextpnr, nextpnr_sha256=_sha(nextpnr),
        python=Path(sys.executable), perf_main=perf_main,
        perf_main_sha256=_sha(perf_main), constraint=constraint,
        constraint_sha256=_sha(constraint), scratch=tmp_path / "scratch",
    )
    plan = make_plan(**kwargs)
    assert plan["ordered_sources"] == [str(root / item["path"]) for item in records]
    assert plan["conversion_argv"][1:3] == ["-m", "ghdl"]
    assert "--no-bitstream" in plan["metrics_argv"]
    receipt_path = tmp_path / "source_receipt.json"
    receipt = {"kind": "discover-perf-neorv32-fpga-source-stage-receipt",
               "status": "accepted_source_stage_only", "stage": "fpga_metrics",
               "source_revision": revision, "top": "neorv32_cpu",
               "ordered_sources": records}
    receipt_path.write_text(json.dumps(receipt))
    selected = {**kwargs, "source_receipt_path": receipt_path,
                "source_receipt_sha256": _sha(receipt_path)}
    assert make_plan(**selected)["source_receipt_sha256"] == _sha(receipt_path)
    receipt_path.write_text(json.dumps({**receipt, "ordered_sources": list(reversed(records))}))
    selected["source_receipt_sha256"] = _sha(receipt_path)
    with pytest.raises(ValueError, match="source_receipt_mismatch"):
        make_plan(**selected)
    (root / "unit_10.vhd").write_text("-- changed\n")
    with pytest.raises(ValueError, match="input_changed"):
        make_plan(**kwargs)


def test_published_source_receipt_rejects_library_drift() -> None:
    selected = [{"path": "unit.vhd", "sha256": "a" * 64,
                 "size": 12, "library": "neorv32"}]
    manifest = {"source_revision": "revision", "top": "neorv32_cpu",
                "ordered_sources": selected}
    receipt = {
        "kind": "discover-perf-neorv32-fpga-source-stage-receipt",
        "status": "accepted_source_stage_only", "stage": "fpga_metrics",
        "published_config_sha256": "9c94af894d38db97b54ca880addd4b4b2d638c81ab7f72b6926887b123a11d6c",
        "candidate_manifest_sha256": "91e0f5302e0666d41bf86800342d46b8a92274c5a6d03245a26ae152915ab007",
        "source_revision": "revision", "top": "neorv32_cpu",
        "ordered_sources": selected,
        "source_list_digest": "2e353585640bad803a8513bcc0373fc22506294249143f7e86d19ba3817ff9f3",
    }
    assert _accepted_source_receipt(receipt, manifest)
    changed = {**receipt, "ordered_sources": [{**selected[0], "library": "work"}]}
    assert not _accepted_source_receipt(changed, manifest)


def test_published_vhdl_metrics_service_inspects_exact_selected_job(tmp_path: Path) -> None:
    perf = Path(__file__).resolve().parents[1]
    repository = Path("/home/gabcro/Code/Processor_CI")
    discover = repository / "processor_ci_discover"
    source = repository / "RV-Bench/cores/neorv32"
    tools = repository / "RV-Bench/toolchain/oss-cad-suite/bin"
    if not (discover / "published/core-config/perf/v1/neorv32.json").is_file():
        pytest.skip("published Discover NEORV32 job unavailable")
    catalog = build_neorv32_published_catalog(
        perf_root=perf, discover_root=discover, source_root=source,
        state_root=tmp_path / "state", python_path=Path(sys.executable),
        yosys_bin=tools / "yosys", nextpnr_bin=tools / "nextpnr-ecp5",
        temp_root=tmp_path,
    )
    target = next(iter(catalog["selections"])).split(":", 1)[1]
    service = FpgaMetricsService(catalog)
    selected = service.plan_metrics(target)
    assert selected["inspection"]["status"] == "supported"
    assert selected["inspection"]["source_stage_receipt_sha256"] == (
        "8ee334d5afc9e4bc39664ab3a664262cbc6a2c82873b8c3bac4e9da05ba4769b")
    assert selected["inspection"]["vhdl_execution_plan"]["top"] == "neorv32_cpu"
    assert len(selected["inspection"]["ordered_rtl"]) == 20
    assert selected["inspection"]["plan_digest"] == selected["plan"]["plan_digest"]
    catalog["selections"]["fpga_metrics:" + target]["source_stage_receipt"] = (
        str(tmp_path / "wrong.json"))
    with pytest.raises(Phase1ServiceError, match="vhdl_source_receipt_changed"):
        service.inspect_metrics_job(target)
