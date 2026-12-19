"""Guard a reviewed effective job immediately before launching its final command."""

from __future__ import annotations

import subprocess
from pathlib import Path
from typing import Any, Callable, Mapping, Sequence

from core.jobs.source_receipt import capture_source_snapshot, verify_source_snapshot


class SelectedStageLaunchError(ValueError):
    pass


def capture_selected_launch(
    job: Mapping[str, Any], *, source_root: Path,
    target_assets: Mapping[str, str | Path], generated_files: Mapping[str, str | Path],
    argv: Sequence[str], cwd: Path,
) -> dict[str, Any]:
    if (not isinstance(argv, (list, tuple)) or not argv
            or any(not isinstance(x, str) or not x for x in argv)):
        raise SelectedStageLaunchError("invalid_argv")
    directory = Path(cwd).resolve(strict=True)
    if not directory.is_dir():
        raise SelectedStageLaunchError("invalid_cwd")
    return {
        "kind": "perf-selected-stage-launch",
        "schema_version": "1.0.0",
        "snapshot": capture_source_snapshot(
            job, source_root=source_root, target_assets=target_assets,
            generated_files=generated_files,
        ),
        "argv": list(argv),
        "cwd": str(directory),
    }


def run_selected_launch(
    saved: Mapping[str, Any], job: Mapping[str, Any], *, source_root: Path,
    target_assets: Mapping[str, str | Path], generated_files: Mapping[str, str | Path],
    argv: Sequence[str], cwd: Path,
    runner: Callable[..., Any] = subprocess.run,
) -> Any:
    """Rehash selected inputs, then invoke one exact argv without a shell."""
    if (not isinstance(saved, Mapping)
            or saved.get("kind") != "perf-selected-stage-launch"
            or saved.get("schema_version") != "1.0.0"
            or not isinstance(saved.get("snapshot"), Mapping)
            or not isinstance(saved.get("argv"), list)
            or not isinstance(argv, (list, tuple))):
        raise SelectedStageLaunchError("invalid_receipt")
    if list(argv) != saved.get("argv"):
        raise SelectedStageLaunchError("argv_changed")
    directory = Path(cwd).resolve(strict=True)
    if not directory.is_dir() or str(directory) != saved.get("cwd"):
        raise SelectedStageLaunchError("cwd_changed")
    verify_source_snapshot(
        saved["snapshot"], job, source_root=source_root,
        target_assets=target_assets, generated_files=generated_files,
    )
    return runner(list(argv), cwd=str(directory), check=False)
