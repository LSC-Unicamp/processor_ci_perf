"""Pinned ASIC inspect decisions without synthesis or Docker execution."""

from __future__ import annotations

import copy
import hashlib
import json
import subprocess
from pathlib import Path

from processor_ci_configuration_contracts import canonical_digest

from core.jobs.inputs import resolve_inputs
from core.jobs.runner import plan_job
from core.backends.asic.inspect import inspect_asic_job


def _sha(raw: bytes) -> str:
    return hashlib.sha256(raw).hexdigest()


class FakeProbe:
    def __init__(self, image: str, paths: dict[str, str]):
        self.image = image
        self.paths = paths

    def image_digest(self, _tag: str) -> str:
        return self.image

    def file_sha256(self, _image: str, path: str) -> str:
        return self.paths.get(path, "")

    def is_executable(self, _image: str, _path: str) -> bool:
        return True

    def liberty_time_unit(self, _image: str, _path: str) -> str:
        return "1ps"


def _fixture(root: Path):
    source = root / "source"
    source.mkdir()
    (source / "picorv32.v").write_text("module picorv32(input clk, resetn); endmodule\n")
    subprocess.run(["git", "init", "-q", str(source)], check=True)
    subprocess.run(["git", "-C", str(source), "add", "picorv32.v"], check=True)
    subprocess.run(["git", "-C", str(source), "-c", "user.name=Test", "-c",
                    "user.email=test@example.invalid", "commit", "-qm", "fixture"], check=True)
    revision = subprocess.check_output(["git", "-C", str(source), "rev-parse", "HEAD"],
                                       text=True).strip()
    config = root / "core.json"
    config.write_text(json.dumps({
        "kind": "core-config", "schema_version": "1.1.0", "config_key": "picorv32",
        "name": "picorv32", "folder": "picorv32",
        "repository": "https://example.invalid/picorv32", "source_revision": revision,
        "source_sets": {"files": ["picorv32.v"], "stages": {
            "asic": {"include": [], "exclude": []}}},
        "elaboration": {"top": "picorv32"},
    }))
    target = root / "target"
    target.mkdir()
    sdc = target / "clock.sdc"
    sdc.write_text("set clk_port $::env(CLK_PORT)\nset clk_period 10\n"
                   "create_clock [get_ports $clk_port] -period $clk_period\n")
    profile = {
        "kind": "perf-target-profile", "schema_version": "1.0.0", "stage": "asic",
        "target_id": "fixture-asap7", "platform": "asap7", "backend": "orfs",
        "frontend": {"name": "slang", "version": "fixture-1"},
        "clock": {"port": "clk", "period_ns": 0.01},
        "execution_limits": {"wall_seconds": 60, "memory_bytes": 1024**3,
                             "workers": 1},
        "assets": [{"role": "constraint", "path": "clock.sdc",
                    "sha256": _sha(sdc.read_bytes())}],
        "execution_defaults": {},
    }
    profile_path = root / "profile.json"
    profile_path.write_text(json.dumps(profile))
    inputs = resolve_inputs(config, profile_path, "asic", source_root=source,
                            target_root=target)
    filelist_sha = _sha(b"/source/picorv32.v\n")
    archive = {"kind": "phase0-selected-picorv32-asic-final-job-receipt",
               "selection": {"stage": "asic", "source_revision": revision,
                             "top": "picorv32", "parameters": {}, "defines": [],
                             "include_dirs": [], "vhdl_libraries": {},
                             "ordered_rtl": [{"path": "picorv32.v",
                                              "sha256": _sha((source / "picorv32.v").read_bytes())}]},
               "derived": {"filelist": {"sha256": filelist_sha}}}
    archive_path = root / "archive.json"
    archive_path.write_text(json.dumps(archive))
    image = "sha256:" + "a" * 64
    paths = {"/opt/yosys": "1" * 64, "/opt/config.mk": "2" * 64,
             "/opt/lib.lib.gz": "3" * 64}
    manifest = {"kind": "perf-asic-platform-manifest", "schema_version": "1.0.0",
                "stage": "asic", "pdk": "asap7", "backend": "orfs",
                "target_profile_digest": canonical_digest(profile),
                "runtime": {"kind": "docker-image", "tag": "fixture-image",
                            "image_digest": image},
                "tool_files": [{"role": "yosys", "path": "/opt/yosys", "sha256": paths["/opt/yosys"]}],
                "platform_files": [{"role": "config", "path": "/opt/config.mk",
                                    "sha256": paths["/opt/config.mk"]}],
                "cell_libraries": [{"role": "liberty", "path": "/opt/lib.lib.gz",
                                    "sha256": paths["/opt/lib.lib.gz"]}],
                "phase0_receipt_sha256": _sha(archive_path.read_bytes()),
                "assumptions": {"liberty_time_unit": "1ps", "corner": "BC"},
                "limits": profile["execution_limits"]}
    manifest_path = root / "manifest.json"
    manifest_path.write_text(json.dumps(manifest))
    docker = root / "docker"
    docker.write_text("#!/bin/sh\nexit 0\n")
    docker.chmod(0o700)
    script = ("set -e\nprintf '/source/picorv32.v\\n' > /work/rtl.f\n"
              "timeout 45 python /perf/main.py --flow asic --technology asap7 "
              "--top picorv32 --filelist /work/rtl.f")
    plan = plan_job(inputs, tool_path=docker,
                    argv=[str(docker), "run", "--mount",
                          f"type=bind,source={source / 'picorv32.v'},target=/source/picorv32.v",
                          "--mount", "type=bind,source={scratch},target=/work",
                          image, "bash", "-c", script],
                    environment={"CLK_PORT": "clk"}, expected_outputs=["rtl.f"],
                    state_root=root / "state")
    return inputs, plan, manifest_path, archive_path, FakeProbe(image, paths)


def _inspect(fixture):
    inputs, plan, manifest, archive, probe = fixture
    return inspect_asic_job(inputs, plan, manifest_path=manifest,
                            phase0_receipt_path=archive, probe=probe)


def test_bound_selected_clock_and_deterministic_filelist(tmp_path: Path) -> None:
    receipt = _inspect(_fixture(tmp_path))
    assert receipt["status"] == "supported"
    assert receipt["clock_binding"]["verified"] is True
    assert receipt["clock_binding"]["period_ns"] == 0.01
    assert receipt["filelist_evidence"]["postrun_verification_required"] is True
    assert receipt["ordered_rtl"][0]["path"] == "picorv32.v"


def test_unsupported_target_unbound_clock_and_wrong_final_input(tmp_path: Path) -> None:
    fixture = _fixture(tmp_path)
    inputs, plan, manifest_path, archive, probe = fixture
    manifest = json.loads(manifest_path.read_text())
    manifest["backend"] = "unimplemented"
    manifest_path.write_text(json.dumps(manifest))
    assert _inspect(fixture)["reason"] == "unsupported_pdk_or_backend"
    manifest["backend"] = "orfs"
    manifest_path.write_text(json.dumps(manifest))

    wrong_clock = copy.deepcopy(plan)
    wrong_clock["env"]["CLK_PORT"] = "ghost"
    wrong_clock["plan_digest"] = canonical_digest({k: v for k, v in wrong_clock.items()
                                                   if k != "plan_digest"})
    unbound = inspect_asic_job(inputs, wrong_clock, manifest_path=manifest_path,
                               phase0_receipt_path=archive, probe=probe)
    assert unbound["timing_status"] == "unbound_area_only"

    wrong_filelist = copy.deepcopy(plan)
    wrong_filelist["argv"][-1] = wrong_filelist["argv"][-1].replace(
        "printf '/source/picorv32.v\\n'", "printf '/source/other.v\\n'")
    wrong_filelist["plan_digest"] = canonical_digest({k: v for k, v in wrong_filelist.items()
                                                      if k != "plan_digest"})
    rejected = inspect_asic_job(inputs, wrong_filelist, manifest_path=manifest_path,
                                phase0_receipt_path=archive, probe=probe)
    assert rejected["reason"] == "unbound_final_input"
