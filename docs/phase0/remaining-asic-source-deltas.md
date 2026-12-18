# Remaining ASIC source-delta boundary

This review uses the frozen [202-config release inventory](release_inventory.md)
at RV-Bench commit `bc479527debe00bee704f16a86b2ae739114adad` and the
already pinned Phase 0 frontend and final-job receipts. It classifies **file
selection**, not RTL correctness, macro implementation, timing, or power. No
frozen check or denominator changed, and this review ran no HDL tool.
Closure scope is the checked jobs below; configs without prepared, paired
effective jobs remain candidates in the 202-config inventory.
The later [checked-job closure](checked-job-source-delta-closure.md) records
the e603 and riscv_fpga neutral source publications. The inventory categories
below remain an audit of authored lists, not a publication count.

## Source-list differences in the release selection

The inventory identifies 27 configs whose authored `sim_files` differ from
`files`. Reading those exact config blobs gives the following disjoint groups:

| Authored relationship | Count | Keys and source-selection meaning |
| --- | ---: | --- |
| Simulation list is a strict subset of `files` | 17 | Evensgn_RISC-V-CPU, Fahad-Habib_RISC-V-Single-Cycle-Processor, Stardusten_riscv, Zhulong-RISCV-CPU, brockboe_riscv_processor_mp3, e603_hbird, ibex, ibex_lockstep, ibex_max, ibex_min, riscv-processor, riscv_fpga, scarv-cpu, undefined01_riscv, vanilla-riscv, wb_riscvscale, ysyx_riscv64_cpu. The omitted members are **candidates** for stage additions; a short simulation list may also be only a lint subset. |
| Simulation list is empty | 6 | Grande-Risco-5, Grande-Risco-5_min, SprintRV, T13x, cve2, riscv-atom. An empty list supplies no simulation base for an ASIC comparison. |
| Simulation list is a strict superset | 2 | cva6 adds `clk_rst_gen.sv` for simulation; the pinned riscv_pipeline config adds `vivado/xgriscv_mem.v`. These are candidates for simulation-only assets or a source-list defect, not automatic ASIC exclusions. |
| Same members, different order | 1 | simple_riscv_cpu reverses the three-file order; any order-only delta requires an executed frontend dependency and final-job receipt. |
| Substitution | 1 | Fede997_RISCV-PROCESSOR lists `cpuRISCV-cpu_test.v` in `files` and `cpuRISCV-cpu_summation.v` in `sim_files`; the selected top and active variant have not been compared under paired jobs. |

These are authored-list relationships, **not 27 qualified ASIC deltas**.
The release inventory does not contain final opened ASIC and FPGA inputs for
each key. A path name or directory (`vivado`, `modelsim`, `test`) cannot assign
a file to a synthesis stage. The same rule applies to the 162 configs without
`sim_files`: omission does not prove a zero delta.

## Checked case dispositions

| Case | ASIC source-delta disposition | Remaining source-selection evidence |
| --- | --- | --- |
| PicoRV32 | No core file delta for the pinned one-file selection; the [current stage review](picorv32-stage-source-review.md) checks its selected routes. | A new source revision or stage define requires a new comparison. |
| RISCuinho | Reviewed and [published](riscuinho-source-publication-review.md) ASIC selection; its graph uses eight reachable core files and the metrics stage six. | No further ASIC source change for that pinned revision/top/defines. |
| e603_hbird | [Discover publication](../../../processor_ci_discover/docs/perf-e603-source-publication.md) selects a four-file simulation base, seven ASIC core files and six FPGA metrics core files. The original `std_lvt.v` remains pinned **target library membership**, inactive under selected `SYNTHESIS`; the [paired ORFS check](e603-target-qualification-checkpoint.md) verifies its final filelist. | The six-file FPGA list is qualified by a new frontend replay, distinct from the archived seven-file invocation. Target metrics and RTL correctness remain unqualified. |
| Ibex | The [published neutral base and legacy `files`](source-delta-candidate-boundary.md) contain the same 58 core paths in the same order. The eight-file `sim_files` list is not the published neutral base. | A current executed ASIC final filelist and the five-versus-six include-directory comparison are absent; archived ASIC `rtl.f` bytes were unavailable. Do not invent a 50-file ASIC addition from `sim_files`. |
| riscv_pipeline | A later [source patch](riscv-pipeline-source-variant-qualification.md) gives coherent ModelSim and Vivado pools, with distinct same-name memory providers; the earlier release config had a mixed list. | Neither pool is assigned by a checked ASIC-versus-FPGA effective job. The fixed-top graph selects six members per pool but cannot decide their stage roles. Keep replacement unassigned. |
| TinyRV, Hazard3, KianV | [Single-config frontend probes](additional-core-source-probes.md) identify selected source closure and diagnostic boundaries. | No paired, pinned stage jobs. No ASIC-specific include/exclude/order can be stated from these probes. |
| riscv_fpga | [Discover publication](../../../processor_ci_discover/docs/evidence/perf-riscv-fpga-source-publication.md) makes the three-file opened simulation list explicit; ASIC adds six ordered core files, while FPGA metrics needs no core delta. | The original ASIC Slang run remains blocked by an RTL diagnostic. This publication certifies source membership, not operational ASIC synthesis. |

The other authored-list candidates require a lint-backed Discover base and
two checked, stage-labeled effective jobs or equivalent final input receipts
at the **same source revision and core top**. Only then can the active graph,
headers, unique providers and exact ordered inputs decide a neutral core
include/exclude/order versus a target asset. This is an input-evidence gap,
not a request to repair RTL. The current ASIC lane cannot certify another
source delta from list differences alone.
