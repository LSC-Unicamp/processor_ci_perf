"""Pure boundaries for source-pinned exploratory ASIC memory limits."""

import hashlib
import json

import pytest

from scripts import asic_corpus_memory as memory


def _digest(value):
    return hashlib.sha256(json.dumps(value, sort_keys=True,
                                     separators=(",", ":")).encode()).hexdigest()


def _profile(tmp_path, monkeypatch, key, *, target=False):
    source = tmp_path / "source"
    source.mkdir()
    (source / "a.v").write_text("module a; endmodule\n")
    (source / "b.v").write_text("module b; endmodule\n")
    names = ["a.v", "b.v"]
    entries = [{"path": name, "sha256": hashlib.sha256(
        (source / name).read_bytes()).hexdigest()} for name in names]
    config = {"top_module": "top", "rtl_files": names}
    profile = {
        "config_sha256": "config-pin",
        "config_semantic_sha256": _digest(config),
        "source_revision": "revision-pin",
        "top": "top",
        "source_digest": _digest(entries),
        "largest_memory_bits": 4096,
        "total_memory_bits": 6144,
        "synth_memory_max_bits": 8192,
    }
    if target:
        target_path = source / "library.v"
        target_path.write_text("module library; endmodule\n")
        target_sha = hashlib.sha256(target_path.read_bytes()).hexdigest()
        profile.update(target_owned_file="library.v",
                       target_owned_sha256=target_sha,
                       target_insert_index=1,
                       final_source_digest=_digest([
                           entries[0], {"path": "library.v", "sha256": target_sha},
                           entries[1],
                       ]))
    monkeypatch.setitem(memory.PROFILES, key, profile)
    row = {"config_key": key, "config_sha256": "config-pin",
           "source_revision": "revision-pin", "top_module": "top"}
    return source, row, config, names


def test_memory_profile_rejects_unreviewed_and_changed_inputs(tmp_path, monkeypatch):
    source, row, config, names = _profile(tmp_path, monkeypatch, "sample")
    selected = memory.select_memory_profile(row, config, source, names)
    assert selected["synth_memory_max_bits"] == "8192"
    assert selected["final_ordered_sources"] == names

    with pytest.raises(memory.MemoryProfileError):
        memory.select_memory_profile(row | {"config_key": "other"}, config,
                                     source, names)
    with pytest.raises(memory.MemoryProfileError):
        memory.select_memory_profile(row, config, source, list(reversed(names)))
    with pytest.raises(memory.MemoryProfileError):
        memory.select_memory_profile(row, config | {"define": "changed"},
                                     source, names)
    (source / "a.v").write_text("module changed; endmodule\n")
    with pytest.raises(memory.MemoryProfileError):
        memory.select_memory_profile(row, config, source, names)


def test_reviewed_memory_limit_accepts_pinned_neutral_top(tmp_path, monkeypatch):
    source, row, _config, names = _profile(tmp_path, monkeypatch, "sample")
    neutral = {"kind": "core-config", "elaboration": {"top": "top"},
               "source_sets": {"files": names}}
    memory.PROFILES["sample"]["config_semantic_sha256"] = _digest(neutral)
    assert memory.select_memory_profile(row, neutral, source, names)[
        "synth_memory_max_bits"] == "8192"
    neutral["elaboration"]["top"] = "other"
    with pytest.raises(memory.MemoryProfileError, match="memory_profile_identity_drift"):
        memory.select_memory_profile(row, neutral, source, names)


def test_target_library_is_separate_from_neutral_core_list(tmp_path, monkeypatch):
    source, row, config, names = _profile(tmp_path, monkeypatch,
                                          "e603_hbird", target=True)
    selected = memory.select_memory_profile(row, config, source, names)
    assert selected["final_ordered_sources"] == ["a.v", "library.v", "b.v"]
    assert selected["target_owned_files"][0]["insert_index"] == 1
    assert selected["source_digest"] != selected["final_source_digest"]

    (source / "library.v").write_text("module changed; endmodule\n")
    with pytest.raises(memory.MemoryProfileError,
                       match="e603_target_library_drift"):
        memory.select_memory_profile(row, config, source, names)


def test_vhdl_profile_requires_pinned_converted_verilog(tmp_path, monkeypatch):
    source, row, config, names = _profile(tmp_path, monkeypatch, "NOEL-V")
    converted = tmp_path / "converted.v"
    converted.write_text(f"// {source}\nmodule converted; endmodule\n")
    monkeypatch.setitem(memory.PROFILES["NOEL-V"], "normalized_converted_sha256",
                        hashlib.sha256(converted.read_bytes().replace(
                            str(source).encode(), b"<SOURCE_ROOT>")).hexdigest())
    monkeypatch.setitem(memory.PROFILES["NOEL-V"], "conversion_profile_digest",
                        "conversion-pin")
    selected = memory.select_memory_profile(row, config, source, names,
                                            converted_source=converted)
    assert selected["converted_verilog_sha256"]
    assert selected["normalized_converted_sha256"]
    assert selected["conversion_profile_digest"] == "conversion-pin"
    with pytest.raises(memory.MemoryProfileError,
                       match="converted_verilog_missing_or_linked"):
        memory.select_memory_profile(row, config, source, names)
    converted.write_text("module changed; endmodule\n")
    with pytest.raises(memory.MemoryProfileError, match="converted_verilog_drift"):
        memory.select_memory_profile(row, config, source, names,
                                     converted_source=converted)
