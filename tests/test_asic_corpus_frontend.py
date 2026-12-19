"""Fail-closed checks for the finite ASIC frontend selector."""

import hashlib
import json
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
from asic_corpus_frontend import (  # noqa: E402
    _AQUILA_IMAGE, _PINNED, _RV32IC_INCLUDE_DIRS, select_frontend_profile,
)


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

    def test_2005_profiles_require_exact_authored_dialect(self):
        flags = ("--std", "1364-2005", "--single-unit")
        with tempfile.TemporaryDirectory() as temporary:
            source = Path(temporary)
            (source / "rtl").mkdir()
            core = source / "rtl/core.v"
            core.write_bytes(b"module core; endmodule\n")
            ordered = [{"path": "rtl/core.v",
                        "sha256": hashlib.sha256(core.read_bytes()).hexdigest()}]
            digest = hashlib.sha256(json.dumps(
                ordered, sort_keys=True, separators=(",", ":")
            ).encode()).hexdigest()
            for key in ("PipyV", "RV32IC-CPU"):
                with self.subTest(key=key):
                    row = {"config_key": key, "config_sha256": "2" * 64,
                           "source_revision": "3" * 40, "top_module": "core"}
                    extra = (["--language", "1364-2005"]
                             if key == "RV32IC-CPU" else [])
                    config = {"name": key, "top_module": "core",
                              "language_version": "2005", "extra_flags": extra}
                    if key == "RV32IC-CPU":
                        config["include_dirs"] = list(_RV32IC_INCLUDE_DIRS)
                    pinned = ("2" * 64, "3" * 40, digest, "selected", flags,
                              "authored_2005_single_unit_input_only")
                    with patch.dict(_PINNED, {key: pinned}):
                        selected = select_frontend_profile(
                            row, config, source, ordered, source / "output"
                        )
                        self.assertEqual(selected["slang_args"], list(flags))
                        if key == "RV32IC-CPU":
                            self.assertEqual(selected["include_dirs"], [])
                        changed = {**config, "language_version": "1800-2017"}
                        rejected = select_frontend_profile(
                            row, changed, source, ordered, source / "output"
                        )
                        self.assertEqual(rejected["profile_status"], "unsupported")
                        if key == "RV32IC-CPU":
                            core.write_bytes(b"`include \"bad.vh\"\n")
                            rejected = select_frontend_profile(
                                row, config, source, ordered, source / "output"
                            )
                            self.assertEqual(rejected["reason"], "unreviewed_include_source")

    def test_aquila_image_requires_mapping_regular_file_and_hash(self):
        ordered = [{"path": "rtl/core.v", "sha256": "4" * 64}]
        digest = hashlib.sha256(json.dumps(
            ordered, sort_keys=True, separators=(",", ":")
        ).encode()).hexdigest()
        row = {"config_key": "Aquila", "config_sha256": "5" * 64,
               "source_revision": "6" * 40, "top_module": "aquila_top"}
        config = {"name": "Aquila", "top_module": "aquila_top",
                  "language_version": "2005", "extra_flags": [],
                  "synth_memory_images": {"uartboot.mem": "mem/uartboot.mem"}}
        image_bytes = b"01020304\n"
        image_pin = {"source": "mem/uartboot.mem", "destination": "uartboot.mem",
                     "sha256": hashlib.sha256(image_bytes).hexdigest()}
        pinned = ("5" * 64, "6" * 40, digest, "selected",
                  ("--std", "1364-2005", "--single-unit"),
                  "authored_2005_image_input_only")
        with tempfile.TemporaryDirectory() as temporary, \
                patch.dict(_PINNED, {"Aquila": pinned}), \
                patch.dict(_AQUILA_IMAGE, image_pin):
            source = Path(temporary)
            (source / "mem").mkdir()
            image = source / "mem/uartboot.mem"
            image.write_bytes(image_bytes)
            selected = select_frontend_profile(
                row, config, source, ordered, source / "output"
            )
            self.assertEqual(selected["profile_status"], "selected")
            self.assertEqual(selected["image_staging"], [image_pin])
            self.assertFalse((source / "output").exists())

            changed = {**config, "synth_memory_images": {}}
            self.assertEqual(select_frontend_profile(
                row, changed, source, ordered, source
            )["profile_status"], "unsupported")
            image.write_bytes(b"changed\n")
            self.assertEqual(select_frontend_profile(
                row, config, source, ordered, source
            )["reason"], "pinned_image_mismatch")
            image.unlink()
            target = source / "target.mem"
            target.write_bytes(image_bytes)
            image.symlink_to(target)
            self.assertEqual(select_frontend_profile(
                row, config, source, ordered, source
            )["reason"], "pinned_image_mismatch")


if __name__ == "__main__":
    unittest.main()
