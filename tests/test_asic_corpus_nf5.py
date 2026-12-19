"""Fail-closed checks for the exact NF5 frontend input profile."""

import hashlib
import json
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
import asic_corpus_nf5 as nf5  # noqa: E402


class Nf5InputProfileTest(unittest.TestCase):
    def test_external_interface_selects_only_pinned_core(self):
        with tempfile.TemporaryDirectory() as directory:
            source = Path(directory)
            core = source / "src/top/Core.v"
            core.parent.mkdir(parents=True)
            core.write_bytes(b"`ifdef SIMULATION\n" + b"\n".join(
                (*nf5.EXTERNAL_MEMORY_PORTS, *nf5.EXTERNAL_MEMORY_BINDINGS)
            ) + b"\n`endif\n`ifdef SIMULATION\n`endif\n")
            selected = {"profile_status": "selected", "include_dirs": ["iverilog-project"],
                        "defines": [], "slang_args": list(nf5.SLANG_ARGS), "image_staging": []}
            with patch.object(nf5, "select_nf5_frontend_profile", return_value=selected), \
                    patch.object(nf5, "CORE_SHA256", hashlib.sha256(core.read_bytes()).hexdigest()):
                chosen = nf5.select_nf5_external_memory_profile({}, {}, source, [])
                self.assertEqual(chosen["profile_status"], "selected")
                self.assertEqual(chosen["defines"], ["SIMULATION"])
                self.assertEqual(chosen["slang_args"], ["--single-unit"])
                self.assertEqual(chosen["external_memory_interface"]["synth_memory_max_bits"], 8192)
                core.write_bytes(core.read_bytes().replace(b"Fetch_NextPC", b"bad_address"))
                rejected = nf5.select_nf5_external_memory_profile({}, {}, source, [])
                self.assertEqual(rejected["profile_status"], "unsupported")

    def test_exact_source_loop_is_selected_and_mutations_reject(self):
        with tempfile.TemporaryDirectory() as directory:
            source = Path(directory)
            dcache = source / "src/memAccess/Dcache.v"
            dcache.parent.mkdir(parents=True)
            dcache.write_bytes(b"reg [31:0] data [0:9215];\n"
                               b"for(i = 0 ; i < 9216 ;i = i + 1) data[i] <= 0;\n")
            ordered = []
            for index in range(28):
                path = source / f"src/other{index}.v"
                path.write_bytes(f"module m{index}; endmodule\n".encode())
                ordered.append({"path": str(path.relative_to(source)),
                                "sha256": hashlib.sha256(path.read_bytes()).hexdigest()})
            ordered.append({"path": "src/memAccess/Dcache.v",
                            "sha256": hashlib.sha256(dcache.read_bytes()).hexdigest()})
            digest = hashlib.sha256(json.dumps(
                ordered, sort_keys=True, separators=(",", ":")
            ).encode()).hexdigest()
            row = {"config_key": "NF5", "config_sha256": "a" * 64,
                   "source_revision": "b" * 40, "top_module": "Core"}
            config = {"name": "NF5", "top_module": "Core",
                      "language_version": "1800-2017",
                      "include_dirs": ["iverilog-project"], "extra_flags": []}
            with patch.object(nf5, "CONFIG_SHA256", row["config_sha256"]), \
                    patch.object(nf5, "SOURCE_REVISION", row["source_revision"]), \
                    patch.object(nf5, "ORDERED_SOURCE_SHA256", digest), \
                    patch.object(nf5, "DCACHE_SHA256", ordered[-1]["sha256"]):
                chosen = nf5.select_nf5_frontend_profile(row, config, source, ordered)
                self.assertEqual(chosen["profile_status"], "selected")
                self.assertEqual(chosen["slang_args"],
                                 ["--single-unit", "--unroll-limit=10000"])
                self.assertEqual(chosen["defines"], [])
                self.assertEqual(chosen["image_staging"], [])
                changed_config = {**config, "defines": ["SIMULATION"]}
                self.assertEqual(nf5.select_nf5_frontend_profile(
                    row, changed_config, source, ordered
                )["profile_status"], "unsupported")
                changed_row = {**row, "source_revision": "c" * 40}
                self.assertEqual(nf5.select_nf5_frontend_profile(
                    changed_row, config, source, ordered
                )["profile_status"], "unsupported")
                dcache.write_bytes(dcache.read_bytes().replace(b"9216", b"8192"))
                rejected = nf5.select_nf5_frontend_profile(row, config, source, ordered)
                self.assertEqual(rejected["reason"], "pinned_nf5_source_drift")


if __name__ == "__main__":
    unittest.main()
