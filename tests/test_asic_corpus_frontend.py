"""Fail-closed checks for the finite ASIC frontend selector."""

import hashlib
import json
import sys
import unittest
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
from asic_corpus_frontend import _PINNED, select_frontend_profile  # noqa: E402


class FrontendSelectorTest(unittest.TestCase):
    def test_selected_profile_requires_exact_inputs_and_authored_flags(self):
        ordered = [{"path": "rtl/core.sv", "sha256": "a" * 64}]
        digest = hashlib.sha256(json.dumps(
            ordered, sort_keys=True, separators=(",", ":")
        ).encode()).hexdigest()
        row = {"config_key": "fixture", "config_sha256": "b" * 64,
               "source_revision": "c" * 40, "top_module": "core"}
        config = {"name": "fixture", "top_module": "core",
                  "synth_slang_args": ["--single-unit"], "include_dirs": ["rtl"]}
        pinned = ("b" * 64, "c" * 40, digest, "selected",
                  ("--single-unit",), "authored_compilation_unit")
        with patch.dict(_PINNED, {"fixture": pinned}):
            selected = select_frontend_profile(row, config, Path("source"),
                                               ordered, Path("output"))
            self.assertEqual(selected["profile_status"], "selected")
            self.assertEqual(selected["slang_args"], ["--single-unit"])
            self.assertEqual(selected["include_dirs"], ["rtl"])
            self.assertEqual(selected["image_staging"], [])

            cases = [
                ({**row, "config_sha256": "0" * 64}, config, ordered),
                (row, {**config, "top_module": "other"}, ordered),
                (row, {**config, "synth_slang_args": []}, ordered),
                (row, config, [{**ordered[0], "sha256": "0" * 64}]),
                (row, config, [{**ordered[0], "extra": "unreviewed"}]),
            ]
            for changed_row, changed_config, changed_ordered in cases:
                with self.subTest(changed_row=changed_row,
                                  changed_config=changed_config,
                                  changed_ordered=changed_ordered):
                    result = select_frontend_profile(
                        changed_row, changed_config, Path("source"),
                        changed_ordered, Path("output")
                    )
                    self.assertEqual(result["profile_status"], "unsupported")
                    self.assertEqual(result["slang_args"], [])

    def test_unreviewed_key_is_unsupported(self):
        result = select_frontend_profile(
            {"config_key": "unknown"}, {}, Path("source"), [], Path("output")
        )
        self.assertEqual(result["profile_status"], "unsupported")
        self.assertEqual(result["reason"], "unreviewed_asic_frontend_profile")

    def test_source_backed_veer_exception_rejects_authored_override(self):
        ordered = [{"path": "design/top.sv", "sha256": "d" * 64}]
        digest = hashlib.sha256(json.dumps(
            ordered, sort_keys=True, separators=(",", ":")
        ).encode()).hexdigest()
        row = {"config_key": "Cores-VeeR-EL2", "config_sha256": "e" * 64,
               "source_revision": "f" * 40, "top_module": "el2_veer_wrapper"}
        config = {"name": "Cores-VeeR-EL2", "top_module": "el2_veer_wrapper"}
        pinned = ("e" * 64, "f" * 40, digest, "selected",
                  ("--single-unit", "--allow-toplevel-iface-ports"),
                  "source_backed_top_interface_frontend_only")
        with patch.dict(_PINNED, {"Cores-VeeR-EL2": pinned}):
            result = select_frontend_profile(
                row, config, Path("source"), ordered, Path("output")
            )
            self.assertEqual(result["profile_status"], "selected")
            self.assertEqual(result["slang_args"], list(pinned[4]))
            changed = {**config, "synth_slang_args": ["--ignore-timing"]}
            result = select_frontend_profile(
                row, changed, Path("source"), ordered, Path("output")
            )
            self.assertEqual(result["profile_status"], "unsupported")
            self.assertEqual(result["slang_args"], [])


if __name__ == "__main__":
    unittest.main()
