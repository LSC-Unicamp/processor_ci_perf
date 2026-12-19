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

    def test_exact_pico_reference_requires_wrapper_verifier(self) -> None:
        base = Path("/home/gabcro/Code/Processor_CI")
        wrapper = base / "processor_ci_wrapper"
        reference = next((wrapper / "docs/evidence/picorv32_perf").glob("reference-*.json"), None)
        if reference is None:
            self.skipTest("pinned Wrapper directed reference unavailable")
        record = {
            "wrapper_root": str(wrapper),
            "config": str(base / "processor_ci_discover/published/core-config/perf/v1/picorv32.json"),
            "wrapper_integration_reference": str(reference),
            "wrapper_integration_reference_sha256": hashlib.sha256(reference.read_bytes()).hexdigest(),
        }
        inputs = {
            "source_root": str(base / "RV-Bench/cores/picorv32"),
            "effective_job": {
                "source_list_digest": "926396509a098cdf094173e9921137da78cd8dc239085d784dbc26fcb1a60061",
            },
        }
        self.assertEqual(_wrapper_admission(record, inputs), (
            "accepted", "d3dc6d8a9bff83a8824ffd4aa5462255868e8524f8a0ff0517c71d035d9b9df7"))
        record["wrapper_integration_reference_sha256"] = "0" * 64
        with self.assertRaisesRegex(Phase1ServiceError, "unreviewed_wrapper_reference"):
            _wrapper_admission(record, inputs)


if __name__ == "__main__":
    unittest.main()
