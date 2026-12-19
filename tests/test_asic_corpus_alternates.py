"""Local pinned-corpus checks for the two alternate ASIC input profiles."""

import json
import os
import shutil
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
from asic_corpus_alternates import (  # noqa: E402
    select_anfield_header, select_rv12_bridge,
)


class AlternateFrontendTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.corpus = Path(os.environ.get("PERF_ASIC_CORPUS_RUNS", ""))
        cls.rv_bench = Path(os.environ.get("PERF_RV_BENCH", ""))
        if (not os.environ.get("PERF_ASIC_CORPUS_RUNS")
            or not os.environ.get("PERF_RV_BENCH")
            or not cls.corpus.is_dir() or not cls.rv_bench.is_dir()):
            raise unittest.SkipTest("pinned local 30-core ASIC corpus unavailable")

    def _inputs(self, rank, key):
        receipt = json.loads((self.corpus / f"{rank:02d}-{key}" / "result.json").read_text())
        config = json.loads((self.rv_bench / "config/cores" / f"{key}.json").read_text())
        row = {"config_key": key, "config_sha256": receipt["config_sha256"],
               "source_revision": receipt["source_revision"],
               "top_module": receipt["top"]}
        return row, config, Path(receipt["source_root"]), receipt["ordered_sources"]

    def test_rv12_checked_bridge_and_config_mutation(self):
        row, config, source, ordered = self._inputs(14, "RV12")
        bridge = select_rv12_bridge(row, config, source, ordered)
        self.assertEqual(bridge["frontend"], "synlig_rtlil")
        self.assertEqual(bridge["synlig_script_sha256"],
                         "e18816754741a7717df05eda6614a693a8979820da6527e38e3f095d346750df")
        with self.assertRaises(ValueError):
            select_rv12_bridge(row, {**config, "top_module": "other"}, source, ordered)

    def test_anfield_header_and_byte_mutation(self):
        row, config, source, ordered = self._inputs(19, "Anfield")
        profile = select_anfield_header(row, config, source, ordered)
        self.assertEqual(profile["ordered_sources"][0]["path"], "vsrc/defines.v")
        self.assertEqual(len(profile["ordered_sources"]), 44)
        self.assertEqual(profile["defines"], ["SIMULATION", "PIPELINED_WISHBONE"])
        with tempfile.TemporaryDirectory() as temporary:
            copy = Path(temporary)
            for item in profile["ordered_sources"]:
                target = copy / item["path"]
                target.parent.mkdir(parents=True, exist_ok=True)
                shutil.copyfile(source / item["path"], target)
            (copy / "vsrc/defines.v").write_bytes(b"changed\n")
            with self.assertRaises(ValueError):
                select_anfield_header(row, config, copy, ordered)


if __name__ == "__main__":
    unittest.main()
