"""Stage boundary for future FPGA hardware artifact consumers."""

from __future__ import annotations

import hashlib
import re
from pathlib import Path
from typing import Any, Mapping


class HardwareArtifactError(ValueError):
    pass


def select_hardware_bitstream(result: Mapping[str, Any]) -> dict[str, str]:
    """Select one pinned hardware bitstream; reject all core metrics results."""
    if (not isinstance(result, Mapping) or result.get("kind") != "perf-job-result"
            or result.get("stage") != "fpga_hardware"
            or result.get("execution_status") != "succeeded"):
        raise HardwareArtifactError("not_qualified_hardware_result")
    raw = result.get("raw")
    artifacts = raw.get("artifacts") if isinstance(raw, Mapping) else None
    if not isinstance(artifacts, list):
        raise HardwareArtifactError("missing_hardware_artifacts")
    selected = [item for item in artifacts if isinstance(item, Mapping)
                and isinstance(item.get("path"), str)
                and item["path"].endswith(".bit")]
    if len(selected) != 1:
        raise HardwareArtifactError("ambiguous_hardware_bitstream")
    path = Path(selected[0]["path"])
    digest = selected[0].get("sha256")
    if (not path.is_absolute() or path.is_symlink() or not path.is_file()
            or not isinstance(digest, str)
            or re.fullmatch(r"[0-9a-f]{64}", digest) is None
            or hashlib.sha256(path.read_bytes()).hexdigest() != digest):
        raise HardwareArtifactError("changed_hardware_bitstream")
    return {"path": str(path), "sha256": digest}
