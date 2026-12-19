# Phase 5 raw-report parser qualification

The [versioned corpus](parser_corpus.json) pins the actual report bytes, their
stored archive bytes, sizes and the tool versions observable in saved stdout.
It is deliberately small. Its selected ORFS and ECP5 entries are existing
measured jobs. The original Vivado 2021.2 entry is a genuine external
parser-format example with a separate source hash. A later
[selected neutral Vivado 2024.2 run](vivado_selected_checkpoint.md) adds
version-bound routed reports for the checked PicoRV32 source.

| Corpus | Raw source and stage | Parser and selected fields | Tool identity |
| --- | --- | --- | --- |
| PicoRV32 ASAP7 ORFS | [Phase 2 fresh area CSV](../phase2b/artifacts/picorv32_area_csv.gz), [finish report](../phase2b/artifacts/picorv32_finish_report.gz), [stdout](../phase2b/artifacts/picorv32_stdout.gz); finish completed | `orfs_area_finish` v1.1.0; 1,529.52948 cell-library area units, 582.1065 sequential, no reported macro/footprint, 10 ps objective, 880.54 ps minimum period, Fmax 1,135.66 MHz, WNS -870.54 ps and TNS -696,555.81 ps. Objective failed; power unavailable. | OpenROAD `26Q2-1164-g08f67ee5ec`, Yosys `0.69+274`; selected image digest is in the [Phase 2 checkpoint](../phase2b-ordinary-asic-checkpoint.md). |
| PicoRV32 ECP5 | [Phase 0 real CSV](../phase0/artifacts/picorv32_metrics_final_report.csv.gz), [nextpnr JSON](../phase0/artifacts/picorv32_metrics_final_pnr_report.json), [flow](../phase0/artifacts/picorv32_metrics_final_flow.json), [synthesis JSON](../phase0/artifacts/picorv32_metrics_final_synth.json.gz); route completed | `ecp5_nextpnr_metrics` v1.1.0; 1,826 LUT and 573 FF, separate 25 MHz objective and 101.55377197 MHz Fmax; WNS and power unavailable. CSV resource counts agree with nextpnr. FMAX is excluded from resource rows. | One `read_verilog_sv`/`abc9` attempt; Yosys `0.69+274` and nextpnr `0.11.1-59-g837d0eed` bound by launcher hashes in the [Phase 0 receipt](../phase0/artifacts/picorv32_metrics_final_receipt.json) and [version output](../phase4/artifacts/tool_versions/nextpnr-ecp5.txt). |
| NEORV32 ECP5 | [Phase 3 selected partial CSV](../phase3/artifacts/neorv32_synthesis_partial.csv.gz); synthesis only | 1,455 LUT and 716 FF remain partial. Missing memory is unavailable; printed or stale Fmax is not promoted without a valid nextpnr report. | `read_verilog_sv`/`abc9` as pinned in the [selected source review](../phase3/neorv32-selected-published-source-review.md). |
| PicoRV32 Vivado example | [Archived raw log](artifacts/picorv32_eqy_vivado_2021_2.log.gz) from the OSS-CAD-suite EQY `picorv32_modified.v` example (source SHA-256 `d4a5b788bbec8bc576e9c975d732b18b718fce7f63956bc95b7a2c57d9c96548`); `opt_design` and `report_utilization` completed | `vivado_optimized_utilization` v1.0.0 parses 991 LUT, 564 FF and explicitly reported zero BRAM. It flags 342 bonded IOB and one BUFGCTRL as omitted positive resources. `report_timing` says `Slack: inf`, `Path Group: (none)`; timing and power stay unavailable. | Vivado v2021.2 build 3367213, device `xc7k70tfbg676-3`, optimized/unplaced state. |
| PicoRV32 Vivado selected | [Pinned raw report manifest](vivado_selected_manifest.json) from [one selected neutral job](vivado_selected_checkpoint.md); synthesized and routed out-of-context | `vivado_selected_2024` v1.0.0 parses 938 synthesis LUT, 918 routed LUT, 575 FF, zero BRAM/DSP, 2.906 ns internal-clock WNS and vectorless 0.011 W dynamic power. It verifies raw CSV agreement, report version/part/stage and zero route errors. | Vivado v2024.2 build 5239630, `xc7a100tcsg324-1`; 34 inputs and 201 outputs lack delay constraints. |

The ASIC parser now checks the exact 64-hex raw SHA when supplied, rejects a
missing or truncated finish marker, and reconciles reported Fmax against
minimum period and the verified Liberty time conversion. It reports clock
target and achieved Fmax separately; a genuine raw zero remains zero while
missing macro, physical footprint and power stay null/unavailable. It rejects
bool, nonfinite and contradictory measurements. The ECP5 parser keeps its
existing pinned CSV/PNR hash and stage checks and now verifies the legacy CSV
FMAX ratio against raw target/achieved values. Its separate `clock_target_mhz`
and `fmax_mhz` fields preserve the prior field names for existing consumers.

Both selected normalizers add `parser_provenance` with name, version, raw
format and `raw_tool_version: null`. Tool version is null there because a
standalone report parser cannot authenticate its executable. The corpus binds
actual versions to saved stdout/launcher hashes. The Vivado parser accepts
only this exact version/header and exposes its version from the report; it
does not produce a placed or timing-qualified result.

The [original focused test](../../tests/test_phase5_parser_qualification.py) replays
the real raw bytes and checks stale hash, truncated finish/PNR, changed ASIC
Fmax, zero FPGA Fmax, Vivado version/part and utilization-ratio changes. The
previous selected ASIC/ECP5 parser controls remain valid. The
[selected Vivado replay](../../tests/test_phase5_vivado_selected_parser.py)
checks the 2024.2 raw corpus, hashes, stage, version and clock objective.
A changed backend format or tool version requires fresh parser qualification.
This selected result supplies internal-clock-only timing and vectorless
power; it does not qualify board paths or other Vivado targets.
