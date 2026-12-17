# Remaining graph-parser discovery gaps

The [pinned rerun](artifacts/remaining_discovery_algorithm_gap_rerun.json)
rechecks every candidate hash from the earlier 32-core cohort receipts before
and after discovery. It uses the same top, source order, includes and defines.
The [e603 rerun](e603-technology-library-provenance.md) separately checks the
ASIC technology-library provenance against its final job.

| Core | Result | Remaining boundary |
| --- | --- | --- |
| AdamRiscv | 22 of 22 files and 22 module origins recovered by Yosys `hierarchy; write_rtlil` after `proc; write_json` fails | Its multiple-edge reset/flush process still prevents the existing Yosys structural frontend from passing. The RTLIL result is a source graph, not synthesis qualification. |
| RV12 | Slang trims 29 of 33 files; its compiled AST supplies 25 definition origins when the Yosys Slang plugin fails | Module origins are available for candidate review; Slang frontend success still does not qualify a final ASIC or FPGA job. |
| RS5 | Slang single-unit graph retains all 19 files, and its compiled AST maps 19 definition origins | Slang forbids dependency trimming in single-unit mode; source reduction remains unproved. |
| NF5 | Slang single-unit graph accepts all 29 candidates | `Define.v` is macro-only, and module origins do not cover every selected file. Full-pool selection and incomplete provider mapping remain explicit. |

The RTLIL fallback removes a Yosys **process-lowering** dependency from source
selection. The Slang AST fallback restores definition provenance only when its
selected files are covered, the top is present and no origin is ambiguous.
Neither fallback changes the frozen structural oracle or treats a graph pass as
hardware validation. For RS5 and NF5, the single-unit full pool is still a
safe compile input, but an exact minimum list has not been established.
