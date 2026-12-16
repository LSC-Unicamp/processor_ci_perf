# Additional fixed-top source-discovery probes

Three more pinned RV-Bench cores exercise the graph selector and both
frontend receipt paths. The [machine record](artifacts/additional_core_source_probes.json)
contains source revisions, config and candidate hashes, selected files,
frontend outcome and consumed-header hashes.

| Core | Selected/configured sources | Checked frontends | Boundary observed |
| --- | ---: | --- | --- |
| Hazard3 `hazard3_core` | 14/21 | Yosys and Slang pass | Both consume the same six header files and bytes. |
| KianV `kianv_harris_mc_edition` | 28/29 | Yosys and Slang pass | Seven headers are common; Slang additionally opens `design_func.vh`. Header closure is frontend specific. |
| TinyRV `tinyriscv` | 12/16 | Slang passes; Yosys rejects 32 `check -assert` problems | Source reachability alone cannot qualify a Yosys synthesis frontend. |

The [TinyRV source review](tinyriscv-yosys-failure.md) resolves those 32
warnings to one undriven 32-bit CLINT read-address port; an isolated tie-off
diagnostic clears the check without changing the pinned core.

Each run uses its config's exact file order, include directories, defines and
fixed top. KianV uses the authored `NUM_ENTRIES_ITLB=64` and
`NUM_ENTRIES_DTLB=64` defines. The excluded files are listed in the machine
record. Neither the seven unreachable Hazard3 files nor the one unreachable
KianV file are inferred to be generally unnecessary outside these tops and
define sets.

These are **single-config frontend probes**. Their configs do not supply two
distinct checked ASIC and FPGA stage jobs, so no ASIC/FPGA source delta is
published for them. Together with the e603 replay and earlier PicoRV32,
RISCuinho and riscv_fpga checks, they broaden the observed source shapes,
but do not prove correctness for arbitrary cores. The frozen Phase 0 checks
and selected PicoRV32 closure are unchanged.
