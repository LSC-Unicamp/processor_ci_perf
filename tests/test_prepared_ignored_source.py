"""Reviewed new ignored file must participate in prepared-source identity."""

from __future__ import annotations

import hashlib
import os
import subprocess
import tempfile
from pathlib import Path

import pytest

from core.config_stage_baseline import BaselineError, _check_revision


def _git(root: Path, *args: str, env: dict[str, str] | None = None) -> bytes:
    return subprocess.check_output(["git", "-C", str(root), *args], env=env)


def test_ignored_new_rom_is_pinned_without_changing_checkout_index(tmp_path: Path) -> None:
    root = tmp_path / "source"
    root.mkdir()
    _git(root, "init", "-q")
    (root / ".gitignore").write_text("rom.txt\n")
    (root / "top.v").write_text("module top; endmodule\n")
    _git(root, "add", ".gitignore", "top.v")
    _git(root, "-c", "user.name=Test", "-c", "user.email=test@example.invalid",
         "commit", "-qm", "base")
    head = _git(root, "rev-parse", "HEAD").decode().strip()
    (root / "top.v").write_text("module top(input clk); endmodule\n")
    (root / "rom.txt").write_text("1234\n")
    with tempfile.TemporaryDirectory() as temporary:
        env = dict(os.environ, GIT_INDEX_FILE=str(Path(temporary) / "index"))
        _git(root, "read-tree", "HEAD", env=env)
        _git(root, "add", "-N", "-f", "--", "rom.txt", env=env)
        diff = _git(root, "diff", "--binary", "HEAD", env=env)
    sha = lambda name: hashlib.sha256((root / name).read_bytes()).hexdigest()
    pin = {"kind": "reviewed_external_patch", "review_status": "approved",
           "base_revision": head, "diff": diff.decode(),
           "diff_sha256": hashlib.sha256(diff).hexdigest(),
           "selected_source_sha256": {"top.v": sha("top.v"), "rom.txt": sha("rom.txt")},
           "after_sha256": {"top.v": sha("top.v"), "rom.txt": sha("rom.txt")},
           "touched_paths": ["rom.txt", "top.v"]}
    index = root / _git(root, "rev-parse", "--git-path", "index").decode().strip()
    prior_index = index.read_bytes()
    _check_revision(root, head, pin)
    assert index.read_bytes() == prior_index
    (root / "rom.txt").write_text("1235\n")
    with pytest.raises(BaselineError, match="prepared_source_changed"):
        _check_revision(root, head, pin)
    (root / "rom.txt").write_text("1234\n")
    (root / ".git" / "info" / "exclude").write_text("extra.tmp\n")
    (root / "extra.tmp").write_text("unreviewed\n")
    _check_revision(root, head, pin)  # Unselected build artifact remains compatible.
    selected_extra = {**pin, "consumed_headers": ["extra.tmp"]}
    with pytest.raises(BaselineError, match="prepared_source_incomplete"):
        _check_revision(root, head, selected_extra)
    _git(root, "add", "-f", "--", "extra.tmp")
    _check_revision(root, head, pin)  # Unselected staged new file is also compatible.
    pinned_extra = {**pin, "selected_source_sha256": {
        **pin["selected_source_sha256"], "extra.tmp": sha("extra.tmp")}}
    with pytest.raises(BaselineError, match="prepared_source_incomplete"):
        _check_revision(root, head, pinned_extra)


def test_published_riscv_fpga_patch_and_mutated_rom(tmp_path: Path) -> None:
    import json

    config = Path("/home/gabcro/Code/Processor_CI/processor_ci_discover/published/core-config/perf/v1/riscv_fpga.json")
    upstream = Path("/home/gabcro/Code/Processor_CI/RV-Bench/cores/riscv_fpga")
    if not config.is_file() or not (upstream / ".git").exists():
        pytest.skip("published local riscv_fpga source is absent")
    source = tmp_path / "riscv_fpga"
    subprocess.run(["git", "clone", "--quiet", "--local", "--no-hardlinks",
                    str(upstream), str(source)], check=True)
    raw = json.loads(config.read_text())
    pin = raw["preparation"]["reviewed_patches"][0]
    subprocess.run(["git", "-C", str(source), "apply", "--binary", "-"],
                   input=pin["diff"].encode(), check=True)
    index = source / ".git" / "index"
    before = hashlib.sha256(index.read_bytes()).hexdigest()
    _check_revision(source, raw["source_revision"], pin)
    assert hashlib.sha256(index.read_bytes()).hexdigest() == before
    with (source / "rom.txt").open("ab") as stream:
        stream.write(b"0\n")
    with pytest.raises(BaselineError, match="prepared_source_changed"):
        _check_revision(source, raw["source_revision"], pin)
