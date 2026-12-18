# Remaining FPGA core-source delta review

This review uses the frozen [202-config release inventory](release_inventory.md)
at RV-Bench `bc479527debe00bee704f16a86b2ae739114adad` and the pinned
Phase 0 source-graph and final-input receipts. It decides ordered **core RTL
membership** only. A board constraint, ROM image, Wrapper/Controller asset,
mapping difference, clock warning, or RTL semantic diagnostic is recorded
separately. No frozen check or denominator changes here. The original review
ran no HDL job; the later e603 six-file frontend replay is linked below.
Closure scope is the checked jobs below; configs without prepared, paired
effective jobs remain candidates in the 202-config inventory.

## Decisions supported by current evidence

| Case and exact mode | Core-source disposition | Limit |
| --- | --- | --- |
| PicoRV32, pinned one-file selection | [No ASIC, FPGA metrics, or FPGA hardware core delta](picorv32-stage-source-review.md). The hardware profile supplies its integration files and constraint as target assets. | New source revisions or stage options need a new comparison. |
| RISCuinho, `SIMULATION` FPGA metrics mode | [Published Discover v1 selection](riscuinho-source-publication-review.md): six reachable files from the ten-file candidate base, excluding `InstructionDecoderCSO.v`, `IVerilogInstructionTable.v`, `DataBusControl.v`, and `ProgramMemory.v`. The prepared-source graph and final metrics comparison support this exact selection. | No FPGA hardware selection is published by that review. |
| e603_hbird, `FPGA_SOURCE` metrics mode | The [Discover publication](../../../processor_ci_discover/docs/perf-e603-source-publication.md) starts from four explicit simulation RTL files, adds sync and clockgate sources for the six-file FPGA metrics list, and adds RAM for ASIC. The [new six-file frontend replay](../../../processor_ci_discover/docs/evidence/perf-e603-fpga-six-file-replay.json) matches the archived seven-file run's reachable statistics. | The historical FPGA argv contained seven files, including inactive RAM. The new six-file frontend selection does not qualify later mapped metrics or correctness; ASIC `std_lvt.v` remains a target asset. |

## riscv_fpga: source selection versus neutral-base choice

The pinned prepared core is revision
`def2d90ed133fc0c052478dcbe6663295cdf8c21` with reviewed patch SHA-256
`f682f10d947338c843615f64611ab8bebe4faf4baa904377eec6e72ca6f105ee`.
The [source graph and final-input receipt](riscv-fpga-second-core-final-inputs.md)
select all nine legacy `files` for the no-define ASIC mode and exactly
`src/ciscv.v`, `src/eeprom.v`, `src/mandelbrot.v`, in that order, for the
`PROCESSOR_CI` FPGA metrics mode. The original, reviewed three-file Colorlight
metrics job completed. The same selected files and hashes appear in the
unpublished [neutral candidate](artifacts/riscv_fpga_unpublished_neutral_candidate.json),
graph, final script, argv and logs. Its six exclusions are exactly
`src/spi.v`, `src/peripherals.v`, `src/rom.v`, `src/ram.v`,
`src/memory_bus.v`, and `src/uart.v` **relative to that nine-file base**.
The original ORFS ASIC job opened the nine listed files but stopped on a
Slang RTL diagnostic in `mandelbrot.v`; the later mapped run used an
unpublished private source correction and is not evidence for publishing the
original source bytes. The Slang diagnostic does not change this file
membership decision.

The pinned release [flat config](../../../RV-Bench/config/cores/riscv_fpga.json)
also has `sim_files=["src/ciscv.v"]`. The nine-file neutral candidate inherited
legacy synthesis `files`; it was **not derived from that one-file simulation
list**. The one-file simulation command implicitly opened `eeprom.v` and
`mandelbrot.v`, so treating its literal argv as a complete source list would
hide two providers. The later [Discover publication](../../../processor_ci_discover/docs/evidence/perf-riscv-fpga-source-publication.md)
instead makes the three opened simulation RTL files explicit: FPGA metrics
needs no core delta, while ASIC adds six files in the checked order. The
six-exclusion form remains conditional on the unpublished nine-file legacy
base. The original ASIC Slang diagnostic still blocks operational synthesis
of the published source bytes; this source membership decision required no
RTL repair.

The [reduced/full metrics comparison](riscv-fpga-source-delta-qualification.md)
reported different mapped resource counts under one fixed seed; that is
reviewed intended drift under the frozen P0C-03 comparison categories, not a
reason to add an inactive core source. The Colorlight constraint names do
not match this iceFUN core, so board timing remains unqualified. Neither
fact changes the published core file list.

## Other observed differences that cannot yet be published

| Case | Source evidence | Exact missing source-selection input |
| --- | --- | --- |
| Ibex | The [published neutral base](source-delta-candidate-boundary.md) and selected legacy `files` have the same 58 ordered core paths. A bounded [include-path comparison](ibex-include-path-comparison.md) found byte-identical Verilator preprocessing with five versus six include directories. The eight `sim_files` entries are a separate authored subset. | Current, stage-labeled final FPGA metrics and hardware inputs under the selected defines and target assets. The eight-file subset alone cannot justify a 50-file FPGA addition or exclusion. |
| riscv_pipeline | The [reviewed source patch](riscv-pipeline-source-variant-qualification.md) yields coherent seven-file ModelSim and eight-file Vivado sets with different same-name `dmem` implementations; each elaborates. | An effective, stage-labeled final FPGA job and matching simulation/ASIC job at one revision and top. Directory names cannot assign the variants to a stage. |
| Hazard3, KianV, TinyRV | [Single-config frontend probes](additional-core-source-probes.md) identify selected closure for their one inspected mode. | Paired ASIC/FPGA effective jobs and a reviewed Discover base. No FPGA include, exclude, replacement or order change follows from one graph. |
| Aquila and yarvi images | The [inventory](release_inventory.md) records target memory-image maps. | These are target assets to pin with final jobs, not core RTL source deltas. |

The inventory's 27 authored `sim_files`/`files` differences were candidates,
not 27 stage deltas. The 162 configs without `sim_files` do not prove zero
delta. Generated outputs, VHDL libraries, headers, and target files need
their own checked preparation and final-job provenance. For the unpaired
configs, the remaining FPGA source-selection boundary is an input-evidence
gap: a pinned simulation base, two stage-labeled effective filelists at the
same source revision and top, and a reviewed exact include/exclude/order
decision. Correctness,
memory implementation, mapping, timing and board repair are separate work.
