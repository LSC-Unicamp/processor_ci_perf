import hashlib
import json
import subprocess
import sys
from pathlib import Path

import pytest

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
    (root / "unit_10.vhd").write_text("-- changed\n")
    with pytest.raises(ValueError, match="input_changed"):
        make_plan(**kwargs)
