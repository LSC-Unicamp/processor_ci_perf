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
| RS5 | Serial Slang removal keeps the fixed-top elaborated AST unchanged with 12 of 19 direct sources; the selected frontend passes and maps 12 origins | The seven omitted sources are excluded only from this fixed-top compile input. Cross-stage replacement and final-job behavior still need review. |
| NF5 | The same bounded reduction keeps 27 of 29 direct sources; the selected frontend passes and maps their origins | Omitted `Define.v` is still consumed as a header and pinned by SHA-256. The reduction does not make that header optional. |

The RTLIL fallback removes a Yosys **process-lowering** dependency from source
selection. The Slang AST fallback restores definition provenance only when its
selected files are covered, the top is present and no origin is ambiguous.
For single-unit jobs with at most 48 candidates, discovery repeats a baseline
AST to check fingerprint stability, then serially removes one source at a
time. It accepts a removal only when Slang exits successfully and the
elaborated design matches the baseline after normalization of process-local
AST pointer IDs. A separate selected-source include capture hashes headers,
including NF5's `Define.v`; selected frontend runs then check the resulting
source lists. These are reviewable source-selection candidates, not proof of a
globally minimal list, final ASIC/FPGA job equality, or hardware behavior.
The frozen structural oracle is unchanged.
