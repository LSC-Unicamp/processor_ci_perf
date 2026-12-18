# Checked-job ASIC and FPGA source-delta closure

The source-delta review closes for the pinned jobs with executed source-input
evidence. The remaining configs in the 202-config inventory stay **candidates**
until a lint-backed Discover base and paired, stage-labeled effective jobs exist.
This disposition does not expand or change the frozen Phase 0 checklist.

| Checked case | Neutral source selection | Evidence limit |
| --- | --- | --- |
| PicoRV32 | The selected one-file [stage review](picorv32-stage-source-review.md) needs no core source delta. | Applies to its pinned revision and profiles. |
| RISCuinho | The [Discover publication](riscuinho-source-publication-review.md) selects eight ASIC and six FPGA metrics core files. | Its FPGA hardware route is outside that publication. |
| e603_hbird | Discover `09a66a7` published a four-file explicit simulation base with an embedded reviewed patch. The [six-file FPGA frontend replay](../../../processor_ci_discover/docs/evidence/perf-e603-fpga-six-file-replay.json) qualifies removal of an inactive RAM file from the archived seven-file frontend input. The ASIC list has seven core files; `std_lvt.v` remains a separately pinned target library. | The six-file replay is a new frontend input, not historical argv equality or a mapped FPGA metrics result. RTL warnings, memory mapping, timing, and behavior remain separate. |
| riscv_fpga | Discover `3921236` published the explicit three-file opened simulation/FPGA list and a six-file ASIC addition with reviewed order. Its embedded patch and all nine possible core RTL files are pinned. | The original ASIC Slang job stopped on an RTL diagnostic; the publication qualifies **source membership only**, not operational ASIC synthesis. |

Both new configs replay their embedded patches from clean upstream checkouts
using Discover's bounded materializer, and the shared resolver returns the
checked ordered core file lists. Perf's prepared-source adapter independently
replayed simulation lint for the same patched trees. A separate local replay
of the e603 six-file Yosys command matched its recorded stdout and stderr
SHA-256 values. Focused Perf adapter tests passed (7); directly implicated
Discover materializer and legacy tests passed (39). No source or correctness
repair was made here.

The [ASIC review](remaining-asic-source-deltas.md) and
[FPGA review](remaining-fpga-source-deltas.md) started from 27 authored
`sim_files`/`files` disagreements; that count is not a count of qualified
deltas. Unprepared cases remain candidates. The
162 configs without `sim_files` likewise provide no no-delta proof. Ibex,
riscv_pipeline, TinyRV, Hazard3 and KianV have only partial or unpaired stage
evidence in this scope. New prepared, paired jobs are needed before assigning
their neutral stage patches. Target assets, metrics, RTL correctness and
hardware behavior remain with their later roadmap owners.
