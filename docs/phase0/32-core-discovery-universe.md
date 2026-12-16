# Fixed-top discovery universe: 32 pinned cores

The source graph and checked frontend paths have now been probed on **32
distinct cores**. This includes eight earlier pinned cases and the 24 new
RV-Bench configs below. The new [cohort A](artifacts/core_universe_cohort_a.json)
and [cohort B](artifacts/core_universe_cohort_b.json) receipts pin each config
hash, checkout revision, candidate file hashes, top, defines, includes,
selection, first rejection, and frontend outcome. An independent review of
all 24 current config, HEAD, and candidate pins found zero mismatches.

| New core | Selected/configured | Yosys on selection | Slang on selection |
| --- | ---: | --- | --- |
| AUK-V-Aethia | 8/8 | Pass | Reject |
| AdamRiscv | Reject | — | — |
| Anfield | Reject | — | — |
| Baby-Risco-5 | 6/6 | Pass | Reject |
| Evensgn_RISC-V-CPU | Reject | — | — |
| Fahad-Habib_RISC-V-Single-Cycle-Processor | Reject | — | — |
| Fede997_RISCV-PROCESSOR | 1/1 | Reject | Pass |
| Grande-Risco-5 | Reject | — | — |
| Minimax | Reject | — | — |
| NF5 | Reject | — | — |
| Pequeno-Risco-5 | 10/10 | Pass | Pass |
| PipyV | 14/14 | Reject | Reject |
| RISC-V_Angelo | 9/9 | Pass | Pass |
| RISCVPipelinedProcessor | Reject | — | — |
| RISCV_Single_Cycle | 13/13 | Pass | Pass |
| RS5 | Reject | — | — |
| RV12 | Reject | — | — |
| RV32IC-CPU | Reject | — | — |
| Ridecore | 35/39 | Reject | Pass |
| Risco-5 | 10/10 | Reject | Pass |
| RudolV | 1/4 | Pass | Reject |
| SparrowRV | 9/11 | Pass | Pass |
| SprintRV | Reject | — | — |
| Stardusten_riscv | 12/12 | Pass | Pass |

Of these 24, **12 graph selections completed**, and **5** of those passed
both checked frontends. The other 12 graph calls rejected. A dash means no
frontend result on a graph-selected list. Cohort B also saved some direct
frontend diagnostics on the full configured list after graph rejection; those
are not counted as graph-qualified outcomes.

The eight earlier distinct cases are [PicoRV32](multicore-source-discovery-replay.md),
[RISCuinho](checked-frontend-input-comparison.md),
[riscv_fpga](riscv-fpga-second-core-final-inputs.md),
[riscv_pipeline](multicore-source-discovery-replay.md),
[e603_hbird](e603-model-assisted-source-delta.md), and
[Hazard3, KianV, TinyRV](additional-core-source-probes.md). Their scopes
differ: e603 uses a pinned graph-only cell model; several others have one
checked config rather than paired final ASIC/FPGA jobs.

The rejections expose real boundaries, including unsupported syntax or
hierarchies, missing candidate providers, a source path with spaces, frontend
specific headers, and undriven nets. In particular, Evensgn has a provider
from a textual include outside its candidate list; the current selector
rejects that provenance instead of silently accepting it. The pass rate is
therefore **not** a general correctness estimate or a reason to publish
unreviewed source deltas. This corpus establishes reproducible outcomes and
specific next compatibility work while leaving the frozen Phase 0 checks
unchanged.

The [source-backed attribution](32-core-failure-attribution.md) separates
source/config defects from discovery and frontend coverage limits.

The [e603 final-job review](e603-final-asic-job-source-review.md) subsequently
confirmed its eight ASIC compile inputs with the original library; synthesis
stopped at the flow's memory-size limit before a mapped result.
