"""Native-Yosys source gates and mapped-top qualification boundary."""

import hashlib
import json
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
from asic_corpus_native import _PINS, select_native_frontend_profile  # noqa: E402
from run_real_core_asic_corpus import _synth_status  # noqa: E402


class NativeCandidateTest(unittest.TestCase):
    def test_selected_files_are_exact_and_drift_fails_closed(self):
        with tempfile.TemporaryDirectory() as directory:
            source = Path(directory)
            (source / "rtl").mkdir()
            files = [source / "rtl/core.v", source / "rtl/register.v"]
            files[0].write_bytes(b"module core; endmodule\n")
            files[1].write_bytes(b"module register; endmodule\n")
            ordered = [{"path": str(path.relative_to(source)),
                        "sha256": hashlib.sha256(path.read_bytes()).hexdigest()}
                       for path in files]
            digest = hashlib.sha256(json.dumps(
                ordered, sort_keys=True, separators=(",", ":")
            ).encode()).hexdigest()
            for key, includes in (("Stardusten_riscv", []),
                                  ("Evensgn_RISC-V-CPU", ["rtl"])):
                with self.subTest(key=key):
                    row = {"config_key": key, "config_sha256": "a" * 64,
                           "source_revision": "b" * 40, "top_module": "core"}
                    config = {"name": key, "top_module": "core",
                              "language_version": "1800-2017",
                              "include_dirs": includes, "extra_flags": []}
                    pin = (row["config_sha256"], row["source_revision"], digest,
                           2, includes, "rtl/register.v", ordered[1]["sha256"])
                    with patch.dict(_PINS, {key: pin}):
                        selected = select_native_frontend_profile(
                            row, config, source, ordered
                        )
                        self.assertEqual(selected["profile_status"], "selected")
                        self.assertEqual(selected["frontend"], "native")
                        self.assertEqual(selected["native_files"],
                                         [item["path"] for item in ordered])
                        changed = {**config, "defines": ["SIMULATION"]}
                        self.assertEqual(select_native_frontend_profile(
                            row, changed, source, ordered
                        )["profile_status"], "unsupported")
                        files[1].write_bytes(b"module changed; endmodule\n")
                        rejected = select_native_frontend_profile(
                            row, config, source, ordered
                        )
                        self.assertEqual(rejected["reason"], "pinned_native_source_drift")
                        files[1].write_bytes(b"module register; endmodule\n")

    def test_zero_cell_core_is_not_completed_synthesis(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            synth, check = root / "synth_stat.txt", root / "synth_check.txt"
            check.write_text("Found and reported 0 problems.\n")
            synth.write_text("=== Core ===\n\n  2 ports\n  2 port bits\n")
            self.assertEqual(_synth_status(0, synth, check, "Core"),
                             ("empty_mapped_top", 0))
            synth.write_text("=== Core ===\n  1 cells\n=== design hierarchy ===\n"
                             "  105  12.4 cells\n")
            self.assertEqual(_synth_status(0, synth, check, "Core"),
                             ("synthesis_completed", 105))
            self.assertEqual(_synth_status(124, synth, check, "Core"),
                             ("timeout", 105))


if __name__ == "__main__":
    unittest.main()
