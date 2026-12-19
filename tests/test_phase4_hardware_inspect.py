"""Fail-closed controls for the selected board inspection contract."""

from __future__ import annotations

import hashlib
import json
import tempfile
import unittest
from pathlib import Path

from core.phase1_service import Phase1ServiceError
from core.phase4_hardware_inspect import _pinned, _wrapper_admission


class HardwareInspectionBoundaryTest(unittest.TestCase):
    def test_wrapper_report_is_required_and_counterfeit_is_rejected(self) -> None:
        self.assertEqual(
            _wrapper_admission({}, {}), ("missing_wrapper_integration_report", None))
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "report.json"
            raw = json.dumps({"kind": "processorci-wrapper-integration"}).encode()
            path.write_bytes(raw)
            record = {"wrapper_integration_report": str(path),
                      "wrapper_integration_report_sha256": hashlib.sha256(raw).hexdigest()}
            with self.assertRaisesRegex(Phase1ServiceError,
                                        "invalid_wrapper_integration_report"):
                _wrapper_admission(record, {})

    def test_pinned_evidence_rejects_changed_bytes_and_symlinks(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            path = root / "source.sv"
            path.write_bytes(b"original")
            digest = hashlib.sha256(b"original").hexdigest()
            self.assertEqual(_pinned(path, digest, "source"), b"original")
            path.write_bytes(b"changed")
            with self.assertRaisesRegex(Phase1ServiceError,
                                        "changed_hardware_evidence"):
                _pinned(path, digest, "source")
            alias = root / "alias.sv"
            alias.symlink_to(path)
            with self.assertRaisesRegex(Phase1ServiceError,
                                        "missing_hardware_evidence"):
                _pinned(alias, hashlib.sha256(b"changed").hexdigest(), "source")


if __name__ == "__main__":
    unittest.main()
