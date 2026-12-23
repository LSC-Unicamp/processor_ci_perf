"""Run the production ASIC pre-ABC liveness gate before cell mapping."""

from __future__ import annotations

import json
import re
import subprocess
from pathlib import Path
from typing import Any

from scripts.asic_live_design import assess_live_design


_TOP = re.compile(r"[A-Za-z_][A-Za-z0-9_$]*\Z")


class LiveDesignGateError(ValueError):
    """The selected top lacks valid pre-mapping liveness evidence."""

    def __init__(self, reason: str, receipt: dict[str, Any] | None = None):
        self.reason = reason
        self.receipt = receipt
        super().__init__(reason)


def run_live_design_gate(
    *, top: str, canonical_rtlil: Path, output_dir: Path,
    yosys_executable: str = "yosys",
) -> dict[str, Any]:
    """Assess the exact canonical top with ``synth -noabc`` and save evidence.

    A successful Yosys process and a ``live`` assessment are both required.
    The caller must invoke this before ORFS's mapped ``synth`` target. The
    returned receipt is also written to ``live_design.json``; a rejection
    raises ``LiveDesignGateError`` after recording the available evidence.
    """
    canonical = Path(canonical_rtlil).absolute()
    output = Path(output_dir)
    if not isinstance(top, str) or not _TOP.fullmatch(top):
        raise LiveDesignGateError("invalid_top")
    if (not output.is_dir() or output.is_symlink()
            or not canonical.is_file() or canonical.is_symlink()):
        raise LiveDesignGateError("missing_canonical_rtlil")
    if not isinstance(yosys_executable, str) or not yosys_executable:
        raise LiveDesignGateError("invalid_yosys_executable")
    # Yosys's -p command is parsed by Yosys itself, so reject characters that
    # could change the command structure. Production private paths meet this.
    if any(character.isspace() or character in ";\"'\\" for character in str(canonical)):
        raise LiveDesignGateError("unsupported_canonical_path")
    log_path = output / "live_design.log"
    receipt_path = output / "live_design.json"
    if log_path.is_symlink() or receipt_path.is_symlink():
        raise LiveDesignGateError("invalid_gate_output")
    script = (f"read_rtlil {canonical}; synth -top {top} -noabc; "
              "check; stat")
    exit_code: int | None = None
    try:
        with log_path.open("wb") as log:
            completed = subprocess.run(
                [yosys_executable, "-p", script], cwd=output, stdout=log,
                stderr=subprocess.STDOUT, check=False,
            )
        exit_code = completed.returncode
    except OSError as exc:
        with log_path.open("ab") as log:
            log.write((f"Yosys launch failed: {exc}\n").encode())
    receipt = assess_live_design(log_path, top, canonical)
    receipt["yosys_exit_code"] = exit_code
    if exit_code != 0:
        receipt["status"] = "unsupported"
        receipt["reason"] = "yosys_failed"
    receipt_path.write_text(json.dumps(receipt, indent=2, sort_keys=True) + "\n")
    if receipt["status"] != "live":
        raise LiveDesignGateError(receipt["reason"], receipt)
    return receipt
