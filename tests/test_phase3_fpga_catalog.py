from pathlib import Path

from core.backends.fpga.metrics_catalog import build_picorv32_catalog


def test_selected_catalog_is_fixed_and_carries_inspection_evidence(tmp_path: Path) -> None:
    perf = tmp_path / "perf"
    profiles = perf / "profiles/fpga_metrics"
    profiles.mkdir(parents=True)
    (perf / "main.py").write_text("# pinned driver\n")
    (perf / "core").mkdir()
    (perf / "core/fpga.py").write_text("# pinned engine\n")
    (profiles / "picorv32_ecp5_45f_manifest.json").write_text("manifest\n")
    receipt = perf / "docs/phase0/artifacts/picorv32_metrics_final_receipt.json"
    receipt.parent.mkdir(parents=True)
    receipt.write_text("receipt\n")
    catalog = build_picorv32_catalog(
        perf_root=perf,
        discover_root=tmp_path / "discover",
        source_root=tmp_path / "pico",
        state_root=tmp_path / "state",
        python_path=Path("/usr/bin/python3"),
        yosys_bin=Path("/opt/oss-cad-suite/bin/yosys"),
        nextpnr_bin=Path("/opt/oss-cad-suite/bin/nextpnr-ecp5"),
    )
    assert catalog["kind"] == "perf-phase1-catalog"
    assert list(catalog["selections"]) == [
        "fpga_metrics:picorv32-ecp5-45f-ooc-clock25-v1"
    ]
    selected = next(iter(catalog["selections"].values()))
    assert selected["argv"][0] == selected["tool_path"]
    assert selected["argv"][selected["argv"].index("--files") + 1] == str(tmp_path / "pico/picorv32.v")
    assert selected["argv"][selected["argv"].index("--constraint") + 1] == str(
        profiles / "picorv32_core_clock25.lpf"
    )
    assert "--no-bitstream" in selected["argv"]
    assert "build/colorlight_i9.pnr.json" in selected["expected_outputs"]
    assert selected["fpga_manifest_sha256"] != selected["phase0_receipt_sha256"]
    assert len(selected["staged_inputs"]) == 2
