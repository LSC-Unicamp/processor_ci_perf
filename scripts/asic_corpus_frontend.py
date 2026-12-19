"""Exact, read-only ASIC input profiles for the audited 30-core corpus.

This selector changes no RTL or files. A selected profile only qualifies the
frontend inputs for a fresh synthesis attempt; it does not qualify synthesis,
timing, or a physical ASIC target. The caller must verify the audited config
bytes and hash every selected source before calling it.
"""

from __future__ import annotations

import hashlib
import json
from pathlib import Path


_AQUILA_IMAGE = {
    "source": "hw/ip_repo/aquila/hdl/mem/uartboot.mem",
    "destination": "uartboot.mem",
    "sha256": "f6422c03ea25ee7a35eef88d26192504f32f4006bf26d42763bcadb06de203f7",
}

_RV32IC_INCLUDE_DIRS = [
    "RTL/Control", "RTL/Global", "RTL/Registers", "RTL/ALU",
    "RTL/Other Units", "RTL/Memory", "RTL/Others", "RTL",
]


# config SHA, upstream revision, ordered prepared-source receipt SHA, status,
# exact frontend flags, diagnostic. The ordered receipt is the SHA-256 of the
# compact, sorted-key JSON list of {"path": ..., "sha256": ...} entries. It
# covers order and every prepared source byte, including reviewed patches.
_PINNED = {
    "RISCuinho": (
        "ba07b6317c5f4a4754468b7e5590960bdafeb36f8d199f4d2e2c7d48940672c3",
        "02ec99a8aae9d645face41c4d4e27f8529bf6f80",
        "e280664a93f5b92cac6cca5b19585f5f81b69c7d6728fbcc7ae164afba2fc6a4",
        "unsupported", (), "missing_program_image_and_initialization_constructs",
    ),
    "riscv_fpga": (
        "594b84f63b5525102d5f650a1ceb336ee51155862794f586cefab124ed4915fe",
        "def2d90ed133fc0c052478dcbe6663295cdf8c21",
        "63d34b1bd8c1e3f69313abd9702ef5d8f079cb1138f3482eb6a5e80fa0adf8a1",
        "unsupported", (), "assignment_construct_and_missing_rom_image",
    ),
    "Stardusten_riscv": (
        "528fd7f053cf3865b492624e3d0a53163075597d4f0f81698ad93bc29ddeb36d",
        "b2c2582497f6c46e7d2c4b6fb0e3832385c0569d",
        "6ed671751e73cd802cf84c42f7aa3d067097c509a9f7b28f7e747a71d4a37556",
        "unsupported", (), "unsupported_design_initialization",
    ),
    "PipyV": (
        "c803a898cf7847cb41bd8a4e53b335d487e04687a97252d7c74c8232fa5fa483",
        "86310b8edb70fa7bc78afa9a5007b8530a51261b",
        "e97bf71a76beb32ee421ef22e589817de3f2926d17d5baa18bb7fba44debcfb9",
        "selected", ("--std", "1364-2005", "--single-unit"),
        "authored_2005_single_unit_input_only",
    ),
    "RS5": (
        "a4d5bda026d545931339c4b33fa092c1951558b8c8ddb9835d7f51187bd12efe",
        "b2351f0e8377318f62b6298bfe55740d451cb055",
        "c84651b13554ca71d302e82b8054f20ed324716055f46ffb6b777bf6652fbe4d",
        "selected", ("--single-unit",), "config_authored_compilation_unit",
    ),
    "RV12": (
        "0d49ab5fb64ad6fb4c3c86d3e75f7aad06498ccde24ce0cd7589304f3d65494f",
        "526bd14da6f6eb0bf04460d5d50519f61bcbc84a",
        "3f4ec43434d54437f1f8bf0d1dd1f4abce398d778d81ad6085d64faab4294a36",
        "unsupported", (), "yosys_slang_internal_error_after_single_unit",
    ),
    "RV32IC-CPU": (
        "9411c1526618ac8643b1581d9b17e4f647804e8b257b6a8d2a1ae497bdd60aba",
        "39e1a0feb10108be15045ac6ecf0bda6b8a0b5b2",
        "0850cd65fb19e589cd3f3de6002433a6c1eceb06abbce5a084900a19c9b973f0",
        "selected", ("--std", "1364-2005", "--single-unit"),
        "authored_2005_single_unit_input_only",
    ),
    "Evensgn_RISC-V-CPU": (
        "bbef6cd497ea6807a89f48e1056cb00f43c5959c4181b1597677a7310ba9711f",
        "bdd2d7c9e6a8954d6eae98a0b73f4c52ce2d2bbb",
        "8a3cb864197b470d467f09acc6f5741a97eb6b9f37ede66d31f0b4aa0c413fc1",
        "unsupported", (), "mixed_blocking_and_nonblocking_in_cache",
    ),
    "NF5": (
        "303d5bc160a906c9f76b268e355a8f8a6784204d2b125032b9c9bf79caa7f629",
        "d38d19de8cd7c27edff05fd9298e482ddae2366f",
        "b55299d0848999f5f16147b1e22090907523f1b0f474ed00c9ca236148221c85",
        "unsupported", (), "dcache_reset_loop_exceeds_frontend_unroll_limit",
    ),
    "Anfield": (
        "cde8146452de29b9df6703963cd657021eb8c0b383f0551b8eea9635df5005d5",
        "81fd184e0c68f2f40647567e6f1b2a8ff2c72a7d",
        "64d2e5a43868ee2d6234431257ccded088ab30da41f02fb4a355304fdeab4c91",
        "unsupported", (), "yosys_slang_procedural_internal_error_with_pinned_header",
    ),
    "Aquila": (
        "5cfef5d34d1811590973eb966f33e1f5f099b7c6578d31c13fa822cc2dae959e",
        "2e3cdbb2f2e9b794d8eebe3278250f52ecc2acb6",
        "1c8a21bca348371f37baaf613115563f691e63c6dd79fe0ad597629b3677c982",
        "selected", ("--std", "1364-2005", "--single-unit"),
        "authored_2005_image_input_only",
    ),
    "e203_hbirdv2": (
        "55a3b21c194f564c5de871922783e0b1128e2bd052d91c9c09be4401ece67cdc",
        "9f3e34f337f5d0a1236a285871ffa2032491617a",
        "ba994484b708223a0fba8d1f8e57e741e053517a3532f01446f220ce8830bf1a",
        "selected", ("--ignore-timing",), "config_authored_timing_control",
    ),
    "Cores-VeeR-EL2": (
        "b3ae6dd5c1ff57efa31d02a8407e03823dff38c478ce1095ecd0e340fafe2018",
        "aefefae20b77fa61ba306bff36a72f42ae4cc028",
        "738cd28aef46b34bfc480d42d6328aadc0222ed3bd8b01135fc7921ae790f74a",
        "selected", ("--single-unit", "--allow-toplevel-iface-ports"),
        "source_backed_top_interface_frontend_only",
    ),
}

REVIEWED_KEYS = frozenset(_PINNED)


def select_frontend_profile(
    row: dict, config: dict, source: Path, ordered_sources: list[dict], output: Path,
) -> dict:
    """Return a pinned profile or a fail-closed, actionable unsupported result.

    ``source`` and ``output`` are caller-owned paths. Only Aquila's declared
    image is read for its exact hash. This function never writes to either
    path and never performs a source or image repair.
    """
    _ = output
    key = row.get("config_key")
    pinned = _PINNED.get(key)
    result = {
        "config_key": key,
        "profile_status": "unsupported",
        "reason": "unreviewed_asic_frontend_profile",
        "ordered_sources": ordered_sources,
        "include_dirs": config.get("include_dirs") or [],
        "defines": config.get("defines") or [],
        "slang_args": [],
        "image_staging": [],
        "pins": {},
    }
    if pinned is None:
        return result
    config_sha, revision, source_digest, status, flags, reason = pinned
    result["pins"] = {
        "config_sha256": config_sha,
        "source_revision": revision,
        "ordered_source_receipt_sha256": source_digest,
    }
    if not isinstance(ordered_sources, list) or any(
        not isinstance(item, dict) or set(item) != {"path", "sha256"}
        for item in ordered_sources
    ):
        result["reason"] = "invalid_ordered_source_receipt"
        return result
    actual_digest = hashlib.sha256(
        json.dumps(ordered_sources, sort_keys=True, separators=(",", ":")).encode()
    ).hexdigest()
    if (row.get("config_sha256") != config_sha
        or row.get("source_revision") != revision
        or config.get("name") != key
        or config.get("top_module") != row.get("top_module")
        or actual_digest != source_digest):
        result["reason"] = "pinned_asic_input_mismatch"
        return result
    result["profile_status"] = status
    result["reason"] = reason
    if status == "selected":
        # RS5 and e203 flags are authored in their audited configs. The three
        # Verilog-2005 profiles map their exact authored dialect to Slang's
        # spelling and add a source-proven single compilation unit. VeeR's
        # exact top declares two interface ports; its pinned ASIC run passed
        # canonicalization before timing out during ABC mapping.
        authored = config.get("synth_slang_args")
        if key == "Cores-VeeR-EL2":
            flags_match = authored in (None, [])
        elif key in {"PipyV", "RV32IC-CPU", "Aquila"}:
            expected_extra = (["--language", "1364-2005"]
                              if key == "RV32IC-CPU" else [])
            flags_match = (authored in (None, [])
                           and config.get("language_version") == "2005"
                           and config.get("extra_flags") == expected_extra)
        else:
            flags_match = authored == list(flags)
        if not flags_match:
            result["profile_status"] = "unsupported"
            result["reason"] = "authored_frontend_flags_mismatch"
        else:
            result["slang_args"] = list(flags)
    if key == "Aquila" and result["profile_status"] == "selected":
        expected_mapping = {_AQUILA_IMAGE["destination"]: _AQUILA_IMAGE["source"]}
        image = source / _AQUILA_IMAGE["source"]
        if config.get("synth_memory_images") != expected_mapping:
            result["profile_status"] = "unsupported"
            result["reason"] = "authored_image_mapping_mismatch"
        elif (image.is_symlink() or not image.is_file()
              or not image.resolve().is_relative_to(source.resolve())
              or hashlib.sha256(image.read_bytes()).hexdigest() != _AQUILA_IMAGE["sha256"]):
            result["profile_status"] = "unsupported"
            result["reason"] = "pinned_image_mismatch"
        else:
            result["image_staging"] = [dict(_AQUILA_IMAGE)]
        if result["profile_status"] != "selected":
            result["slang_args"] = []
    if key == "RV32IC-CPU" and result["profile_status"] == "selected":
        if config.get("include_dirs") != _RV32IC_INCLUDE_DIRS:
            result["profile_status"] = "unsupported"
            result["reason"] = "authored_include_dirs_mismatch"
            result["slang_args"] = []
        else:
            # ORFS splits VERILOG_INCLUDE_DIRS on whitespace. Verify every
            # exact source byte and the absence of textual includes before
            # dropping all unnecessary directories, including the spaced one.
            for item in ordered_sources:
                relative = item["path"]
                if not isinstance(relative, str):
                    result["reason"] = "unreviewed_include_source"
                    break
                path = source / relative
                if (path.is_symlink() or not path.is_file()
                    or not path.resolve().is_relative_to(source.resolve())):
                    result["reason"] = "unreviewed_include_source"
                    break
                content = path.read_bytes()
                if (hashlib.sha256(content).hexdigest() != item["sha256"]
                    or b"`include" in content):
                    result["reason"] = "unreviewed_include_source"
                    break
            else:
                result["include_dirs"] = []
                return result
            result["profile_status"] = "unsupported"
            result["slang_args"] = []
    return result
