"""Source-pinned memory limits for exploratory ASIC corpus synthesis.

The limit only allows ORFS to attempt synthesis. It does not select a real
memory macro, qualify the mapped area, or authorize a physical ASIC job.
"""

from __future__ import annotations

import hashlib
import json
from pathlib import Path
from typing import Mapping, Sequence


class MemoryProfileError(ValueError):
    """A selected source set has no reviewed ASIC memory policy."""


# The source digests are SHA-256 over compact JSON ordered [{path, sha256}]
# records. mem_json_sha256 and yosys_log_sha256 pin the first-pass ORFS
# canonicalization and inferred-memory summaries used to choose the bounds.
# e603's neutral source digest is seven core files; its accepted final ASIC job
# inserts a separately pinned target-owned standard-cell model at index five.
PROFILES = {
    "e603_hbird": {
        "config_sha256": "c9e70b6632c675b7543211b4c01cdf096f2ae030646d3d23e125c6b79192d05f",
        "config_semantic_sha256": "4688bfa0c1c3789d30935bf49ccc62f9f9a08322dd5e1a5f1625dba75ab28612",
        "source_revision": "b246aaa5343b195c0e73ab0776871a3a60b29e0d",
        "top": "e603_core_rams",
        "source_digest": "b17178705dd2c8bd1a9fed42db1b876e91c62a2a1f2d72ae772408beb6f8062d",
        "final_source_digest": "4f7cea2bd118de8f699ae00932bd60faba1ae9fbab65fdd5858438c978d4d5c2",
        "target_owned_file": "syn/techlib/library/std_lvt/verilog/std_lvt.v",
        "target_owned_sha256": "efc129d7d85dbc7985bdf55aca6303a9688137a37aba2101b5ab6c2d4b9d1d1e",
        "target_insert_index": 5,
        "largest_memory_bits": 131072,
        "total_memory_bits": 562952,
        "synth_memory_max_bits": 1048576,
        "clock_port": "core_clk_aon",
        "evidence": "docs/phase0/e603-corrected-asic-synthesis.md",
    },
    "Pequeno-Risco-5": {
        "config_sha256": "9801beeee053c4103cd3fc068933859025f7c6f197d0747639b33b3856f22b1c",
        "config_semantic_sha256": "045cc758d9bcfa7be7095731cf9e62e3c62742906684b63c8c58ec922f3ffd5a",
        "source_revision": "27b7a9561618504e1465d2707973e8efaf507f6e",
        "top": "Core",
        "source_digest": "a5febdfc8133f419c92e641bec3b5fccdd222060c8b7a722ab7d8512716981e7",
        "mem_json_sha256": "a5656867747f3e74a450d8ffa21af2b0999cc3421fd1185d32756a544b9503f6",
        "yosys_log_sha256": "d123475c5bdcae71dc093d784b8b102f40baae5b271aa7cee610e4cfec9ece64",
        "largest_memory_bits": 32768,
        "total_memory_bits": 32768,
        "synth_memory_max_bits": 65536,
    },
    "SparrowRV": {
        "config_sha256": "593fe9b54bc5ca5cc4b5d22382eeb7b89b99b84eb19c044651ad208a773899ee",
        "config_semantic_sha256": "678cccc31063fce8672da99c704dd474a99d7247d8aeca8ada827f6245b857eb",
        "source_revision": "2b74868f0e0f5ec80b7b6dbcf1d502c0e8b5dff0",
        "top": "core",
        "source_digest": "26e96b3f2fa2f7b57cf4301f63bffe5613fe1c568ade10da9bb94c954d780931",
        "mem_json_sha256": "cd5819be431d58ac86675a516d1b15d90ed85037492fd426e3c51664b88ef66f",
        "yosys_log_sha256": "e84460cde5411dd63d2990ac74ec956705b79b270de12600b367a262c9d43fd5",
        "largest_memory_bits": 262144,
        "total_memory_bits": 262144,
        "synth_memory_max_bits": 524288,
    },
    "Grande-Risco-5": {
        "config_sha256": "beef3b83dae625318915b9ff43b936732416875a6bcdec5107bf4c81ce6ca949",
        "config_semantic_sha256": "d550cb539a70d77d1c009219efff1c7030dd4ebb8d26c4046aa47a9e3e93858e",
        "source_revision": "81a6084117741fd99558be7c4d5be4d24692194d",
        "top": "Core",
        "source_digest": "63bc19dbc252d8b68f8ccdac4dead4c99218ab9997211d2b2893d487736ac807",
        "mem_json_sha256": "4a066e2b48f29f7225d2211bdff16daa6980bf88fb7a27838b4e9f576909699d",
        "yosys_log_sha256": "c6d4034c9b6edd98a22af95fe043eb270d80da4e72ce4a5e21e89b420fc422b7",
        "largest_memory_bits": 16384,
        "total_memory_bits": 17408,
        "synth_memory_max_bits": 32768,
    },
    "VexRiscv": {
        "config_sha256": "0b93b78d9e513a3dc690a4b1ab4616cf1e240725966b4d42f13a3f72b9c05ce6",
        "config_semantic_sha256": "3d275cdfb9d82ea03028ea40d9d343a54291192f005a01610fc4164a0cfbe861",
        "source_revision": "2130484fe93c04edc0f17a4991108fdef9db89b3",
        "top": "VexRiscv",
        "source_digest": "d209880516fbf2505a51da644c332dba830969fce4d761916a923cc81eba8f04",
        "mem_json_sha256": "ea4fb7eb8f8e35bd1c107956f316f3c5ca595e9d36f130c8fb8c4013a0dc6411",
        "yosys_log_sha256": "a83adb32149df80020afc17d6aee0a131290f877fd1e4e69bee35a505a7e2ef5",
        "largest_memory_bits": 32768,
        "total_memory_bits": 71168,
        "synth_memory_max_bits": 131072,
    },
    "spinalhdl_vexriscv": {
        # URL-only generated RTL at baf7dc8, independently pinned to its
        # Discover-published stage config and the failed ORFS memory summary.
        # This is a new source identity, separate from the older VexRiscv row.
        "config_sha256": "e8e0e3fb8d4987a27853dd688710e1b45c3b7877893b95b4fa494645b3af2067",
        "config_semantic_sha256": "4f44c69a9e1a6dccde322755a4a686e8a5818fd24d887c863e337f838b1d0134",
        "source_revision": "baf7dc82f855eddaf5b0a20a6802c526f127e38a",
        "top": "VexRiscv",
        "source_digest": "f570b0d77fe4e2f01b36e9b1beeaf3a4d6c5c76d20047e1fa2356fee8005c258",
        "yosys_log_sha256": "b7036a43687ed5ac43f1ca206dfe85f7174a619e0db8a0d749c00fc91bc24390",
        "largest_memory_bits": 32768,
        "total_memory_bits": 71168,
        "synth_memory_max_bits": 131072,
        "clock_port": "clk",
        "evidence": "docs/asic-url-vex-memory-review.md",
    },
    "cva6": {
        "config_sha256": "61f125a69b3eb6e236f134cbfda1a12901ecf5699e6f606731f3eb46200a6c18",
        "config_semantic_sha256": "b6f4c44d25e7becad379e6c2ece0bcfaf5494617efef685faf138fa41ce61633",
        "source_revision": "c62515de1a624d0c10a8bf4592028464dfe76b83",
        "top": "cva6_processorci",
        "source_digest": "9330833292f0dfb57fcb7de43913a2718abe3b85210344ad99ec62f9f55c2075",
        "mem_json_sha256": "1aea930dd20ad5521e826c3e78a72c34ddf89d17d394830b1059af1bcfac2c4d",
        "yosys_log_sha256": "0e2a8a80236775f17b62ddd794a8995aaec3530d2b052193662c4d37ea660de2",
        "largest_memory_bits": 10624,
        "total_memory_bits": 13224,
        "synth_memory_max_bits": 16384,
    },
    "NOEL-V": {
        "config_sha256": "69221156a25d9e99ed9a0dde77d561cee344f16330918a991348203854f503b8",
        "config_semantic_sha256": "0dc55e4f72486bfeb2c6e58aa9bff1355ab7e69d1df5ad6ccd6eb24925fbb186",
        "source_revision": "46010c63148aa63d45051a8ed76abc0ff2af3e90",
        "top": "noelvcpu",
        "source_digest": "9a58dcac50ad3b5608716ddb76e06936148d37f53a2102ec2f22ebf37ee0fb76",
        "normalized_converted_sha256": "9294f99083ad392b0755d047cd87b34450e395c7d6f4f17f729db02bbd2684ae",
        "conversion_profile_digest": "9bea67f4233bb4d8285335a97a403cb578ccfeb17841377df61cdd5fb4d8b440",
        "mem_json_sha256": "30d6b38dd874d57c2051770cc5040f23c4b6b7ab41f4bfaf8defaedd6ef3c10b",
        "yosys_log_sha256": "6e3be6b913ed0f1c180e8aa13afef5c113dfb112bb05511f5041fe5ee7be6290",
        "largest_memory_bits": 16384,
        "total_memory_bits": 364353,
        "synth_memory_max_bits": 524288,
    },
    "ReonV": {
        "config_sha256": "360cedb5391f93b418086d41ade62db78dbb0016c1d00044a32178a10ab13652",
        "config_semantic_sha256": "09997742a5a48311af507f037af0077c7ca4e4a9c44928c1cf025343f8e2c253",
        "source_revision": "c529828eae1b134a5f8d462a8c73644e5e63eaef",
        "top": "leon3x",
        "source_digest": "0aae6cf1bd21d15a07c7f927277ba491af54419464e83ff2ebc68f9c151b384e",
        "normalized_converted_sha256": "5ce61aca03f6d476a60c9d6f11299c49f5435fd4a2ee7e0f5c5c690cbf74733f",
        "conversion_profile_digest": "0db288c3750c74e2f098ad4d598938ad17725303890f721506f8e3dbb11a7996",
        "mem_json_sha256": "d41a6a63db718687956688080ef4230143a29f9057cf6ff6090d7241ee237d81",
        "yosys_log_sha256": "31ee38753244f430054e218a5999f6ee8943b544d4061a6d6caaa01606fd89d5",
        "largest_memory_bits": 4352,
        "total_memory_bits": 4352,
        "synth_memory_max_bits": 8192,
    },
}


def select_memory_profile(row: Mapping, config: Mapping, source: Path,
                          ordered_sources: Sequence[str], *,
                          converted_source: Path | None = None) -> dict:
    """Return one exact synthesis-only limit or reject source/profile drift.

    ``ordered_sources`` is the list of relative paths emitted to the final
    ORFS filelist, in order. All bytes are rehashed at the point of selection.
    """
    key = row.get("config_key")
    expected = PROFILES.get(key)
    if expected is None:
        raise MemoryProfileError("no_reviewed_memory_profile")
    config_top = (config.get("elaboration", {}).get("top")
                  if config.get("kind") == "core-config" else config.get("top_module"))
    if (row.get("config_sha256") != expected["config_sha256"]
            or row.get("source_revision") != expected["source_revision"]
            or row.get("top_module") != expected["top"]
            or config_top != expected["top"]):
        raise MemoryProfileError("memory_profile_identity_drift")
    config_digest = hashlib.sha256(json.dumps(config, sort_keys=True,
                                               separators=(",", ":")).encode()).hexdigest()
    if config_digest != expected["config_semantic_sha256"]:
        raise MemoryProfileError("memory_config_semantic_drift")
    if (not ordered_sources or len(ordered_sources) != len(set(ordered_sources))
            or any(not isinstance(name, str) or Path(name).is_absolute()
                   or ".." in Path(name).parts for name in ordered_sources)):
        raise MemoryProfileError("invalid_memory_source_list")
    entries = []
    for name in ordered_sources:
        path = source / name
        if not path.is_file() or path.is_symlink():
            raise MemoryProfileError("missing_or_linked_memory_source")
        entries.append({"path": name,
                        "sha256": hashlib.sha256(path.read_bytes()).hexdigest()})
    digest = hashlib.sha256(json.dumps(entries, sort_keys=True,
                                       separators=(",", ":")).encode()).hexdigest()
    if digest != expected["source_digest"]:
        raise MemoryProfileError("memory_source_digest_drift")
    normalized_sha = expected.get("normalized_converted_sha256")
    converted_sha = None
    if normalized_sha:
        if (converted_source is None or not converted_source.is_file()
                or converted_source.is_symlink()):
            raise MemoryProfileError("converted_verilog_missing_or_linked")
        raw_bytes = converted_source.read_bytes()
        converted_sha = hashlib.sha256(raw_bytes).hexdigest()
        normalized = raw_bytes.replace(str(source).encode(), b"<SOURCE_ROOT>")
        if hashlib.sha256(normalized).hexdigest() != normalized_sha:
            raise MemoryProfileError("converted_verilog_drift")
    final_sources = list(ordered_sources)
    target_owned_files = []
    if key == "e603_hbird":
        target = expected["target_owned_file"]
        target_path = source / target
        if not target_path.is_file() or target_path.is_symlink():
            raise MemoryProfileError("e603_target_library_missing")
        target_sha = hashlib.sha256(target_path.read_bytes()).hexdigest()
        if target_sha != expected["target_owned_sha256"]:
            raise MemoryProfileError("e603_target_library_drift")
        final_sources.insert(expected["target_insert_index"], target)
        target_owned_files = [{"path": target, "sha256": target_sha,
                               "insert_index": expected["target_insert_index"]}]
        final_entries = [{"path": name,
                          "sha256": target_sha if name == target else
                          entries[ordered_sources.index(name)]["sha256"]}
                         for name in final_sources]
        final_digest = hashlib.sha256(json.dumps(final_entries, sort_keys=True,
                                                  separators=(",", ":")).encode()).hexdigest()
        if final_digest != expected["final_source_digest"]:
            raise MemoryProfileError("e603_final_target_filelist_drift")
    else:
        final_digest = digest
    limit = expected["synth_memory_max_bits"]
    if not (expected["largest_memory_bits"] < limit
            and expected["total_memory_bits"] < limit):
        raise MemoryProfileError("invalid_memory_limit")
    return {"synth_memory_max_bits": str(limit),
            "source_digest": digest,
            "final_source_digest": final_digest,
            "final_ordered_sources": final_sources,
            "target_owned_files": target_owned_files,
            "largest_memory_bits": expected["largest_memory_bits"],
            "total_memory_bits": expected["total_memory_bits"],
            "evidence": expected.get("evidence", "first_pass_orfs_mem_json_and_yosys_log"),
            "mem_json_sha256": expected.get("mem_json_sha256"),
            "yosys_log_sha256": expected.get("yosys_log_sha256"),
            "clock_port": expected.get("clock_port"),
            "converted_verilog_sha256": converted_sha,
            "normalized_converted_sha256": normalized_sha,
            "conversion_profile_digest": expected.get("conversion_profile_digest"),
            "scope": "source_pinned_exploratory_synthesis_only"}
